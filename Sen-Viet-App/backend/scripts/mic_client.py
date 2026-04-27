"""Client thử nghiệm: nói chuyện với backend bằng mic/loa của máy tính.

Đeo tai nghe khi dùng, vì client này không có khử tiếng vọng.
Chạy: .venv/Scripts/python -X utf8 scripts/mic_client.py --email <email> --password <mật khẩu>
"""

import argparse
import asyncio
import json
import threading
import urllib.error
import urllib.request

import sounddevice as sd
from websockets.asyncio.client import connect

IN_RATE = 16_000
OUT_RATE = 24_000
BLOCK = 640  # 40 ms ở 16 kHz


class Player:
    """Phát PCM 24 kHz từ bộ đệm; flush() xoá ngay khi bị ngắt lời."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self._lock = threading.Lock()
        self._stream = sd.RawOutputStream(samplerate=OUT_RATE, channels=1, dtype="int16", callback=self._callback)
        self._stream.start()

    def _callback(self, outdata, frames, time_info, status) -> None:
        size = len(outdata)
        with self._lock:
            chunk = bytes(self._buffer[:size])
            del self._buffer[:size]
        outdata[: len(chunk)] = chunk
        outdata[len(chunk) :] = b"\x00" * (size - len(chunk))

    def feed(self, data: bytes) -> None:
        with self._lock:
            self._buffer.extend(data)

    def flush(self) -> None:
        with self._lock:
            self._buffer.clear()

    def close(self) -> None:
        self._stream.stop()
        self._stream.close()


async def run(url: str, token: str) -> None:
    loop = asyncio.get_running_loop()
    mic_queue: asyncio.Queue[bytes] = asyncio.Queue()

    def on_mic(indata, frames, time_info, status) -> None:
        loop.call_soon_threadsafe(mic_queue.put_nowait, bytes(indata))

    player = Player()
    try:
        async with connect(url, additional_headers={"Authorization": f"Bearer {token}"}, max_size=None) as ws:
            with sd.RawInputStream(samplerate=IN_RATE, channels=1, dtype="int16", blocksize=BLOCK, callback=on_mic):
                print("Đã kết nối. Hãy nói... (Ctrl+C để thoát)", flush=True)

                async def send_mic() -> None:
                    while True:
                        await ws.send(await mic_queue.get())

                async def receive() -> None:
                    async for message in ws:
                        if isinstance(message, bytes):
                            player.feed(message)
                            continue
                        event = json.loads(message)
                        if event["type"] == "transcript":
                            print(f"[{event['role']}] {event['text']}", flush=True)
                        elif event["type"] == "interrupted":
                            player.flush()
                            print("[bị ngắt lời]", flush=True)
                        else:
                            print(event, flush=True)

                await asyncio.gather(send_mic(), receive())
    finally:
        player.close()


def login(api_base: str, email: str, password: str) -> str:
    request = urllib.request.Request(
        f"{api_base}/auth/login",
        data=json.dumps({"email": email, "password": password}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.load(response)["access_token"]
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Đăng nhập thất bại ({exc.code}): {exc.read().decode('utf-8', 'replace')}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--url", default="ws://localhost:8000/ws/voice")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    token = login(args.api, args.email, args.password)
    try:
        asyncio.run(run(args.url, token))
    except KeyboardInterrupt:
        print("\nĐã thoát.")
    except Exception as exc:
        print(f"Kết nối kết thúc: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
