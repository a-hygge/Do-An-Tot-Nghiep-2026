"""Tạo bộ câu hỏi đánh giá truy hồi: 100 câu diễn đạt lại từ kho (phân tầng theo nhóm).

Chạy (từ backend): PYTHONUTF8=1 .venv/Scripts/python -m eval.build_sets
Ghi eval/data/paraphrases.json. Câu ngoài kho viết tay ở eval/data/out_of_kb.json.
"""
import json
import random
import sys
import time
from pathlib import Path

from google.genai import types

from app.dataset import load_qa
from eval.common import BACKEND, DATA_DIR, TEXT_MODEL, gemini_client

PER_CATEGORY = {"Culture": 49, "Law": 30, "History": 21}  # theo tỉ lệ 2.550 / 1.576 / 1.065, tổng 100
SEED = 2026
BATCH = 10

PARAPHRASE_PROMPT = """Bạn giúp tạo bộ câu hỏi kiểm thử cho trợ lý giọng nói về văn hoá, lịch sử, pháp luật Việt Nam.
Với mỗi mục dưới đây có "question" (câu hỏi hoặc cụm từ gốc) và "answer" (đáp án gốc).
Hãy viết lại thành MỘT câu hỏi nói tự nhiên bằng tiếng Việt, như người thật hỏi bằng miệng:
- giữ nguyên ý, vẫn được trả lời đúng bởi "answer";
- đổi cách diễn đạt, KHÔNG sao chép lại cụm từ dài của "question";
- KHÔNG đưa đáp án hay một phần đáp án vào câu hỏi;
- nếu "question" chỉ là cụm danh từ thì biến thành câu hỏi hoàn chỉnh.
Chỉ trả về JSON: một mảng các đối tượng {{"id": <số>, "paraphrase": "<câu hỏi>"}}, đủ mọi id.

Dữ liệu:
{items}
"""

CHECK_PROMPT = """Với mỗi mục có "question" gốc, "answer" gốc và "paraphrase" (câu hỏi mới), hãy đánh giá:
- same_meaning: câu mới có hỏi đúng điều mà "answer" gốc giải đáp không (true/false);
- leaks_answer: câu mới có chứa đáp án hoặc gần như nói luôn đáp án không (true/false).
Chỉ trả về JSON: mảng {{"id": <số>, "same_meaning": <bool>, "leaks_answer": <bool>}}, đủ mọi id.

Dữ liệu:
{items}
"""


def call_json(client, prompt: str) -> list[dict]:
    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model=TEXT_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.4),
            )
            data = json.loads(response.text)
            if isinstance(data, list):
                return data
        except Exception as exc:  # noqa: BLE001 - thử lại với lỗi mạng hoặc JSON hỏng
            print("  retry", attempt + 1, type(exc).__name__, str(exc)[:100], file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("Gemini không trả về JSON hợp lệ")


def main() -> None:
    qa = [q for q in load_qa(Path(BACKEND / "data")) if len(q.question) >= 15]
    rng = random.Random(SEED)
    chosen = []
    for category, count in PER_CATEGORY.items():
        pool = sorted((q for q in qa if q.category == category), key=lambda q: q.id)
        chosen += rng.sample(pool, count)
    rng.shuffle(chosen)

    client = gemini_client()
    rows = []
    for start in range(0, len(chosen), BATCH):
        batch = chosen[start : start + BATCH]
        items = json.dumps([{"id": q.id, "question": q.question, "answer": q.answer} for q in batch], ensure_ascii=False)
        paraphrases = {int(r["id"]): r["paraphrase"].strip() for r in call_json(client, PARAPHRASE_PROMPT.format(items=items))}
        check_items = json.dumps(
            [
                {"id": q.id, "question": q.question, "answer": q.answer, "paraphrase": paraphrases[q.id]}
                for q in batch
                if q.id in paraphrases
            ],
            ensure_ascii=False,
        )
        checks = {int(r["id"]): r for r in call_json(client, CHECK_PROMPT.format(items=check_items))}
        for q in batch:
            if q.id not in paraphrases:
                continue
            check = checks.get(q.id, {})
            rows.append(
                {
                    "id": q.id,
                    "category": q.category,
                    "subcategory": q.subcategory,
                    "split": q.split,
                    "question": q.question,
                    "answer": q.answer,
                    "paraphrase": paraphrases[q.id],
                    "same_meaning": bool(check.get("same_meaning")),
                    "leaks_answer": bool(check.get("leaks_answer")),
                }
            )
        print(f"{len(rows)}/{len(chosen)}")

    out = DATA_DIR / "paraphrases.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for r in rows if r["same_meaning"] and not r["leaks_answer"])
    print(f"ghi {out} | {len(rows)} câu | {ok} câu qua lượt kiểm tự động")


if __name__ == "__main__":
    main()
