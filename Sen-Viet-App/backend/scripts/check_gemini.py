"""Kiểm tra API key, model Live và hành vi embedding với Gemini thật.

Chạy (từ thư mục backend, đã nạp .env):
    set -a; source ../.env; set +a
    env -u GOOGLE_API_KEY .venv/Scripts/python -X utf8 scripts/check_gemini.py
"""

import asyncio
import os
import sys

from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})
live_model = os.environ.get("GEMINI_LIVE_MODEL", "gemini-3.8-live")


async def probe_live() -> int:
    total = 0
    async with client.aio.live.connect(model=live_model, config={"response_modalities": ["AUDIO"]}) as session:
        await session.send_realtime_input(text="Chào bạn")
        async for msg in session.receive():
            sc = msg.server_content
            if sc and sc.model_turn and sc.model_turn.parts:
                for part in sc.model_turn.parts:
                    if part.inline_data and part.inline_data.data:
                        total += len(part.inline_data.data)
    return total


try:
    n = asyncio.run(probe_live())
except Exception as exc:
    print(f"Live {live_model}: FAIL ({type(exc).__name__}: {exc})")
    sys.exit(1)
print(f"Live {live_model}: OK, {n} bytes audio")

texts = ["title: Thủ đô Việt Nam? | text: Hà Nội.", "task: question answering | query: Thủ đô là gì?"]
result = client.models.embed_content(
    model="gemini-embedding-2",
    contents=[types.Content(parts=[types.Part(text=t)]) for t in texts],
    config=types.EmbedContentConfig(output_dimensionality=768),
)
print("Số vector:", len(result.embeddings), "| số chiều:", len(result.embeddings[0].values))
