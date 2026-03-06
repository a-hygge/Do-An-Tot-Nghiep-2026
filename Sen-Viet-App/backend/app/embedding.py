from typing import Protocol

from google.genai import types

from app.dataset import QA


def doc_text(item: QA) -> str:
    """Định dạng tài liệu cho gemini-embedding-2 (truy hồi bất đối xứng)."""
    return f"title: {item.question} | text: {item.answer}"


def query_text(query: str) -> str:
    """Định dạng câu hỏi cho gemini-embedding-2."""
    return f"task: question answering | query: {query}"


class Embedder(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class GeminiEmbedder:
    def __init__(self, client, model: str, dim: int) -> None:
        self._client = client
        self._model = model
        self._dim = dim

    async def embed(self, texts: list[str]) -> list[list[float]]:
        response = await self._client.aio.models.embed_content(
            model=self._model,
            # Mỗi text một Content riêng, nếu không model gộp thành 1 vector.
            contents=[types.Content(parts=[types.Part(text=t)]) for t in texts],
            config=types.EmbedContentConfig(output_dimensionality=self._dim),
        )
        vectors = [list(e.values) for e in response.embeddings or []]
        if len(vectors) != len(texts):
            raise ValueError(f"Expected {len(texts)} embeddings, got {len(vectors)}")
        return vectors
