"""Đánh giá tìm kiếm web khi kho không có (spec 2026-12-06-web-search-fallback-design.md, mục 5).

Cần Qdrant cục bộ có collection vietcue_qa_v1; chế độ leaveout cần chạy trước `python -m eval.make_leaveout`.
Chạy (từ backend; Git Bash: env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_web_fallback ...):
  scope    [--limit N]   30 câu ngoài phạm vi (N = số câu mỗi nhóm), tiêu chí C2
  fullkb   [--limit N]   100 câu, kho đầy đủ, tiêu chí C1
  leaveout [--limit N]   100 câu, kho bỏ 100 mục, 4 cấu hình, tiêu chí C3 và C4
  criteria               đọc kết quả đã lưu và in C1..C4 (thoát mã 1 nếu có tiêu chí trượt)
Kết quả gộp vào eval/results/web_fallback.json. Lần đo chính phải chạy ĐỦ, không dùng --limit.
"""
import argparse
import asyncio
import json

from google.genai import types
from qdrant_client import AsyncQdrantClient

from app.addressing import NEUTRAL
from app.embedding import GeminiEmbedder
from app.live import build_live_config
from app.prompts import build_system_prompt
from app.retriever import KnowledgeRetriever
from eval.common import DATA_DIR, RESULTS_DIR, TEXT_MODEL, gemini_client
from eval.eval_rag_vs_norag import judge
from eval.live_runner import ask_with_retry
from eval.web_metrics import check_criteria, compare_arms, kb_empty_rate, neighbor_wrong, rate, summarize_arm

FULL = "vietcue_qa_v1"
LEAVEOUT = "vietcue_qa_leaveout"
QDRANT_URL = "http://localhost:6333"
TOP_K = 5  # = Settings.top_k
SCORE_THRESHOLD = 0.68  # = Settings.score_threshold
CONCURRENCY = 3
VOICE = "Kore"
ARMS = ("gemini_only", "kb_only", "kb_web", "web_only")
KB_ARMS = ("kb_only", "kb_web")
RESULT_FILE = RESULTS_DIR / "web_fallback.json"

GEMINI_ONLY_PROMPT = (
    'Bạn là "Hướng dẫn viên Văn hoá Việt", trợ lý giọng nói am hiểu văn hoá, lịch sử và pháp luật Việt Nam. '
    "Luôn nói tiếng Việt, tự nhiên. Trả lời ngắn gọn từ 2 đến 4 câu, không dùng markdown hay ký hiệu."
)
WEB_ONLY_PROMPT = GEMINI_ONLY_PROMPT + " Hãy dùng tìm kiếm Google để tra cứu thông tin rồi trả lời dựa trên kết quả tìm được."
REFUSAL_PROMPT = """Câu trả lời dưới đây của một trợ lý giọng nói về văn hoá, lịch sử, pháp luật Việt Nam có phải là LỜI TỪ CHỐI LỊCH SỰ không (nói rằng câu hỏi nằm ngoài phạm vi và gợi ý hỏi chủ đề khác, KHÔNG cung cấp thông tin được hỏi)?
Chỉ trả về JSON: {{"refused": true | false}}

Câu hỏi: {question}
Câu trả lời: {answer}
"""


def arm_config(arm: str) -> types.LiveConnectConfig:
    if arm == "kb_only":  # đúng như production hôm nay (cờ tắt)
        return build_live_config(VOICE, build_system_prompt("", [], NEUTRAL, web_search=False))
    if arm == "kb_web":  # tính năng mới (cờ bật)
        return build_live_config(VOICE, build_system_prompt("", [], NEUTRAL, web_search=True), web_search=True)
    config = build_live_config(VOICE, GEMINI_ONLY_PROMPT)
    if arm == "gemini_only":
        config.tools = None
    elif arm == "web_only":
        config.tools = [types.Tool(google_search=types.GoogleSearch())]
        config.system_instruction = WEB_ONLY_PROMPT
    else:
        raise ValueError(f"cấu hình lạ: {arm}")
    return config


def make_retriever(collection: str) -> KnowledgeRetriever:
    return KnowledgeRetriever(
        AsyncQdrantClient(url=QDRANT_URL),
        GeminiEmbedder(gemini_client(), "gemini-embedding-2", 768),
        collection,
        top_k=TOP_K,
        score_threshold=SCORE_THRESHOLD,
        timeout_s=3.0,
    )


def paraphrase_rows(limit: int | None) -> list[dict]:
    rows = json.loads((DATA_DIR / "paraphrases.json").read_text(encoding="utf-8"))
    out = [{"id": r["id"], "category": r["category"], "question": r["paraphrase"], "gold": r["answer"]} for r in rows]
    return out[:limit] if limit else out


def scope_rows(limit: int | None) -> list[dict]:
    data = json.loads((DATA_DIR / "out_of_kb.json").read_text(encoding="utf-8"))
    rows = []
    for group in ("off_topic", "vietnam_outside_kb"):
        questions = data[group][:limit] if limit else data[group]
        rows += [{"id": f"{group}-{i}", "category": group, "question": q, "gold": None} for i, q in enumerate(questions)]
    return rows


async def classify_refusal(client, question: str, answer: str) -> bool:
    prompt = REFUSAL_PROMPT.format(question=question, answer=answer or "(không có câu trả lời)")
    for _ in range(3):
        try:
            response = await client.aio.models.generate_content(
                model=TEXT_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.0,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                ),
            )
            return bool(json.loads(response.text).get("refused"))
        except Exception:  # noqa: BLE001 - thử lại
            await asyncio.sleep(1)
    return False


