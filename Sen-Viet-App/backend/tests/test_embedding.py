from types import SimpleNamespace

import pytest
from google.genai import types

from app.dataset import QA
from app.embedding import GeminiEmbedder, doc_text, query_text


class FakeModels:
    def __init__(self, n_vectors: int | None = None) -> None:
        self.kwargs: dict = {}
        self.n_vectors = n_vectors

    async def embed_content(self, **kwargs):
        self.kwargs = kwargs
        n = len(kwargs["contents"]) if self.n_vectors is None else self.n_vectors
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1 * i, 0.2]) for i in range(n)])


def fake_client(models: FakeModels):
    return SimpleNamespace(aio=SimpleNamespace(models=models))


def test_text_formats():
    item = QA(1, "Thủ đô là gì?", "Hà Nội.", "Culture", None, "train")
    assert doc_text(item) == "title: Thủ đô là gì? | text: Hà Nội."
    assert query_text("Thủ đô?") == "task: question answering | query: Thủ đô?"


async def test_gemini_embedder_wraps_each_text_in_its_own_content():
    models = FakeModels()
    embedder = GeminiEmbedder(fake_client(models), model="gemini-embedding-2", dim=768)

    vectors = await embedder.embed(["a", "b"])

    assert vectors == [[0.0, 0.2], [0.1, 0.2]]
    assert models.kwargs["model"] == "gemini-embedding-2"
    contents = models.kwargs["contents"]
    assert len(contents) == 2 and all(isinstance(c, types.Content) for c in contents)
    assert contents[1].parts[0].text == "b"
    assert models.kwargs["config"].output_dimensionality == 768
    assert models.kwargs["config"].task_type is None


async def test_gemini_embedder_rejects_aggregated_response():
    embedder = GeminiEmbedder(fake_client(FakeModels(n_vectors=1)), model="m", dim=768)
    with pytest.raises(ValueError, match="Expected 2 embeddings, got 1"):
        await embedder.embed(["a", "b"])
