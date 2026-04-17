import pytest
from qdrant_client import AsyncQdrantClient

from app.dataset import QA
from app.indexer import build_index
from tests.fakes import DIM, SAMPLE, FakeEmbedder


@pytest.fixture
async def qdrant():
    client = AsyncQdrantClient(location=":memory:")
    yield client
    await client.close()


async def test_build_index_embeds_in_batches_and_stores_payload(qdrant):
    embedder = FakeEmbedder()

    embedded = await build_index(qdrant, embedder, SAMPLE, "qa", DIM, batch_size=2)

    assert embedded == 3
    assert [len(c) for c in embedder.calls] == [2, 1]
    assert embedder.calls[0][0].startswith("title: Thủ đô của Việt Nam là gì?")
    assert (await qdrant.count("qa", exact=True)).count == 3
    [point] = await qdrant.retrieve("qa", ids=[3])
    assert point.payload["answer"] == "Trần Hưng Đạo."
    assert point.payload["split"] == "test"


async def test_build_index_skips_when_complete(qdrant):
    await build_index(qdrant, FakeEmbedder(), SAMPLE, "qa", DIM)
    embedder = FakeEmbedder()

    embedded = await build_index(qdrant, embedder, SAMPLE, "qa", DIM)

    assert embedded == 0
    assert embedder.calls == []


async def test_build_index_rebuilds_when_count_differs(qdrant):
    await build_index(qdrant, FakeEmbedder(), SAMPLE[:2], "qa", DIM)

    embedded = await build_index(qdrant, FakeEmbedder(), SAMPLE, "qa", DIM)

    assert embedded == 3
    assert (await qdrant.count("qa", exact=True)).count == 3


class FlakyEmbedder(FakeEmbedder):
    def __init__(self, failures: int) -> None:
        super().__init__()
        self.failures = failures

    async def embed(self, texts):
        if self.failures:
            self.failures -= 1
            raise RuntimeError("429 rate limited")
        return await super().embed(texts)


async def test_build_index_retries_transient_errors(qdrant):
    embedded = await build_index(qdrant, FlakyEmbedder(failures=2), SAMPLE, "qa", DIM, retry_delay_s=0)
    assert embedded == 3


async def test_build_index_gives_up_after_attempts(qdrant):
    with pytest.raises(RuntimeError, match="429"):
        await build_index(qdrant, FlakyEmbedder(failures=10), SAMPLE, "qa", DIM, retry_delay_s=0, attempts=3)


class AggregatingEmbedder(FakeEmbedder):
    async def embed(self, texts):
        self.calls.append(list(texts))
        raise ValueError("Expected 3 embeddings, got 1")


async def test_build_index_does_not_retry_value_errors(qdrant):
    embedder = AggregatingEmbedder()
    with pytest.raises(ValueError):
        await build_index(qdrant, embedder, SAMPLE, "qa", DIM, retry_delay_s=0)
    assert len(embedder.calls) == 1
