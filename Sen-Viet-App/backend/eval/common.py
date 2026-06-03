"""Tiện ích dùng chung cho các script đánh giá: đọc .env và tạo client Gemini."""
import os
import pathlib

from google import genai

BACKEND = pathlib.Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
DATA_DIR = pathlib.Path(__file__).resolve().parent / "data"
RESULTS_DIR = pathlib.Path(__file__).resolve().parent / "results"
TEXT_MODEL = "gemini-2.5-flash"


def load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def gemini_client() -> genai.Client:
    env = load_env()
    return genai.Client(api_key=env["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})
