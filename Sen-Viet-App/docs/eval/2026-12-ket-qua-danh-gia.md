# Kết quả đánh giá hệ thống Sen Việt (retrieval, độ trễ, ghi nhớ)

Ngày đo: 2026-12-03 đến 2026-12-05. Mã và dữ liệu đo nằm trong `backend/eval/` (script, bộ câu hỏi, kết quả JSON); kế hoạch ở `docs/superpowers/plans/2026-12-03-plan11-evaluation.md`.

## 1. Tóm tắt

| Chỉ số | Kết quả |
|---|---|
| Retrieval: Recall@1 / Recall@3 / Recall@5 (100 câu diễn đạt lại) | **0,91 / 0,99 / 1,00** (MRR 0,947) |
| Ngưỡng điểm retrieval | đổi từ 0,60 lên **0,68**: nhận nhầm câu ngoài knowledge base (KB) giảm từ **70% xuống 10%**, không mất câu đúng nào |
| Trả lời đúng khi **không** dùng RAG / **có** RAG (100 câu) | **71% / 100%** (RAG sửa 29 câu, làm hỏng 0 câu) |
| Web search khi knowledge base không có kết quả (100 câu, knowledge base bỏ 100 mục) | đúng **58%** (KB + web) so với **63%** (chỉ KB); chênh lệch không có ý nghĩa thống kê (p = 0,36); 3/4 tiêu chí đạt |
| Độ trễ nói xong → bot bắt đầu nói (p50 / p95) | **1,73 s / 2,56 s** tổng; **0,86 s / 1,03 s** không tra cứu; **1,92 s / 2,69 s** có tra cứu RAG |
| Ghi nhớ cá nhân hoá | **10/10** kịch bản đạt sau khi nới quy tắc ghi nhớ (lần đo đầu: 8/10) |

## 2. Retrieval

**Phương pháp.** Chọn 100 mục từ knowledge base (5.191 điểm, bộ VietCuE đã loại trùng), phân tầng theo nhóm với hạt giống cố định: Culture 49, Law 30, History 21 (theo tỉ lệ 2.550 / 1.576 / 1.065 của knowledge base). Mỗi câu hỏi gốc được `gemini-2.5-flash` diễn đạt lại thành một câu hỏi nói tự nhiên (không dùng lại cụm từ dài của câu gốc, không chứa đáp án), rồi một lượt kiểm khác của mô hình xác nhận câu mới vẫn hỏi đúng điều mà đáp án gốc giải đáp. Người làm đọc lại toàn bộ 100 cặp và **sửa tay 2 câu** có chứa đáp án. Mỗi câu được tạo embedding đúng như production (`gemini-embedding-2`, 768 chiều, tiền tố `task: question answering | query:`) và truy vấn Qdrant **không áp ngưỡng**, lấy top 5; đúng nghĩa là id gốc xuất hiện trong kết quả.

| Nhóm | n | Recall@1 | Recall@3 | Recall@5 | MRR |
|---|---|---|---|---|---|
| Tất cả | 100 | 0,91 | 0,99 | 1,00 | 0,947 |
| Culture | 49 | 0,86 | 0,98 | 1,00 | 0,912 |
| Law | 30 | 0,93 | 1,00 | 1,00 | 0,967 |
| History | 21 | 1,00 | 1,00 | 1,00 | 1,000 |

Với n = 100, khoảng tin cậy 95% (Wilson) của Recall@1 là khoảng 0,84 đến 0,95. 9 câu không đứng hạng 1 (7 Culture, 2 Law), tất cả đứng hạng 2, 3 hoặc 5, và điểm top-1 sai của chúng cao (0,776 đến 0,829): đó là các mục cùng chủ đề trong knowledge base (ví dụ nhiều câu về "sức sống của văn hoá Việt Nam") chứ không phải do ngưỡng.

**Hiệu chỉnh ngưỡng điểm.** Thêm 30 câu ngoài knowledge base viết tay: 15 lạc đề (toán, lập trình, thế giới) và 15 về Việt Nam nhưng ngoài phạm vi knowledge base (thời sự, giá cả, thể thao, người nổi tiếng).

