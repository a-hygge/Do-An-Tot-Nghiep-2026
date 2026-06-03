"""Đo độ trễ "nói xong -> bot bắt đầu nói" trên server production.

Câu hỏi được tổng hợp giọng (gemini-2.5-flash-preview-tts), phát theo thời gian thực qua WebSocket như app thật.
Cần biến môi trường EVAL_EMAIL, EVAL_PASSWORD (tài khoản đánh giá tạm đã xác minh trên production).
Chạy (từ backend):
  PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_latency [số câu trong kho, mặc định 20] [số câu lạc đề, mặc định 10]
Ghi eval/results/latency.json. Cần ssh vào server (khoá và địa chỉ như deploy/ship.sh) để đọc log
first_audio và tool_call.
"""
import asyncio
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import numpy as np
import websockets
from google.genai import types

from eval.common import DATA_DIR, RESULTS_DIR, ROOT, gemini_client
from eval.metrics import percentile

BASE = "https://voicebot.sonktx.io.vn"
WS_URL = "wss://voicebot.sonktx.io.vn/ws/voice"
USER_AGENT = "voicebot-eval/1.0"  # Cloudflare chặn User-Agent mặc định của Python
FRAME_BYTES = 1280  # 40 ms x 16 kHz x 2 byte
FRAME_S = 0.04
LEAD_IN_S = 1.0
FIRST_AUDIO_TIMEOUT_S = 30
TURN_END_TIMEOUT_S = 40
STOP_MESSAGE = json.dumps({"type": "stop"})
TTS_CACHE = Path(tempfile.gettempdir()) / "voicebot_eval_tts"


def synthesize(client, text: str) -> bytes:
    """PCM 16-bit 16 kHz mono; có cache trên đĩa để chạy lại không tốn thêm."""
    TTS_CACHE.mkdir(exist_ok=True)
    cache = TTS_CACHE / (hashlib.sha1(text.encode("utf-8")).hexdigest() + ".pcm")
    if cache.exists():
        return cache.read_bytes()
    raw = None
    for attempt in range(4):  # bộ tổng hợp giọng thỉnh thoảng trả về rỗng: thử lại
        response = client.models.generate_content(
            model="gemini-2.5-flash-preview-tts",
            contents=text,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck"))
                ),
            ),
        )
        candidates = response.candidates or []
        if candidates and candidates[0].content and candidates[0].content.parts:
            raw = candidates[0].content.parts[0].inline_data.data
            break
        time.sleep(2 * (attempt + 1))
    if raw is None:
        raise RuntimeError("không tổng hợp được giọng")
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    n = int(len(samples) * 16000 / 24000)
    pcm = np.interp(np.linspace(0, len(samples) - 1, n), np.arange(len(samples)), samples).astype(np.int16).tobytes()
    cache.write_bytes(pcm)
    return pcm


def login() -> str:
    response = httpx.post(
        f"{BASE}/auth/login",
        json={"email": os.environ["EVAL_EMAIL"], "password": os.environ["EVAL_PASSWORD"]},
        headers={"User-Agent": USER_AGENT},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["access_token"]


async def run_question(token: str, pcm: bytes) -> dict:
    """Một phiên mới cho mỗi câu. Trả về các mốc (perf_counter) và các trạng thái đã thấy."""
    marks: dict = {"states": []}
    headers = {"Authorization": f"Bearer {token}", "User-Agent": USER_AGENT}
    async with websockets.connect(WS_URL, additional_headers=headers, max_size=None) as ws:
        first_audio = asyncio.Event()
        turn_done = asyncio.Event()
        ready = asyncio.Event()

        async def reader() -> None:
            async for message in ws:
                now = time.perf_counter()
                if isinstance(message, bytes):
                    if "first_audio" not in marks:
                        marks["first_audio"] = now
                        first_audio.set()
                    continue
                event = json.loads(message)
                if event.get("type") == "state":
                    marks["states"].append((event["value"], now))
                    if event["value"] == "listening" and "first_audio" not in marks:
                        ready.set()
                    if event["value"] == "listening" and "first_audio" in marks:
                        turn_done.set()
                elif event.get("type") == "error":
                    marks["error"] = event.get("code")
                    first_audio.set()
                    turn_done.set()
                    ready.set()

        reader_task = asyncio.create_task(reader())
        try:
            await asyncio.wait_for(ready.wait(), timeout=20)
            silence = bytes(FRAME_BYTES)
            frames = [silence] * int(LEAD_IN_S / FRAME_S)
            frames += [pcm[i : i + FRAME_BYTES].ljust(FRAME_BYTES, b"\x00") for i in range(0, len(pcm), FRAME_BYTES)]
            last_speech_frame = len(frames) - 1
            next_time = time.perf_counter()
            for index, frame in enumerate(frames):
                await ws.send(frame)
                if index == last_speech_frame:
                    marks["speech_end"] = time.perf_counter()
                next_time += FRAME_S
                await asyncio.sleep(max(0.0, next_time - time.perf_counter()))
            deadline = time.perf_counter() + FIRST_AUDIO_TIMEOUT_S
            while not first_audio.is_set() and time.perf_counter() < deadline:
                await ws.send(silence)
                next_time += FRAME_S
                await asyncio.sleep(max(0.0, next_time - time.perf_counter()))
            if first_audio.is_set():
                try:
                    await asyncio.wait_for(turn_done.wait(), timeout=TURN_END_TIMEOUT_S)
                except asyncio.TimeoutError:
                    marks["turn_timeout"] = True
            await ws.send(STOP_MESSAGE)
        finally:
            reader_task.cancel()
    return marks


def server_rows(since_epoch: float) -> tuple[list[dict], dict[str, float]]:
    """Đọc log server: các dòng first_audio (theo thời gian) và độ trễ tra cứu theo session."""
    config = json.loads((ROOT.parent / "ec2-config" / "config.json").read_text(encoding="utf-8"))
    key = os.environ.get("EC2_KEY", str(ROOT.parent / "ec2-config" / "sonktx001-sg.pem"))
    command = f"docker logs --since {int(since_epoch)} voicebot-backend-1 2>&1 | grep -E 'first_audio|tool_call'"
    out = subprocess.run(
        [
            "ssh", "-i", key, "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
            f"{config['username']}@{config['host']}", command,
        ],
        capture_output=True, text=True, timeout=120, encoding="utf-8",
    ).stdout
    firsts, tools = [], {}
    for line in out.splitlines():
        try:
            row = json.loads(line[line.index("{") :])
        except ValueError:
            continue
        if row.get("event") == "first_audio":
            firsts.append(row)
        elif row.get("event") == "tool_call" and row.get("session_id"):
            tools[row["session_id"]] = row.get("latency_ms")
    firsts.sort(key=lambda r: r.get("ts", 0))
    return firsts, tools


def summarize(values: list) -> dict:
    values = [v for v in values if v is not None]
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "p50": round(percentile(values, 50)),
        "p95": round(percentile(values, 95)),
        "min": round(min(values)),
        "max": round(max(values)),
    }


