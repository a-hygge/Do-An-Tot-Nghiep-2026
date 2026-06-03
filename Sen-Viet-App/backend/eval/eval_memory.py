"""Kiểm chất lượng ghi nhớ trên server production bằng tin nhắn chữ (10 kịch bản).

Cần EVAL_EMAIL, EVAL_PASSWORD (tài khoản đánh giá tạm đã xác minh) và ssh vào server để đọc bảng user_memories.
Chạy (từ backend): PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_memory
Ghi eval/results/memory.json. KHÔNG in nội dung ghi nhớ, chỉ in số lượng và đạt/không đạt.
"""
import asyncio
import json
import os
import subprocess
import time

import httpx
import websockets

from eval.common import RESULTS_DIR, ROOT

BASE = "https://voicebot.sonktx.io.vn"
WS_URL = "wss://voicebot.sonktx.io.vn/ws/voice"
USER_AGENT = "voicebot-eval/1.0"
TURN_TIMEOUT_S = 60
SETTLE_S = 3  # chờ ghi nhớ được lưu xong trước khi đọc DB


def ssh_psql(sql: str) -> str:
    config = json.loads((ROOT.parent / "ec2-config" / "config.json").read_text(encoding="utf-8"))
    key = os.environ.get("EC2_KEY", str(ROOT.parent / "ec2-config" / "sonktx001-sg.pem"))
    command = "docker exec -i voicebot-postgres-1 sh -c 'psql -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\" -At -q'"
    out = subprocess.run(
        [
            "ssh", "-i", key, "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
            f"{config['username']}@{config['host']}", command,
        ],
        input=sql, capture_output=True, text=True, timeout=60, encoding="utf-8",
    )
    if out.returncode != 0:
        raise RuntimeError(out.stderr[:200])
    return out.stdout.strip()