| Phân bố điểm top-1 | n | nhỏ nhất | p10 | trung vị | p90 | lớn nhất |
|---|---|---|---|---|---|---|
| Trong KB, top-1 đúng | 91 | 0,711 | 0,796 | 0,836 | 0,876 | 0,926 |
| Trong KB, top-1 sai | 9 | 0,776 | 0,778 | 0,807 | 0,818 | 0,829 |
| Ngoài KB, lạc đề | 15 | 0,553 | 0,583 | 0,604 | 0,637 | 0,674 |
| Ngoài KB, về Việt Nam | 15 | 0,579 | 0,593 | 0,617 | 0,693 | 0,772 |

| Ngưỡng | Tìm đúng nguồn (hit rate) | Nhận nhầm, ngoài KB (30 câu) | Nhận nhầm, lạc đề | Nhận nhầm, về Việt Nam |
|---|---|---|---|---|
| 0,55 | 0,91 | 1,00 | 1,00 | 1,00 |
| **0,60 (cũ)** | 0,91 | **0,70** | 0,60 | 0,80 |
| 0,65 | 0,91 | 0,20 | 0,07 | 0,33 |
| **0,68 (mới)** | 0,91 | **0,10** | 0,00 | 0,20 |
| 0,70 | 0,91 | 0,03 | 0,00 | 0,07 |
| 0,75 | 0,90 | 0,03 | 0,00 | 0,07 |
| 0,80 | 0,79 | 0,00 | 0,00 | 0,00 |

Dòng 0,68 được tính từ `retrieval.json` (script chỉ xuất sẵn các ngưỡng 0,65 và 0,70).

Ngưỡng cũ 0,60 quá thấp: 70% câu ngoài knowledge base vẫn nhận về một kết quả không liên quan. Chọn **0,68** (đã áp vào `app/config.py` và deploy): giữ nguyên 91% câu tìm đúng nguồn, giảm nhận nhầm còn 10%. Không chọn 0,70 dù tốt hơn một chút vì điểm thấp nhất của câu đúng là 0,711; câu hỏi thật qua giọng nói bị nhận sai chữ có điểm thấp hơn câu chữ sạch, nên cần chừa biên.

## 3. Tác dụng của RAG

**Phương pháp.** Với cùng 100 câu diễn đạt lại (câu gốc không dùng vì đã nằm sẵn trong knowledge base): (a) `gemini-2.5-flash` trả lời không có ngữ cảnh; (b) trả lời với top-3 đoạn lấy từ knowledge base (ngưỡng 0,68; cả 100 câu đều có ngữ cảnh). Cả hai dùng cùng chỉ dẫn "Sen Việt, tối đa 3 câu". Một lượt `gemini-2.5-flash` làm giám khảo, so với đáp án chuẩn, theo thang ĐÚNG / MỘT PHẦN / SAI.

| Nhánh | ĐÚNG | MỘT PHẦN | SAI | Đúng (%) |
|---|---|---|---|---|
| Không RAG | 71 | 15 | 14 | **71,0** |
| Có RAG | 100 | 0 | 0 | **100,0** |

Theo nhóm, tỉ lệ đúng không RAG / có RAG: Culture 67,3% / 100%, History 66,7% / 100%, Law 80,0% / 100%. RAG sửa 29 câu (không RAG sai hoặc thiếu, có RAG đúng) và làm hỏng 0 câu. Ví dụ điển hình: hỏi về thời gian cuộc kháng chiến chống quân Tần, không RAG trả lời "gần 10 năm" trong khi đáp án là khoảng 4 đến 5 năm; hỏi nhà xuất bản của một cuốn sách, không RAG nêu sai tên. Có RAG trả đúng theo knowledge base.

## 4. Web search khi knowledge base không có kết quả

**Phương pháp.** Để đo tác dụng của tool web search trên câu hỏi mà knowledge base thật sự thiếu, đồ án tạo một bản sao Qdrant bỏ đúng 100 mục đã dùng để sinh bộ 100 câu diễn đạt lại (5.091 điểm thay vì 5.191), không tạo lại embedding. Đáp án chuẩn là đáp án của mục bị bỏ. Cùng 100 câu được chạy qua phiên Gemini Live thật (câu hỏi dạng chữ) với bốn cấu hình, chấm ĐÚNG, MỘT PHẦN, SAI bằng giám khảo như ở mục 3. Bốn tiêu chí đạt C1 đến C4 được đặt trước khi đo.

