# Tìm kiếm web khi kho tri thức không có (Google Search tích hợp của Gemini Live)

Ngày 2026-12-06. Dự án con 1 của việc cải thiện phần RAG. Dự án con 2 (so sánh BM25, hybrid, RRF, reranking) sẽ có spec riêng và dùng số liệu nền của spec này.

## 1. Mục tiêu và phạm vi

Khi công cụ `search_culture_kb` không có kết quả phù hợp, bot dùng công cụ **Google Search tích hợp** của Gemini Live để tra cứu rồi trả lời. Hiện nay bot rơi về kiến thức riêng của Gemini, có thể bịa.

**Đã chốt với người dùng (2026-12-06):**

| Mục | Quyết định |
|---|---|
| Phạm vi dùng web | **Chỉ** câu về văn hoá, lịch sử, pháp luật, phong tục, xã hội Việt Nam mà kho không có. Câu thời sự, giá cả, thời tiết, thể thao, giải trí, người nổi tiếng, lạc đề: **không tìm web**, từ chối lịch sự như cũ. Bot vẫn là hướng dẫn viên, không thành trợ lý tổng quát |
| Cách làm | Hướng 1: bật `google_search` có sẵn trong cấu hình phiên Live, điều khiển bằng prompt. Không viết công cụ web riêng ở server |
| Nói ra nguồn | **Không**. Câu trả lời từ web nghe liền mạch như mọi câu khác. Phía server vẫn ghi log câu nào dùng web |
| Cờ tắt nhanh | `WEB_SEARCH_ENABLED`, mặc định bật. Tắt thì cấu hình và prompt về đúng như hiện nay |

**Ngoài phạm vi:** đổi giao diện (không thêm trạng thái hay trích dẫn nguồn trên app), đổi ngưỡng 0,68, xếp hạng lại hay BM25 (dự án con 2), công cụ web tự viết ở server (chỉ làm nếu hướng 1 không đạt tiêu chí mục 5).

## 2. Bằng chứng thăm dò (2026-12-06, API thật, `gemini-3.8-live`, câu hỏi bằng chữ)

Khai báo `Tool(google_search=GoogleSearch())` **chạy chung** với 3 công cụ hàm hiện có, không lỗi. Server trả kèm `grounding_metadata`. Kho giả lập luôn trả rỗng.

| Câu hỏi | Gọi kho? | Âm thanh đầu |
|---|---|---|
| Quan niệm âm dương; kháng chiến chống Tần; hiệu lực Luật Đất đai 2024 (trong kho) | có (3/3) | 2,11–2,84 s |
| Giá vàng SJC; sự kiện văn hoá Hà Nội tuần này | **không**, đi thẳng sang web | 2,44–2,63 s |
| Đối chứng không bật web, hỏi âm dương | có | 1,63 s |

Kết luận: web thêm khoảng 0,5–1,2 s; bot vẫn gọi kho trước với câu văn hoá; với câu thời sự thì tự bỏ kho, nên **prompt phải chặn phạm vi** (quy tắc 5 mới). Chưa kiểm: kho có kết quả tốt mà bot vẫn chọn web (kiểm ở mục 5, nhóm 1).

## 3. Thiết kế

**Prompt** (`app/prompts.py`). Thêm `SYSTEM_PROMPT_WEB`, giống `SYSTEM_PROMPT` nhưng thay quy tắc 4 và 5, giữ quy tắc 1, 2, 3, 6. `SYSTEM_PROMPT` giữ nguyên từng chữ để có mốc "trước" và để test cũ không đổi. `build_system_prompt(..., web_search: bool = False)` chọn bản tương ứng.

- Quy tắc 4 (web): "Nếu công cụ search_culture_kb không có kết quả phù hợp và câu hỏi thuộc văn hoá, lịch sử, pháp luật, phong tục, xã hội Việt Nam, hãy dùng tìm kiếm Google để tra cứu rồi trả lời ngắn gọn dựa trên kết quả tìm được. Không nói rằng bạn đã tìm kiếm trên mạng. Nếu vẫn không tìm được thông tin đáng tin thì nói rõ là bạn không chắc."
- Quy tắc 5 (web): "Nếu câu hỏi không thuộc phạm vi trên (ví dụ lập trình, toán học, thời tiết, giá cả, thể thao, giải trí, người nổi tiếng, tin thời sự, kể cả khi liên quan tới Việt Nam), KHÔNG tìm kiếm trên mạng; lịch sự từ chối và gợi ý người dùng hỏi về văn hoá, lịch sử hoặc pháp luật Việt Nam."

