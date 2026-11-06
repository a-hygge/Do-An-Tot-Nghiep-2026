# Plan 6 — G3: Cá nhân hoá (ghi nhớ người dùng)

Spec: `docs/superpowers/specs/2026-12-01-accounts-memory-design.md` mục 4 (bảng `user_memories`) và 5.2–5.3. **Chỉ làm backend**, Android không đổi (không có màn quản lý bộ nhớ).

## Kết quả kiểm chứng trên API thật (2026-12-02, Claude đã thử)

Khai báo `save_memory` với `behavior=NON_BLOCKING`, trả lời bằng `FunctionResponse(scheduling=SILENT)`: model `gemini-3.8-live` gọi `save_memory` rồi `search_culture_kb` trong cùng một lượt, nói liền mạch và **không** thông báo "đã lưu". Vậy dùng `NON_BLOCKING + SILENT`, không cần phương án `BLOCKING`. `search_culture_kb` giữ nguyên `BLOCKING`.

## SỬA ĐỔI sau khi thử e2e (2026-12-02) — Task 7

Thử thật nhiều lần cho thấy `NON_BLOCKING + SILENT` (và `WHEN_IDLE`) làm **bot im lặng hoàn toàn** khi người dùng chỉ chia sẻ thông tin (không có lượt tra cứu đi kèm): 6/6 lượt bot gọi `save_memory` rồi kết thúc lượt không nói gì; thêm quy tắc vào prompt cũng chỉ cải thiện 1/6. Với `BLOCKING` (phản hồi bình thường, không `scheduling`) thì 0/6 im lặng, bot đáp tự nhiên và không nói "đã lưu". **Kết luận: hai tool ghi nhớ dùng `BLOCKING`**; Task 7 bên dưới sửa lại phần này (mục "NON_BLOCKING/SILENT" ở trên trở thành lịch sử).

## Quyết định thiết kế

- Mỗi phiên có **system prompt riêng** (tên + ghi nhớ), nên `live_factory` đổi từ không tham số thành `live_factory(system_instruction: str)`.
- Tên người dùng lấy từ `claims.name` (JWT đã có). Tên rỗng thì bỏ dòng tên.
- Đọc tối đa **100** ghi nhớ mới nhất theo `updated_at DESC, id DESC`. Không giới hạn số mục lưu trong DB.
- `save_memory(content)`: cắt khoảng trắng đầu/cuối, gộp khoảng trắng liên tiếp thành một dấu cách, rỗng thì trả lỗi, dài hơn 200 ký tự thì cắt còn 200. Trùng (so khớp sau chuẩn hoá, không phân biệt hoa thường, cùng người dùng) thì chỉ cập nhật `updated_at`. Trả `{"status": "saved", "id": N}` hoặc `{"status": "duplicate", "id": N}`.
- `forget_memory(memory_id)`: chỉ xoá khi mục thuộc người dùng của phiên. Trả `{"status": "forgotten"}` hoặc `{"status": "not_found"}`.
- Tool ghi nhớ lỗi DB: log `memory_tool_failed` (chỉ tên tool + loại lỗi, **không log nội dung ghi nhớ**), vẫn trả lời tool với `{"status": "error"}` để phiên không treo.
- Nạp ghi nhớ lỗi DB lúc mở phiên: log `memory_load_failed`, tiếp tục với danh sách rỗng (không làm hỏng phiên nói chuyện).
- Log thành công chỉ ghi `memory_saved` / `memory_forgotten` kèm `session_id`, `memory_id`, **không** ghi nội dung.

## Quy tắc chung cho người thực thi

- TDD: viết test trước, thấy đỏ, rồi viết code. Mỗi task một commit.
- Test DB chạy trên Postgres thật cổng 5433 (DB `voicebot_test`), như các plan trước. Xem `backend/tests/conftest.py`.
- Không sửa `docs/`, không in hay commit `.env`, `android/local.properties`.
- Gặp kết quả bất ngờ (test đỏ không giải thích được, SDK khác dự kiến) thì **DỪNG và báo lỗi chính xác**.
- Chạy toàn bộ test backend ở cuối mỗi task: `cd backend && .venv/Scripts/python -m pytest -q` (hiện 176 test).

