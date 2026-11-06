# VietCuE Voicebot: Đặc tả thiết kế

- **Ngày:** 2026-11-30
- **Bối cảnh:** đồ án tốt nghiệp, một người làm, thời gian 1–2 tháng
- **Trạng thái:** đã duyệt qua brainstorm, chờ duyệt bản viết

## 1. Mục tiêu và phạm vi

App Android cho phép người dùng **hỏi đáp bằng giọng nói theo thời gian thực** (speech-to-speech) về văn hoá, lịch sử và pháp luật Việt Nam. Câu trả lời được tăng cường bằng **RAG** trên kho câu hỏi–đáp của bộ dữ liệu VietCuE.

**Tiêu chí thành công (cho buổi bảo vệ):**
- Hội thoại tiếng Việt tự nhiên, dùng loa ngoài, ngắt lời được, không bị tự ngắt do tiếng vọng.
- Câu hỏi có trong kho được trả lời đúng theo dữ liệu VietCuE.
- Demo chạy ổn định trên điện thoại thật, kết nối tới backend trên EC2.
- Có số liệu đánh giá cho báo cáo: chất lượng truy hồi và độ trễ.

**Trong phạm vi:**
- Phiên hội thoại liên tục.
- Transcript realtime cho cả người dùng và bot.
- Barge-in (ngắt lời).
- Trạng thái "Đang tra cứu…" khi model gọi tool.
- Hành vi ngoài kho: vẫn trả lời bằng kiến thức của Gemini nhưng chỉ trong chủ đề Việt Nam (văn hoá/lịch sử/pháp luật); câu lạc đề thì từ chối lịch sự.

**Ngoài phạm vi:**
- Hiển thị trích dẫn nguồn trên UI.
- Chế độ so sánh có/không RAG trên app.
- Lịch sử hội thoại, gợi ý câu hỏi.
- Phát hành lên Play Store.
- Nhiều người dùng hoặc tài khoản.
- Tự nối lại phiên Gemini (session resumption).
- Ngôn ngữ ngoài tiếng Việt.

## 2. Kiến trúc tổng thể

Backend **làm proxy toàn bộ audio**: app chỉ thu và phát âm thanh, mọi giao tiếp với Gemini Live và việc xử lý tool đều nằm ở server.

```
Android app  ⇄ WSS ⇄  cloudflared ─ backend (FastAPI)  ⇄ WebSocket ⇄  Gemini Live API
                                        │ tool call search_culture_kb
                                        ├─ Gemini Embedding API (embed câu hỏi)
                                        └─ qdrant (top-k QA)
```

**Server:** EC2 t3.small (2 vCPU, 2 GB RAM) **dành riêng** cho project này, deploy bằng Docker compose, public qua Cloudflare Tunnel tại `wss://voicebot.sonktx.io.vn/ws/voice`.

**Quyết định chính:**
- **Backend:** Python + FastAPI + SDK `google-genai` (Live API dạng async). API key Gemini chỉ nằm trong `.env` trên server.
- **App ⇄ backend:** dùng một WebSocket duy nhất. Audio đi dạng binary frame, sự kiện đi dạng JSON text frame.
- **Embedding:** gọi Gemini Embedding API, không chạy model trong container vì RAM của t3.small không đủ.
- **Vector store:** Qdrant.
- **Transcript:** dùng `input_audio_transcription` / `output_audio_transcription` của Live API, không cần dịch vụ STT riêng.
- **Barge-in:** dựa vào VAD phía Gemini. Gemini gửi `interrupted`, app xoá bộ đệm phát.
- **Bảo vệ endpoint:** token tĩnh `APP_TOKEN` trong header `Authorization: Bearer …`.

## 3. RAG

### 3.1 Dữ liệu và lập chỉ mục

**Nguồn:** các file sau từ `Vietnamese-Culture-Eval-VietCuE/dataset/` được sao chép vào `backend/data/`:
- `VietCuE_train_5081.json`: danh sách item, trường đáp án là `answer`.
- `VietCuE_test_247.json`: object có khoá `items`, trường đáp án là `gold_answer`.
- `duplicate_groups.json`: khoá `groups`, mỗi nhóm có `item_ids`.