async def main(n_in_kb: int, n_off: int) -> None:
    client = gemini_client()
    paraphrases = json.loads((DATA_DIR / "paraphrases.json").read_text(encoding="utf-8"))
    off_topic = json.loads((DATA_DIR / "out_of_kb.json").read_text(encoding="utf-8"))["off_topic"]
    rng = random.Random(7)
    questions = [("in_kb", r["paraphrase"]) for r in rng.sample(paraphrases, n_in_kb)]
    questions += [("off_topic", q) for q in off_topic[:n_off]]
    rng.shuffle(questions)

    token = login()
    started = time.time()
    runs = []
    for index, (kind, text) in enumerate(questions, start=1):
        try:
            pcm = await asyncio.to_thread(synthesize, client, text)
        except RuntimeError:
            print(f"{index}/{len(questions)} [{kind}] bỏ qua (không tổng hợp được giọng)", flush=True)
            continue
        marks = await run_question(token, pcm)
        searched = any(state == "searching" for state, _ in marks["states"])
        has_marks = "first_audio" in marks and "speech_end" in marks
        client_ms = (marks["first_audio"] - marks["speech_end"]) * 1000 if has_marks else None
        runs.append(
            {
                "kind": kind,
                "question": text,
                "speech_s": round(len(pcm) / 32000, 2),
                "client_ms": client_ms,
                "searched": searched,
                "error": marks.get("error"),
                "turn_timeout": marks.get("turn_timeout", False),
            }
        )
        shown = "lỗi" if client_ms is None else f"{client_ms:.0f} ms"
        print(f"{index}/{len(questions)} [{kind}] {shown} {'(tra cứu)' if searched else ''}", flush=True)
        await asyncio.sleep(1.5)

    firsts, tools = server_rows(started - 5)
    usable = [r for r in runs if r["client_ms"] is not None]
    for run, first in zip(usable, firsts):  # mỗi phiên một dòng first_audio, thứ tự trùng thứ tự chạy
        run["server_latency_ms"] = first.get("latency_ms")
        run["after_vad_ms"] = first.get("after_vad_ms")
        run["tool_ms"] = tools.get(first.get("session_id"))

    def group(name: str, rows: list[dict]) -> dict:
        return {
            "name": name,
            "client_ms": summarize([r["client_ms"] for r in rows]),
            "server_latency_ms": summarize([r.get("server_latency_ms") for r in rows]),
            "after_vad_ms": summarize([r.get("after_vad_ms") for r in rows]),
            "tool_ms": summarize([r.get("tool_ms") for r in rows]),
        }

    summary = {
        "n_runs": len(runs),
        "n_ok": len(usable),
        "server_first_audio_rows": len(firsts),
        "all": group("tất cả", usable),
        "with_rag": group("có tra cứu", [r for r in usable if r["searched"]]),
        "without_rag": group("không tra cứu", [r for r in usable if not r["searched"]]),
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "latency.json").write_text(
        json.dumps({"summary": summary, "runs": runs}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 20, int(sys.argv[2]) if len(sys.argv) > 2 else 10))