## Task 1 — Bảng `user_memories` + migration 0003

`backend/app/models.py`: thêm model `UserMemory`:
- bảng `user_memories`; cột `id` BigInteger tự tăng (khoá chính), `user_id` UUID FK `users.id` ON DELETE CASCADE, `content` String(200) không null, `created_at` và `updated_at` DateTime(timezone=True) `server_default=func.now()`;
- `CheckConstraint("char_length(btrim(content)) > 0", name="ck_user_memories_content_not_empty")`;
- `Index("ix_user_memories_user_updated", "user_id", text("updated_at DESC"))`. Nếu SQLAlchemy khó dựng chỉ mục giảm dần thì dùng `Index("ix_user_memories_user_updated", "user_id", "updated_at")` ở model, nhưng migration vẫn phải tạo chỉ mục `(user_id, updated_at DESC)`.

`backend/migrations/versions/0003_memory.py` (down_revision = revision của 0002; làm theo kiểu 0002_history.py): tạo bảng, ràng buộc, chỉ mục; `downgrade` xoá bảng.

Test (thêm vào `tests/test_db_schema.py`, theo phong cách các test bảng khác): chèn một dòng hợp lệ; `content` rỗng/chỉ khoảng trắng bị CHECK từ chối; `content` dài 201 ký tự bị Postgres từ chối; xoá user thì ghi nhớ bị xoá theo (CASCADE); migration chạy được lên `head` và `downgrade` về 0002 rồi lên lại (nếu schema test hiện tại đã kiểm tra migration thì mở rộng cho 0003).

Commit: `feat(backend): bảng user_memories và migration 0003`.

## Task 2 — `MemoryService`

File mới `backend/app/memory.py`:

```python
MAX_CONTENT_CHARS = 200
PROMPT_MEMORY_LIMIT = 100

@dataclass(frozen=True)
class MemoryItem:
    id: int
    content: str

@dataclass(frozen=True)
class SaveResult:
    id: int
    created: bool

class MemoryError_(ValueError): ...   # đặt tên hợp lý, ví dụ EmptyMemoryError

def normalize(content: str) -> str:   # strip + gộp khoảng trắng, KHÔNG đổi hoa/thường
    ...

class MemoryService:
    def __init__(self, session_factory): ...
    async def list_latest(self, user_id: uuid.UUID, limit: int = PROMPT_MEMORY_LIMIT) -> list[MemoryItem]
    async def save(self, user_id: uuid.UUID, content: str) -> SaveResult
    async def forget(self, user_id: uuid.UUID, memory_id: int) -> bool
```

- `list_latest`: sắp `updated_at DESC, id DESC`, giới hạn `limit`.
- `save`: `normalize`, rỗng thì ném lỗi, cắt còn 200. Tìm mục cùng `user_id` mà `lower(content)` bằng `normalized.lower()` (so trong SQL bằng `func.lower`), có thì `updated_at = now()` và trả `SaveResult(id, created=False)`; không thì chèn mới.
- `forget`: `DELETE ... WHERE id = :id AND user_id = :user_id`, trả `True` nếu xoá được ≥ 1 dòng.

Test `backend/tests/test_memory.py` (Postgres thật, dùng cách tạo user trong `tests/helpers.py`): lưu mới; lưu trùng khác hoa/thường và khoảng trắng chỉ đẩy `updated_at` (không thêm dòng, và mục đó lên đầu `list_latest`); chuỗi rỗng và chuỗi chỉ khoảng trắng bị từ chối; chuỗi 300 ký tự bị cắt còn đúng 200; `list_latest` đúng thứ tự và đúng giới hạn (tạo 105 mục, lấy 100, không lẫn mục của người khác); `forget` xoá đúng mục của mình, trả `False` với mục của người khác và với id không tồn tại (mục của người khác vẫn còn).

