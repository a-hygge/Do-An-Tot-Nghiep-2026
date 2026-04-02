import asyncio

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.config import Settings
from app.dataset import QA, load_qa, qa_to_payload
from app.embedding import Embedder, GeminiEmbedder, doc_text
from app.gemini_client import make_client
from app.logs import log_event, setup_logging


async def build_index(
    qdrant: AsyncQdrantClient,
    embedder: Embedder,
    items: list[QA],
    collection: str,
    dim: int,
    batch_size: int = 20,
    retry_delay_s: float = 5.0,
    attempts: int = 6,
) -> int:
    """Nạp items vào collection. Trả về số item đã embed (0 nếu collection đã đủ)."""
    if await qdrant.collection_exists(collection):
        existing = (await qdrant.count(collection_name=collection, exact=True)).count
        if existing == len(items):
            return 0
        await qdrant.delete_collection(collection)
    await qdrant.create_collection(
        collection_name=collection,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )
    for start in range(0, len(items), batch_size):
        batch = items[start : start + batch_size]
        vectors = await _embed_with_retry(embedder, [doc_text(q) for q in batch], attempts, retry_delay_s)
        await qdrant.upsert(
            collection_name=collection,
            points=[
                PointStruct(id=q.id, vector=v, payload=qa_to_payload(q))
                for q, v in zip(batch, vectors, strict=True)
            ],
        )
        log_event("index_progress", done=start + len(batch), total=len(items))
    return len(items)


async def _embed_with_retry(embedder: Embedder, texts: list[str], attempts: int, retry_delay_s: float) -> list[list[float]]:
    for attempt in range(1, attempts + 1):
        try:
            return await embedder.embed(texts)
        except ValueError:
            raise  # lỗi dữ liệu/định dạng: thử lại cũng vô ích
        except Exception as exc:
            if attempt == attempts:
                raise
            delay = retry_delay_s * 2 ** (attempt - 1)
            log_event("embed_retry", attempt=attempt, delay_s=delay, error=f"{type(exc).__name__}: {exc}")
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")


async def _main() -> None:
    setup_logging()
    settings = Settings()
    items = load_qa(settings.data_dir)
    client = make_client(settings)
    qdrant = AsyncQdrantClient(url=settings.qdrant_url)
    try:
        embedder = GeminiEmbedder(client, settings.gemini_embed_model, settings.embed_dim)
        embedded = await build_index(qdrant, embedder, items, settings.collection, settings.embed_dim)
    finally:
        await qdrant.close()
    log_event("index_done", collection=settings.collection, total=len(items), embedded=embedded)


if __name__ == "__main__":
    asyncio.run(_main())