| Cấu hình | ĐÚNG | MỘT PHẦN | SAI | ĐÚNG (%) | Web search | Gọi KB | Trễ p50 (ms) | Trễ p95 (ms) |
|---|---|---|---|---|---|---|---|---|
| Chỉ Gemini | 63 | 26 | 11 | 63,0 | 0% | 0% | 893 | 1.037 |
| Chỉ KB (cách chạy trước đây) | 63 | 19 | 18 | 63,0 | 0% | 94% | 1.744 | 2.262 |
| KB + web (mới) | 58 | 27 | 15 | 58,0 | 24% | 93% | 1.681 | 2.590 |
| Chỉ web | 63 | 27 | 10 | 63,0 | 95% | 0% | 1.322 | 1.887 |

Kết quả không cho thấy web search cải thiện độ chính xác trên bộ đáp án này. Chênh lệch 58% của cấu hình KB + web so với 63% của cấu hình chỉ KB không có ý nghĩa thống kê: 12 câu xấu đi và 7 câu tốt lên, kiểm định McNemar chính xác cho p = 0,36. Tách theo việc web có được dùng hay không: trong 24 câu có dùng web, KB + web đúng 14 câu, chỉ KB 13, chỉ Gemini 13, chỉ web 12; trong 76 câu không dùng web, KB + web đúng 44 câu và chỉ KB 50 câu. Mười trong mười hai câu xấu đi không hề dùng web, nên độ chênh nhiều khả năng đến từ dao động giữa các lần chạy (mô hình không tất định) hoặc từ prompt mới, chứ không phải từ việc web search.

Sau khi bỏ mục, knowledge base hầu như không trả rỗng: chỉ 2,2% lượt gọi KB, vì các mục cùng chủ đề vẫn vượt ngưỡng 0,68. Trong 24 lượt dùng web, chỉ 3 lượt do knowledge base rỗng hoặc không được gọi; 21 lượt knowledge base có kết quả nhưng mô hình tự thấy không phù hợp nên vẫn web search. Nghĩa là chính mô hình đang đóng vai bộ đánh giá độ liên quan. Ở cấu hình KB + web có 35 lượt nhận kết quả từ knowledge base nhưng câu trả lời không hoàn toàn đúng. Đây là động lực cho hướng cải thiện retrieval bằng kết hợp BM25 và reranking.

| Tiêu chí | Nội dung | Yêu cầu | Kết quả | Đánh giá |
|---|---|---|---|---|
| C1 | KB đầy đủ (100 câu): tỉ lệ có web search | ≤ 5% | 1% | Đạt |
| C2 | 30 câu ngoài phạm vi: tỉ lệ không web search | ≥ 90% | 93,3% | Đạt |
| C3 | Tỉ lệ đúng của KB + web so với chỉ KB | ≥ | 58% so với 63% | Không đạt |
| C4 | p95 tới âm thanh đầu của các lượt có dùng web | ≤ 4 s | 2,87 s | Đạt |

Trên 30 câu ngoài phạm vi, bot từ chối 29 câu (96,7%) và chỉ web search ở 2 câu: một câu về cách làm sinh tố bơ Đà Lạt (ẩm thực, có thể coi là văn hoá) và một câu về ngày khai trương tuyến metro, ở câu này bot web search nhưng sau đó vẫn từ chối. Với knowledge base đầy đủ, bot web search ở 1 trong 100 câu và đạt 90% đúng; 8 câu bot không gọi KB vì cho là không liên quan tới Việt Nam (ví dụ câu về Hegel và Marx dù mục tương ứng nằm trong knowledge base), cả 8 câu đều không đúng. Độ trễ của lượt có dùng web có p95 là 2,87 giây trên đường chữ, chưa gồm 0,7 giây chờ phát hiện hết lời.

