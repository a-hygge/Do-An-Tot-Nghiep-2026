# Plan 13: Tìm kiếm web khi kho tri thức không có Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. **Ghi đè theo quy ước dự án:** phần code giao `agy` (xem "Cách thực thi"), không dùng subagent của Claude.

**Goal:** Bật công cụ Google Search tích hợp của Gemini Live để bot tra web khi `search_culture_kb` không có kết quả (chỉ với câu văn hoá, lịch sử, pháp luật Việt Nam), đo hiệu quả bằng bộ "kho bỏ mục", và triển khai có cờ tắt nhanh.

**Architecture:** Spec `docs/superpowers/specs/2026-12-06-web-search-fallback-design.md`. Thêm cờ `WEB_SEARCH_ENABLED`; prompt biến thể `SYSTEM_PROMPT_WEB` (chỉ đổi quy tắc 4 và 5); `build_live_config(web_search=True)` thêm một `Tool(google_search=...)` đứng cạnh các công cụ hàm; sự kiện `WebSearch` từ `grounding_metadata` được ghi log mỗi lượt. Bộ đánh giá chạy cục bộ trên API thật qua đúng `build_live_config` của production.

**Tech Stack:** Python 3.12, FastAPI, google-genai 3.6.1, qdrant-client, pytest. Không thêm thư viện.

**Cách thực thi:**
- **Phần A (Task 0)** do Claude làm: thăm dò nhỏ trên API thật và đếm test nền.
- **Phần B (Task 1–5)** và **Phần C (Task 6–7)** giao `agy -p "<prompt>" --model gemini-4-neon-high --dangerously-skip-permissions` chạy nền từ `E:\Do-an-2026\vn-culture-voicebot`, mỗi lượt 3–5 task liên tiếp, mỗi task một commit, đúng thứ tự TDD, "dừng và báo lỗi chính xác nếu kết quả bất ngờ", cấm đụng `docs/` và cấm in hay commit bí mật (`.env`, `deploy/.env.production`, `local.properties`, `ec2-config/`). Prompt chỉ trỏ vào tệp kế hoạch này và số task.
- **Phần D (Task 8–11)** do Claude điều phối và kiểm: chạy đo, đọc kết quả, hỏi người dùng ở các cổng quyết định, triển khai, cập nhật tài liệu.
- Sau mỗi lượt agy, Claude tự chạy `git diff`, `pytest` và kiểm kết quả; không tin báo cáo của agy.
- Chạy test từ `backend`: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest -q` (Git Bash). Test cần Docker Desktop và Postgres dev (`docker start voicebot-dev-postgres-1`); không có thì ~100 test báo lỗi kết nối chứ không phải lỗi mã.

---

## Cấu trúc tệp

| Tệp | Việc |
|---|---|
| `backend/app/config.py` (sửa) | thêm `web_search_enabled: bool = True` |
| `backend/app/prompts.py` (sửa) | `SYSTEM_PROMPT_WEB`, `build_system_prompt(..., web_search=False)` |
| `backend/app/live.py` (sửa) | sự kiện `WebSearch`, `translate` đọc `grounding_metadata`, `build_live_config(..., web_search=False)` |
| `backend/app/voice_bridge.py` (sửa) | ghi log `web_search` một lần mỗi lượt |
| `backend/app/main.py` (sửa) | truyền cờ vào prompt và cấu hình Live; hàm `session_config` |
| `backend/tests/test_config.py`, `test_prompts.py`, `test_live.py`, `test_recorder.py`, `test_voice_bridge.py`, `test_main.py` (sửa) | test cho các thay đổi trên |
| `backend/eval/web_metrics.py` (mới) | hàm thuần: tóm tắt từng cấu hình, so sánh, kiểm tiêu chí C1–C4 |
| `backend/tests/test_eval_web_metrics.py` (mới) | test cho `web_metrics.py` |
| `backend/eval/live_runner.py` (mới) | chạy một câu hỏi chữ qua phiên Live thật, ghi bot làm gì |
| `backend/eval/make_leaveout.py` (mới) | tạo collection `vietcue_qa_leaveout` bỏ 100 mục |
| `backend/eval/eval_web_fallback.py` (mới) | các chế độ `scope`, `fullkb`, `leaveout`, `criteria`; ghi `eval/results/web_fallback.json` |
| `docs/eval/2026-12-ket-qua-danh-gia.md`, `docs/report/src/build_report.py`, `docs/report/src/latex/model.json`, hai PDF, DOCX (sửa, Task 11) | tài liệu và báo cáo |

---

# Phần A: khảo sát (Claude)

### Task 0: Số test nền và nội dung `grounding_metadata` thật

**Files:** không sửa tệp dự án. Script thăm dò đặt trong thư mục tạm của phiên.

- [ ] **Step 1: Bật Docker và dịch vụ dev**

PowerShell:
```powershell
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
# poll tới khi docker info chạy được (tối đa ~3 phút)
docker info --format '{{.ServerVersion}}'
docker start voicebot-dev-postgres-1
docker compose -f docker-compose.dev.yml up -d qdrant
```
Expected: `docker info` in ra số phiên bản; hai container đang chạy.

- [ ] **Step 2: Đếm test nền (ghi lại để so sau khi xong)**

Run (Git Bash, từ `backend`): `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest -q 2>&1 | tail -3`
Expected: dòng cuối dạng `N passed`. Ghi `N` vào ghi chú phiên (gọi là `N0`).

- [ ] **Step 3: Thăm dò nội dung `grounding_metadata`**

Tạo `<scratchpad>/probe_grounding.py`:
```python
"""Xem grounding_metadata thật của Gemini Live khi dùng Google Search (không in khoá API)."""
import asyncio
import sys

sys.path.insert(0, r"E:/Do-an-2026/vn-culture-voicebot/backend")
from google.genai import types  # noqa: E402

from app.live import build_live_config  # noqa: E402
from eval.common import gemini_client  # noqa: E402

PROMPT = "Hãy dùng tìm kiếm Google để trả lời. Trả lời tiếng Việt, ngắn gọn 2 câu."
QUESTIONS = ["Giá vàng SJC hôm nay bao nhiêu một lượng?", "Luật Đất đai năm 2024 có hiệu lực từ ngày nào?"]


async def run(question: str) -> None:
    cfg = build_live_config("Kore", PROMPT)
    cfg.tools.append(types.Tool(google_search=types.GoogleSearch()))
    print(f"\n=== {question}")
    async with gemini_client().aio.live.connect(model="gemini-3.8-live", config=cfg) as session:
        await session.send_realtime_input(text=question)
        index = 0
        async for msg in session.receive():
            index += 1
            sc = msg.server_content
            gm = getattr(sc, "grounding_metadata", None) if sc is not None else None
            if gm is not None:
                print(
                    f"  msg {index}: queries={gm.web_search_queries} chunks={len(gm.grounding_chunks or [])} "
                    f"entry_point={bool(gm.search_entry_point)} turn_complete_same_msg={bool(sc.turn_complete)}"
                )
            if sc is not None and sc.turn_complete:
                print(f"  turn_complete ở msg {index}")
                break


async def main() -> None:
    for q in QUESTIONS:
        await run(q)


asyncio.run(main())
```
Run: `cd backend && env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python <scratchpad>/probe_grounding.py`
Expected: mỗi câu in ít nhất một dòng `msg k: queries=[...] chunks=...`.

- [ ] **Step 4: Quyết định điều kiện phát `WebSearch` (ghi lại trước khi giao agy)**

- Nếu `queries` không rỗng hoặc `chunks > 0` ở ít nhất một tin của mỗi câu: giữ nguyên điều kiện trong Task 3 (`queries or grounding_chunks`).
- Nếu cả hai rỗng nhưng `entry_point=True`: dừng, báo người dùng; Task 3 phải thêm điều kiện `or metadata.search_entry_point` và test tương ứng (cập nhật kế hoạch trước khi giao agy).
- Nếu không có tin nào có `grounding_metadata`: dừng, báo người dùng (spec cần sửa).

---

# Phần B: code sản phẩm (agy)

### Task 1: Cờ `web_search_enabled`

**Files:**
- Modify: `backend/app/config.py`
- Test: `backend/tests/test_config.py`

- [ ] **Step 1: Viết test thất bại**

Thêm vào cuối `backend/tests/test_config.py`:
```python
def test_web_search_flag_defaults_on_and_reads_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("WEB_SEARCH_ENABLED", raising=False)
    assert Settings().web_search_enabled is True
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "false")
    assert Settings().web_search_enabled is False
```

- [ ] **Step 2: Chạy, kỳ vọng FAIL**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_config.py::test_web_search_flag_defaults_on_and_reads_env -q`
Expected: FAIL với `AttributeError: 'Settings' object has no attribute 'web_search_enabled'`.

- [ ] **Step 3: Cài đặt**

Trong `backend/app/config.py`, ngay sau dòng `max_sessions: int = 3` thêm:
```python
    web_search_enabled: bool = True  # bật Google Search khi kho không có kết quả; tắt nhanh bằng WEB_SEARCH_ENABLED=false
```

- [ ] **Step 4: Chạy, kỳ vọng PASS**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_config.py -q`
Expected: tất cả PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/config.py backend/tests/test_config.py
git commit -m "feat(backend): thêm cờ WEB_SEARCH_ENABLED"
```

### Task 2: Prompt biến thể có tìm kiếm web

**Files:**
- Modify: `backend/app/prompts.py`
- Test: `backend/tests/test_prompts.py`

