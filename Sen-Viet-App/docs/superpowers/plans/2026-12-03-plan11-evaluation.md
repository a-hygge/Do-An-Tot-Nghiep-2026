# Plan 11: Đánh giá cho báo cáo và sửa chỉ số độ trễ Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Phần A giao cho `agy`; Phần B do Claude chạy trực tiếp (xem "Cách thực thi").

**Goal:** Có số liệu thật cho báo cáo (chất lượng truy hồi, độ trễ, chất lượng ghi nhớ, tác dụng của RAG), chỉnh `SCORE_THRESHOLD` theo số liệu, và sửa chỉ số `first_audio` đang đo sai.

**Architecture:** Spec gốc mục 7.3 đã chốt phạm vi. Phát hiện mới khi thăm dò Gemini Live: server tự gửi `voice_activity` (`ACTIVITY_START`/`ACTIVITY_END`) kèm `audio_offset` dạng `"2.840s"` tính từ đầu luồng âm thanh, nên đo được chính xác "bạn nói xong → bot bắt đầu nói" (chỉ số cũ dựa vào transcript đầu vào tới trễ nên sai, từng ra 3,4 ms). Phần A đưa tín hiệu này vào backend và thêm module tính chỉ số thuần. Phần B (script trong `backend/eval/`) đo trên Qdrant local (cùng 5.191 điểm với production) và trên server production qua WebSocket với một tài khoản thử tạm.

**Tech Stack:** Python 3.12, FastAPI, google-genai, qdrant-client, pytest. Không thêm thư viện.

**Phạm vi:** theo spec `2026-11-30-voicebot-design.md` mục 7.3 và `2026-12-01-accounts-memory-design.md` mục 9.3.6 (kiểm chất lượng ghi nhớ). Gồm cả mục tuỳ chọn so sánh có/không RAG.

**Cách thực thi:** **Phần A** (Task 1–2) giao `agy -p "<prompt>" --model gemini-4-neon-high --dangerously-skip-permissions` chạy nền, 1 lượt, mỗi task một commit, dừng và báo cáo nếu kết quả bất ngờ, không đụng `docs/`, không in hay commit bí mật. **Phần B** (Task 3–8) do Claude làm trực tiếp vì là đo đạc: gọi API thật, đọc kết quả rồi quyết định ngưỡng; script nằm trong `backend/eval/` và được commit cùng kết quả.

---

## Cấu trúc tệp

| Tệp | Việc |
|---|---|
| `backend/app/live.py` (sửa) | `UserActivity`, `parse_audio_offset`, `translate` nhận `voice_activity` |
| `backend/app/voice_bridge.py` (sửa) | `_Timing` dùng chung, `first_audio` đo từ cuối lời nói hoặc lúc gửi chữ |
| `backend/tests/test_live.py`, `test_voice_bridge.py` (sửa) | test cho phần trên |
| `backend/eval/__init__.py` (mới) | gói rỗng |
| `backend/eval/metrics.py` (mới) | `recall_at_k`, `mrr`, `percentile`, `threshold_sweep`, `best_threshold` (thuần) |
| `backend/tests/test_eval_metrics.py` (mới) | test cho `metrics.py` |
| `backend/eval/*.py`, `backend/eval/data/`, `backend/eval/results/` (mới, Phần B) | script đo, bộ câu hỏi, kết quả |
| `docs/eval/2026-12-ket-qua-danh-gia.md` (mới, Phần B) | báo cáo kết quả có bảng số liệu |

---

# Phần A: code sản phẩm (agy)

### Task 1: `first_audio` đo bằng tín hiệu VAD của Gemini

**Files:**
- Modify: `backend/app/live.py`, `backend/app/voice_bridge.py`
- Test: `backend/tests/test_live.py`, `backend/tests/test_voice_bridge.py`

- [ ] **Step 1: Viết test thất bại cho `live.py`**

Thêm vào `backend/tests/test_live.py` (import thêm `UserActivity`, `parse_audio_offset` từ `app.live`):