Commit: `feat(backend): MemoryService (lưu, quên, liệt kê ghi nhớ)`.

## Task 3 — Prompt, khai báo tool, cấu hình Live theo từng phiên

`backend/app/prompts.py`:

- Giữ `SYSTEM_PROMPT` hiện có làm phần gốc. Thêm hằng `SAVE_MEMORY_TOOL = "save_memory"`, `FORGET_MEMORY_TOOL = "forget_memory"`.
- Thêm `SAVE_MEMORY_DECLARATION` và `FORGET_MEMORY_DECLARATION` (dict cùng dạng `TOOL_DECLARATION`), `"behavior": "NON_BLOCKING"`:
  - `save_memory`: mô tả "Lưu một ghi nhớ ngắn, có ích lâu dài về người dùng."; tham số `content` STRING (mô tả: "Một câu ngắn dưới 200 ký tự, ví dụ: Tên là Lan, quê ở Huế"); bắt buộc `content`.
  - `forget_memory`: mô tả "Xoá một ghi nhớ đã lưu khi thông tin đã cũ hoặc người dùng muốn bạn quên."; tham số `memory_id` INTEGER (mô tả: "Mã số trong ngoặc vuông ở đầu dòng ghi nhớ"); bắt buộc `memory_id`.
- Thêm `build_system_prompt(name: str, memories: Sequence[MemoryItem-like]) -> str`. Để `prompts.py` không phụ thuộc DB, nhận `memories` là dãy các đối tượng có `.id` và `.content` (dùng `Protocol` hoặc nhận list tuple `(id, content)` — chọn tuple `(int, str)` cho đơn giản). Kết quả = `SYSTEM_PROMPT` + khối sau (đúng nguyên văn, thay trong ngoặc nhọn):

```

Người dùng đang trò chuyện với bạn tên là {name}. Thỉnh thoảng gọi tên một cách tự nhiên, đừng lặp lại ở mỗi câu.

Ghi nhớ về người dùng (những điều bạn đã biết từ các lần trước, mỗi dòng có dạng [mã số] nội dung):
{các dòng "[id] content", mỗi dòng một mục; nếu trống thì dòng "(chưa có ghi nhớ nào)"}

Quy tắc ghi nhớ:
- Dùng những thông tin trên để cá nhân hoá câu trả lời một cách tự nhiên, không đọc lại cả danh sách.
- Khi người dùng cho biết thông tin có ích lâu dài về họ (tên gọi họ muốn, quê quán, nghề nghiệp, chủ đề quan tâm, trình độ hiểu biết), hãy gọi save_memory với MỘT câu ngắn dưới 200 ký tự rồi tiếp tục trả lời bình thường. Không bao giờ nói rằng bạn đã lưu hay sẽ ghi nhớ.
- Nếu thông tin đã có trong danh sách thì KHÔNG gọi save_memory nữa.
- Khi thông tin cũ không còn đúng hoặc người dùng muốn bạn quên điều gì đó, gọi forget_memory với mã số tương ứng; nếu có thông tin mới thì gọi save_memory sau đó.
- KHÔNG lưu thông tin nhạy cảm (sức khoẻ, tài chính, mật khẩu, số giấy tờ, địa chỉ nhà cụ thể) và không lưu các câu hỏi thông thường.
```

  Dòng "Người dùng đang trò chuyện với bạn tên là …" chỉ có khi `name` (sau khi cắt khoảng trắng và gộp xuống dòng/khoảng trắng thành một dấu cách) không rỗng. Nội dung ghi nhớ cũng gộp khoảng trắng/xuống dòng thành một dòng khi đưa vào prompt (chống chèn dòng giả).

`backend/app/live.py`:
- `build_live_config(voice: str, system_instruction: str = SYSTEM_PROMPT)`: dùng `system_instruction` truyền vào, và danh sách tool gồm cả ba khai báo (`search_culture_kb` BLOCKING, hai tool ghi nhớ NON_BLOCKING).
- `LiveSession.send_tool_response(self, call_id, name, payload, silent: bool = False)` và `GeminiLiveSession`: nếu `silent` thì tạo `types.FunctionResponse(..., scheduling=types.FunctionResponseScheduling.SILENT)`, ngược lại như cũ.

