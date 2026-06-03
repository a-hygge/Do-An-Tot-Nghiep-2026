"""So sánh trả lời có và không có RAG trên 100 câu diễn đạt lại (dạng chữ), chấm bằng giám khảo LLM.

Cần Qdrant local chạy. Chạy (từ backend):
  PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_rag_vs_norag [ngưỡng, mặc định 0.6]
Ghi eval/results/rag_vs_norag.json. Câu hỏi là câu diễn đạt lại (không dùng câu gốc vì câu gốc nằm sẵn trong kho).
Hạn chế: giám khảo là LLM cùng họ với mô hình trả lời.
"""
import asyncio
import json
import sys
from collections import defaultdict

from google.genai import types
from qdrant_client import AsyncQdrantClient

from app.embedding import GeminiEmbedder, query_text
from eval.common import DATA_DIR, RESULTS_DIR, TEXT_MODEL, gemini_client

QDRANT_URL = "http://localhost:6333"
COLLECTION = "vietcue_qa_v1"
TOP_K = 3
CONCURRENCY = 6

SYSTEM = (
    "Bạn là Cô Hương, hướng dẫn viên trả lời câu hỏi về văn hoá, lịch sử và pháp luật Việt Nam. "
    "Trả lời bằng tiếng Việt, ngắn gọn (tối đa 3 câu), đi thẳng vào nội dung."
)
RAG_ADDENDUM = (
    "\n\nDưới đây là thông tin tham khảo từ kho tri thức. Ưu tiên dùng thông tin này nếu liên quan tới câu hỏi; "
    "nếu không liên quan thì trả lời bằng hiểu biết của bạn.\n{context}"
)
JUDGE_PROMPT = """Bạn là giám khảo chấm câu trả lời. Dưới đây là một câu hỏi, đáp án chuẩn và câu trả lời cần chấm.
Chấm theo thang:
- "ĐÚNG": câu trả lời nêu đúng ý chính của đáp án chuẩn, không mâu thuẫn với nó (có thể diễn đạt khác hoặc nói thêm).
- "MỘT PHẦN": nêu đúng một phần ý chính hoặc quá chung chung, thiếu ý quan trọng.
- "SAI": sai, mâu thuẫn với đáp án chuẩn, lạc đề, hoặc từ chối trả lời.
Chỉ trả về JSON: {{"verdict": "ĐÚNG" | "MỘT PHẦN" | "SAI", "reason": "<một câu ngắn>"}}

Câu hỏi: {question}
Đáp án chuẩn: {gold}
Câu trả lời cần chấm: {answer}
"""


async def generate(client, system: str, question: str) -> str:
    response = await client.aio.models.generate_content(
        model=TEXT_MODEL,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=system, temperature=0.0, thinking_config=types.ThinkingConfig(thinking_budget=0)
        ),
    )
    return (response.text or "").strip()


async def judge(client, question: str, gold: str, answer: str) -> dict:
    prompt = JUDGE_PROMPT.format(question=question, gold=gold, answer=answer or "(không có câu trả lời)")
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
            data = json.loads(response.text)
            if data.get("verdict") in ("ĐÚNG", "MỘT PHẦN", "SAI"):
                return data
        except Exception:  # noqa: BLE001 - thử lại
            await asyncio.sleep(1)
    return {"verdict": "SAI", "reason": "giám khảo lỗi"}


async def main(threshold: float) -> None:
    rows = json.loads((DATA_DIR / "paraphrases.json").read_text(encoding="utf-8"))
    client = gemini_client()
    embedder = GeminiEmbedder(client, "gemini-embedding-2", 768)
    qdrant = AsyncQdrantClient(url=QDRANT_URL)
    semaphore = asyncio.Semaphore(CONCURRENCY)

    async def retrieve(question: str) -> list[dict]:
        [vector] = await embedder.embed([query_text(question)])
        response = await qdrant.query_points(
            collection_name=COLLECTION, query=vector, limit=TOP_K, score_threshold=threshold, with_payload=True
        )
        return [{"question": p.payload["question"], "answer": p.payload["answer"], "score": round(p.score, 3)} for p in response.points]

    async def one(row: dict) -> dict:
        async with semaphore:
            question = row["paraphrase"]
            passages = await retrieve(question)
            context = "\n".join(f"- Hỏi: {p['question']} | Đáp: {p['answer']}" for p in passages)
            plain = await generate(client, SYSTEM, question)
            grounded = await generate(client, SYSTEM + (RAG_ADDENDUM.format(context=context) if passages else ""), question)
            plain_verdict = await judge(client, question, row["answer"], plain)
            grounded_verdict = await judge(client, question, row["answer"], grounded)
            return {
                "id": row["id"],
                "category": row["category"],
                "question": question,
                "gold": row["answer"],
                "retrieved_ids_scores": [p["score"] for p in passages],
                "had_context": bool(passages),
                "no_rag": {"answer": plain, **plain_verdict},
                "rag": {"answer": grounded, **grounded_verdict},
            }

    results = []
    for chunk_start in range(0, len(rows), 25):
        results += await asyncio.gather(*(one(r) for r in rows[chunk_start : chunk_start + 25]))
        print(f"{len(results)}/{len(rows)}")

    def tally(items: list[dict], arm: str) -> dict:
        counts = {"ĐÚNG": 0, "MỘT PHẦN": 0, "SAI": 0}
        for item in items:
            counts[item[arm]["verdict"]] += 1
        n = len(items)
        return {"n": n, **counts, "đúng_%": round(100 * counts["ĐÚNG"] / n, 1) if n else 0.0,
                "đúng+một_phần_%": round(100 * (counts["ĐÚNG"] + counts["MỘT PHẦN"]) / n, 1) if n else 0.0}

    by_category: dict[str, list[dict]] = defaultdict(list)
    for item in results:
        by_category[item["category"]].append(item)
    summary = {
        "threshold": threshold,
        "overall": {"no_rag": tally(results, "no_rag"), "rag": tally(results, "rag")},
        "by_category": {c: {"no_rag": tally(v, "no_rag"), "rag": tally(v, "rag")} for c, v in sorted(by_category.items())},
        "with_context_only": {
            "no_rag": tally([r for r in results if r["had_context"]], "no_rag"),
            "rag": tally([r for r in results if r["had_context"]], "rag"),
        },
        "fixed_by_rag": sum(1 for r in results if r["no_rag"]["verdict"] != "ĐÚNG" and r["rag"]["verdict"] == "ĐÚNG"),
        "broken_by_rag": sum(1 for r in results if r["no_rag"]["verdict"] == "ĐÚNG" and r["rag"]["verdict"] != "ĐÚNG"),
        "questions_with_context": sum(1 for r in results if r["had_context"]),
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "rag_vs_norag.json").write_text(
        json.dumps({"summary": summary, "items": results}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.6))