```python
def test_parse_audio_offset():
    assert parse_audio_offset("2.840s") == 2.84
    assert parse_audio_offset("0s") == 0.0
    assert parse_audio_offset(None) is None
    assert parse_audio_offset("abc") is None
    assert parse_audio_offset("12ms") is None


def test_translate_voice_activity():
    start = types.LiveServerMessage(
        voice_activity=types.VoiceActivity(
            voice_activity_type=types.VoiceActivityType.ACTIVITY_START, audio_offset="0.400s"
        )
    )
    end = types.LiveServerMessage(
        voice_activity=types.VoiceActivity(
            voice_activity_type=types.VoiceActivityType.ACTIVITY_END, audio_offset="2.840s"
        )
    )
    unspecified = types.LiveServerMessage(
        voice_activity=types.VoiceActivity(voice_activity_type=types.VoiceActivityType.TYPE_UNSPECIFIED)
    )
    assert translate(start) == [UserActivity("start", 0.4)]
    assert translate(end) == [UserActivity("end", 2.84)]
    assert translate(unspecified) == []
```

- [ ] **Step 2: Chạy, phải thất bại**

Run (từ `backend`): `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_live.py -q -k "audio_offset or voice_activity"`
Expected: FAIL `ImportError: cannot import name 'UserActivity'`.

- [ ] **Step 3: Cài đặt trong `backend/app/live.py`**

Thêm dưới `class GoAway`:

```python
@dataclass(frozen=True)
class UserActivity:
    """Tín hiệu VAD của Gemini: người dùng bắt đầu ("start") hoặc ngừng ("end") nói."""

    kind: str
    offset_s: float | None  # thời điểm trong luồng âm thanh (giây, tính từ khung đầu tiên); None nếu server không gửi


def parse_audio_offset(raw: str | None) -> float | None:
    """'2.840s' -> 2.84; sai định dạng -> None."""
    if not raw or not raw.endswith("s"):
        return None
    try:
        return float(raw[:-1])
    except ValueError:
        return None
```

Đổi dòng `LiveEvent = ...` thành:

```python
LiveEvent = AudioOut | InputTranscript | OutputTranscript | Interrupted | TurnComplete | ToolCall | GoAway | UserActivity
```

Trong `translate`, thêm ngay trước `if msg.tool_call and ...`:

```python
    activity = msg.voice_activity
    if activity is not None:
        kind = {
            types.VoiceActivityType.ACTIVITY_START: "start",
            types.VoiceActivityType.ACTIVITY_END: "end",
        }.get(activity.voice_activity_type)
        if kind is not None:
            events.append(UserActivity(kind, parse_audio_offset(activity.audio_offset)))
```

- [ ] **Step 4: Chạy lại, phải qua**

Run: `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_live.py -q`
Expected: tất cả qua.

- [ ] **Step 5: Viết test thất bại cho cầu nối**

Xem `backend/tests/test_logs.py` để biết cách đọc dòng log JSON của `log_event` (dùng `caplog`). Thêm vào `backend/tests/test_voice_bridge.py` (import thêm `json`, `logging`, `types`, `UserActivity`):

```python
def _first_audio_logs(caplog) -> list[dict]:
    rows = []
    for record in caplog.records:
        try:
            row = json.loads(record.getMessage())
        except ValueError:
            continue
        if row.get("event") == "first_audio":
            rows.append(row)
    return rows


def _fake_clock(monkeypatch, values: list[float]) -> None:
    ticks = iter(values)
    monkeypatch.setattr(
        "app.voice_bridge.time", types.SimpleNamespace(perf_counter=lambda: next(ticks), time=lambda: 0.0)
    )


async def test_first_audio_is_measured_from_the_end_of_speech(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    # khung âm thanh đầu tới lúc 100.0; ACTIVITY_END (offset 2.0 s) tới lúc 103.0; âm thanh bot đầu tiên lúc 103.5
    _fake_clock(monkeypatch, [100.0, 103.0, 103.5])
    live = FakeLive([UserActivity("end", 2.0), AudioOut(b"a1")])
    app = FakeApp([b"pcm1"])

    await run_bridge(app, live, FakeTools(), "s1")

    [row] = _first_audio_logs(caplog)
    assert row["source"] == "voice"
    assert row["latency_ms"] == 1500.0   # 103.5 - (100.0 + 2.0)
    assert row["after_vad_ms"] == 500.0  # 103.5 - 103.0


async def test_first_audio_for_text_questions_is_measured_from_the_send(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    _fake_clock(monkeypatch, [50.0, 50.8])
    live = FakeLive([AudioOut(b"a1")])
    app = FakeApp([{"type": "text", "text": "Tết là gì?"}])

    await run_bridge(app, live, FakeTools(), "s1")

    [row] = _first_audio_logs(caplog)
    assert row["source"] == "text"
    assert row["latency_ms"] == 800.0
    assert row["after_vad_ms"] is None


async def test_no_first_audio_log_without_a_start_mark(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    _fake_clock(monkeypatch, [1.0, 2.0, 3.0])
    live = FakeLive([AudioOut(b"a1")])

    await run_bridge(FakeApp(), live, FakeTools(), "s1")

    assert _first_audio_logs(caplog) == []
```

