import asyncio
import time
from dataclasses import dataclass
from typing import Protocol

from qdrant_client import AsyncQdrantClient

from app.dataset import QA, qa_from_payload
from app.embedding import Embedder, query_text

NOT_FOUND_NOTE = "không có trong kho"
ERROR_NOTE = "tra cứu tạm lỗi"


@dataclass(frozen=True)
class Hit:
    qa: QA
    score: float


@dataclass(frozen=True)
class ToolResult:
    payload: dict
    hits: list[tuple[int, float]]
    latency_ms: float
    error: str | None = None


class ToolRunner(Protocol):
    async def run_tool(self, query: str) -> ToolResult: ...


class KnowledgeRetriever:
    def __init__(
        self,
        qdrant: AsyncQdrantClient,
        embedder: Embedder,
        collection: str,
        top_k: int = 5,
        score_threshold: float = 0.6,
        timeout_s: float = 3.0,
    ) -> None:
        self._qdrant = qdrant
        self._embedder = embedder
        self._collection = collection
        self._top_k = top_k
        self._score_threshold = score_threshold
        self._timeout_s = timeout_s

    async def search(self, query: str) -> list[Hit]:
        [vector] = await self._embedder.embed([query_text(query)])
        response = await self._qdrant.query_points(
            collection_name=self._collection,
            query=vector,
            limit=self._top_k,
            score_threshold=self._score_threshold,
            with_payload=True,
        )
        return [Hit(qa_from_payload(p.payload), float(p.score)) for p in response.points]

    async def run_tool(self, query: str) -> ToolResult:
        """Không bao giờ ném lỗi: lỗi hoặc timeout đều trả payload rỗng kèm note."""
        started = time.perf_counter()
        try:
            hits = await asyncio.wait_for(self.search(query), timeout=self._timeout_s)
        except Exception as exc:
            return ToolResult({"results": [], "note": ERROR_NOTE}, [], _elapsed_ms(started), f"{type(exc).__name__}: {exc}")
        if hits:
            payload = {
                "results": [
                    {"question": h.qa.question, "answer": h.qa.answer, "category": h.qa.category} for h in hits
                ]
            }
        else:
            payload = {"results": [], "note": NOT_FOUND_NOTE}
        return ToolResult(payload, [(h.qa.id, round(h.score, 4)) for h in hits], _elapsed_ms(started))


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)