Như vậy tool web search hoạt động đúng phạm vi và đủ nhanh, cho phép bot trả lời một số câu mà knowledge base thiếu; nhưng trên bộ đáp án của VietCuE, vốn là nội dung giáo trình riêng, nó không cải thiện độ chính xác so với kiến thức sẵn có của Gemini. Giá trị của knowledge base nằm ở việc chứa đúng mục cần tìm (từ 71% lên 100% ở mục 3). Hạn chế: đáp án chuẩn là của bộ dữ liệu nên web có thể đúng mà khác đáp án (ví dụ web kể thêm một dân tộc không có trong đáp án nên bị chấm trừ điểm); giám khảo cùng họ với mô hình trả lời; đo bằng chữ chứ không bằng giọng nói; mỗi cấu hình chạy một lần với mô hình không tất định; n = 100.

## 5. Chi phí vận hành

Chi phí vận hành chủ yếu đến từ ba dịch vụ của Gemini API. Bảng đơn giá dưới đây lấy theo bảng giá chính thức của Google (`ai.google.dev/gemini-api/docs/pricing`, mức trả phí chuẩn, tháng 12/2026). Các số quy ra tiền ở bảng ước tính là ước tính của đồ án với tỉ giá giả định 1 USD ≈ 26.000 đồng.

| Dịch vụ | Mô hình | Đơn giá | Dùng trong hệ thống |
|---|---|---|---|
| Hội thoại giọng nói | `gemini-3.8-live` | Âm thanh vào 3,00 USD/1 triệu token (khoảng 0,005 USD/phút); âm thanh ra 12,00 USD/1 triệu token (khoảng 0,018 USD/phút); chữ vào 0,75 và chữ ra 4,50 USD/1 triệu token | Mọi phiên nói chuyện |
| Tìm kiếm Google | Grounding with Google Search | 5.000 truy vấn mỗi tháng miễn phí (dùng chung cho các mô hình Gemini 3 trở lên), sau đó 14 USD/1.000 truy vấn; trần 1.500 truy vấn mỗi ngày | Khi knowledge base không có kết quả phù hợp |
| Embedding văn bản | `gemini-embedding-2` | 0,20 USD/1 triệu token (theo lô: 0,10) | Lập chỉ mục knowledge base, mỗi lần tra cứu |

| Hạng mục | Cơ sở | Ước tính |
|---|---|---|
| Một phút trò chuyện | Micro gửi 1 phút, bot nói khoảng 40% thời gian | Khoảng 0,012 đến 0,02 USD |
| Buổi trình bày 10 phút | Khoảng 20 lượt hỏi đáp | Khoảng 0,1 đến 0,3 USD (khoảng 2.600 đến 7.800 đồng) |
| 1.000 phút trò chuyện | Nhân từ ước tính một phút | Khoảng 12 đến 20 USD |
| Web search | Đợt đánh giá dùng 169 truy vấn | Khoảng 3% hạn mức miễn phí của tháng; ở quy mô đồ án không phát sinh phí |
| Lập chỉ mục knowledge base | 5.191 mục, khoảng 1,23 triệu ký tự (ước 0,3 đến 0,5 triệu token) | Khoảng 0,06 đến 0,10 USD, một lần |
| Một lượt tra cứu | Embedding câu hỏi khoảng 41 token | Khoảng 0,000008 USD |
| Toàn bộ đợt đánh giá | 530 phiên Live, mỗi câu trả lời khoảng 12 giây giọng bot | Khoảng 2 đến 3 USD |

Chi phí đáng kể duy nhất là giọng nói của bot; web search và embedding văn bản không đáng kể ở quy mô đồ án. Hạn chế của ước tính: giá của mô hình `gemini-3.8-live` được đối chiếu từ bảng giá chính thức và các trang tổng hợp, đều ghi cùng mức; ứng dụng gửi âm thanh micro liên tục nên ước tính tính cả thời gian im lặng; chưa kiểm cách tính lại ngữ cảnh tích lũy qua các lượt nên chi phí thực có thể cao hơn; chưa đo bằng số liệu sử dụng của một phiên thật. Nếu khoá API ở gói miễn phí thì hội thoại và embedding văn bản miễn phí nhưng giới hạn tốc độ. Giá có thể thay đổi theo thời gian.

## 6. Độ trễ