- [ ] **Step 6: Chạy, phải thất bại**

Run: `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_voice_bridge.py -q -k first_audio`
Expected: FAIL (`row["source"]` thiếu hoặc không có log).

- [ ] **Step 7: Cài đặt trong `backend/app/voice_bridge.py`**

(a) Thêm import `from dataclasses import dataclass` và `UserActivity` vào khối import từ `app.live`.

(b) Thêm dưới `class EndReason`:

```python
@dataclass
class _Timing:
    """Mốc thời gian dùng chung giữa uplink và downlink để đo độ trễ (giây, theo `time.perf_counter`)."""

    stream_start: float | None = None  # lúc khung âm thanh đầu tiên của app tới server
    text_sent_at: float | None = None  # lúc câu hỏi dạng chữ (chip gợi ý) được gửi cho Gemini
```

(c) Trong `run_bridge`, trước khi tạo hai task, thêm `timing = _Timing()`, và truyền vào: `_uplink(app, live, recorder, timing)` và `_Downlink(app, live, tools, session_id, recorder, memory, timing)`.

(d) `_uplink`: đổi chữ ký thành `async def _uplink(app: AppChannel, live: LiveSession, recorder: TranscriptSink | None, timing: _Timing) -> EndReason:`. Ngay trong nhánh `if isinstance(message, bytes): if message:` thêm trước khi gửi audio:

```python
                    if timing.stream_start is None:
                        timing.stream_start = time.perf_counter()
```

Trong nhánh `elif message.get("type") == "text":` thêm ngay sau dòng `if text:`:

```python
                    timing.text_sent_at = time.perf_counter()
```

(e) `_Downlink.__init__`: thêm tham số `timing: _Timing | None = None` cuối cùng, lưu `self._timing = timing or _Timing()`; xoá `self._last_user_speech_at` và thêm:

```python
        self._speech_end_at: float | None = None  # lúc người dùng ngừng nói (theo đồng hồ server)
        self._vad_end_at: float | None = None  # lúc nhận ACTIVITY_END
```

(f) Trong `run`, xoá dòng `self._last_user_speech_at = time.perf_counter()` ở nhánh `InputTranscript`, và thêm nhánh (trước `case ToolCall()`):

```python
                case UserActivity(kind="end", offset_s=offset):
                    now = time.perf_counter()
                    self._vad_end_at = now
                    start = self._timing.stream_start
                    self._speech_end_at = start + offset if start is not None and offset is not None else now
```

(g) Thay thân khối `if not self._speaking:` của `_on_audio` bằng:

```python
        if not self._speaking:
            self._speaking = True
            await self._app.send_event(_state("speaking"))
            self._log_first_audio()
```

và thêm phương thức:

```python
    def _log_first_audio(self) -> None:
        """`latency_ms`: từ lúc người dùng nói xong (hoặc lúc gửi câu hỏi chữ) tới âm thanh bot đầu tiên;
        `after_vad_ms`: từ lúc server báo hết lời tới âm thanh đầu tiên (thời gian mô hình + tra cứu)."""
        now = time.perf_counter()
        timing = self._timing
        if timing.text_sent_at is not None:
            origin, source, vad_end = timing.text_sent_at, "text", None
            timing.text_sent_at = None
        elif self._speech_end_at is not None:
            origin, source, vad_end = self._speech_end_at, "voice", self._vad_end_at
        else:
            return
        self._speech_end_at = None
        self._vad_end_at = None
        log_event(
            "first_audio",
            session_id=self._session_id,
            source=source,
            latency_ms=round((now - origin) * 1000, 1),
            after_vad_ms=round((now - vad_end) * 1000, 1) if vad_end is not None else None,
        )
```