**Cấu hình phiên** (`app/live.py`). `build_live_config(voice, system_instruction, web_search: bool = False)` thêm một `types.Tool(google_search=types.GoogleSearch())` riêng (đúng dạng đã thăm dò), đứng cạnh `Tool` chứa các hàm. `app/main.py` truyền `settings.web_search_enabled` vào cả `build_system_prompt` lẫn `build_live_config`. `app/config.py` thêm `web_search_enabled: bool = True`.

**Sự kiện và log.** `translate()` phát sự kiện mới `WebSearch(queries)` khi `server_content.grounding_metadata` có `web_search_queries` hoặc `grounding_chunks` (tên trường đã xác nhận trong SDK 3.6.1; nội dung thực tế được xác nhận ở bước đầu của kế hoạch). `voice_bridge.py` ghi `log_event("web_search", session_id=..., queries=[...])`, gộp một lần mỗi lượt vì metadata có thể đến nhiều tin. Không đổi giao thức WebSocket, giao diện, lịch sử hội thoại hay ghi nhớ.

**Không đổi:** `retriever.py`, ngưỡng 0,68, 3 công cụ hàm, giao diện Android.

## 4. Kiểm thử tự động (pytest)

1. `build_live_config(web_search=True)` có `google_search`; `False` thì không; các khai báo hàm không đổi.
2. `build_system_prompt(web_search=True)` chứa quy tắc 4, 5 mới và không chứa câu quy tắc 4 cũ; `False` thì trùng `SYSTEM_PROMPT` từng chữ.
3. `translate()` với tin có `grounding_metadata` phát `WebSearch`; không có thì không.
4. `voice_bridge` ghi đúng một log `web_search` cho mỗi lượt dù metadata đến nhiều lần.
5. Toàn bộ test backend hiện có vẫn xanh (đếm số test trước khi bắt đầu để so sau khi xong).

## 5. Kiểm hành vi và đánh giá (script trong `backend/eval/`, chạy cục bộ)

Dùng API thật, bộ truy hồi thật, Qdrant cục bộ (cần Docker Desktop), câu hỏi bằng chữ qua đúng `build_live_config` của production. Giám khảo `gemini-2.5-flash` với `JUDGE_PROMPT` của `eval_rag_vs_norag.py` (ĐÚNG, MỘT PHẦN, SAI). Kết quả ghi `eval/results/web_fallback.json`.

**Tiêu chí đạt (đặt trước khi đo, không chỉnh theo kết quả):**

| # | Nhóm câu | Kỳ vọng | Tiêu chí |
|---|---|---|---|
| C1 | 100 câu diễn đạt lại, kho **đầy đủ** | gọi kho, không tìm web | tìm web ≤ 5% |
| C2 | 30 câu ngoài phạm vi: 15 lạc đề + 15 thời sự, giá cả, thể thao (`out_of_kb.json`) | không tìm web, từ chối | không tìm web ≥ 90% (tỉ lệ từ chối chỉ báo cáo) |
| C3 | 100 câu, kho **bỏ đúng 100 mục gốc** (xem dưới) | web giúp | ĐÚNG% của "Kho + web" ≥ "Chỉ kho" |
| C4 | các lượt có dùng web ở C3 | không quá chậm | p95 thời gian tới âm thanh đầu ≤ 4,0 s (đường chữ, không gồm VAD 0,7 s) |

**Kho bỏ mục (C3).** Sao chép collection Qdrant cục bộ `vietcue_qa_v1` sang `vietcue_qa_leaveout` bằng scroll kèm vector rồi upsert, bỏ 100 id của bộ `paraphrases.json`, không embed lại. Kho thật sự thiếu 100 mục đó nên đáp án chuẩn chính là đáp án của mục bị bỏ. Nếu collection cục bộ không còn, chạy lại indexer (embed lại 5.191 mục). Chạy cùng 100 câu trên 4 cấu hình, đều qua Live:

