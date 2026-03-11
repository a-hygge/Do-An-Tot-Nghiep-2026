from google import genai

from app.config import Settings


def make_client(settings: Settings) -> genai.Client:
    """Live API (gemini-3.8-live) chỉ có trên v1beta; mặc định của SDK 3.x trả 404."""
    return genai.Client(api_key=settings.gemini_api_key, http_options={"api_version": settings.gemini_api_version})