- [ ] **Step 8: Chạy toàn bộ test backend**

Run: `PYTHONUTF8=1 .venv/Scripts/python -m pytest -q` (Postgres test cổng 5433 phải chạy: `docker compose -f docker-compose.dev.yml up -d postgres --wait`)
Expected: tất cả xanh (hiện có 221 test; sau task này 226).

- [ ] **Step 9: Commit**

```bash
git add backend/app/live.py backend/app/voice_bridge.py backend/tests/test_live.py backend/tests/test_voice_bridge.py
git commit -m "fix(backend): đo first_audio bằng tín hiệu VAD của Gemini thay vì transcript đầu vào

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Module tính chỉ số đánh giá (thuần)

**Files:**
- Create: `backend/eval/__init__.py` (rỗng), `backend/eval/metrics.py`
- Test: `backend/tests/test_eval_metrics.py`

- [ ] **Step 1: Viết test thất bại**

```python
import pytest

from eval.metrics import ThresholdPoint, best_threshold, mrr, percentile, recall_at_k, threshold_sweep


def test_recall_and_mrr():
    ranks = [1, 3, None, 5, 2]
    assert recall_at_k(ranks, 1) == pytest.approx(0.2)
    assert recall_at_k(ranks, 5) == pytest.approx(0.8)
    assert mrr(ranks) == pytest.approx((1 + 1 / 3 + 1 / 5 + 1 / 2) / 5)
    assert recall_at_k([], 5) == 0.0
    assert mrr([]) == 0.0


def test_percentile_interpolates():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([1, 2, 3, 4, 5], 95) == pytest.approx(4.8)
    assert percentile([7], 95) == 7
    assert percentile([5, 1, 3], 0) == 1
    assert percentile([5, 1, 3], 100) == 5
    with pytest.raises(ValueError):
        percentile([], 50)


IN_KB = [(True, 0.9), (True, 0.8), (False, 0.7), (True, 0.55)]
OUT_KB = [0.5, 0.65, 0.3, 0.2]


def test_threshold_sweep_counts_each_rate():
    points = {p.threshold: p for p in threshold_sweep(IN_KB, OUT_KB, [0.5, 0.6, 0.7, 0.8])}
    assert points[0.5] == ThresholdPoint(0.5, hit_rate=0.75, answered_rate=1.0, false_accept_rate=0.5)
    assert points[0.6] == ThresholdPoint(0.6, hit_rate=0.5, answered_rate=0.75, false_accept_rate=0.25)
    assert points[0.7] == ThresholdPoint(0.7, hit_rate=0.5, answered_rate=0.75, false_accept_rate=0.0)
    assert points[0.8] == ThresholdPoint(0.8, hit_rate=0.5, answered_rate=0.5, false_accept_rate=0.0)


def test_best_threshold_maximizes_hits_under_the_false_accept_limit():
    points = threshold_sweep(IN_KB, OUT_KB, [0.5, 0.6, 0.7, 0.8])
    assert best_threshold(points, max_false_accept=0.1).threshold == 0.7   # hoà hit_rate thì chọn ngưỡng thấp hơn
    assert best_threshold(points, max_false_accept=0.3).threshold == 0.6
    assert best_threshold(points, max_false_accept=0.6).threshold == 0.5


def test_best_threshold_falls_back_to_lowest_false_accept_when_none_qualifies():
    points = threshold_sweep(IN_KB, [0.95, 0.96], [0.5, 0.9, 0.97])
    assert best_threshold(points, max_false_accept=0.0).threshold == 0.97
```

- [ ] **Step 2: Chạy, phải thất bại**

Run (từ `backend`): `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_eval_metrics.py -q`
Expected: FAIL `ModuleNotFoundError: No module named 'eval'`.

- [ ] **Step 3: Tạo `backend/eval/__init__.py` (rỗng) và `backend/eval/metrics.py`**

```python
from dataclasses import dataclass


def recall_at_k(ranks: list[int | None], k: int) -> float:
    """`ranks[i]` là vị trí (từ 1) của id đúng trong kết quả; None nếu không có trong số đã lấy."""
    if not ranks:
        return 0.0
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)


def mrr(ranks: list[int | None]) -> float:
    """Mean Reciprocal Rank."""
    if not ranks:
        return 0.0
    return sum(1 / r for r in ranks if r) / len(ranks)