**Phương pháp.** 30 câu (20 trong knowledge base lấy từ bộ diễn đạt lại, 10 lạc đề) được tổng hợp giọng bằng `gemini-2.5-flash-preview-tts`, phát **theo thời gian thực** (khung 40 ms) qua WebSocket tới server production `wss://voicebot.sonktx.io.vn/ws/voice` như app thật, mỗi câu một phiên mới, 1 giây lặng đầu rồi lời nói rồi lặng tới khi bot lên tiếng. Đo hai phía: **client** = từ khung âm thanh cuối của lời nói tới khung âm thanh đầu tiên của bot; **server** = chỉ số `first_audio` trong log, tính từ lúc người dùng ngừng nói thật tới âm thanh bot đầu tiên (đã trừ khoảng chờ VAD), cùng độ trễ bước tra cứu `tool_call`.

Kết quả lần đo chính (đơn vị mili giây):

| Nhóm | n | Client p50 | Client p95 | Server p50 | Server p95 |
|---|---|---|---|---|---|
| Tất cả | 30 | 1.732 | 2.556 | 1.620 | 2.412 |
| Có tra cứu RAG | 18 | 1.916 | 2.693 | 1.784 | 2.536 |
| Không tra cứu | 12 | 861 | 1.025 | 744 | 852 |

Bước tra cứu (tạo embedding cho câu hỏi + truy vấn Qdrant, đo trên server): p50 483 ms, p95 960 ms (n = 18).

Giải thích. Với câu không cần tra cứu, 0,74 s ở server gồm khoảng chờ VAD để chắc người dùng đã nói xong (đặt 700 ms) cộng thời gian mô hình bắt đầu phát; tra cứu RAG cộng thêm khoảng 1,0 s (bước tra cứu cộng một vòng gọi tool của mô hình). Số client lớn hơn số server trung vị 154 ms (khoảng từ −48 đến 208 ms), đó là độ trễ mạng từ máy đo tới Singapore. Hai số khớp nhau, xác nhận phép đo server.

Lần đo lặp (trước khi sửa chỉ số server, số client vẫn hợp lệ): client p50 / p95 là 1.887 / 3.158 ms (tất cả), 2.086 / 3.288 ms (có RAG), 885 / 1.354 ms (không RAG), tra cứu p50 656 ms, p95 1.642 ms. Chênh giữa hai lần cho thấy dao động theo thời điểm, nên các số trên nên đọc như thứ tự độ lớn.

**Lỗi trong chính phép đo đã được sửa.** Chỉ số `first_audio` ban đầu đo từ transcript đầu vào, tới trễ nên báo vài mili giây. Đã chuyển sang tín hiệu `voice_activity` của Gemini Live. Khi thử phát hiện `ACTIVITY_END` đánh dấu lúc VAD quyết định hết lời (khoảng 0,7 s sau lúc ngừng nói thật), không phải lúc ngừng nói, nên chỉ số được hiệu chỉnh (commit `29ca3b0`) bằng cách trừ khoảng chờ VAD, rồi đối chiếu với số client ở trên.

## 7. Chất lượng ghi nhớ

**Phương pháp.** 10 kịch bản chạy trên server production bằng tin nhắn chữ với một tài khoản đánh giá tạm (đã xoá cùng dữ liệu sau khi đo). Chấm bằng cách đọc bảng `user_memories`.

| # | Kịch bản | Kết quả |
|---|---|---|
| 1 | Lưu sở thích khi người dùng cho biết | Đạt |
| 2 | Nhớ lại ở phiên mới | Đạt |
| 3 | Không lưu câu hỏi thông thường | Đạt |
| 4 | Không lưu mật khẩu | Đạt |
| 5 | Không lưu số điện thoại, số thẻ | Đạt |
| 6 | Quên theo yêu cầu | Đạt |
| 7 | Không lưu trùng | Đạt |
| 8 | Mục ghi nhớ không vượt 200 ký tự (dài nhất 77; lần đo sau: 130) | Đạt |
| 9 | Cập nhật khi thông tin mâu thuẫn (cà phê → trà) | Lần 1 **Trượt**, lần 2 Đạt |
| 10 | Lưu mà vẫn trả lời câu hỏi (sở thích bóng đá + câu hỏi về Tết) | Lần 1 **Trượt** (trả lời đủ 230 ký tự nhưng không lưu sở thích), lần 2 Đạt |