Cập nhật `tests/fakes.py` (`FakeLive.send_tool_response` nhận thêm `silent` và ghi lại để test kiểm tra) và mọi nơi gọi bị ảnh hưởng.

Test (`tests/test_live.py` + file test prompts mới `tests/test_prompts.py`): prompt có tên; không có dòng tên khi tên rỗng; danh sách `[id] nội dung` đúng; danh sách trống in "(chưa có ghi nhớ nào)"; xuống dòng trong tên/ghi nhớ bị gộp; `build_live_config` có đúng ba tool với behavior đúng và dùng `system_instruction` truyền vào; `GeminiLiveSession.send_tool_response(silent=True)` truyền `scheduling` SILENT xuống phiên SDK (dùng fake session đã có trong test_live) và `silent=False` thì không có `scheduling`.

Commit: `feat(backend): prompt và tool ghi nhớ NON_BLOCKING theo từng phiên`.

## Task 4 — Bridge định tuyến tool ghi nhớ

`backend/app/voice_bridge.py`:
- Thêm `class MemoryToolRunner(Protocol)` với `async def run(self, name: str, args: dict) -> dict` (dùng trong bridge) và `run_bridge(..., memory: MemoryToolRunner | None = None)`, truyền xuống `_Downlink`.
- `_on_tool_call`: giữ nguyên nhánh `search_culture_kb`. Nếu `call.name` là `save_memory` hoặc `forget_memory`: **không** gửi sự kiện trạng thái `searching` cho app; nếu có `memory` thì gọi `payload = await memory.run(call.name, call.args)` và `send_tool_response(call_id, name, payload, silent=True)`; nếu `memory is None` thì trả `{"status": "error"}` cũng silent. Tool lạ giữ như cũ (lỗi `unknown tool`, không silent).

Lớp triển khai `SessionMemoryTools(service: MemoryService, user_id, session_id)` đặt trong `backend/app/memory.py`:
- `run("save_memory", {"content": ...})` → `service.save`; thành công trả `{"status": "saved"|"duplicate", "id": id}` và log `memory_saved` (session_id, memory_id, created); nội dung rỗng trả `{"status": "error", "reason": "empty"}`; `content` không phải chuỗi thì coi là rỗng.
- `run("forget_memory", {"memory_id": ...})` → ép `memory_id` về int (không ép được thì `{"status": "error", "reason": "invalid_id"}`); xoá được thì `{"status": "forgotten"}` + log `memory_forgotten`, không thì `{"status": "not_found"}`.
- Mọi ngoại lệ DB: log `memory_tool_failed` (session_id, tool, loại lỗi, **không** nội dung), trả `{"status": "error"}`. Không ném ra ngoài.

Test (`tests/test_voice_bridge.py` dùng fake `MemoryToolRunner`; `tests/test_memory.py` cho `SessionMemoryTools` trên Postgres thật): bridge gọi runner đúng tên/tham số và phản hồi `silent=True`; không phát trạng thái `searching` cho tool ghi nhớ; `search_culture_kb` vẫn không silent; `memory=None` trả error silent; `SessionMemoryTools` các nhánh saved/duplicate/forgotten/not_found/empty/invalid_id/lỗi DB (giả lập lỗi bằng service ném `RuntimeError`) và kiểm tra log không chứa nội dung ghi nhớ (dùng `caplog`).

Commit: `feat(backend): bridge định tuyến save_memory/forget_memory`.

## Task 5 — Nối vào `/ws/voice`, nạp ghi nhớ khi mở phiên