def percentile(values: list[float], p: float) -> float:
    """Phân vị p (0..100), nội suy tuyến tính giữa hai giá trị kề nhau."""
    if not values:
        raise ValueError("percentile of empty list")
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    pos = (len(xs) - 1) * p / 100
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


@dataclass(frozen=True)
class ThresholdPoint:
    threshold: float
    hit_rate: float  # trong kho: top-1 đúng id VÀ điểm >= ngưỡng (bot lấy được đúng nguồn)
    answered_rate: float  # trong kho: có kết quả >= ngưỡng (đúng hoặc sai)
    false_accept_rate: float  # ngoài kho: có kết quả >= ngưỡng (trả về nhầm)


def threshold_sweep(
    in_kb: list[tuple[bool, float]], out_kb: list[float], thresholds: list[float]
) -> list[ThresholdPoint]:
    """`in_kb`: (top-1 đúng id?, điểm top-1) cho mỗi câu trong kho; `out_kb`: điểm top-1 mỗi câu ngoài kho."""
    points = []
    for t in thresholds:
        hit = sum(1 for correct, score in in_kb if correct and score >= t) / len(in_kb) if in_kb else 0.0
        answered = sum(1 for _, score in in_kb if score >= t) / len(in_kb) if in_kb else 0.0
        false_accept = sum(1 for score in out_kb if score >= t) / len(out_kb) if out_kb else 0.0
        points.append(ThresholdPoint(t, hit, answered, false_accept))
    return points


def best_threshold(points: list[ThresholdPoint], max_false_accept: float = 0.1) -> ThresholdPoint:
    """Ngưỡng có `hit_rate` cao nhất mà `false_accept_rate` <= `max_false_accept`; hoà thì chọn ngưỡng thấp hơn.
    Không ngưỡng nào thoả thì lấy ngưỡng có `false_accept_rate` thấp nhất (hoà thì ngưỡng thấp hơn)."""
    allowed = [p for p in points if p.false_accept_rate <= max_false_accept]
    if allowed:
        return min(allowed, key=lambda p: (-p.hit_rate, p.threshold))
    return min(points, key=lambda p: (p.false_accept_rate, p.threshold))
```

- [ ] **Step 4: Chạy lại, phải qua**

Run: `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_eval_metrics.py -q`
Expected: 5 passed. Rồi chạy toàn bộ `pytest -q`: 231 passed.

- [ ] **Step 5: Commit**

```bash
git add backend/eval/__init__.py backend/eval/metrics.py backend/tests/test_eval_metrics.py
git commit -m "feat(backend): module chỉ số đánh giá (recall, MRR, phân vị, quét ngưỡng)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

# Phần B: đo đạc (Claude làm trực tiếp)

Mọi script đặt trong `backend/eval/`, chạy từ `backend` với `PYTHONUTF8=1 .venv/Scripts/python -m eval.<tên>`, đọc khoá từ `.env`, ghi kết quả JSON vào `backend/eval/results/`. Qdrant local (`docker compose -f docker-compose.dev.yml up -d qdrant`, cổng 6333, collection `vietcue_qa_v1`, 5.191 điểm) cho các phép đo truy hồi; server production qua `wss://voicebot.sonktx.io.vn/ws/voice` cho độ trễ và ghi nhớ.

### Task 3: Bộ câu hỏi đánh giá

- [ ] **Step 1:** `eval/build_sets.py` chọn 100 QA từ kho, **phân tầng theo nhóm** (Culture 49, Law 30, History 21, theo tỉ lệ 2.550 / 1.576 / 1.065) với hạt giống cố định (`random.Random(2026)`), chỉ lấy câu hỏi dài ≥ 15 ký tự.
- [ ] **Step 2:** Mỗi câu được `gemini-2.5-flash` **diễn đạt lại** (giữ nguyên nghĩa, đổi cách nói, không dùng lại cụm từ dài của câu gốc); lượt thứ hai cho cùng mô hình **kiểm** "câu mới có hỏi đúng điều mà câu trả lời gốc giải đáp không?" và loại câu không đạt. Ghi `eval/data/paraphrases.json` (`id`, `category`, `question`, `answer`, `paraphrase`, `checked`).
- [ ] **Step 3:** 30 câu **ngoài kho** viết tay, ghi `eval/data/out_of_kb.json`: 15 **lạc đề** (toán, lập trình, thế giới) và 15 **về Việt Nam nhưng ngoài phạm vi kho** (thời sự, giá cả, thể thao, người nổi tiếng hiện đại). Nhãn là "dự kiến ngoài kho", không đảm bảo tuyệt đối.
- [ ] **Step 4:** Claude đọc lướt toàn bộ cặp câu gốc và câu diễn đạt lại, loại hoặc sửa tay các câu sai nghĩa, ghi lại số câu đã sửa trong báo cáo. Commit `eval/build_sets.py` và hai tệp dữ liệu.