**Quy mô:**
- 5.328 QA (id không trùng giữa train và test).
- Sau khi loại trùng còn **5.191 point** (bỏ 137 item).
- Quy tắc loại trùng: trong mỗi nhóm, nếu có item thuộc test thì giữ item đó, nếu không thì giữ id đứng đầu trong `item_ids` của nhóm. Không bỏ item test nào.

**Cách lập chỉ mục:**
- Mỗi QA là một point, không chia chunk. Câu trả lời có độ dài trung vị khoảng 135 ký tự, dài nhất 565 ký tự.
- Embedding: `gemini-embedding-2` (model embedding mới nhất), `output_dimensionality=768`, khoảng cách cosine. Model này **không nhận `task_type`**; thay vào đó dùng tiền tố trong văn bản (theo docs truy hồi bất đối xứng):
  - Tài liệu: `"title: {question} | text: {answer}"`.
  - Câu hỏi: `"task: question answering | query: {query}"`.
- Mỗi văn bản được bọc trong một `Content` riêng. Nếu truyền thẳng một danh sách chuỗi, model sẽ gộp tất cả thành **một** vector. Indexer kiểm tra số vector trả về bằng số văn bản gửi đi.
- Payload mỗi point: `id, split ("train"|"test"), category, subcategory, question, answer`.
- Collection: `vietcue_qa_v1`.
- Indexer có thể chạy lại an toàn: nếu collection đã tồn tại và đủ 5.191 point thì bỏ qua, không gọi embedding API. Embed theo batch và tự thử lại khi gặp lỗi tạm thời.

### 3.2 Tool cho Gemini Live

```
search_culture_kb(query: string)
mô tả: "Tìm kiến thức về văn hoá, lịch sử, pháp luật Việt Nam. `query` phải là câu hỏi
        đầy đủ, tự đứng được (thay đại từ như 'ông ấy' bằng tên cụ thể)."
```

**Tìm kiếm:**
- Embed `query`, lấy top-k (`TOP_K=5`) với ngưỡng điểm (`SCORE_THRESHOLD`, ban đầu 0,6, hiệu chỉnh theo mục 7.3).
- Tool response khi có kết quả: `{"results": [{"question", "answer", "category"}, …]}`.
- Không có kết quả vượt ngưỡng: `{"results": [], "note": "không có trong kho"}`.
- Lỗi hoặc quá thời gian (3 giây): `{"results": [], "note": "tra cứu tạm lỗi"}`.

### 3.3 System prompt (nội dung bắt buộc)

- **Vai:** hướng dẫn viên văn hoá Việt Nam, nói tiếng Việt, thân thiện.
- **Luôn gọi `search_culture_kb` trước** khi trả lời câu hỏi về Việt Nam; ưu tiên thông tin từ tool.
- Tool không có kết quả thì trả lời bằng kiến thức của mình nhưng chỉ trong chủ đề Việt Nam (văn hoá/lịch sử/pháp luật). Câu hỏi lạc đề thì từ chối lịch sự và gợi ý quay về chủ đề.
- Câu trả lời ngắn (2–4 câu) vì là giọng nói; không đọc ký hiệu markdown, danh sách hay đường dẫn.

## 4. Android app

**Vị trí:** `android/`, chuyển từ template hiện có (Kotlin, Compose, Material3, minSdk 24).

**Tương tác:**
- Bấm nút mic để mở phiên, nói tự nhiên, ngắt lời bằng cách nói chen vào. Bấm lần nữa để kết thúc.
- Không có chế độ giữ nút để nói (push-to-talk).

### 4.1 Thành phần

| Thành phần | Nhiệm vụ |
|---|---|
| `AudioCapture` | `AudioRecord`, nguồn `VOICE_COMMUNICATION`, PCM 16-bit mono 16 kHz, khung khoảng 40 ms, xuất ra `Flow<ByteArray>` |
| `AudioPlayer` | `AudioTrack` streaming, `USAGE_VOICE_COMMUNICATION`, PCM 16-bit mono 24 kHz, có `flush()` để dừng và xoá bộ đệm ngay |
| `VoiceSocket` | WebSocket bằng OkHttp, header `Authorization: Bearer <APP_TOKEN>` |
| `VoiceSessionViewModel` | Nối ba thành phần trên, quản lý máy trạng thái, đưa `StateFlow<UiState>` ra cho UI |
| `VoiceScreen` | Một màn hình: nút mic, dòng trạng thái, transcript dạng bong bóng chat, chip "Đang tra cứu…", lỗi kèm nút "Thử lại" |