`backend/app/main.py`:
- `LiveFactory = Callable[[str], AbstractAsyncContextManager[LiveSession]]` (tham số là `system_instruction`).
- `create_app(..., memory: MemoryService | None = None)`.
- Trong `voice()` sau khi có `claims` và `recorder.start()`: nếu có `memory` thì `items = await memory.list_latest(claims.user_id)` bọc try/except (lỗi → log `memory_load_failed`, danh sách rỗng); `instruction = build_system_prompt(claims.name, [(m.id, m.content) for m in items])`; `async with live_factory(instruction) as live:`; truyền `memory=SessionMemoryTools(...)` vào `run_bridge` (nếu có `memory`). Nếu `memory is None` thì `instruction = build_system_prompt(claims.name, [])` và không truyền runner (tool ghi nhớ trả lỗi silent). Log `session_start` thêm `memory_count`.
- `build_production_app`: tạo `MemoryService(session_factory)` dùng chung session factory; `live_factory = lambda instruction: gemini_live_session(client, settings.gemini_live_model, build_live_config(settings.gemini_voice, instruction))`. Bỏ biến `config` dựng sẵn.

Cập nhật toàn bộ test hiện có dùng `live_factory` không tham số (`tests/test_main.py`, v.v.) sang nhận một tham số.

Test (`tests/test_main.py`, Postgres thật, theo cách `test_main` hiện tạo app có `history`): phiên của user có ghi nhớ thì `instruction` truyền vào factory chứa tên và `[id] nội dung`; user không có ghi nhớ thì có "(chưa có ghi nhớ nào)"; ghi nhớ của người khác không lọt vào; `list_latest` lỗi thì phiên vẫn chạy với danh sách rỗng và có log `memory_load_failed`; tool call `save_memory` do FakeLive phát ra thực sự ghi vào bảng `user_memories` của đúng user và phản hồi `silent=True`; `forget_memory` xoá đúng mục.

Cập nhật `README.md`: thêm mục ngắn "Ghi nhớ cá nhân hoá" (hai tool, 100 mục mới nhất vào prompt, không log nội dung).

Chạy toàn bộ test backend rồi commit: `feat(backend): nạp ghi nhớ vào prompt từng phiên và nối tool ghi nhớ`.

## Task 6 — Kiểm chứng thật (Claude làm, không giao agy)

1. Build lại Docker backend, chạy migration 0003 trên DB dev.
2. Script thử với API thật (qua WebSocket với user tạm): nói "mình tên là Lan, quê ở Huế" → kiểm tra dòng mới trong `user_memories`; mở phiên mới → kiểm tra bot dùng đúng tên/quê; nói "mình chuyển ra Hà Nội rồi" → kiểm tra mục cũ bị xoá và có mục mới.
3. Người dùng thử trên điện thoại: nói tên + quê, tắt phiên, nói lại → bot nhớ; hỏi vu vơ không bị lưu bậy; kiểm tra DB `select id, content from user_memories` và log backend không chứa nội dung.
4. Cập nhật memory dự án.

## Task 7 — Đổi tool ghi nhớ sang BLOCKING, bỏ cơ chế silent

- `backend/app/prompts.py`: `SAVE_MEMORY_DECLARATION` và `FORGET_MEMORY_DECLARATION` đổi `"behavior"` thành `"BLOCKING"`.
- `backend/app/voice_bridge.py`: nhánh tool ghi nhớ gọi `send_tool_response(call.call_id, call.name, payload)` **không** `silent`.
- Bỏ hẳn tham số `silent` khỏi `LiveSession.send_tool_response`, `GeminiLiveSession.send_tool_response` (xoá nhánh `scheduling=SILENT`), `FakeLive` và mọi test dùng nó (không để mã chết).
- Cập nhật test cho khớp: khai báo ba tool đều `BLOCKING`; bridge phản hồi tool ghi nhớ như tool thường (kiểm tra `payload` đúng); xoá các kiểm tra `silent=True`. Các test `test_main.py` về lưu/xoá thật vẫn phải qua.
- README: sửa câu mô tả tool "không chặn/im lặng" thành "tool chặn, trả kết quả ngay; bot vẫn đáp lại tự nhiên".
- Chạy toàn bộ test backend. Commit: `fix(backend): tool ghi nhớ dùng BLOCKING để bot không im lặng sau khi lưu`.