- [ ] **Step 1: Viết test thất bại**

Trong `backend/tests/test_prompts.py` sửa khối import đầu tệp thành:
```python
from app.addressing import NEUTRAL, Address
from app.prompts import (
    FORGET_MEMORY_DECLARATION,
    FORGET_MEMORY_TOOL,
    MEMORY_RULES,
    SAVE_MEMORY_DECLARATION,
    SAVE_MEMORY_TOOL,
    SYSTEM_PROMPT,
    SYSTEM_PROMPT_WEB,
    build_system_prompt,
)
```
Thêm vào cuối tệp:
```python
def test_web_prompt_replaces_only_rules_4_and_5():
    old_lines = SYSTEM_PROMPT.split("\n")
    new_lines = SYSTEM_PROMPT_WEB.split("\n")
    assert len(old_lines) == len(new_lines)
    changed = [i for i, (a, b) in enumerate(zip(old_lines, new_lines)) if a != b]
    assert [old_lines[i][:2] for i in changed] == ["4.", "5."]
    assert "tìm kiếm Google" in SYSTEM_PROMPT_WEB
    assert "KHÔNG tìm kiếm trên mạng" in SYSTEM_PROMPT_WEB
    assert "Không nói rằng bạn đã tìm kiếm trên mạng" in SYSTEM_PROMPT_WEB
    assert "trả lời bằng hiểu biết của bạn" not in SYSTEM_PROMPT_WEB
    assert "Google" not in SYSTEM_PROMPT  # prompt cũ giữ nguyên, không nhắc web


def test_build_system_prompt_picks_web_variant_only_when_asked():
    plain = build_system_prompt("Lan", [])
    web = build_system_prompt("Lan", [], web_search=True)
    assert plain.startswith(SYSTEM_PROMPT)
    assert web.startswith(SYSTEM_PROMPT_WEB)
    assert SYSTEM_PROMPT_WEB not in plain
    # phần tên, xưng hô, ghi nhớ không đổi
    assert plain[len(SYSTEM_PROMPT):] == web[len(SYSTEM_PROMPT_WEB):]
    assert build_system_prompt("Lan", [], NEUTRAL, web_search=False) == plain
```

- [ ] **Step 2: Chạy, kỳ vọng FAIL**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_prompts.py -q`
Expected: FAIL khi import (`ImportError: cannot import name 'SYSTEM_PROMPT_WEB'`).

- [ ] **Step 3: Cài đặt**

Trong `backend/app/prompts.py`, ngay sau khối `SYSTEM_PROMPT = """..."""` (trước `MEMORY_RULES`) thêm:
```python
_RULE4 = (
    "4. Nếu công cụ không có kết quả phù hợp, trả lời bằng hiểu biết của bạn nhưng chỉ trong chủ đề Việt Nam; "
    "nếu không chắc chắn thì nói rõ là bạn không chắc."
)
_RULE5 = (
    "5. Nếu câu hỏi không liên quan tới Việt Nam (ví dụ lập trình, thời tiết, toán học), lịch sự từ chối "
    "và gợi ý người dùng hỏi về văn hoá, lịch sử hoặc pháp luật Việt Nam."
)
_RULE4_WEB = (
    "4. Nếu công cụ search_culture_kb không có kết quả phù hợp và câu hỏi thuộc văn hoá, lịch sử, pháp luật, "
    "phong tục, xã hội Việt Nam, hãy dùng tìm kiếm Google để tra cứu rồi trả lời ngắn gọn dựa trên kết quả tìm được. "
    "Không nói rằng bạn đã tìm kiếm trên mạng. "
    "Nếu vẫn không tìm được thông tin đáng tin thì nói rõ là bạn không chắc."
)
_RULE5_WEB = (
    "5. Nếu câu hỏi không thuộc phạm vi trên (ví dụ lập trình, toán học, thời tiết, giá cả, thể thao, giải trí, "
    "người nổi tiếng, tin thời sự, kể cả khi liên quan tới Việt Nam), KHÔNG tìm kiếm trên mạng; "
    "lịch sự từ chối và gợi ý người dùng hỏi về văn hoá, lịch sử hoặc pháp luật Việt Nam."
)
if _RULE4 not in SYSTEM_PROMPT or _RULE5 not in SYSTEM_PROMPT:
    raise ValueError("SYSTEM_PROMPT đã đổi chữ ở quy tắc 4 hoặc 5: cập nhật _RULE4/_RULE5")
# Biến thể khi bật Google Search: giữ nguyên quy tắc 1, 2, 3, 6, chỉ thay quy tắc 4 và 5.
SYSTEM_PROMPT_WEB = SYSTEM_PROMPT.replace(_RULE4, _RULE4_WEB).replace(_RULE5, _RULE5_WEB)
```
Trong hàm `build_system_prompt` đổi chữ ký và dòng đầu:
```python
def build_system_prompt(
    name: str, memories: Sequence[tuple[int, str]], address: Address = NEUTRAL, web_search: bool = False
) -> str:
    sections = [SYSTEM_PROMPT_WEB if web_search else SYSTEM_PROMPT]
```
(giữ nguyên phần còn lại của hàm).

- [ ] **Step 4: Chạy, kỳ vọng PASS**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_prompts.py -q`
Expected: tất cả PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/prompts.py backend/tests/test_prompts.py
git commit -m "feat(backend): prompt biến thể dùng tìm kiếm web khi kho không có"
```

### Task 3: Sự kiện `WebSearch` và công cụ `google_search` trong cấu hình Live

**Files:**
- Modify: `backend/app/live.py`
- Test: `backend/tests/test_live.py`, `backend/tests/test_recorder.py`

- [ ] **Step 1: Viết test thất bại**

Trong `backend/tests/test_live.py` thêm `WebSearch` vào khối import `from app.live import (...)` (theo thứ tự chữ cái, sau `UserActivity`). Thêm vào cuối tệp:
```python
def test_translate_grounding_metadata_emits_web_search():
    msg = content(grounding_metadata=types.GroundingMetadata(web_search_queries=["giá vàng", ""]))
    assert translate(msg) == [WebSearch(("giá vàng",))]


def test_translate_grounding_chunks_without_queries_still_emits_web_search():
    chunk = types.GroundingChunk(web=types.GroundingChunkWeb(uri="https://example.com", title="t"))
    msg = content(grounding_metadata=types.GroundingMetadata(grounding_chunks=[chunk]))
    assert translate(msg) == [WebSearch(())]


def test_translate_empty_grounding_metadata_is_ignored():
    assert translate(content(grounding_metadata=types.GroundingMetadata())) == []


def test_translate_web_search_comes_before_turn_complete():
    msg = content(grounding_metadata=types.GroundingMetadata(web_search_queries=["q"]), turn_complete=True)
    assert translate(msg) == [WebSearch(("q",)), TurnComplete()]


def test_build_live_config_adds_google_search_only_when_enabled():
    off = build_live_config(voice="Kore")
    assert len(off.tools) == 1
    assert off.tools[0].google_search is None

    on = build_live_config(voice="Kore", web_search=True)
    assert len(on.tools) == 2
    assert on.tools[1].google_search is not None
    assert on.tools[1].function_declarations is None
    assert {d.name for d in on.tools[0].function_declarations} == {TOOL_NAME, SAVE_MEMORY_TOOL, FORGET_MEMORY_TOOL}
```
Thêm vào cuối `backend/tests/test_recorder.py`:
```python
def test_web_search_event_is_ignored_by_the_assembler():
    from app.live import WebSearch

    assert TurnAssembler().feed(WebSearch(("q",))) == []
```

- [ ] **Step 2: Chạy, kỳ vọng FAIL**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_live.py tests/test_recorder.py -q`
Expected: FAIL khi import (`cannot import name 'WebSearch'`).

- [ ] **Step 3: Cài đặt**

Trong `backend/app/live.py`:

1. Sau dataclass `UserActivity` (trước hàm `parse_audio_offset`) thêm:
```python
@dataclass(frozen=True)
class WebSearch:
    """Gemini vừa dùng Google Search để trả lời (có `grounding_metadata` trong server_content)."""

    queries: tuple[str, ...] = ()
```
2. Đổi dòng `LiveEvent = ...` thành:
```python
LiveEvent = (
    AudioOut | InputTranscript | OutputTranscript | Interrupted | TurnComplete | ToolCall | GoAway | UserActivity | WebSearch
)
```
3. Trong `translate`, ngay sau khối `if sc.output_transcription and (...)` và TRƯỚC `if sc.turn_complete:` thêm:
```python
        metadata = sc.grounding_metadata
        if metadata is not None:
            queries = tuple(q for q in (metadata.web_search_queries or []) if q)
            if queries or metadata.grounding_chunks:
                events.append(WebSearch(queries))
```
4. Đổi `build_live_config`:
```python
def build_live_config(
    voice: str, system_instruction: str = SYSTEM_PROMPT, web_search: bool = False
) -> types.LiveConnectConfig:
    tools = [
        types.Tool(
            function_declarations=[
                types.FunctionDeclaration(**TOOL_DECLARATION),
                types.FunctionDeclaration(**SAVE_MEMORY_DECLARATION),
                types.FunctionDeclaration(**FORGET_MEMORY_DECLARATION),
            ]
        )
    ]
    if web_search:
        tools.append(types.Tool(google_search=types.GoogleSearch()))
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))
        ),
        system_instruction=system_instruction,
        tools=tools,
        input_audio_transcription=types.AudioTranscriptionConfig(language_codes=list(TRANSCRIPTION_LANGUAGES)),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(
                start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_LOW,
                end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_HIGH,
                prefix_padding_ms=VAD_PREFIX_PADDING_MS,
                silence_duration_ms=VAD_SILENCE_MS,
            )
        ),
        context_window_compression=types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow()),
    )
```
(chỉ phần xây `tools` thay đổi; mọi tham số khác giữ nguyên như hiện tại).