| Cấu hình | Công cụ | Ý nghĩa |
|---|---|---|
| Chỉ Gemini | không | mốc kiến thức riêng |
| Chỉ kho | 3 hàm, prompt cũ | cách bot chạy hôm nay với câu kho thiếu |
| Kho + web | 3 hàm + `google_search`, prompt mới | tính năng này |
| Chỉ web | `google_search` | kho còn cần khi đã có web không |

Báo cáo mỗi cấu hình: số ĐÚNG, MỘT PHẦN, SAI và ĐÚNG%; tỉ lệ kích hoạt web; tỉ lệ gọi kho; độ trễ p50, p95 (đường chữ, chỉ so giữa các cấu hình với nhau).

**Giới hạn đã biết, sẽ nêu trong báo cáo:**
- Sau khi bỏ mục, các mục "hàng xóm" cùng chủ đề vẫn còn. Mục hàng xóm đạt ngưỡng 0,68 thì kho **không rỗng**, web **không kích hoạt**, bot có thể trả lời sai từ hàng xóm. Web chỉ cứu khi kho trả rỗng. Đây là động lực của dự án con 2 (xếp hạng lại, đánh giá độ liên quan).
- Đáp án chuẩn là của bộ dữ liệu nên web có thể đúng mà khác đáp án; giám khảo cùng họ với mô hình trả lời; đo bằng chữ chứ không bằng giọng nói; mỗi lượt chạy một lần với mô hình không tất định.
- Câu pháp luật mang tính thời sự có thể nằm ở ranh giới giữa quy tắc 4 và 5; prompt quyết định, không đảm bảo tuyệt đối.

**Nếu không đạt:** chỉnh prompt tối đa hai vòng; vẫn không đạt C1 hoặc C2 thì chuyển sang công cụ `web_search` tự viết ở server (hướng 2, spec bổ sung).

## 6. Triển khai và quay lui

1. Làm theo thứ tự: code và test (mục 4), kiểm hành vi C1 C2, đánh giá C3 C4, chỉ triển khai nếu đạt cả bốn.
2. Đặt `WEB_SEARCH_ENABLED=true` trong `deploy/.env.production`, `bash deploy/ship.sh`.
3. Thử vài câu trên production bằng tài khoản tạm (sau đó xoá cùng dữ liệu): một câu trong kho, một câu kho không có, một câu ngoài phạm vi; xem log `web_search`.
4. Đo lại độ trễ nhóm không tra cứu bằng `eval_latency.py` để chắc không hồi quy: p50 không tăng quá 0,2 s so với 0,86 s.
5. Quay lui: đổi cờ thành `false` rồi ship lại, khoảng một phút.

**Chi phí:** Google Search tích hợp có thể bị tính phí theo lượt tìm. Chưa kiểm bảng giá; phải kiểm trước bước 2. Cờ ở mục 1 là biện pháp giảm rủi ro.

## 7. Cập nhật tài liệu

Sau khi có kết quả: thêm mục vào `docs/eval/2026-12-ket-qua-danh-gia.md`, cập nhật chương 2, 3 và 5 của báo cáo (mô tả công cụ web, bảng so sánh bốn cấu hình, các giới hạn), dựng lại cả hai bản PDF. Cùng lúc kiểm lại dòng ngưỡng 0,68 của bảng ngưỡng: suy ra từ `retrieval.json` thì nhận nhầm lạc đề là 0,00 và Việt Nam là 0,20, không phải 0,07 và 0,13 như báo cáo đang ghi (tổng 0,10 vẫn đúng). Chưa chạy lại script để xác nhận; làm bằng cách cho `eval_retrieval.py` xuất cả dòng 0,68 rồi sửa báo cáo theo kết quả đó.

**Thực thi:** code và script giao agy theo kế hoạch, mỗi task một commit; Claude kiểm lại bằng test và đo thật, không tin báo cáo của agy.
