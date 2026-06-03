"""Tạo collection vietcue_qa_leaveout = vietcue_qa_v1 bỏ đúng các id của bộ paraphrases.json (không embed lại).

Cần Qdrant cục bộ chạy với collection vietcue_qa_v1 (docker compose -f docker-compose.dev.yml up -d qdrant).
Chạy (từ backend): PYTHONUTF8=1 .venv/Scripts/python -m eval.make_leaveout
"""
import asyncio
import json

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from eval.common import DATA_DIR

QDRANT_URL = "http://localhost:6333"
SOURCE = "vietcue_qa_v1"
TARGET = "vietcue_qa_leaveout"
DIM = 768


def leaveout_ids() -> set[int]:
    rows = json.loads((DATA_DIR / "paraphrases.json").read_text(encoding="utf-8"))
    return {int(r["id"]) for r in rows}


async def main() -> None:
    exclude = leaveout_ids()
    qdrant = AsyncQdrantClient(url=QDRANT_URL)
    try:
        total = (await qdrant.count(collection_name=SOURCE, exact=True)).count
        if await qdrant.collection_exists(TARGET):
            await qdrant.delete_collection(TARGET)
        await qdrant.create_collection(
            collection_name=TARGET, vectors_config=VectorParams(size=DIM, distance=Distance.COSINE)
        )
        offset = None
        while True:
            points, offset = await qdrant.scroll(
                collection_name=SOURCE, limit=256, offset=offset, with_payload=True, with_vectors=True
            )
            keep = [PointStruct(id=p.id, vector=p.vector, payload=p.payload) for p in points if int(p.id) not in exclude]
            if keep:
                await qdrant.upsert(collection_name=TARGET, points=keep)
            if offset is None:
                break
        final = (await qdrant.count(collection_name=TARGET, exact=True)).count
        print(f"{SOURCE}: {total} điểm; bỏ {len(exclude)} id; {TARGET}: {final} điểm")
        if final != total - len(exclude):
            raise SystemExit(f"Sai số điểm: mong {total - len(exclude)}, có {final}")
    finally:
        await qdrant.close()


if __name__ == "__main__":
    asyncio.run(main())