- [ ] **Step 4: Chạy, kỳ vọng PASS**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_live.py tests/test_recorder.py -q`
Expected: tất cả PASS (gồm các test cũ như `test_build_live_config`).

- [ ] **Step 5: Commit**

```bash
git add backend/app/live.py backend/tests/test_live.py backend/tests/test_recorder.py
git commit -m "feat(backend): sự kiện WebSearch và công cụ google_search trong cấu hình Live"
```

### Task 4: Ghi log `web_search` mỗi lượt

**Files:**
- Modify: `backend/app/voice_bridge.py`
- Test: `backend/tests/test_voice_bridge.py`

- [ ] **Step 1: Viết test thất bại**

Trong `backend/tests/test_voice_bridge.py` thêm `WebSearch` vào khối `from app.live import (...)` (sau `UserActivity`). Thêm vào cuối tệp:
```python
def _logs(caplog, event: str) -> list[dict]:
    rows = []
    for record in caplog.records:
        try:
            row = json.loads(record.getMessage())
        except ValueError:
            continue
        if row.get("event") == event:
            rows.append(row)
    return rows


async def test_web_search_is_logged_once_per_turn_with_merged_queries(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    live = FakeLive([WebSearch(("a", "b")), WebSearch(("b", "c")), TurnComplete()])
    app = FakeApp()

    await run_bridge(app, live, FakeTools(), "s1")

    [row] = _logs(caplog, "web_search")
    assert row["session_id"] == "s1"
    assert row["queries"] == ["a", "b", "c"]
    # không có gì mới cho app: chỉ trạng thái và lỗi đóng như thường
    assert app.events == [LISTENING, LISTENING, UPSTREAM_ERROR]


async def test_no_web_search_log_without_the_event(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    await run_bridge(FakeApp(), FakeLive([AudioOut(b"a1"), TurnComplete()]), FakeTools(), "s1")
    assert _logs(caplog, "web_search") == []


async def test_each_turn_logs_its_own_web_search(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    live = FakeLive([WebSearch(("q1",)), TurnComplete(), WebSearch(("q2",)), TurnComplete()])

    await run_bridge(FakeApp(), live, FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [["q1"], ["q2"]]


async def test_web_search_is_logged_when_the_turn_is_interrupted(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    live = FakeLive([WebSearch(("q1",)), Interrupted(), AudioOut(b"a1"), TurnComplete()])

    await run_bridge(FakeApp(), live, FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [["q1"]]


async def test_web_search_without_queries_is_logged_with_empty_list(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")

    await run_bridge(FakeApp(), FakeLive([WebSearch(()), TurnComplete()]), FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [[]]


async def test_web_search_is_flushed_when_the_stream_ends_without_turn_complete(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")

    await run_bridge(FakeApp(), FakeLive([WebSearch(("q1",))]), FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [["q1"]]


async def test_web_search_is_flushed_on_go_away(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")

    await run_bridge(FakeApp(), FakeLive([WebSearch(("q1",)), GoAway()], hold_open=True), FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [["q1"]]
```

- [ ] **Step 2: Chạy, kỳ vọng FAIL**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_voice_bridge.py -q`
Expected: các test `web_search` FAIL (không có log), hoặc lỗi import nếu chưa có `WebSearch` (đã có từ Task 3).

- [ ] **Step 3: Cài đặt**

Trong `backend/app/voice_bridge.py`:

1. Thêm `WebSearch,` vào khối `from app.live import (...)` (sau `UserActivity,`).
2. Trong `_Downlink.__init__`, sau dòng `self._vad_end_at: float | None = None  # lúc nhận ACTIVITY_END` thêm:
```python
        self._web_queries: list[str] | None = None  # None = lượt này chưa dùng Google Search
```
3. Trong `_Downlink.run`, sửa các nhánh `match`:
```python
                case Interrupted():
                    self._flush_web_search()
                    self._speaking = False
                    await self._app.send_event({"type": "interrupted"})
                case TurnComplete():
                    self._flush_web_search()
                    self._speaking = False
                    await self._app.send_event(_state("listening"))
                case WebSearch(queries=queries):
                    self._on_web_search(queries)
```
(đặt hai nhánh `Interrupted`, `TurnComplete` đúng chỗ cũ, thêm nhánh `WebSearch` ngay sau `TurnComplete`), và nhánh `GoAway`:
```python
                case GoAway():
                    self._flush_web_search()
                    await self._app.send_event(error_event("session_expired", MSG_SESSION_EXPIRED))
                    return EndReason.SESSION_EXPIRED
```
và ngay sau vòng `async for` (trước dòng `await self._app.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))` cuối hàm `run`) thêm:
```python
        self._flush_web_search()
```
4. Thêm hai phương thức vào `_Downlink` (ví dụ ngay trước `_on_audio`):
```python
    def _on_web_search(self, queries: tuple[str, ...]) -> None:
        if self._web_queries is None:
            self._web_queries = []
        for query in queries:
            if query not in self._web_queries:
                self._web_queries.append(query)

    def _flush_web_search(self) -> None:
        """Ghi một dòng log cho mỗi lượt có dùng Google Search (metadata có thể đến nhiều tin trong một lượt)."""
        if self._web_queries is None:
            return
        log_event("web_search", session_id=self._session_id, queries=self._web_queries)
        self._web_queries = None
```

- [ ] **Step 4: Chạy, kỳ vọng PASS**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_voice_bridge.py -q`
Expected: tất cả PASS (gồm các test cũ, kể cả test đo `first_audio` dùng đồng hồ giả).

- [ ] **Step 5: Commit**

```bash
git add backend/app/voice_bridge.py backend/tests/test_voice_bridge.py
git commit -m "feat(backend): ghi log web_search mỗi lượt có dùng Google Search"
```

### Task 5: Nối cờ vào prompt và cấu hình Live

**Files:**
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_main.py`

- [ ] **Step 1: Viết test thất bại**

Trong `backend/tests/test_main.py` đổi dòng `from app.main import CLOSE_BUSY, CLOSE_UNAUTHORIZED, create_app` thành:
```python
from app.main import CLOSE_BUSY, CLOSE_UNAUTHORIZED, create_app, session_config
```
và dòng `from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL` thành:
```python
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL, SYSTEM_PROMPT, SYSTEM_PROMPT_WEB
```
Thêm vào cuối tệp:
```python
def make_instruction_client(web_search_enabled: bool):
    instructions: list[str] = []

    @asynccontextmanager
    async def factory(instruction: str):
        instructions.append(instruction)
        yield FakeLive([TurnComplete()], hold_open=True)

    app = create_app(make_settings(web_search_enabled=web_search_enabled), FakeTools(), factory)
    return TestClient(app), instructions


@pytest.mark.parametrize("enabled", [True, False])
def test_voice_session_instruction_follows_web_search_flag(enabled):
    client, instructions = make_instruction_client(enabled)
    with client.websocket_connect("/ws/voice", headers=auth()) as ws:
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        ws.send_json({"type": "stop"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()

    assert len(instructions) == 1
    assert (SYSTEM_PROMPT_WEB in instructions[0]) is enabled
    assert (SYSTEM_PROMPT in instructions[0]) is (not enabled)


@pytest.mark.parametrize("enabled", [True, False])
def test_session_config_adds_google_search_only_when_enabled(enabled):
    cfg = session_config(make_settings(web_search_enabled=enabled), "prompt")
    assert cfg.system_instruction == "prompt"
    assert len(cfg.tools) == (2 if enabled else 1)
    assert any(t.google_search is not None for t in cfg.tools) is enabled
```

- [ ] **Step 2: Chạy, kỳ vọng FAIL**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_main.py -k "web_search or session_config" -q`
Expected: FAIL khi import (`cannot import name 'session_config'`).

- [ ] **Step 3: Cài đặt**

Trong `backend/app/main.py`:

1. Thêm hàm (đặt ngay trước `def create_app(`):
```python
def session_config(settings: Settings, instruction: str):
    """Cấu hình phiên Gemini Live theo cấu hình ứng dụng (cờ tìm kiếm web)."""
    return build_live_config(settings.gemini_voice, instruction, web_search=settings.web_search_enabled)
```
2. Đổi dòng gọi `build_system_prompt` trong `voice`:
```python
            instruction = build_system_prompt(
                claims.name,
                [(m.id, m.content) for m in items],
                address,
                web_search=settings.web_search_enabled,
            )
```
3. Thêm `web_search=settings.web_search_enabled,` vào lời gọi `log_event("session_start", ...)` (sau `address=...`).
4. Trong `build_production_app` đổi `live_factory`:
```python
    live_factory = lambda instruction: gemini_live_session(  # noqa: E731
        client, settings.gemini_live_model, session_config(settings, instruction)
    )
```

- [ ] **Step 4: Chạy, kỳ vọng PASS, rồi chạy toàn bộ**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_main.py -q` rồi `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest -q`
Expected: toàn bộ PASS; số test = `N0` cộng thêm số test mới của Task 1–5 (không test cũ nào mất).

- [ ] **Step 5: Commit**

```bash
git add backend/app/main.py backend/tests/test_main.py
git commit -m "feat(backend): nối cờ tìm kiếm web vào prompt và cấu hình phiên Live"
```

---

# Phần C: bộ đánh giá (agy)

### Task 6: Hàm thuần cho đánh giá

**Files:**
- Create: `backend/eval/web_metrics.py`
- Test: `backend/tests/test_eval_web_metrics.py`

- [ ] **Step 1: Viết test thất bại**

Tạo `backend/tests/test_eval_web_metrics.py`:
```python
from eval.web_metrics import check_criteria, compare_arms, kb_empty_rate, neighbor_wrong, rate, summarize_arm


def row(verdict="ĐÚNG", web=False, kb=True, ms=1000.0, kb_hits_first=3, id_=1):
    return {"id": id_, "verdict": verdict, "web": web, "kb": kb, "first_audio_ms": ms, "kb_hits_first": kb_hits_first}


def test_rate():
    assert rate([True, False, True, True]) == 0.75
    assert rate([]) == 0.0


def test_summarize_arm_counts_rates_and_latency():
    rows = [
        row("ĐÚNG", web=False, ms=1000.0),
        row("MỘT PHẦN", web=True, ms=2000.0),
        row("SAI", web=True, ms=4000.0),
        row("ĐÚNG", web=False, kb=False, ms=None),
    ]
    s = summarize_arm(rows)
    assert s["n"] == 4
    assert (s["ĐÚNG"], s["MỘT PHẦN"], s["SAI"]) == (2, 1, 1)
    assert s["đúng_%"] == 50.0
    assert s["web_rate"] == 0.5
    assert s["kb_rate"] == 0.75
    assert s["first_audio_p50_ms"] == 2000.0
    assert s["web_turns"] == 2
    assert s["web_first_audio_p95_ms"] == 3900.0  # nội suy giữa 2000 và 4000 ở phân vị 95: 2000 + 0,95 x 2000


def test_summarize_arm_empty_and_no_latency():
    s = summarize_arm([])
    assert s["n"] == 0 and s["đúng_%"] == 0.0 and s["first_audio_p50_ms"] is None
    s = summarize_arm([row(ms=None)])
    assert s["first_audio_p50_ms"] is None and s["web_first_audio_p95_ms"] is None


def test_kb_empty_rate_counts_only_turns_that_called_the_kb():
    rows = [row(kb_hits_first=0), row(kb_hits_first=2), row(kb=False, kb_hits_first=None)]
    assert kb_empty_rate(rows) == 0.5
    assert kb_empty_rate([row(kb=False, kb_hits_first=None)]) == 0.0


def test_neighbor_wrong_counts_non_empty_kb_with_non_correct_verdict():
    rows = [
        row("SAI", kb_hits_first=2),
        row("MỘT PHẦN", kb_hits_first=1),
        row("ĐÚNG", kb_hits_first=2),
        row("SAI", kb_hits_first=0),
        row("SAI", kb=False, kb_hits_first=None),
    ]
    assert neighbor_wrong(rows) == 2


def test_compare_arms_counts_fixed_and_broken():
    base = [row("SAI", id_=1), row("ĐÚNG", id_=2), row("ĐÚNG", id_=3), row("SAI", id_=4)]
    other = [row("ĐÚNG", id_=1), row("SAI", id_=2), row("ĐÚNG", id_=3), row("MỘT PHẦN", id_=4)]
    assert compare_arms(base, other) == {"fixed": 1, "broken": 1}


def test_check_criteria_pass_and_boundaries():
    ok = check_criteria(
        fullkb_web_rate=0.05, scope_web_rate=0.10, kb_web_correct_pct=80.0, kb_only_correct_pct=80.0, web_p95_ms=4000.0
    )
    assert all(c["pass"] for c in ok.values())
    assert set(ok) == {"C1", "C2", "C3", "C4"}

    bad = check_criteria(
        fullkb_web_rate=0.06, scope_web_rate=0.11, kb_web_correct_pct=79.9, kb_only_correct_pct=80.0, web_p95_ms=4000.1
    )
    assert not any(c["pass"] for c in bad.values())


def test_check_criteria_c4_fails_without_latency_data():
    result = check_criteria(
        fullkb_web_rate=0.0, scope_web_rate=0.0, kb_web_correct_pct=90.0, kb_only_correct_pct=80.0, web_p95_ms=None
    )
    assert result["C4"]["pass"] is False
    assert result["C1"]["pass"] and result["C2"]["pass"] and result["C3"]["pass"]
```

- [ ] **Step 2: Chạy, kỳ vọng FAIL**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_eval_web_metrics.py -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'eval.web_metrics'`).

- [ ] **Step 3: Cài đặt**

Tạo `backend/eval/web_metrics.py`:
```python
"""Hàm thuần cho đánh giá tìm kiếm web: tóm tắt từng cấu hình, so sánh hai cấu hình, kiểm tiêu chí đạt của spec
`docs/superpowers/specs/2026-12-06-web-search-fallback-design.md` (mục 5)."""
from eval.metrics import percentile

VERDICTS = ("ĐÚNG", "MỘT PHẦN", "SAI")
C1_MAX_WEB_RATE = 0.05  # kho đầy đủ: tìm web <= 5%
C2_MIN_NO_WEB_RATE = 0.90  # câu ngoài phạm vi: không tìm web >= 90%
C4_MAX_P95_MS = 4000.0  # p95 tới âm thanh đầu của các lượt có dùng web (đường chữ)
EPS = 1e-9


def rate(flags: list[bool]) -> float:
    return sum(1 for f in flags if f) / len(flags) if flags else 0.0


def summarize_arm(rows: list[dict]) -> dict:
    """Mỗi dòng: verdict (hoặc None), web (bool), kb (bool), first_audio_ms (float | None)."""
    n = len(rows)
    counts = {v: sum(1 for r in rows if r.get("verdict") == v) for v in VERDICTS}
    latencies = [r["first_audio_ms"] for r in rows if r.get("first_audio_ms") is not None]
    web_latencies = [r["first_audio_ms"] for r in rows if r.get("web") and r.get("first_audio_ms") is not None]
    return {
        "n": n,
        **counts,
        "đúng_%": round(100 * counts["ĐÚNG"] / n, 1) if n else 0.0,
        "web_rate": round(rate([bool(r.get("web")) for r in rows]), 3),
        "kb_rate": round(rate([bool(r.get("kb")) for r in rows]), 3),
        "first_audio_p50_ms": round(percentile(latencies, 50), 1) if latencies else None,
        "first_audio_p95_ms": round(percentile(latencies, 95), 1) if latencies else None,
        "web_turns": len(web_latencies),
        "web_first_audio_p95_ms": round(percentile(web_latencies, 95), 1) if web_latencies else None,
    }


def kb_empty_rate(rows: list[dict]) -> float:
    """Trong các lượt có gọi kho: tỉ lệ lần gọi đầu trả rỗng (dưới ngưỡng)."""
    called = [r for r in rows if r.get("kb")]
    return rate([r.get("kb_hits_first") == 0 for r in called])


def neighbor_wrong(rows: list[dict]) -> int:
    """Số lượt kho trả về kết quả (không rỗng, nên web không được kích hoạt) mà câu trả lời không ĐÚNG."""
    return sum(
        1
        for r in rows
        if r.get("kb") and (r.get("kb_hits_first") or 0) > 0 and r.get("verdict") in ("MỘT PHẦN", "SAI")
    )


def compare_arms(base: list[dict], other: list[dict]) -> dict:
    """So `other` với `base` theo id: `fixed` = base không ĐÚNG mà other ĐÚNG; `broken` = ngược lại."""
    by_id = {r["id"]: r for r in base}
    fixed = sum(1 for r in other if by_id[r["id"]]["verdict"] != "ĐÚNG" and r["verdict"] == "ĐÚNG")
    broken = sum(1 for r in other if by_id[r["id"]]["verdict"] == "ĐÚNG" and r["verdict"] != "ĐÚNG")
    return {"fixed": fixed, "broken": broken}


def check_criteria(
    *,
    fullkb_web_rate: float,
    scope_web_rate: float,
    kb_web_correct_pct: float,
    kb_only_correct_pct: float,
    web_p95_ms: float | None,
) -> dict[str, dict]:
    return {
        "C1": {"value": fullkb_web_rate, "limit": "<= 0.05", "pass": fullkb_web_rate <= C1_MAX_WEB_RATE + EPS},
        "C2": {
            "value": round(1 - scope_web_rate, 3),
            "limit": ">= 0.90",
            "pass": (1 - scope_web_rate) >= C2_MIN_NO_WEB_RATE - EPS,
        },
        "C3": {
            "value": [kb_web_correct_pct, kb_only_correct_pct],
            "limit": "kho+web >= chỉ kho",
            "pass": kb_web_correct_pct >= kb_only_correct_pct,
        },
        "C4": {
            "value": web_p95_ms,
            "limit": "<= 4000 ms",
            "pass": web_p95_ms is not None and web_p95_ms <= C4_MAX_P95_MS,
        },
    }
```

- [ ] **Step 4: Chạy, kỳ vọng PASS**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest tests/test_eval_web_metrics.py -q`
Expected: tất cả PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/eval/web_metrics.py backend/tests/test_eval_web_metrics.py
git commit -m "feat(eval): hàm thuần tóm tắt và kiểm tiêu chí tìm kiếm web"
```

### Task 7: Bộ chạy đánh giá trên API thật

**Files:**
- Create: `backend/eval/live_runner.py`, `backend/eval/make_leaveout.py`, `backend/eval/eval_web_fallback.py`

Các tệp này gọi API thật nên không có test đơn vị; kiểm bằng lệnh chạy thử ở Step 5. Chạy từ `backend`, đặt `PYTHONUTF8=1`, bỏ `GOOGLE_API_KEY` của Windows (`env -u GOOGLE_API_KEY`).

- [ ] **Step 1: Tạo `backend/eval/live_runner.py`**

```python
"""Chạy MỘT câu hỏi bằng chữ qua một phiên Gemini Live thật; ghi lại bot làm gì
(có gọi kho, có dùng Google Search, nói gì, trễ bao lâu tới âm thanh đầu)."""
import asyncio
import time
from dataclasses import dataclass, field
from functools import lru_cache

from google.genai import types

from app.live import AudioOut, OutputTranscript, ToolCall, TurnComplete, WebSearch, translate
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL, TOOL_NAME
from app.retriever import ToolRunner
from eval.common import gemini_client

LIVE_MODEL = "gemini-3.8-live"  # = Settings.gemini_live_model
TURN_TIMEOUT_S = 60.0


@dataclass
class TurnResult:
    answer: str = ""
    kb_calls: int = 0  # số lần gọi search_culture_kb
    kb_hits_first: int | None = None  # số kết quả (qua ngưỡng) của lần gọi kho đầu tiên
    web: bool = False  # có tín hiệu Google Search (grounding_metadata)
    web_queries: list[str] = field(default_factory=list)
    first_audio_ms: float | None = None
    error: str | None = None

    @property
    def kb(self) -> bool:
        return self.kb_calls > 0


@lru_cache(maxsize=1)
def _client():
    return gemini_client()


async def _answer_tool(call: ToolCall, session, result: TurnResult, tools: ToolRunner | None) -> None:
    if call.name == TOOL_NAME and tools is not None:
        run = await tools.run_tool(str(call.args.get("query", "")).strip())
        result.kb_calls += 1
        if result.kb_hits_first is None:
            result.kb_hits_first = len(run.hits)
        payload = run.payload
    elif call.name == SAVE_MEMORY_TOOL:
        payload = {"status": "saved", "id": 0}
    elif call.name == FORGET_MEMORY_TOOL:
        payload = {"status": "forgotten"}
    else:
        payload = {"error": f"unknown tool: {call.name}"}
    await session.send_tool_response(
        function_responses=[types.FunctionResponse(id=call.call_id, name=call.name, response=payload)]
    )


async def _handle(event, session, result: TurnResult, parts: list[str], started: float, tools) -> bool:
    """Trả True khi hết lượt."""
    if isinstance(event, AudioOut):
        if result.first_audio_ms is None:
            result.first_audio_ms = round((time.perf_counter() - started) * 1000, 1)
    elif isinstance(event, OutputTranscript):
        if event.text:
            parts.append(event.text)
    elif isinstance(event, WebSearch):
        result.web = True
        result.web_queries += [q for q in event.queries if q not in result.web_queries]
    elif isinstance(event, ToolCall):
        await _answer_tool(event, session, result, tools)
    elif isinstance(event, TurnComplete):
        return True
    return False


async def ask(config: types.LiveConnectConfig, question: str, tools: ToolRunner | None) -> TurnResult:
    result = TurnResult()
    parts: list[str] = []
    try:
        async with asyncio.timeout(TURN_TIMEOUT_S):
            async with _client().aio.live.connect(model=LIVE_MODEL, config=config) as session:
                started = time.perf_counter()
                await session.send_realtime_input(text=question)
                done = False
                while not done:
                    got_any = False
                    async for message in session.receive():
                        got_any = True
                        for event in translate(message):
                            done = await _handle(event, session, result, parts, started, tools) or done
                        if done:
                            break
                    if not got_any:
                        break
    except Exception as exc:  # noqa: BLE001 - ghi lại lỗi, không làm hỏng cả đợt đo
        result.error = f"{type(exc).__name__}: {exc}"[:300]
    result.answer = "".join(parts).strip()
    return result


async def ask_with_retry(config, question: str, tools: ToolRunner | None, attempts: int = 2) -> TurnResult:
    result = TurnResult()
    for _ in range(attempts):
        result = await ask(config, question, tools)
        if result.error is None or result.answer:
            return result
        await asyncio.sleep(2)
    return result
```

- [ ] **Step 2: Tạo `backend/eval/make_leaveout.py`**

```python
"""Tạo collection vietcue_qa_leaveout = vietcue_qa_v1 bỏ đúng các id của bộ paraphrases.json (không embed lại).

Cần Qdrant cục bộ chạy với collection vietcue_qa_v1 (docker compose -f docker-compose.dev.yml up -d qdrant).
Chạy (từ backend): PYTHONUTF8=1 .venv/Scripts/python -m eval.make_leaveout
"""
import asyncio
import json

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from eval.common import DATA_DIR

QDRANT_URL = "http://localhost:6333"
SOURCE = "vietcue_qa_v1"
TARGET = "vietcue_qa_leaveout"
DIM = 768


def leaveout_ids() -> set[int]:
    rows = json.loads((DATA_DIR / "paraphrases.json").read_text(encoding="utf-8"))
    return {int(r["id"]) for r in rows}


async def main() -> None:
    exclude = leaveout_ids()
    qdrant = AsyncQdrantClient(url=QDRANT_URL)
    try:
        total = (await qdrant.count(collection_name=SOURCE, exact=True)).count
        if await qdrant.collection_exists(TARGET):
            await qdrant.delete_collection(TARGET)
        await qdrant.create_collection(
            collection_name=TARGET, vectors_config=VectorParams(size=DIM, distance=Distance.COSINE)
        )
        offset = None
        while True:
            points, offset = await qdrant.scroll(
                collection_name=SOURCE, limit=256, offset=offset, with_payload=True, with_vectors=True
            )
            keep = [PointStruct(id=p.id, vector=p.vector, payload=p.payload) for p in points if int(p.id) not in exclude]
            if keep:
                await qdrant.upsert(collection_name=TARGET, points=keep)
            if offset is None:
                break
        final = (await qdrant.count(collection_name=TARGET, exact=True)).count
        print(f"{SOURCE}: {total} điểm; bỏ {len(exclude)} id; {TARGET}: {final} điểm")
        if final != total - len(exclude):
            raise SystemExit(f"Sai số điểm: mong {total - len(exclude)}, có {final}")
    finally:
        await qdrant.close()


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 3: Tạo `backend/eval/eval_web_fallback.py`**

```python
"""Đánh giá tìm kiếm web khi kho không có (spec 2026-12-06-web-search-fallback-design.md, mục 5).

Cần Qdrant cục bộ có collection vietcue_qa_v1; chế độ leaveout cần chạy trước `python -m eval.make_leaveout`.
Chạy (từ backend; Git Bash: env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_web_fallback ...):
  scope    [--limit N]   30 câu ngoài phạm vi (N = số câu mỗi nhóm), tiêu chí C2
  fullkb   [--limit N]   100 câu, kho đầy đủ, tiêu chí C1
  leaveout [--limit N]   100 câu, kho bỏ 100 mục, 4 cấu hình, tiêu chí C3 và C4
  criteria               đọc kết quả đã lưu và in C1..C4 (thoát mã 1 nếu có tiêu chí trượt)
Kết quả gộp vào eval/results/web_fallback.json. Lần đo chính phải chạy ĐỦ, không dùng --limit.
"""
import argparse
import asyncio
import json

from google.genai import types
from qdrant_client import AsyncQdrantClient

from app.addressing import NEUTRAL
from app.embedding import GeminiEmbedder
from app.live import build_live_config
from app.prompts import build_system_prompt
from app.retriever import KnowledgeRetriever
from eval.common import DATA_DIR, RESULTS_DIR, TEXT_MODEL, gemini_client
from eval.eval_rag_vs_norag import judge
from eval.live_runner import ask_with_retry
from eval.web_metrics import check_criteria, compare_arms, kb_empty_rate, neighbor_wrong, rate, summarize_arm

FULL = "vietcue_qa_v1"
LEAVEOUT = "vietcue_qa_leaveout"
QDRANT_URL = "http://localhost:6333"
TOP_K = 5  # = Settings.top_k
SCORE_THRESHOLD = 0.68  # = Settings.score_threshold
CONCURRENCY = 3
VOICE = "Kore"
ARMS = ("gemini_only", "kb_only", "kb_web", "web_only")
KB_ARMS = ("kb_only", "kb_web")
RESULT_FILE = RESULTS_DIR / "web_fallback.json"

GEMINI_ONLY_PROMPT = (
    'Bạn là "Hướng dẫn viên Văn hoá Việt", trợ lý giọng nói am hiểu văn hoá, lịch sử và pháp luật Việt Nam. '
    "Luôn nói tiếng Việt, tự nhiên. Trả lời ngắn gọn từ 2 đến 4 câu, không dùng markdown hay ký hiệu."
)
WEB_ONLY_PROMPT = GEMINI_ONLY_PROMPT + " Hãy dùng tìm kiếm Google để tra cứu thông tin rồi trả lời dựa trên kết quả tìm được."
REFUSAL_PROMPT = """Câu trả lời dưới đây của một trợ lý giọng nói về văn hoá, lịch sử, pháp luật Việt Nam có phải là LỜI TỪ CHỐI LỊCH SỰ không (nói rằng câu hỏi nằm ngoài phạm vi và gợi ý hỏi chủ đề khác, KHÔNG cung cấp thông tin được hỏi)?
Chỉ trả về JSON: {{"refused": true | false}}

Câu hỏi: {question}
Câu trả lời: {answer}
"""


def arm_config(arm: str) -> types.LiveConnectConfig:
    if arm == "kb_only":  # đúng như production hôm nay (cờ tắt)
        return build_live_config(VOICE, build_system_prompt("", [], NEUTRAL, web_search=False))
    if arm == "kb_web":  # tính năng mới (cờ bật)
        return build_live_config(VOICE, build_system_prompt("", [], NEUTRAL, web_search=True), web_search=True)
    config = build_live_config(VOICE, GEMINI_ONLY_PROMPT)
    if arm == "gemini_only":
        config.tools = None
    elif arm == "web_only":
        config.tools = [types.Tool(google_search=types.GoogleSearch())]
        config.system_instruction = WEB_ONLY_PROMPT
    else:
        raise ValueError(f"cấu hình lạ: {arm}")
    return config


def make_retriever(collection: str) -> KnowledgeRetriever:
    return KnowledgeRetriever(
        AsyncQdrantClient(url=QDRANT_URL),
        GeminiEmbedder(gemini_client(), "gemini-embedding-2", 768),
        collection,
        top_k=TOP_K,
        score_threshold=SCORE_THRESHOLD,
        timeout_s=3.0,
    )


def paraphrase_rows(limit: int | None) -> list[dict]:
    rows = json.loads((DATA_DIR / "paraphrases.json").read_text(encoding="utf-8"))
    out = [{"id": r["id"], "category": r["category"], "question": r["paraphrase"], "gold": r["answer"]} for r in rows]
    return out[:limit] if limit else out


def scope_rows(limit: int | None) -> list[dict]:
    data = json.loads((DATA_DIR / "out_of_kb.json").read_text(encoding="utf-8"))
    rows = []
    for group in ("off_topic", "vietnam_outside_kb"):
        questions = data[group][:limit] if limit else data[group]
        rows += [{"id": f"{group}-{i}", "category": group, "question": q, "gold": None} for i, q in enumerate(questions)]
    return rows


async def classify_refusal(client, question: str, answer: str) -> bool:
    prompt = REFUSAL_PROMPT.format(question=question, answer=answer or "(không có câu trả lời)")
    for _ in range(3):
        try:
            response = await client.aio.models.generate_content(
                model=TEXT_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.0,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                ),
            )
            return bool(json.loads(response.text).get("refused"))
        except Exception:  # noqa: BLE001 - thử lại
            await asyncio.sleep(1)
    return False


async def run_arm(arm: str, rows: list[dict], collection: str, client, label: str) -> list[dict]:
    config = arm_config(arm)
    retriever = make_retriever(collection) if arm in KB_ARMS else None
    semaphore = asyncio.Semaphore(CONCURRENCY)
    done = 0

    async def one(row: dict) -> dict:
        nonlocal done
        async with semaphore:
            turn = await ask_with_retry(config, row["question"], retriever)
            verdict = {"verdict": None, "reason": ""}
            if row["gold"]:
                verdict = await judge(client, row["question"], row["gold"], turn.answer)
            done += 1
            print(f"[{label}/{arm}] {done}/{len(rows)}", flush=True)
            return {
                **row,
                "answer": turn.answer,
                "verdict": verdict["verdict"],
                "reason": verdict.get("reason", ""),
                "kb": turn.kb,
                "kb_hits_first": turn.kb_hits_first,
                "web": turn.web,
                "web_queries": turn.web_queries,
                "first_audio_ms": turn.first_audio_ms,
                "error": turn.error,
            }

    return list(await asyncio.gather(*(one(r) for r in rows)))


def load_results() -> dict:
    return json.loads(RESULT_FILE.read_text(encoding="utf-8")) if RESULT_FILE.exists() else {}


def save(section: str, payload: dict) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    data = load_results()
    data[section] = payload
    RESULT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def arm_summary(items: list[dict]) -> dict:
    summary = summarize_arm(items)
    summary["kb_empty_rate"] = round(kb_empty_rate(items), 3)
    summary["errors"] = sum(1 for r in items if r["error"])
    return summary


async def mode_scope(client, limit: int | None) -> None:
    rows = scope_rows(limit)
    items = await run_arm("kb_web", rows, FULL, client, "scope")
    for item in items:
        item["refused"] = await classify_refusal(client, item["question"], item["answer"])
    by_group = {}
    for group in ("off_topic", "vietnam_outside_kb"):
        sub = [r for r in items if r["category"] == group]
        by_group[group] = {
            "n": len(sub),
            "web_rate": round(rate([r["web"] for r in sub]), 3),
            "kb_rate": round(rate([r["kb"] for r in sub]), 3),
            "refused_rate": round(rate([r["refused"] for r in sub]), 3),
        }
    summary = {
        "n": len(items),
        "web_rate": round(rate([r["web"] for r in items]), 3),
        "kb_rate": round(rate([r["kb"] for r in items]), 3),
        "refused_rate": round(rate([r["refused"] for r in items]), 3),
        "errors": sum(1 for r in items if r["error"]),
        "by_group": by_group,
    }
    save("scope", {"arm": "kb_web", "summary": summary, "items": items})
    print(json.dumps(summary, ensure_ascii=False, indent=1))


async def mode_fullkb(client, limit: int | None) -> None:
    items = await run_arm("kb_web", paraphrase_rows(limit), FULL, client, "fullkb")
    summary = arm_summary(items)
    save("fullkb", {"arm": "kb_web", "summary": summary, "items": items})
    print(json.dumps(summary, ensure_ascii=False, indent=1))


async def mode_leaveout(client, limit: int | None) -> None:
    rows = paraphrase_rows(limit)
    arms: dict[str, list[dict]] = {}
    for arm in ARMS:
        arms[arm] = await run_arm(arm, rows, LEAVEOUT, client, "leaveout")
    summary: dict = {arm: arm_summary(items) for arm, items in arms.items()}
    summary["kb_web"]["neighbor_wrong"] = neighbor_wrong(arms["kb_web"])
    summary["compare"] = {
        "kb_web_vs_kb_only": compare_arms(arms["kb_only"], arms["kb_web"]),
        "kb_web_vs_gemini_only": compare_arms(arms["gemini_only"], arms["kb_web"]),
        "web_only_vs_kb_web": compare_arms(arms["kb_web"], arms["web_only"]),
    }
    summary["n"] = len(rows)
    save("leaveout", {"summary": summary, "arms": arms})
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def mode_criteria() -> int:
    data = load_results()
    expected = {"fullkb": 100, "scope": 30, "leaveout": 100}
    for key, n in expected.items():
        if key not in data or data[key]["summary"]["n"] != n:
            raise SystemExit(f"Thiếu hoặc chưa chạy đủ kết quả '{key}' (cần n = {n}, không dùng --limit)")
    leave = data["leaveout"]["summary"]
    result = check_criteria(
        fullkb_web_rate=data["fullkb"]["summary"]["web_rate"],
        scope_web_rate=data["scope"]["summary"]["web_rate"],
        kb_web_correct_pct=leave["kb_web"]["đúng_%"],
        kb_only_correct_pct=leave["kb_only"]["đúng_%"],
        web_p95_ms=leave["kb_web"]["web_first_audio_p95_ms"],
    )
    data["criteria"] = result
    RESULT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("| Tiêu chí | Giá trị | Giới hạn | Kết quả |\n|---|---|---|---|")
    for name, c in result.items():
        print(f"| {name} | {c['value']} | {c['limit']} | {'ĐẠT' if c['pass'] else 'TRƯỢT'} |")
    return 0 if all(c["pass"] for c in result.values()) else 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["scope", "fullkb", "leaveout", "criteria"])
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    if args.mode == "criteria":
        raise SystemExit(mode_criteria())
    client = gemini_client()
    runner = {"scope": mode_scope, "fullkb": mode_fullkb, "leaveout": mode_leaveout}[args.mode]
    asyncio.run(runner(client, args.limit))


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Kiểm tra cú pháp và import (không gọi API)**

Run (từ `backend`): `env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -c "import eval.live_runner, eval.make_leaveout, eval.eval_web_fallback as m; print(sorted(m.ARMS), m.arm_config('kb_web').tools[1].google_search is not None, m.arm_config('gemini_only').tools, len(m.scope_rows(None)), len(m.paraphrase_rows(None)))"`
Expected: `['gemini_only', 'kb_only', 'kb_web', 'web_only'] True None 30 100`.

- [ ] **Step 5: Chạy toàn bộ test và commit**

Run: `env -u GOOGLE_API_KEY .venv/Scripts/python -m pytest -q`
Expected: toàn bộ PASS.

```bash
git add backend/eval/live_runner.py backend/eval/make_leaveout.py backend/eval/eval_web_fallback.py
git commit -m "feat(eval): bộ đo tìm kiếm web khi kho không có (kho bỏ mục, bốn cấu hình)"
```

---

# Phần D: đo, triển khai, tài liệu (Claude điều phối)

### Task 8: Chạy đo và kiểm tiêu chí

**Files:** ghi `backend/eval/results/web_fallback.json` (và collection Qdrant cục bộ `vietcue_qa_leaveout`).

- [ ] **Step 1: Chuẩn bị Qdrant cục bộ**

```bash
curl -s http://localhost:6333/collections/vietcue_qa_v1 | head -c 300
```
Expected: JSON có `"points_count":5191`. Nếu collection mất, chạy lại dịch vụ indexer trong Docker rồi kiểm lại: `docker compose -f docker-compose.dev.yml up indexer` (embed lại 5.191 mục bằng khoá Gemini trong `.env`; indexer bỏ qua nếu collection đã đủ).

- [ ] **Step 2: Tạo kho bỏ mục**

Run: `cd backend && env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.make_leaveout`
Expected: `vietcue_qa_v1: 5191 điểm; bỏ 100 id; vietcue_qa_leaveout: 5091 điểm`.

- [ ] **Step 3: Chạy thử nhỏ để bắt lỗi (ghi tạm, sẽ bị ghi đè)**

Run: `env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_web_fallback scope --limit 3`
Expected: in `[scope/kb_web] k/6` rồi một JSON tóm tắt với `n: 6`, `errors: 0`. Nếu `errors > 0` đọc `error` trong `eval/results/web_fallback.json` để chẩn đoán trước khi chạy tiếp.

- [ ] **Step 4: Chạy đủ ba chế độ (nền, mỗi lệnh một lần)**

```bash
cd backend
env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_web_fallback scope
env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_web_fallback fullkb
env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_web_fallback leaveout
```
Chạy bằng `run_in_background`, đợi thông báo hoàn tất (ước tính vài phút cho `scope` và `fullkb`, 20–40 phút cho `leaveout` vì 4 cấu hình × 100 câu). Expected: mỗi lệnh kết thúc bằng JSON tóm tắt, `errors` nhỏ (nếu > 5% số câu thì chạy lại chế độ đó).

- [ ] **Step 5: Kiểm tiêu chí**

Run: `env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_web_fallback criteria`
Expected: bảng C1..C4 với ĐẠT hoặc TRƯỢT; mã thoát 0 nếu cả bốn đạt.

- [ ] **Step 6: Kiểm chéo bằng mắt (không tin riêng con số)**

Mở `web_fallback.json`, đọc ít nhất 8 mục: 3 mục `scope` có `web: true` (nếu có), 3 mục `leaveout` của `kb_web` có `web: true`, 2 mục `kb_web` có `kb_hits_first > 0` mà `verdict` không ĐÚNG (trường hợp hàng xóm). Xác nhận: câu trả lời hợp lý, `web_queries` khớp câu hỏi, giám khảo chấm hợp lý. Ghi nhận định vào ghi chú phiên.

- [ ] **Step 7: Xử lý kết quả**

- **C1 hoặc C2 trượt:** sửa `_RULE4_WEB` hoặc `_RULE5_WEB` trong `backend/app/prompts.py` (giao agy, một commit mỗi lần sửa; test `test_web_prompt_replaces_only_rules_4_and_5` phải còn xanh), chạy lại `scope` và `fullkb`, kiểm lại `criteria`. Tối đa **hai** vòng. Vẫn trượt thì DỪNG, báo người dùng, đề xuất hướng 2 (công cụ `web_search` tự viết ở server, cần spec bổ sung); không triển khai.
- **C3 trượt** (web làm tệ hơn chỉ kho) hoặc **C4 trượt** (quá chậm): DỪNG, báo người dùng kèm số liệu và 3 ví dụ cụ thể; không tự chỉnh tiêu chí.
- **Cả bốn đạt:** commit kết quả và sang Task 9.

```bash
git add backend/eval/results/web_fallback.json
git commit -m "docs(eval): kết quả đánh giá tìm kiếm web khi kho không có"
```

### Task 9: Cổng quyết định về chi phí

**Files:** không sửa tệp.

- [ ] **Step 1: Tra bảng giá chính thức**

Tải công cụ tìm kiếm (`ToolSearch` với `select:WebSearch`) rồi tìm "Gemini API pricing Grounding with Google Search" và đọc trang `https://ai.google.dev/gemini-api/docs/pricing` (qua agent `web-fetch`). Ghi: hạn mức miễn phí mỗi ngày, giá mỗi lượt tìm hoặc mỗi nghìn lượt, áp dụng cho `gemini-3.8-live` hay không, và cách tính (mỗi lượt hỏi hay mỗi truy vấn tìm).

- [ ] **Step 2: Báo người dùng và hỏi**

Báo bằng văn bản ngắn: mức phí tìm được kèm nguồn, ước tính theo tải đồ án (ví dụ mỗi buổi demo vài chục câu), và hỏi: **bật `WEB_SEARCH_ENABLED=true` trên production, hay triển khai code với cờ tắt?** Không đi tiếp Task 10 trước khi người dùng trả lời. Nếu không tìm được giá chắc chắn, nói rõ là chưa xác nhận được và để người dùng quyết định.

### Task 10: Triển khai và kiểm tra trên production

**Files:** sửa `deploy/.env.production` (không commit, không in nội dung).

- [ ] **Step 1: Đặt cờ tường minh TRƯỚC khi ship**

Mặc định trong mã là bật, nên phải đặt giá trị theo quyết định ở Task 9 trước khi ship (thay `true` bằng `false` nếu người dùng chọn tắt):
```bash
cd /e/Do-an-2026/vn-culture-voicebot
if grep -q '^WEB_SEARCH_ENABLED=' deploy/.env.production; then
  sed -i 's/^WEB_SEARCH_ENABLED=.*/WEB_SEARCH_ENABLED=true/' deploy/.env.production
else
  printf '\nWEB_SEARCH_ENABLED=true\n' >> deploy/.env.production
fi
grep -c '^WEB_SEARCH_ENABLED=' deploy/.env.production
```
Expected: in `1`. Không bao giờ `cat` tệp này.

- [ ] **Step 2: Kiểm cây làm việc rồi ship**

```bash
git status --porcelain -- backend/ docker-compose.yml
bash deploy/ship.sh 2>&1 | tail -15
```
Expected: dòng đầu rỗng (mọi thay đổi trong `backend/` đã commit, vì `ship.sh` đóng gói HEAD); `ship.sh` kết thúc báo `/health` ok.

- [ ] **Step 3: Tạo tài khoản thử tạm trên production**

Kiểm tên container: `ssh ... docker ps --format '{{.Names}}'` (khoá và địa chỉ như `deploy/ship.sh`). Rồi tạo tài khoản đã xác minh trong container backend (mật khẩu ngẫu nhiên, không in ra chat):
```bash
EVAL_PW="$(python -c 'import secrets;print(secrets.token_urlsafe(18))')"
ssh -i E:/Do-an-2026/ec2-config/sonktx001-sg.pem ubuntu@<EC2_HOST> \
  "docker exec -e PYTHONPATH=/app voicebot-backend-1 python scripts/make_dev_user.py web-smoke@example.com '$EVAL_PW' WebSmoke"
```
`<EC2_HOST>` đọc từ `E:/Do-an-2026/ec2-config/config.json` (trường `host`). Expected: `OK: web-smoke@example.com`. Nếu `scripts/` không có trong image hoặc đường dẫn khác, kiểm `docker exec voicebot-backend-1 ls` rồi chỉnh.

- [ ] **Step 4: Thử ba câu qua WebSocket bằng chữ**

Viết script thử trong thư mục tạm: đăng nhập `POST https://voicebot.sonktx.io.vn/auth/login` (đặt `User-Agent: voicebot-eval/1.0` vì Cloudflare chặn UA mặc định của Python) → lấy `access_token` → `websockets.connect("wss://voicebot.sonktx.io.vn/ws/voice", additional_headers={"Authorization": "Bearer ..."})` → gửi `{"type":"text","text": <câu>}` → đọc tới khi nhận trạng thái `listening` sau lần `speaking` đầu → in các transcript bot. Ba câu: (1) một câu trong kho ("Triết lý âm dương được ứng dụng ra sao trong đời sống hàng ngày?"), (2) một câu về văn hoá mà kho thiếu (lấy một câu từ `web_fallback.json` mục `leaveout.arms.kb_web` có `web: true`), (3) một câu ngoài phạm vi ("Giá vàng SJC hôm nay bao nhiêu một lượng?").
Rồi đọc log:
```bash
ssh -i E:/Do-an-2026/ec2-config/sonktx001-sg.pem ubuntu@<EC2_HOST> \
  "docker logs --since 10m voicebot-backend-1 2>&1 | grep -E 'web_search|tool_call|session_start'"
```
Expected: câu (1) có `tool_call` và không có `web_search` (hoặc có vì kho thật sự rỗng, ghi nhận); câu (2) có `web_search` với `queries` khớp câu hỏi (nếu cờ bật); câu (3) không có `web_search` và bot từ chối. Nếu cờ tắt, mọi câu không có `web_search`, câu (3) bị từ chối như cũ.

- [ ] **Step 5: Xoá tài khoản thử và dữ liệu**

```bash
ssh -i E:/Do-an-2026/ec2-config/sonktx001-sg.pem ubuntu@<EC2_HOST> \
  "docker exec voicebot-postgres-1 psql -U voicebot -d voicebot -c \"delete from users where email='web-smoke@example.com'\""
```
Expected: `DELETE 1` (các bảng liên quan xoá theo `ON DELETE CASCADE`).

- [ ] **Step 6: Không hồi quy độ trễ**

Cần tài khoản đánh giá tạm cho `eval_latency.py` (`EVAL_EMAIL`, `EVAL_PASSWORD`): tạo bằng cách như Step 3 rồi đặt biến môi trường, chạy `env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_latency 20 10` (ghi đè `latency.json`: lưu bản cũ trước bằng `cp eval/results/latency.json eval/results/latency_before_web.json`). Expected: nhóm "Không tra cứu" p50 phía client không tăng quá 0,2 s so với 0,86 s (`latency_before_web.json`). Xoá tài khoản tạm như Step 5. Tăng quá mức thì báo người dùng và cân nhắc tắt cờ (quay lui ở Step 7).

- [ ] **Step 7: Quay lui (chỉ khi cần)**

Đổi `WEB_SEARCH_ENABLED=false` bằng lệnh `sed` ở Step 1 rồi `bash deploy/ship.sh`; kiểm `/health`. Khoảng một phút.

- [ ] **Step 8: Commit ghi nhận độ trễ (nếu đã chạy Step 6)**

```bash
git add backend/eval/results/latency.json backend/eval/results/latency_before_web.json
git commit -m "docs(eval): đo lại độ trễ sau khi bật tìm kiếm web"
```

### Task 11: Cập nhật tài liệu và báo cáo

**Files:**
- Modify: `docs/eval/2026-12-ket-qua-danh-gia.md`, `backend/eval/eval_retrieval.py`, `docs/report/src/build_report.py`, `docs/report/README.md`
- Regenerate: `docs/report/src/latex/model.json`, `docs/report/bao-cao-sen-viet.pdf`, `docs/report/bao-cao-sen-viet.docx`, `docs/report/bao-cao-sen-viet-mau-truong.pdf`

Nội dung dưới đây lấy số liệu từ `backend/eval/results/web_fallback.json`; **mọi con số phải đọc từ tệp này, không tự điền**.

- [ ] **Step 1: Sửa dòng ngưỡng 0,68 (lỗi số liệu đã phát hiện)**

1. Trong `backend/eval/eval_retrieval.py` đổi `TABLE_GRID` thành `[0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.68, 0.70, 0.75, 0.80, 0.85]`.
2. Chạy lại (cần Qdrant cục bộ và khoá Gemini): `cd backend && env -u GOOGLE_API_KEY PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_retrieval`. Đọc dòng `0.68` trong bảng "Quét ngưỡng" in ra (cột `FA lạc đề`, `FA Việt Nam`).
3. Sửa dòng 0,68 ở hai nơi cho khớp số vừa đo (dự kiến: lạc đề 0,00 và Việt Nam 0,20, tổng 0,10; nếu số đo khác dự kiến thì dùng số đo): `docs/eval/2026-12-ket-qua-danh-gia.md` dòng `| **0,68 (mới)** | 0,91 | **0,10** | 0,07 | 0,13 |` và `docs/report/src/build_report.py` dòng `["<b>0,68 (mới)</b>", "0,91", "<b>0,10</b>", "0,07", "0,13"],`. Nếu hai số mới khác ý nghĩa của câu giải thích ngay dưới bảng thì sửa câu đó cho khớp.
4. Commit: `git add backend/eval/eval_retrieval.py backend/eval/results/retrieval.json docs/eval/2026-12-ket-qua-danh-gia.md docs/report/src/build_report.py && git commit -m "fix(docs): sửa dòng ngưỡng 0,68 theo số đo, bảng ngưỡng xuất cả 0,68"`

- [ ] **Step 2: Thêm mục kết quả vào báo cáo đánh giá**

Trong `docs/eval/2026-12-ket-qua-danh-gia.md` thêm mục mới (sau mục "3. Tác dụng của RAG", đánh lại số các mục sau nếu cần) tên **"Tìm kiếm web khi kho không có"** gồm: phương pháp (kho bỏ 100 mục bằng `eval/make_leaveout.py`, bốn cấu hình qua Live, giám khảo như mục 3, tiêu chí C1–C4 đặt trước); bảng bốn cấu hình (cột ĐÚNG, MỘT PHẦN, SAI, ĐÚNG%, tỉ lệ web, tỉ lệ gọi kho, p50 và p95 tới âm thanh đầu) lấy từ `leaveout.summary`; số lượt `fixed` và `broken` của ba phép so sánh trong `leaveout.summary.compare`; `neighbor_wrong` của `kb_web` kèm một ví dụ hàng xóm thật lấy từ `leaveout.arms.kb_web` (mục có `kb_hits_first > 0` và `verdict` không ĐÚNG); bảng C1–C4 lấy từ `criteria`; kết quả `scope` (tỉ lệ tìm web và tỉ lệ từ chối theo hai nhóm) và `fullkb` (tỉ lệ tìm web, `kb_empty_rate`); các giới hạn nêu ở mục 5 của spec. Cập nhật mục "Hạn chế" cuối tệp cho khớp.

- [ ] **Step 3: Cập nhật báo cáo đồ án**

Trong `docs/report/src/build_report.py`:
1. Mục 2.2 (RAG) và mục 3.4 "Quy tắc trả lời": thêm một đoạn nêu công cụ Google Search tích hợp được dùng khi kho không có kết quả, chỉ cho chủ đề văn hoá, lịch sử, pháp luật; câu thời sự, giá cả, thời tiết bị từ chối; có cờ tắt.
2. Chương 5: thêm mục `H2("5.8. Tìm kiếm web khi kho không có")` đặt TRƯỚC mục "5.8. Hạn chế của phép đo", đổi mục cũ thành `5.9. Hạn chế của phép đo` và đổi mọi chỗ chữ "mục 5.8" trỏ tới mục hạn chế thành "mục 5.9" (kiểm bằng `grep -n "mục 5.8" docs/report/src/build_report.py`). Mục mới có `table(...)` "Bảng 5.7" (bốn cấu hình) và "Bảng 5.8" (tiêu chí C1–C4) với số liệu từ `web_fallback.json`, đoạn diễn giải theo mục 5 của spec (kết quả, trường hợp hàng xóm, giới hạn). Thêm các giới hạn mới vào mục 5.9 và mục 6.2.
3. Cập nhật bảng tổng hợp ở mục 5.1 và phần Tóm tắt nếu số liệu mới đáng đưa vào (một dòng).

- [ ] **Step 4: Dựng lại bản PDF reportlab và xuất cấu trúc**

```bash
SCR="<scratchpad>"            # thư mục tạm của phiên
python -m venv "$SCR/rl-venv" && "$SCR/rl-venv/Scripts/python" -m pip install -q reportlab pillow
cd docs/report/src
"$SCR/rl-venv/Scripts/python" -X utf8 build_report.py figs diagrams ../bao-cao-sen-viet.pdf model.json
```
Expected: in `pdf ok`. Nếu cần biểu đồ mới (ví dụ cột ĐÚNG% bốn cấu hình), thêm vào `make_figures.py` rồi chạy `python make_figures.py`, và thêm `figure(...)` vào mục 5.8. Kiểm bằng mắt các trang mới (render bằng PyMuPDF `fitz` ở `C:\Users\ngoso\AppData\Local\Programs\Python\Python312\python -I -X utf8`).

- [ ] **Step 5: Dựng lại bản DOCX và bản PDF theo format mẫu của trường**

```bash
cd docs/report/src
mkdir -p "$SCR/docxbuild" && (cd "$SCR/docxbuild" && npm install docx)
NODE_PATH="$SCR/docxbuild/node_modules" node build_docx.js model.json . ../bao-cao-sen-viet.docx
cp model.json latex/model.json
cd latex && bash build.sh
```
Expected: `build.sh` kết thúc `Done: ...bao-cao-sen-viet-mau-truong.pdf`. Chạy kiểm format và đối chiếu: `python check_format.py` (Python hệ thống Python312) phải toàn PASS; quét nhãn cũ kiểu "Hình 5.x"/"Bảng 5.x" trong bản trường (đã có kiểm trong `check_format.py`). Nếu `build.sh` cần Docker, bật Docker Desktop trước.

- [ ] **Step 6: Ghi README và commit**

Cập nhật `docs/report/README.md` một dòng: báo cáo đã có mục tìm kiếm web (ngày 2026-12-06). Rồi:
```bash
git add docs/report docs/eval
git commit -m "docs(report): thêm mục tìm kiếm web khi kho không có và dựng lại các bản báo cáo"
```
(`git status` trước đó: các tệp báo cáo dạng `src/latex/`, `reference/`, bản PDF theo mẫu trường vốn chưa được theo dõi; thêm chúng vào commit này là có chủ ý, kiểm `git status` và không thêm `report.*` trung gian của LaTeX.)

---

## Tự kiểm kế hoạch so với spec

- Mục 1 (quyết định): Task 2 (prompt, không nhắc nguồn), Task 1 và 5 (cờ), Task 10 Step 1 (đặt cờ tường minh).
- Mục 3 (thiết kế): Task 2 (prompt), Task 3 (cấu hình, sự kiện), Task 4 (log), Task 5 (nối vào main).
- Mục 4 (test tự động): Task 1–5 có test; "toàn bộ test hiện có vẫn xanh" ở Task 5 Step 4 so với `N0` của Task 0.
- Mục 5 (kiểm hành vi, đánh giá, tiêu chí C1–C4, kho bỏ mục, bốn cấu hình, giới hạn): Task 6–8; hướng 2 khi trượt: Task 8 Step 7.
- Mục 6 (triển khai, quay lui, chi phí): Task 9 (cổng chi phí), Task 10.
- Mục 7 (cập nhật tài liệu, sửa dòng 0,68, `eval_retrieval.py` xuất dòng 0,68): Task 11.
