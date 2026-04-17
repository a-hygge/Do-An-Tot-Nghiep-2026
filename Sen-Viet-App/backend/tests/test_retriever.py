import asyncio

import pytest
from qdrant_client import AsyncQdrantClient

from app.indexer import build_index
from app.retriever import ERROR_NOTE, NOT_FOUND_NOTE, KnowledgeRetriever
from tests.fakes import DIM, SAMPLE, FakeEmbedder


@pytest.fixture
async def qdrant():
    client = AsyncQdrantClient(location=":memory:")
    await build_index(client, FakeEmbedder(), SAMPLE, "qa", DIM)
    yield client
    await client.close()


def make(qdrant, embedder=None, **kwargs) -> KnowledgeRetriever:
    params = {"top_k": 2, "score_threshold": 0.5, "timeout_s": 1.0} | kwargs
    return KnowledgeRetriever(qdrant, embedder or FakeEmbedder(), "qa", **params)


async def test_search_ranks_relevant_item_first(qdrant):
    embedder = FakeEmbedder()
    hits = await make(qdrant, embedder).search("thủ đô Hà Nội")
    assert hits[0].qa.id == 1
    assert len(hits) <= 2
    assert embedder.calls == [["task: question answering | query: thủ đô Hà Nội"]]


async def test_run_tool_returns_results_payload(qdrant):
    result = await make(qdrant).run_tool("bánh chưng ngày tết")
    assert result.error is None
    assert result.payload["results"][0] == {
        "question": "Bánh chưng gắn với dịp nào?",
        "answer": "Bánh chưng gắn với Tết.",
        "category": "Culture",
    }
    assert result.hits[0][0] == 2
    assert result.latency_ms >= 0


async def test_run_tool_reports_not_found(qdrant):
    result = await make(qdrant).run_tool("thời tiết hôm nay thế nào")
    assert result.payload == {"results": [], "note": NOT_FOUND_NOTE}
    assert result.hits == []
    assert result.error is None


class SlowEmbedder(FakeEmbedder):
    async def embed(self, texts):
        await asyncio.sleep(1)
        return await super().embed(texts)


class BrokenEmbedder(FakeEmbedder):
    async def embed(self, texts):
        raise RuntimeError("network down")


async def test_run_tool_times_out(qdrant):
    result = await make(qdrant, SlowEmbedder(), timeout_s=0.05).run_tool("thủ đô")
    assert result.payload == {"results": [], "note": ERROR_NOTE}
    assert result.error.startswith("TimeoutError")


async def test_run_tool_survives_errors(qdrant):
    result = await make(qdrant, BrokenEmbedder()).run_tool("thủ đô")
    assert result.payload == {"results": [], "note": ERROR_NOTE}
    assert "network down" in result.error