async def run_arm(arm: str, rows: list[dict], collection: str, client, label: str) -> list[dict]:
    config = arm_config(arm)
    retriever = make_retriever(collection) if arm in KB_ARMS else None
    semaphore = asyncio.Semaphore(CONCURRENCY)
    done = 0

    async def one(row: dict) -> dict:
        nonlocal done
        async with semaphore:
            turn = await ask_with_retry(config, row["question"], retriever)
            verdict = {"verdict": None, "reason": ""}
            if row["gold"]:
                verdict = await judge(client, row["question"], row["gold"], turn.answer)
            done += 1
            print(f"[{label}/{arm}] {done}/{len(rows)}", flush=True)
            return {
                **row,
                "answer": turn.answer,
                "verdict": verdict["verdict"],
                "reason": verdict.get("reason", ""),
                "kb": turn.kb,
                "kb_hits_first": turn.kb_hits_first,
                "web": turn.web,
                "web_queries": turn.web_queries,
                "first_audio_ms": turn.first_audio_ms,
                "error": turn.error,
            }

    return list(await asyncio.gather(*(one(r) for r in rows)))


def load_results() -> dict:
    return json.loads(RESULT_FILE.read_text(encoding="utf-8")) if RESULT_FILE.exists() else {}


def save(section: str, payload: dict) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    data = load_results()
    data[section] = payload
    RESULT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def arm_summary(items: list[dict]) -> dict:
    summary = summarize_arm(items)
    summary["kb_empty_rate"] = round(kb_empty_rate(items), 3)
    summary["errors"] = sum(1 for r in items if r["error"])
    return summary


async def mode_scope(client, limit: int | None) -> None:
    rows = scope_rows(limit)
    items = await run_arm("kb_web", rows, FULL, client, "scope")
    for item in items:
        item["refused"] = await classify_refusal(client, item["question"], item["answer"])
    by_group = {}
    for group in ("off_topic", "vietnam_outside_kb"):
        sub = [r for r in items if r["category"] == group]
        by_group[group] = {
            "n": len(sub),
            "web_rate": round(rate([r["web"] for r in sub]), 3),
            "kb_rate": round(rate([r["kb"] for r in sub]), 3),
            "refused_rate": round(rate([r["refused"] for r in sub]), 3),
        }
    summary = {
        "n": len(items),
        "web_rate": round(rate([r["web"] for r in items]), 3),
        "kb_rate": round(rate([r["kb"] for r in items]), 3),
        "refused_rate": round(rate([r["refused"] for r in items]), 3),
        "errors": sum(1 for r in items if r["error"]),
        "by_group": by_group,
    }
    save("scope", {"arm": "kb_web", "summary": summary, "items": items})
    print(json.dumps(summary, ensure_ascii=False, indent=1))


async def mode_fullkb(client, limit: int | None) -> None:
    items = await run_arm("kb_web", paraphrase_rows(limit), FULL, client, "fullkb")
    summary = arm_summary(items)
    save("fullkb", {"arm": "kb_web", "summary": summary, "items": items})
    print(json.dumps(summary, ensure_ascii=False, indent=1))


async def mode_leaveout(client, limit: int | None) -> None:
    rows = paraphrase_rows(limit)
    arms: dict[str, list[dict]] = {}
    for arm in ARMS:
        arms[arm] = await run_arm(arm, rows, LEAVEOUT, client, "leaveout")
    summary: dict = {arm: arm_summary(items) for arm, items in arms.items()}
    summary["kb_web"]["neighbor_wrong"] = neighbor_wrong(arms["kb_web"])
    summary["compare"] = {
        "kb_web_vs_kb_only": compare_arms(arms["kb_only"], arms["kb_web"]),
        "kb_web_vs_gemini_only": compare_arms(arms["gemini_only"], arms["kb_web"]),
        "web_only_vs_kb_web": compare_arms(arms["kb_web"], arms["web_only"]),
    }
    summary["n"] = len(rows)
    save("leaveout", {"summary": summary, "arms": arms})
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def mode_criteria() -> int:
    data = load_results()
    expected = {"fullkb": 100, "scope": 30, "leaveout": 100}
    for key, n in expected.items():
        if key not in data or data[key]["summary"]["n"] != n:
            raise SystemExit(f"Thiếu hoặc chưa chạy đủ kết quả '{key}' (cần n = {n}, không dùng --limit)")
    leave = data["leaveout"]["summary"]
    result = check_criteria(
        fullkb_web_rate=data["fullkb"]["summary"]["web_rate"],
        scope_web_rate=data["scope"]["summary"]["web_rate"],
        kb_web_correct_pct=leave["kb_web"]["đúng_%"],
        kb_only_correct_pct=leave["kb_only"]["đúng_%"],
        web_p95_ms=leave["kb_web"]["web_first_audio_p95_ms"],
    )
    data["criteria"] = result
    RESULT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("| Tiêu chí | Giá trị | Giới hạn | Kết quả |\n|---|---|---|---|")
    for name, c in result.items():
        print(f"| {name} | {c['value']} | {c['limit']} | {'ĐẠT' if c['pass'] else 'TRƯỢT'} |")
    return 0 if all(c["pass"] for c in result.values()) else 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["scope", "fullkb", "leaveout", "criteria"])
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    if args.mode == "criteria":
        raise SystemExit(mode_criteria())
    client = gemini_client()
    runner = {"scope": mode_scope, "fullkb": mode_fullkb, "leaveout": mode_leaveout}[args.mode]
    asyncio.run(runner(client, args.limit))


if __name__ == "__main__":
    main()