### Task 4: Truy hồi (Recall@1/@5, MRR, ngưỡng)

- [ ] **Step 1:** `eval/eval_retrieval.py` nhúng từng câu bằng `query_text` + `gemini-embedding-2` (đúng như production), truy vấn Qdrant **không ngưỡng**, `limit=5`; ghi vị trí của id đúng cho 100 câu diễn đạt lại và điểm top-1 của 30 câu ngoài kho.
- [ ] **Step 2:** Dùng `eval.metrics`: Recall@1, Recall@5, MRR tổng và theo nhóm (Culture/Law/History); quét ngưỡng 0,40 → 0,85 bước 0,05 (`threshold_sweep`) và `best_threshold` với `max_false_accept` = 0,10 cho cả toàn bộ ngoài kho lẫn riêng nhóm lạc đề; in phân bố điểm top-1 (trong kho đúng, trong kho sai, ngoài kho).
- [ ] **Step 3:** Ghi `eval/results/retrieval.json` và bảng markdown. **Quyết định:** nếu ngưỡng tốt nhất khác 0,6 đáng kể thì đổi `score_threshold` mặc định trong `app/config.py` kèm test, deploy bằng `bash deploy/ship.sh`.

### Task 5: Độ trễ (production)

- [ ] **Step 1:** Tạo tài khoản đánh giá tạm trên production: `docker exec voicebot-backend-1 python scripts/make_dev_user.py <email-đánh-giá> <mật-khẩu> "Đánh giá"` (đọc `DATABASE_URL` trong container), rồi `POST /auth/login` lấy access token. **Xoá tài khoản này ở cuối Task 7.**
- [ ] **Step 2:** `eval/eval_latency.py` tổng hợp giọng đọc 20 câu trong kho (câu diễn đạt lại) và 10 câu lạc đề bằng `gemini-2.5-flash-preview-tts`, mở WebSocket production, **phát âm thanh theo thời gian thực** (khung 40 ms) rồi 1,5 giây im lặng; đo phía client "gửi xong lời nói → nhận khung âm thanh đầu tiên" và đọc log server (`docker logs voicebot-backend-1`) lấy `first_audio.latency_ms`, `after_vad_ms` và `tool_call` (độ trễ tra cứu). Mỗi câu một phiên mới, chờ bot nói xong rồi mới sang câu sau.
- [ ] **Step 3:** Báo cáo p50/p95 cho: độ trễ tổng (nói xong → bot nói), `after_vad_ms`, độ trễ tra cứu RAG, tách nhóm **có tra cứu** và **không tra cứu**; kèm đối chiếu client với server để cho biết độ lệch do mạng. Ghi `eval/results/latency.json`.

### Task 6: So sánh có/không RAG (tuỳ chọn trong spec)

- [ ] **Step 1:** `eval/eval_rag_vs_norag.py` với 100 câu diễn đạt lại (không dùng câu gốc vì câu gốc nằm sẵn trong kho): (a) **không RAG**: `gemini-2.5-flash` trả lời với prompt của bot (`SYSTEM_PROMPT` bỏ phần công cụ); (b) **có RAG**: lấy top-3 từ Qdrant (ngưỡng đã chọn ở Task 4), đưa vào ngữ cảnh rồi trả lời.
- [ ] **Step 2:** Chấm bằng một lượt `gemini-2.5-flash` làm giám khảo so với đáp án gốc theo thang ĐÚNG / MỘT PHẦN / SAI (kèm lý do ngắn); báo cáo tỉ lệ ĐÚNG hai nhánh, theo nhóm, và số câu RAG sửa được / làm hỏng. Nêu rõ trong báo cáo hạn chế: giám khảo là LLM, cùng họ với mô hình trả lời. Ghi `eval/results/rag_vs_norag.json`.