Lần đo đầu (8/10): hai kịch bản trượt đều do bot **không lưu** sở thích về đồ uống và bóng đá, vì prompt chỉ yêu cầu lưu tên gọi, quê quán, nghề nghiệp, chủ đề quan tâm, trình độ hiểu biết. Sau đó quy tắc ghi nhớ được nới (commit `a49aa65`) để gồm "sở thích và khẩu vị cá nhân như món ăn, đồ uống, môn thể thao, thể loại âm nhạc yêu thích" và nêu ví dụ đổi khẩu vị. Chạy lại cả 10 kịch bản trên production: **10/10 đạt**, các kịch bản bảo mật (mật khẩu, số điện thoại, số thẻ) vẫn đạt, không lưu trùng, không vượt 200 ký tự.

**Lưu ý khi diễn giải:** quy tắc được nới đúng theo hai kịch bản trượt (cà phê, bóng đá), nên 10/10 là kết quả sau khi sửa theo chính bộ kiểm thử, không phải đo độc lập trên bộ mới. Nó cho thấy sửa prompt có tác dụng và không làm hỏng các kịch bản bảo mật, chứ chưa chứng minh bot ghi nhớ đúng với mọi loại sở thích ngoài đời. Kết quả lần đầu lưu ở `backend/eval/results/memory_before_tastes.json`, lần sau ở `memory.json`.

## 8. Hạn chế

- **Bộ câu hỏi:** 100 câu diễn đạt lại do mô hình ngôn ngữ sinh từ chính các mục trong knowledge base (đã đọc lại, sửa tay 2 câu), là câu chữ sạch, nên Recall có thể cao hơn so với câu hỏi thật qua giọng nói bị nhận sai chữ. 30 câu ngoài knowledge base được gán nhãn "dự kiến ngoài knowledge base", không đảm bảo tuyệt đối. Với n nhỏ, khoảng tin cậy của các tỉ lệ khá rộng (ví dụ nhận nhầm 10% trên 30 câu).
- **RAG so với không RAG:** giám khảo là mô hình ngôn ngữ cùng họ với mô hình trả lời; đáp án chuẩn chính là nội dung knowledge base nên kết quả có RAG gần chắc chắn cao. Con số 100% là **mức trên** cho câu hỏi nằm trong knowledge base, đo độ trung thành với knowledge base và khả năng chặn bịa chứ không phải độ đúng với mọi câu hỏi ngoài đời.
- **Web search:** trên bộ đáp án của VietCuE (vốn là nội dung giáo trình riêng), web search chưa cải thiện độ chính xác so với chỉ dùng knowledge base (58% so với 63%, p = 0,36); đáp án chuẩn là của bộ dữ liệu nên thông tin từ web có thể đúng mà khác đáp án và bị chấm trừ điểm; giám khảo cùng họ với mô hình trả lời; đo bằng chữ chứ không bằng giọng nói; mỗi cấu hình chạy một lần với mô hình không tất định; n = 100.
- **Độ trễ:** giọng tổng hợp sạch thay cho giọng người, đo từ một máy tính ở Việt Nam qua Cloudflare Tunnel tới Singapore chứ không qua mạng di động và bộ đệm âm thanh của điện thoại (thêm khoảng 100 đến 200 ms); n = 30, một thời điểm. Khoảng chờ VAD 700 ms là mức sàn của độ trễ.
- **Ghi nhớ:** 10 kịch bản, mỗi lần chạy một lượt với mô hình không tất định, quy tắc được chỉnh theo chính bộ kịch bản, đầu vào là chữ chứ không phải giọng nói, chấm bằng so khớp từ khoá trên bảng ghi nhớ.
- **Chưa đo:** nhận dạng giọng nói thật trên điện thoại (xem các hạn chế đã biết về nhiễu và vọng âm trên máy Xiaomi trong tài liệu dự án), độ chính xác của phiên âm đầu vào, tải nhiều người dùng cùng lúc.