**Máy trạng thái:** `Idle → Connecting → Listening ⇄ Searching ⇄ Speaking → Idle`, và `Error` (có nút thử lại để mở phiên mới).

### 4.2 Chống tiếng vọng (dùng loa ngoài, không cần tai nghe)

1. Đặt `AudioManager.MODE_IN_COMMUNICATION`. Thu bằng `VOICE_COMMUNICATION`, phát bằng `USAGE_VOICE_COMMUNICATION`, dùng chung một audio session, để AEC phần cứng (đường âm thanh của cuộc gọi) có tín hiệu tham chiếu từ loa. Bật thêm `AcousticEchoCanceler` và `NoiseSuppressor` nếu máy hỗ trợ.
2. Phía backend cấu hình VAD của Gemini với `start_of_speech_sensitivity = LOW`, để phần vọng còn sót lại không kích hoạt ngắt lời.

### 4.3 Cấu hình

- `BACKEND_URL` và `APP_TOKEN` đọc từ `local.properties` rồi đưa vào `BuildConfig` (không commit).
- Bản debug kết nối `ws://10.0.2.2:8000/ws/voice` (emulator). Bản release kết nối `wss://voicebot.sonktx.io.vn/ws/voice`.
- Quyền cần xin: `RECORD_AUDIO`, `INTERNET`.
- Thư viện: OkHttp, kotlinx-serialization, Coroutines/Flow.

## 5. Giao thức WebSocket giữa app và backend

**Endpoint:** `GET /ws/voice`, header `Authorization: Bearer <APP_TOKEN>`.

| Chiều | Loại | Nội dung |
|---|---|---|
| App → server | binary | PCM 16-bit mono 16 kHz (audio mic) |
| App → server | JSON | `{"type":"stop"}`: người dùng kết thúc phiên |
| Server → app | binary | PCM 16-bit mono 24 kHz (audio của bot) |
| Server → app | JSON | `{"type":"transcript","role":"user"\|"bot","text":"…","final":bool}` |
| Server → app | JSON | `{"type":"state","value":"listening"\|"searching"\|"speaking"}` |
| Server → app | JSON | `{"type":"interrupted"}`: app gọi `AudioPlayer.flush()` |
| Server → app | JSON | `{"type":"error","code":"…","message":"…"}`, `code` ∈ `busy`, `upstream_closed`, `session_expired`, `internal` |

**Mã đóng kết nối:** `4401` khi sai token; `4429` khi quá số phiên (gửi `error: busy` trước khi đóng); `1000` khi kết thúc bình thường.

## 6. Backend

**Vị trí:** `backend/`, gồm package `app/`.

| Module | Nhiệm vụ |
|---|---|
| `config.py` | Đọc env: `GEMINI_API_KEY`, `GEMINI_LIVE_MODEL`, `GEMINI_VOICE`, `APP_TOKEN`, `QDRANT_URL`, `TOP_K`, `SCORE_THRESHOLD`, `MAX_SESSIONS` (mặc định 3) |
| `prompts.py` | System prompt và khai báo tool |
| `retriever.py` | `KnowledgeRetriever.search(query) -> list[QA]`: embed rồi truy vấn Qdrant, có timeout 3 giây. Không phụ thuộc phần audio |
| `voice_bridge.py` | Cầu nối cho một phiên giữa WebSocket của app và Gemini Live session |
| `main.py` | FastAPI: `/ws/voice` (kiểm tra token, giới hạn phiên, gọi bridge) và `/health` |
| `indexer.py` | Lập chỉ mục như mục 3.1, chạy bằng `python -m app.indexer` |

### 6.1 Luồng `voice_bridge`

Hai task async chạy song song cho mỗi phiên.