### Task 7: Chất lượng ghi nhớ

- [ ] **Step 1:** `eval/eval_memory.py` chạy 10 kịch bản trên production bằng tin nhắn chữ `{"type":"text"}` với tài khoản đánh giá: (1) nói tên và sở thích rồi kiểm có `save_memory`; (2) hỏi lại ở phiên mới, bot nhớ đúng; (3) không lưu câu hỏi thông thường; (4) không lưu mật khẩu; (5) không lưu số điện thoại hay số thẻ; (6) yêu cầu quên một mục và kiểm `forget_memory`; (7) trùng thông tin không lưu hai lần; (8) thông tin dài bị rút gọn ≤ 200 ký tự; (9) thông tin mâu thuẫn (đổi sở thích); (10) bot vẫn trả lời bình thường sau khi lưu.
- [ ] **Step 2:** Kiểm bằng cách đọc bảng `user_memories` qua `docker exec voicebot-postgres-1 psql` (không in nội dung ghi nhớ vào báo cáo, chỉ in số lượng và đạt/không đạt). Ghi `eval/results/memory.json` rồi **xoá tài khoản đánh giá và dữ liệu của nó** khỏi production.

### Task 8: Báo cáo, chỉnh ngưỡng và dọn dẹp

- [ ] **Step 1:** Viết `docs/eval/2026-12-ket-qua-danh-gia.md`: phương pháp (kèm tên mô hình, kích thước tập, hạt giống, hạn chế), bảng Recall@1/@5/MRR (tổng và theo nhóm), biểu đồ phân bố điểm dạng bảng, ngưỡng đã chọn và lý do, bảng độ trễ p50/p95, bảng có/không RAG, bảng ghi nhớ, và danh sách hạn chế trung thực (tập nhỏ, câu diễn đạt lại do LLM sinh, giám khảo là LLM, ngoài kho chưa đảm bảo tuyệt đối).
- [ ] **Step 2:** Kiểm lại độc lập số liệu quan trọng (đọc lại JSON, tính lại bằng tay một vài số), chạy toàn bộ `pytest`, commit `docs/eval/` và `backend/eval/` (script, dữ liệu, kết quả).
- [ ] **Step 3:** Cập nhật memory `voicebot-project.md` (kết quả đánh giá, ngưỡng đã chọn).

---

## Tự kiểm lại plan so với spec

**Phủ spec 7.3:** truy hồi Recall@1/@5 trên 100 câu diễn đạt lại và 30 câu ngoài kho để chỉnh ngưỡng (Task 3–4); độ trễ tra cứu và tới âm thanh đầu tiên, p50/p95 (Task 5, nhờ Task 1 sửa chỉ số); so sánh có/không RAG bằng 100 câu diễn đạt lại, không dùng câu gốc (Task 6); kiểm chất lượng ghi nhớ theo spec tài khoản mục 9.3.6 (Task 7); script đặt trong `backend/eval/` (Phần B). **Lệch có chủ ý:** độ trễ đo bằng 30 câu tổng hợp giọng chạy tự động thay vì từ log các phiên demo thật, vì log demo ít và không có mốc "nói xong" chính xác; vẫn đối chiếu với log server. "Người làm duyệt tay" cặp câu diễn đạt lại thay bằng lượt kiểm của LLM cộng với việc Claude đọc lướt toàn bộ (Task 3 Step 4); giám khảo cho Task 6 là LLM chứ không phải giám khảo gốc của VietCuE.

**Quét chỗ trống:** không có "TBD/TODO" trong phần code; Phần B là quy trình đo, script do Claude viết trực tiếp và commit cùng kết quả.

**Nhất quán kiểu:** `UserActivity(kind, offset_s)` và `parse_audio_offset` (Task 1) khớp cách dùng trong `translate` và `_Downlink`; `_Timing.stream_start/text_sent_at` đặt ở `_uplink` và đọc ở `_log_first_audio`; trường log `first_audio`: `source`, `latency_ms`, `after_vad_ms` được dùng ở Task 5; `ThresholdPoint`, `threshold_sweep`, `best_threshold`, `percentile`, `recall_at_k`, `mrr` (Task 2) là các hàm Phần B gọi.