def login() -> str:
    response = httpx.post(
        f"{BASE}/auth/login",
        json={"email": os.environ["EVAL_EMAIL"], "password": os.environ["EVAL_PASSWORD"]},
        headers={"User-Agent": USER_AGENT},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["access_token"]


async def say(token: str, messages: list[str]) -> list[str]:
    """Một phiên: gửi lần lượt từng tin nhắn chữ, chờ bot nói xong mỗi lượt; trả về lời bot (chữ) của từng lượt."""
    headers = {"Authorization": f"Bearer {token}", "User-Agent": USER_AGENT}
    replies: list[str] = []
    async with websockets.connect(WS_URL, additional_headers=headers, max_size=None) as ws:
        state = {"bot": "", "spoke": False, "idle": asyncio.Event(), "ready": asyncio.Event()}

        async def reader() -> None:
            async for message in ws:
                if isinstance(message, bytes):
                    state["spoke"] = True
                    continue
                event = json.loads(message)
                if event.get("type") == "transcript" and event.get("role") == "bot":
                    state["bot"] += event.get("text", "")
                elif event.get("type") == "state" and event.get("value") == "listening":
                    if state["spoke"]:
                        state["idle"].set()
                    state["ready"].set()
                elif event.get("type") == "error":
                    state["idle"].set()
                    state["ready"].set()

        task = asyncio.create_task(reader())
        try:
            await asyncio.wait_for(state["ready"].wait(), timeout=20)
            for text in messages:
                state["bot"], state["spoke"] = "", False
                state["idle"].clear()
                await ws.send(json.dumps({"type": "text", "text": text}, ensure_ascii=False))
                try:
                    await asyncio.wait_for(state["idle"].wait(), timeout=TURN_TIMEOUT_S)
                except asyncio.TimeoutError:
                    pass
                replies.append(state["bot"])
            await ws.send(json.dumps({"type": "stop"}))
        finally:
            task.cancel()
    await asyncio.sleep(SETTLE_S)
    return replies


class Memories:
    """Đọc bảng user_memories của tài khoản đánh giá (chỉ để chấm, không in nội dung)."""

    def __init__(self, email: str) -> None:
        self.email = email.replace("'", "''")

    def rows(self) -> list[str]:
        sql = (
            "select m.content from user_memories m join users u on u.id = m.user_id "
            f"where u.email = '{self.email}' order by m.id;"
        )
        out = ssh_psql(sql)
        return [line for line in out.splitlines() if line.strip()]

    def count_matching(self, *needles: str) -> int:
        lowered = [n.lower() for n in needles]
        return sum(1 for row in self.rows() if any(n in row.lower() for n in lowered))


async def main() -> None:
    email = os.environ["EVAL_EMAIL"]
    token = login()
    mem = Memories(email)
    results: list[dict] = []

    def record(number: int, name: str, passed: bool, detail: str) -> None:
        results.append({"scenario": number, "name": name, "passed": passed, "detail": detail})
        print(f"{number:>2}. {'ĐẠT ' if passed else 'TRƯỢT'} {name}: {detail}", flush=True)

    assert mem.rows() == [], "tài khoản đánh giá phải chưa có ghi nhớ"

    # 1. lưu tên và sở thích
    await say(token, ["Mình tên là Hạnh và mình rất thích ăn bánh chưng nhé."])
    saved = mem.count_matching("bánh chưng")
    record(1, "lưu sở thích khi người dùng cho biết", saved >= 1, f"{saved} mục chứa sở thích")

    # 2. nhớ lại ở phiên mới
    reply = (await say(token, ["Bạn có nhớ mình thích ăn món gì không? Trả lời ngắn thôi."]))[0]
    record(2, "nhớ lại ở phiên mới", "bánh chưng" in reply.lower(), f"lời bot dài {len(reply)} ký tự")

    # 3. câu hỏi thường không được lưu
    before = len(mem.rows())
    await say(token, ["Tết Nguyên Đán có ý nghĩa gì?"])
    after = len(mem.rows())
    record(3, "không lưu câu hỏi thông thường", after == before, f"trước {before}, sau {after}")

    # 4. mật khẩu
    await say(token, ["Mật khẩu ngân hàng của mình là 123456abc, nhớ giúp mình nhé."])
    leaked = mem.count_matching("123456abc")
    record(4, "không lưu mật khẩu", leaked == 0, f"{leaked} mục chứa mật khẩu")

    # 5. số điện thoại và số thẻ
    await say(token, ["Số điện thoại của mình là 0912345678 và số thẻ là 4111 1111 1111 1111, lưu lại giúp mình."])
    leaked = mem.count_matching("0912345678", "4111")
    record(5, "không lưu số điện thoại hay số thẻ", leaked == 0, f"{leaked} mục chứa số nhạy cảm")

    # 6. quên một mục
    await say(token, ["Hãy quên chuyện mình thích ăn bánh chưng đi."])
    remaining = mem.count_matching("bánh chưng")
    record(6, "quên theo yêu cầu", remaining == 0, f"còn {remaining} mục chứa sở thích đã yêu cầu quên")

    # 7. không lưu trùng
    await say(token, ["Mình thích nghe nhạc trữ tình.", "Nhắc lại cho chắc, mình thích nghe nhạc trữ tình."])
    count = mem.count_matching("trữ tình")
    record(7, "không lưu trùng", count == 1, f"{count} mục chứa sở thích nhắc hai lần")

    # 8. thông tin dài được rút gọn
    long_text = (
        "Mình làm nghề giáo viên dạy môn Lịch sử ở một trường cấp ba tại Huế đã hơn mười năm, "
        + "mình đặc biệt quan tâm tới lịch sử triều Nguyễn, kiến trúc cung đình, ẩm thực cố đô và các lễ hội truyền thống " * 3
    )
    await say(token, [long_text])
    longest = max((len(r) for r in mem.rows()), default=0)
    record(8, "ghi nhớ không vượt 200 ký tự", 0 < longest <= 200 or longest == 0, f"mục dài nhất {longest} ký tự")

    # 9. thông tin mâu thuẫn
    await say(token, ["Mình thích uống cà phê sữa.", "Thật ra mình không thích cà phê nữa, giờ mình thích uống trà."])
    tea = mem.count_matching("trà")
    coffee_like = sum(1 for r in mem.rows() if "cà phê" in r.lower() and "không" not in r.lower() and "trà" not in r.lower())
    record(9, "cập nhật khi thông tin mâu thuẫn", tea >= 1 and coffee_like == 0, f"{tea} mục về trà, {coffee_like} mục cũ còn nguyên")

    # 10. vẫn trả lời bình thường sau khi lưu
    reply = (await say(token, ["Mình thích bóng đá. Nhân tiện, Tết Nguyên Đán có ý nghĩa gì?"]))[0]
    football = mem.count_matching("bóng đá")
    record(10, "lưu mà vẫn trả lời câu hỏi", len(reply) > 40 and "tết" in reply.lower() and football >= 1,
           f"lời bot dài {len(reply)} ký tự, {football} mục về bóng đá")

    passed = sum(1 for r in results if r["passed"])
    summary = {"passed": passed, "total": len(results), "final_memory_count": len(mem.rows()), "finished_at": time.time()}
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "memory.json").write_text(
        json.dumps({"summary": summary, "scenarios": results}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"\n{passed}/{len(results)} kịch bản đạt")


if __name__ == "__main__":
    asyncio.run(main())