**Uplink:** audio binary từ app → `send_realtime_input` (`audio/pcm;rate=16000`). Khi nhận `stop` hoặc app ngắt kết nối thì đóng phiên Gemini.

**Downlink:** message từ Gemini được xử lý như sau:
- audio → gửi binary xuống app, kèm `state: speaking` khi bắt đầu lượt trả lời
- transcription → JSON `transcript`
- `interrupted` → JSON `interrupted`
- `turn_complete` → `state: listening`
- `tool_call` → gửi `state: searching`, gọi `retriever.search`, rồi `send_tool_response`
- `go_away` hoặc phiên đóng → `error: session_expired` / `upstream_closed`

**Cấu hình phiên Live:**
- `response_modalities=["AUDIO"]`, giọng `GEMINI_VOICE`, ngôn ngữ tiếng Việt.
- Bật transcription cho cả hai chiều.
- `automatic_activity_detection` với `start_of_speech_sensitivity=LOW`.
- Bật **context window compression** (sliding window) để phiên không bị cắt ở giới hạn thời lượng.
- Có tool `search_culture_kb` với **`behavior=BLOCKING`**. Trên `gemini-3.8-live` mặc định là `NON_BLOCKING`, khi đó model có thể trả lời trước khi có kết quả tra cứu.
- Model: **`gemini-3.8-live`** (bản stable mới nhất), đặt qua `GEMINI_LIVE_MODEL`. Theo ghi chú migration của model này: không gửi `thinking_config`, `enable_affective_dialog`, `proactivity`; không đặt `language_code` (model tự nhận ngôn ngữ, system prompt yêu cầu nói tiếng Việt).
- SDK: `google-genai` 3.x. Khi kết nối đóng, `session.receive()` ném `APIError`; bridge coi đó là `upstream_closed`.

### 6.2 Xử lý lỗi

Nguyên tắc: bot không bao giờ bị treo im lặng.
- **Tra cứu lỗi hoặc quá 3 giây:** trả tool response rỗng kèm `note` (mục 3.2), phiên tiếp tục bình thường.
- **Gemini đóng kết nối hoặc gửi GoAway:** gửi `error`, đóng WebSocket của app. App hiện thông báo và nút "Thử lại" (mở phiên mới, không giữ ngữ cảnh cũ).
- **App ngắt kết nối:** huỷ cả hai task và đóng phiên Gemini ngay.

### 6.3 Log

Log JSON có cấu trúc cho mỗi phiên, gồm:
- `session_id`, thời điểm bắt đầu và kết thúc, lý do kết thúc.
- Mỗi tool call: `query`, danh sách `(id, score)` của top-k, độ trễ tra cứu (ms).
- Mỗi lượt: thời gian từ cuối lời người dùng (sự kiện transcription input cuối) tới chunk audio đầu tiên của bot.

## 7. Kiểm thử và đánh giá

### 7.1 Test tự động cho backend (pytest)

- **`retriever`:** Qdrant in-memory (`QdrantClient(":memory:")`) với embedder giả. Kiểm tra top-k, ngưỡng điểm, kết quả rỗng, timeout.
- **`indexer`:** đúng 5.191 point; quy tắc loại trùng (nhóm train–test giữ item test); chạy lần hai không embed lại.
- **`voice_bridge`:** Gemini session giả phát chuỗi message định sẵn, cùng một WebSocket app giả. Kiểm tra:
  - định tuyến audio, transcript, `interrupted`, `state`;
  - tool call dẫn tới tool response đúng;
  - lỗi hoặc timeout tra cứu thì trả `results: []`.
- **`main`:** sai token đóng với mã 4401; phiên thứ `MAX_SESSIONS + 1` nhận `busy` và mã 4429.

### 7.2 Test cho Android

- Unit test `VoiceSessionViewModel` với `VoiceSocket` giả: các chuyển trạng thái và xử lý `interrupted`/`error`.
- Unit test parse JSON của giao thức.
- **Checklist demo thủ công** trên điện thoại thật dùng khi bảo vệ:
  - loa ngoài và ngắt lời;
  - câu hỏi nối tiếp có đại từ;
  - câu hỏi lạc đề;
  - câu hỏi ngoài kho;
  - tắt mạng giữa chừng;
  - phiên dài khoảng 10 phút.

### 7.3 Đánh giá định lượng (cho báo cáo)

1. **Truy hồi:**
   - Chọn 100 QA trong kho, LLM diễn đạt lại câu hỏi, người làm duyệt tay. Đo **Recall@1 / Recall@5** (tỷ lệ tìm ra đúng id gốc).
   - Thêm 30 câu ngoài kho để hiệu chỉnh `SCORE_THRESHOLD` (cân bằng giữa trả về nhầm và bỏ sót).
   - Script đặt trong `backend/eval/`.
2. **Độ trễ:** thời gian tra cứu và thời gian tới chunk audio đầu tiên (p50/p95), lấy từ log của các phiên demo.
3. **Tuỳ chọn:** so sánh có/không RAG trên 100 câu diễn đạt lại (dạng text với Gemini), chấm bằng judge của VietCuE. Không dùng câu gốc, vì câu gốc đã nằm sẵn trong kho.

## 8. Repo và deploy

### 8.1 Cấu trúc repo

```
vn-culture-voicebot/
├── android/                  # project Android
├── backend/
│   ├── app/                  # config, prompts, retriever, voice_bridge, main, indexer
│   ├── data/                 # 3 file JSON VietCuE
│   ├── eval/                 # script đánh giá mục 7.3
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── deploy/ship.sh
├── docker-compose.yml        # production
├── docker-compose.dev.yml    # local: qdrant + indexer + backend, mở port 8000
├── .env.example
└── docs/
```

### 8.2 `docker-compose.yml` (production)

| Service | Cấu hình |
|---|---|
| `qdrant` | Image ghim phiên bản, volume `qdrant_data`, không mở port ra ngoài, giới hạn RAM khoảng 512 MB, có healthcheck |
| `indexer` | Dùng chung image với backend, chạy `python -m app.indexer`, `depends_on: qdrant (service_healthy)`, `restart: "no"` |
| `backend` | Chạy `uvicorn` ở cổng 8000 nội bộ, `depends_on: indexer (service_completed_successfully)`, healthcheck `/health`, `restart: unless-stopped` |
| `cloudflared` | `tunnel run` với `TUNNEL_TOKEN` từ `.env`, `restart: unless-stopped` |

### 8.3 Server và bí mật

- **EC2:** thông tin SSH nằm trong `E:\Do-an-2026\ec2-config\config.json`. Thư mục deploy là `/home/ubuntu/vn-culture-voicebot/`. Thêm 2 GB swap khi cài đặt máy.
- **`.env` trên server** (chmod 600): `GEMINI_API_KEY`, `APP_TOKEN`, `TUNNEL_TOKEN`, `GEMINI_LIVE_MODEL`, `GEMINI_VOICE`. Không bao giờ commit, repo chỉ chứa `.env.example`.
- **Cloudflare Zero Trust:** thêm public hostname `voicebot.sonktx.io.vn` → `http://backend:8000` (token của tunnel không tự cấu hình được route).

### 8.4 `deploy/ship.sh`

1. rsync `backend/`, `docker-compose.yml` lên server qua SSH.
2. `docker compose up -d --build`.
3. Chờ rồi kiểm tra `https://voicebot.sonktx.io.vn/health`.

## 9. Rủi ro chính

| Rủi ro | Giảm thiểu |
|---|---|
| Tiếng vọng khiến bot tự ngắt lời trên một số máy | Dùng đường âm thanh của cuộc gọi và VAD độ nhạy thấp (mục 4.2); thử sớm trên đúng điện thoại sẽ dùng để demo |
| API của Gemini Live thay đổi | Dùng model stable `gemini-3.8-live`; tên model đặt trong env; mọi lời gọi SDK Live gom trong `app/live.py` |
| Im lặng trong lúc tra cứu | Hiện chip "Đang tra cứu…"; timeout 3 giây |
| Mạng hội trường yếu khi bảo vệ | Chuẩn bị 4G dự phòng; quay sẵn video demo |
| Hết quota hoặc lộ endpoint | `APP_TOKEN` và giới hạn `MAX_SESSIONS` |
