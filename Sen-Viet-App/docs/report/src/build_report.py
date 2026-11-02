"""Dựng báo cáo đồ án (PDF). Chạy: python build_report.py <thư mục figs> <thư mục diagrams> <tệp ra>."""
import sys
from pathlib import Path

from pdfkit import *  # noqa: F401,F403

FIGS, DIAG, OUTFILE = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
DOT = "." * 38


def build() -> None:
    doc = ReportDoc(OUTFILE, title="Sen Việt: trợ lý giọng nói hỏi đáp văn hoá, lịch sử, pháp luật Việt Nam",
                    author="", subject="Báo cáo đồ án tốt nghiệp", keywords="speech-to-speech, RAG, Gemini Live, Android")
    s: list = []

    # ------------------------------------------------------------------ BÌA
    cover_c = ParagraphStyle("cv_c", parent=S["bodyl"], alignment=TA_CENTER)
    s += [
        Paragraph("TRƯỜNG " + "." * 40, ParagraphStyle("cv1", parent=cover_c, fontName="TNR-B", fontSize=14, leading=19, textColor=TEXT)),
        Paragraph("KHOA " + "." * 40, ParagraphStyle("cv2", parent=cover_c, fontName="TNR-B", fontSize=14, leading=19, textColor=TEXT)),
        Spacer(1, 0.7 * cm),
        Paragraph("BÁO CÁO ĐỒ ÁN TỐT NGHIỆP", ParagraphStyle("cv3", parent=cover_c, fontName="TNR-B", fontSize=16, leading=22, textColor=MUTED)),
        Spacer(1, 0.9 * cm),
        Paragraph("SEN VIỆT", ParagraphStyle("cv4", parent=cover_c, fontName="TNR-B", fontSize=34, leading=40, textColor=GREEN)),
        Spacer(1, 0.25 * cm),
        Paragraph("TRỢ LÝ GIỌNG NÓI HỎI ĐÁP VỀ VĂN HOÁ, LỊCH SỬ VÀ PHÁP LUẬT VIỆT NAM<br/>SỬ DỤNG GEMINI LIVE VÀ RAG (RETRIEVAL-AUGMENTED GENERATION)",
                  ParagraphStyle("cv5", parent=cover_c, fontName="TNR-B", fontSize=15, leading=21, textColor=TEXT)),
        Spacer(1, 0.7 * cm),
    ]
    img = Image(str(FIGS / "cover_mascot.png"), width=5.3 * cm, height=5.3 * cm * 1097 / 675)
    img.hAlign = "CENTER"
    s += [img, Spacer(1, 0.9 * cm)]
    info = ParagraphStyle("cvi", parent=S["bodyl"], fontSize=13, leading=22, textColor=TEXT)
    rows = [
        ["Sinh viên thực hiện", ": " + "." * 42],
        ["Mã số sinh viên", ": " + "." * 42],
        ["Lớp", ": " + "." * 42],
        ["Giảng viên hướng dẫn", ": " + "." * 42],
        ["Niên khoá", ": " + "." * 42],
    ]
    t = Table([[Paragraph(a, ParagraphStyle("cva", parent=info, fontName="TNR-B")), Paragraph(b, info)] for a, b in rows],
              colWidths=[5.6 * cm, 9.6 * cm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    s += [t, Spacer(1, 1.1 * cm),
          Paragraph("......, tháng 12 năm 2026", ParagraphStyle("cvd", parent=cover_c, fontName="TNR-I", fontSize=13, textColor=MUTED)),
          NextPageTemplate("main"), PageBreak()]

    # ------------------------------------------------------------ LỜI CẢM ƠN
    s += [FRONT("LỜI CẢM ƠN"),
          P("Em xin bày tỏ lòng biết ơn sâu sắc tới " + "." * 28 + ", giảng viên hướng dẫn, đã định hướng đề tài, góp ý về cách "
            "đặt vấn đề và cách đánh giá, và theo sát em trong suốt quá trình thực hiện đồ án."),
          P("Em xin cảm ơn các thầy cô Khoa " + "." * 20 + ", Trường " + "." * 24 + " đã truyền đạt cho em nền tảng kiến thức để có thể "
            "hoàn thành đồ án này. Em cũng xin cảm ơn nhóm tác giả bộ dữ liệu VietCuE đã công bố bộ câu hỏi đáp về văn hoá, lịch sử và "
            "pháp luật Việt Nam, là nguồn tri thức cho hệ thống của đồ án."),
          P("Cuối cùng, em xin cảm ơn gia đình và bạn bè đã động viên, và đã dành thời gian dùng thử ứng dụng, góp ý để em hoàn thiện sản phẩm."),
          Spacer(1, 0.6 * cm),
          SIGN("Em xin chân thành cảm ơn!"),
          PageBreak()]

    # ----------------------------------------------------------------- TÓM TẮT
    s += [FRONT("TÓM TẮT"),
          P("Đồ án xây dựng <b>Sen Việt</b>, một ứng dụng Android cho phép người dùng hỏi đáp bằng giọng nói theo thời gian thực "
            "(speech-to-speech) về văn hoá, lịch sử và pháp luật Việt Nam. Ứng dụng kết nối qua một máy chủ trung gian tới mô hình "
            "<i>Gemini Live</i>; khi gặp câu hỏi về Việt Nam, mô hình gọi một tool tra cứu trên knowledge base (KB) gồm 5.191 cặp hỏi đáp của bộ dữ liệu "
            "VietCuE (Retrieval-Augmented Generation, RAG) rồi diễn đạt lại câu trả lời bằng giọng nói. Hệ thống có tài khoản (email với mã OTP, "
            "Google), lịch sử hội thoại, ghi nhớ cá nhân, xưng hô theo năm sinh và giới tính, và một nhân vật hoạt hình phản ánh trạng thái "
            "của hội thoại."),
          P("Hệ thống được triển khai thực tế trên một máy chủ đám mây và được đánh giá bằng số liệu đo trên chính hệ thống đang chạy. "
            "Retrieval đạt Recall@1 = 0,91 và Recall@5 = 1,00 trên 100 câu hỏi diễn đạt lại. Việc đặt ngưỡng điểm 0,68 theo thực nghiệm làm "
            "tỉ lệ nhận nhầm câu ngoài knowledge base giảm từ 70% xuống 10% mà không mất câu đúng nào. Có RAG, tỉ lệ trả lời đúng là 100% so với 71% khi "
            "không có RAG. Độ trễ từ lúc người dùng nói xong đến lúc bot cất tiếng có trung vị 1,73 giây (0,86 giây khi không tra cứu, "
            "1,92 giây khi có tra cứu). Ghi nhớ đạt 10/10 kịch bản kiểm tra. Hệ thống có thêm tool Google Search dùng khi knowledge base không có kết quả, được đánh giá ở mục 5.9."),
          P("<b>Từ khoá:</b> hội thoại giọng nói, speech-to-speech, Retrieval-Augmented Generation (RAG), Gemini Live, văn hoá Việt Nam, Android.", "note"),
          Spacer(1, 0.3 * cm),
          FRONT("ABSTRACT"),
          P("<i>This project presents Sen Viet, an Android voice assistant that answers questions about Vietnamese culture, history and law "
            "in real time. A backend proxy connects the app to Gemini Live; for Vietnam-related questions the model calls a retrieval tool over "
            "5,191 question-answer pairs from the VietCuE dataset (RAG). The system adds accounts, conversation history, personal memory, "
            "age- and gender-aware Vietnamese forms of address, and an animated character. Measured on the deployed system, retrieval reaches "
            "Recall@1 of 0.91 and Recall@5 of 1.00; tuning the score threshold to 0.68 cuts false acceptance of out-of-scope questions from "
            "70% to 10%; answers are correct for 100% of questions with RAG versus 71% without; and the median delay from the end of the user's "
            "speech to the first audio of the bot is 1.73 s. The system also has a Google Search tool used when the knowledge base has no result, evaluated in Section 5.9.</i>", "body"),
          PageBreak()]

    # ------------------------------------------------------------------ MỤC LỤC
    s += [FRONT("MỤC LỤC"), toc("toc1", 2, "TOCEntry"), Spacer(1, 0.2 * cm)]
    s += [FRONT("DANH MỤC HÌNH"), toc("tocf", 1, "TOCFigure"), Spacer(1, 0.1 * cm),
          FRONT("DANH MỤC BẢNG"), toc("tocf", 1, "TOCTable")]

    # =============================================================== CHƯƠNG 1
    s += H1("CHƯƠNG 1. MỞ ĐẦU", hard=True)
    s += [H2("1.1. Đặt vấn đề"),
          P("Việc tìm hiểu văn hoá, lịch sử và pháp luật Việt Nam thường đòi hỏi người dùng tự đọc nhiều nguồn tài liệu. Trợ lý giọng nói cho phép "
            "hỏi và nghe trả lời ngay như một cuộc trò chuyện, thuận tiện hơn khi đang di chuyển hoặc với người không quen gõ phím. "
            "Tuy nhiên, các mô hình ngôn ngữ lớn trả lời tự do dễ bịa chi tiết, đặc biệt với kiến thức riêng của một quốc gia: "
            "trong thử nghiệm của đồ án, khi không có tri thức bổ trợ, mô hình trả lời sai hoặc thiếu ở 29 trên 100 câu hỏi nằm trong knowledge base (KB)."),
          P("Hai yêu cầu đặt ra: (1) cuộc hội thoại phải tự nhiên và có độ trễ thấp, cho phép ngắt lời như nói chuyện thật; (2) câu trả lời phải "
            "bám vào nguồn tri thức đáng tin cậy. Đồ án giải quyết cả hai bằng cách kết hợp mô hình hội thoại âm thanh thời gian thực "
            "với RAG (Retrieval-Augmented Generation) trên một knowledge base hỏi đáp đã được chuẩn hoá."),
          H2("1.2. Mục tiêu"),
          bullets([
              "Xây dựng ứng dụng Android hỏi đáp bằng giọng nói theo thời gian thực, dùng loa ngoài, ngắt lời được, có hiển thị lời hội thoại.",
              "Tích hợp retrieval trên knowledge base gồm 5.191 cặp hỏi đáp VietCuE; câu hỏi ngoài knowledge base vẫn được trả lời nhưng chỉ trong chủ đề Việt Nam, câu lạc đề bị từ chối lịch sự.",
              "Cá nhân hoá: tài khoản, lịch sử hội thoại, ghi nhớ thông tin lâu dài về người dùng, xưng hô đúng tuổi và giới tính.",
              "Phân tích, thiết kế hệ thống bằng UML; triển khai hệ thống chạy thật và đánh giá định lượng chất lượng retrieval, tác dụng của RAG, độ trễ và chất lượng ghi nhớ.",
          ]),
          H2("1.3. Phạm vi"),
          P("Đồ án tập trung vào tiếng Việt trên nền tảng Android. Phạm vi gồm hội thoại giọng nói thời gian thực với Gemini Live, hỏi đáp về văn hoá, lịch sử "
            "và pháp luật Việt Nam dựa trên knowledge base, web search bổ trợ, tài khoản người dùng, xưng hô và ghi nhớ giữa các phiên, cùng việc triển khai và đánh giá hệ thống."),
          H2("1.4. Bố cục báo cáo"),
          P("Chương 2 trình bày cơ sở lý thuyết. Chương 3 giới thiệu hệ thống, công nghệ và phân tích yêu cầu bằng UML (use case). Chương 4 trình bày thiết kế hệ thống: "
            "kiến trúc, cơ sở dữ liệu, biểu đồ lớp, hoạt động, tuần tự, trạng thái, triển khai, API và bảo mật. Chương 5 trình bày kết quả xây dựng và đánh giá. "
            "Chương 6 kết luận và nêu hướng phát triển.")]

    # =============================================================== CHƯƠNG 2
    s += H1("CHƯƠNG 2. CƠ SỞ LÝ THUYẾT")
    s += [H2("2.1. Hội thoại giọng nói thời gian thực"),
          P("Cách làm truyền thống nối ba khâu: nhận dạng giọng nói (ASR), mô hình ngôn ngữ, rồi tổng hợp giọng nói (TTS). Mỗi khâu cộng thêm độ trễ và "
            "làm mất sắc thái giọng. Các mô hình âm thanh gốc (native audio) nhận và sinh âm thanh trực tiếp. <b>Gemini Live API</b> cung cấp "
            "kênh WebSocket hai chiều: máy khách gửi âm thanh liên tục, mô hình gửi lại âm thanh trả lời, kèm các sự kiện như phiên âm lời "
            "người nói, hết lượt, bị ngắt lời và yêu cầu gọi hàm (function calling)."),
          P("Ba khái niệm quan trọng với đồ án: <b>phát hiện hoạt động giọng nói (VAD)</b> quyết định khi nào người dùng bắt đầu và ngừng nói; "
            "<b>ngắt lời (barge-in)</b> cho phép người dùng nói chen khi bot đang nói, lúc đó mô hình báo <i>interrupted</i> và ứng dụng phải xoá "
            "ngay phần âm thanh chưa phát; và <b>khử tiếng vọng</b>, vì khi dùng loa ngoài, micro thu lại chính giọng bot và có thể bị hiểu nhầm là "
            "người dùng đang nói."),
          H2("2.2. Retrieval tăng cường sinh (RAG)"),
          P("RAG (Lewis và cộng sự, 2020) bổ sung tri thức ngoài vào mô hình ngôn ngữ: câu hỏi được chuyển thành vector (embedding), tìm các đoạn tri thức "
            "gần nhất trong cơ sở vector bằng độ tương đồng cosine, rồi đưa các đoạn đó vào ngữ cảnh để mô hình diễn đạt câu trả lời. "
            "Cách này giảm bịa đặt và cho phép cập nhật tri thức mà không huấn luyện lại mô hình."),
          P("Trong đồ án, RAG được cài như một <b>công cụ (tool)</b> của Gemini Live tên <font name='MONO'>search_culture_kb</font>: mô hình tự quyết định "
            "gọi tool với một câu hỏi tự đứng được, máy chủ truy vấn knowledge base và trả kết quả, mô hình đọc kết quả rồi trả lời bằng giọng nói. "
            "Khi tool tra cứu không có kết quả phù hợp, mô hình được phép dùng tool Google Search tích hợp sẵn trong Gemini Live "
            "(Grounding with Google Search), chỉ cho câu hỏi về văn hoá, lịch sử, pháp luật, phong tục, xã hội Việt Nam."),
          H2("2.3. Bộ dữ liệu VietCuE"),
          P("VietCuE là bộ câu hỏi đáp về văn hoá, lịch sử và pháp luật Việt Nam gồm tập kiểm thử 247 mục (đã lọc bằng các mô hình lớn và được bốn người "
            "gán nhãn rà soát) và tập huấn luyện 5.081 mục, chia ba nhóm Culture, History, Law. Đồ án dùng cả hai tập làm knowledge base: 5.328 cặp, sau khi "
            "loại các nhóm trùng còn <b>5.191</b> cặp (Culture 2.550, Law 1.576, History 1.065). Bộ dữ liệu được phát hành theo giấy phép CC BY-NC-SA 4.0 "
            "(phi thương mại), phù hợp với mục đích học thuật của đồ án.")]

    # =============================================================== CHƯƠNG 3
    s += H1("CHƯƠNG 3. PHÂN TÍCH HỆ THỐNG")
    s += [H2("3.1. Giới thiệu hệ thống Sen Việt"),
          P("Sen Việt là ứng dụng Android hỗ trợ người dùng tìm hiểu văn hoá, lịch sử và pháp luật Việt Nam bằng giọng nói. Hệ thống đặt cuộc hội thoại giọng nói "
            "ở vị trí trung tâm: người dùng hỏi bằng lời, bot trả lời bằng giọng nói trong khi hiển thị lời hội thoại, có thể bị ngắt lời giữa chừng, "
            "và tra cứu knowledge base trước khi trả lời. Chu trình sử dụng gồm <b>Đăng nhập → Trò chuyện → Tra cứu → Nghe trả lời → Ghi nhớ và xem lại lịch sử</b>."),
          P("Đối tượng sử dụng là người dùng phổ thông, kể cả người không quen gõ phím, muốn tìm hiểu văn hoá, lịch sử, pháp luật bằng cách hỏi và nghe. "
            "Phạm vi gồm tài khoản (đăng ký, đăng nhập, đặt lại mật khẩu), hội thoại giọng nói có hỏi đáp, ghi nhớ cá nhân, xưng hô theo hồ sơ và lịch sử hội thoại."),
          P("<b>Lý do chọn nền tảng Android.</b> Hỏi đáp bằng giọng nói gắn với thiết bị cầm tay: người dùng cần micro, loa và có thể dùng khi đang di chuyển. "
            "Android cho phép điều khiển trực tiếp việc thu và phát âm thanh, bật khử vọng và khử ồn phần cứng, và chạy được trên nhiều dòng máy phổ biến."),
          P("<b>Kiến trúc lấy máy chủ trung gian làm trung tâm.</b> Ứng dụng chỉ thu và phát âm thanh qua một kết nối WebSocket; máy chủ giữ toàn bộ phiên với Gemini Live, "
            "xử lý tool tra cứu, ghi nhớ và lịch sử. Khoá API của Gemini nhờ đó chỉ nằm trên máy chủ.")]

    s += [H2("3.2. Tài nguyên hệ thống và công nghệ sử dụng"),
          H3("3.2.1. Mô hình Client–Server và công nghệ"),
          P("Hệ thống theo mô hình Client–Server: ứng dụng Android (client) kết nối tới máy chủ FastAPI qua HTTPS cho tài khoản và lịch sử, và qua WebSocket "
            "(WSS) cho hội thoại giọng nói. Máy chủ lưu tài khoản, lịch sử và ghi nhớ trong PostgreSQL, lưu knowledge base dạng vector trong Qdrant, "
            "và gọi các dịch vụ Gemini để hội thoại và tạo embedding.")]
    s += table([
        ["Thành phần", "Công nghệ", "Vai trò"],
        ["Ứng dụng Android", "Kotlin 2.0, Jetpack Compose, Material 3, OkHttp, kotlinx-serialization, Coroutines", "Giao diện, thu và phát âm thanh, WebSocket, đăng nhập"],
        ["Máy chủ API", "FastAPI (Python 3.12), uvicorn, SQLAlchemy bất đồng bộ, Alembic", "Cung cấp /ws/voice và REST, xác thực, ghi lịch sử"],
        ["Cơ sở dữ liệu", "PostgreSQL 16", "Lưu tài khoản, OTP, refresh token, ghi nhớ, hội thoại, tin nhắn"],
        ["Cơ sở vector", "Qdrant 1.17", "Lưu 5.191 vector của knowledge base, truy vấn cosine"],
        ["Mô hình hội thoại", "Gemini Live (gemini-3.8-live), Google Search tích hợp", "Nghe, nói, gọi tool; web search khi knowledge base không có kết quả"],
        ["Embedding", "gemini-embedding-2 (768 chiều)", "Biểu diễn câu hỏi và mục hỏi đáp"],
        ["Hạ tầng", "Docker Compose, Cloudflare Tunnel, AWS EC2", "Chạy và công khai máy chủ qua HTTPS và WSS"],
    ], [1.5, 3.9, 3.0], "Bảng 3.1. Công nghệ sử dụng")
    s += [P("<b>Lý do lựa chọn.</b> Gemini Live cung cấp hội thoại âm thanh hai chiều có ngắt lời và gọi hàm nên không cần ghép ASR và TTS riêng. FastAPI chạy bất đồng bộ "
            "phù hợp với việc giữ nhiều kết nối WebSocket. PostgreSQL bảo đảm ràng buộc khoá ngoại và xoá dây chuyền. Qdrant chạy nhẹ trên máy chủ nhỏ. "
            "Jetpack Compose giúp dựng giao diện nhân vật hoạt hình với chuyển động mượt."),
          H3("3.2.2. Tài nguyên hệ thống")]
    s += table([
        ["Hạng mục", "Giá trị"],
        ["Máy chủ", "AWS EC2 đặt tại Singapore, 2 vCPU, 2 GB RAM (dùng chung với các dự án khác)"],
        ["Môi trường chạy", "Docker Compose: backend (python:3.12-slim), postgres:16-alpine, qdrant/qdrant:v1.17.0, cloudflare/cloudflared"],
        ["Địa chỉ công khai", "voicebot.sonktx.io.vn (HTTPS và WSS qua Cloudflare Tunnel, không mở cổng vào)"],
        ["Thiết bị thử nghiệm", "Điện thoại Android thật (Xiaomi Poco F3); ứng dụng minSdk 24, targetSdk 35"],
        ["Thư viện chính", "FastAPI, google-genai 3.x, qdrant-client 1.17, SQLAlchemy 2, Argon2, PyJWT; Compose BOM 2024.12.01, OkHttp 4.12"],
    ], [1.8, 6.6], "Bảng 3.2. Tài nguyên hệ thống")

    s += [H2("3.3. Phân tích yêu cầu hệ thống"),
          H3("3.3.1. Mô tả hệ thống bằng ngôn ngữ tự nhiên"),
          P("<b>Mục đích.</b> Giúp người dùng tìm hiểu văn hoá, lịch sử, pháp luật Việt Nam bằng cách hỏi đáp giọng nói tự nhiên, với câu trả lời bám vào knowledge base đã chuẩn hoá."),
          P("<b>Đối tượng.</b> Khách chưa đăng nhập (đăng ký, đăng nhập, đặt lại mật khẩu) và người dùng đã đăng nhập (trò chuyện, xem lịch sử, quản lý hồ sơ). "
            "Các tác nhân ngoài hệ thống gồm Gemini Live (sinh giọng nói và gọi tool), Google Search (tra cứu web), dịch vụ email (gửi OTP) và Google (xác thực ID token)."),
          P("<b>Dữ liệu đầu vào.</b> Âm thanh micro (PCM 16 bit, mono, 16 kHz), tin nhắn chữ từ câu hỏi gợi ý (tối đa 500 ký tự), thông tin tài khoản "
            "(email, mật khẩu, tên, năm sinh, giới tính), mã OTP sáu số."),
          P("<b>Dữ liệu đầu ra.</b> Âm thanh trả lời (PCM 24 kHz), lời thoại hai bên theo thời gian thực, trạng thái hội thoại (đang nghe, đang tra cứu, đang nói), "
            "lịch sử hội thoại, và thông báo lỗi khi có sự cố; không lưu âm thanh."),
          P("<b>Luồng tổng thể.</b> Người dùng đăng nhập, bấm micro để mở phiên. Máy chủ mở phiên với Gemini Live kèm system prompt có tên, cách xưng hô và các ghi nhớ. "
            "Khi người dùng hỏi về Việt Nam, mô hình gọi tool tra cứu knowledge base; nếu không có kết quả phù hợp có thể dùng web search. Câu trả lời được phát bằng giọng nói, "
            "người dùng có thể nói chen để ngắt. Lời thoại được lưu vào lịch sử; thông tin có ích lâu dài được bot ghi nhớ."),
          H3("3.3.2. Yêu cầu chức năng")]
    s += table([
        ["Mã", "Mô tả", "Actor"],
        ["FR-01", "Đăng ký bằng email, xác minh bằng mã OTP sáu số, gửi lại OTP", "Khách"],
        ["FR-02", "Đăng nhập bằng email và mật khẩu; đăng nhập bằng Google", "Khách"],
        ["FR-03", "Quên mật khẩu và đặt lại mật khẩu bằng OTP", "Khách"],
        ["FR-04", "Hội thoại giọng nói liên tục, dùng loa ngoài, nói chen để ngắt bot", "Người dùng"],
        ["FR-05", "Hiển thị lời người dùng và lời bot theo thời gian thực; báo trạng thái đang tra cứu", "Người dùng"],
        ["FR-06", "Tra cứu knowledge base 5.191 cặp hỏi đáp (RAG) khi câu hỏi liên quan Việt Nam", "Người dùng"],
        ["FR-07", "Câu hỏi ngoài knowledge base: dùng web search hoặc hiểu biết của mô hình chỉ trong chủ đề Việt Nam; câu lạc đề thì từ chối lịch sự", "Người dùng"],
        ["FR-08", "Chọn câu hỏi gợi ý để hỏi nhanh", "Người dùng"],
        ["FR-09", "Ghi nhớ thông tin cá nhân có ích lâu dài; quên khi người dùng yêu cầu", "Người dùng"],
        ["FR-10", "Xưng hô theo năm sinh và giới tính; hoàn thiện hồ sơ và sửa cách xưng hô", "Người dùng"],
        ["FR-11", "Xem danh sách lịch sử, xem chi tiết và xoá hội thoại", "Người dùng"],
        ["FR-12", "Nhân vật hoạt hình phản ánh trạng thái hội thoại, miệng nhép theo âm lượng giọng bot", "Người dùng"],
    ], [0.7, 6.2, 1.5], "Bảng 3.3. Yêu cầu chức năng", align_center_cols=(0, 2))

    s += [H3("3.3.3. Sơ đồ Use Case tổng quan"),
          P("Hệ thống có hai actor người dùng: <b>Khách</b> (chưa đăng nhập) và <b>Người dùng</b> (đã đăng nhập). Có bốn actor ngoài hệ thống: Gemini Live, Google Search, "
            "dịch vụ email và Google, vì hệ thống gọi các dịch vụ này qua mạng. Qdrant, PostgreSQL và bộ nhúng văn bản là thành phần bên trong hệ thống nên không được "
            "biểu diễn như actor. Hình 3.1 nêu các nhóm chức năng của từng actor; ba sơ đồ tiếp theo mô tả chi tiết từng nhóm."),
          figure(DIAG / "uml" / "h01_usecase_tong_quan.png", "Hình 3.1. Sơ đồ Use Case tổng quan", 15.5, 11),
          H3("3.3.4. Use Case quản lý tài khoản"),
          P("Hình 3.2 mô tả các chức năng tài khoản. Quan hệ <i>include</i> thể hiện bước bắt buộc: đăng ký bao gồm xác minh email bằng OTP, quên mật khẩu bao gồm đặt lại mật khẩu. "
            "Quan hệ <i>extend</i> thể hiện hành vi tuỳ chọn: gửi lại mã OTP mở rộng bước xác minh."),
          figure(DIAG / "uml" / "h02_usecase_tai_khoan.png", "Hình 3.2. Use Case quản lý tài khoản", 15.5, 11),
          H3("3.3.5. Use Case trò chuyện giọng nói"),
          P("Hình 3.3 mô tả chức năng trò chuyện. Trò chuyện giọng nói luôn bao gồm (<i>include</i>) tra cứu knowledge base khi câu hỏi liên quan Việt Nam; "
            "web search và ghi nhớ thông tin cá nhân là hành vi tuỳ chọn (<i>extend</i>)."),
          figure(DIAG / "uml" / "h03_usecase_tro_chuyen.png", "Hình 3.3. Use Case trò chuyện giọng nói", 15.5, 11),
          H3("3.3.6. Use Case lịch sử và hồ sơ"),
          P("Hình 3.4 mô tả các chức năng của người dùng đã đăng nhập: xem danh sách và chi tiết lịch sử hội thoại, xoá hội thoại, xem thông tin tài khoản, sửa cách xưng hô và hoàn thiện hồ sơ."),
          figure(DIAG / "uml" / "h04_usecase_lich_su_ho_so.png", "Hình 3.4. Use Case lịch sử và hồ sơ", 15.5, 11),
          H3("3.3.7. Đặc tả các Use Case"),
          P("Các bảng dưới đây mô tả các use case chính.")]
    s += table([
        ["Mục", "Nội dung"],
        ["Actor", "Khách; dịch vụ email"],
        ["Mục tiêu", "Tạo tài khoản và xác minh địa chỉ email"],
        ["Kích hoạt", "Khách chọn \"Đăng ký\""],
        ["Tiền điều kiện", "Email chưa gắn với tài khoản đã xác minh"],
        ["Hậu điều kiện", "Tài khoản được tạo và email được xác minh; ứng dụng có access token và refresh token hợp lệ"],
        ["Luồng chính", "1. Khách nhập email, mật khẩu, tên, năm sinh, giới tính. 2. Hệ thống kiểm tra định dạng. 3. Hệ thống băm mật khẩu và lưu tài khoản chưa xác minh. "
                        "4. Hệ thống gửi mã OTP sáu số qua email. 5. Khách nhập OTP. 6. Hệ thống đối chiếu mã và hạn dùng, đánh dấu email đã xác minh. 7. Hệ thống cấp token và mở màn Trò chuyện."],
        ["Luồng thay thế", "5a. Khách chọn \"Gửi lại mã\" → hệ thống tạo OTP mới, vô hiệu mã cũ (cách nhau tối thiểu 60 giây)."],
        ["Ngoại lệ", "2a. Email sai định dạng hoặc mật khẩu dưới 8 ký tự → báo lỗi tại trường. 3a. Email đã có tài khoản xác minh → báo email đã tồn tại. "
                     "6a. Mã sai → tăng số lần sai; quá 5 lần thì khoá mã và yêu cầu gửi lại. 6b. Mã hết hạn (10 phút) → yêu cầu gửi lại."],
    ], [1.8, 6.6], "Bảng 3.4. CS-01 Đăng ký và xác minh email")
    s += table([
        ["Mục", "Nội dung"],
        ["Actor", "Khách; Google"],
        ["Mục tiêu", "Truy cập không gian trò chuyện của tài khoản"],
        ["Kích hoạt", "Khách mở ứng dụng hoặc chọn \"Đăng nhập\""],
        ["Tiền điều kiện", "Tài khoản đã đăng ký và đã xác minh email"],
        ["Hậu điều kiện", "Có phiên đăng nhập hợp lệ; token được lưu trong Keystore của thiết bị"],
        ["Luồng chính", "1. Khách nhập email và mật khẩu. 2. Hệ thống đối chiếu mật khẩu băm Argon2id. 3. Hệ thống cấp access token (15 phút) và refresh token (30 ngày). "
                        "4. Ứng dụng lưu token và mở màn Trò chuyện."],
        ["Luồng thay thế", "1a. Khách chọn đăng nhập Google → ứng dụng lấy ID token; hệ thống kiểm tra chữ ký, hạn dùng, email đã xác minh và gộp vào tài khoản cùng email. "
                           "1b. Khi mở lại ứng dụng có refresh token còn hạn → hệ thống phát token mới (xoay vòng), không cần nhập lại."],
        ["Ngoại lệ", "2a. Sai email hoặc mật khẩu → báo lỗi chung, không cấp token. 2b. Quá 5 lần sai trong 15 phút theo cặp (IP, email) → tạm khoá. "
                     "1c. Refresh token đã thu hồi bị trình lại → thu hồi mọi phiên của người dùng và yêu cầu đăng nhập lại."],
    ], [1.8, 6.6], "Bảng 3.5. CS-02 Đăng nhập")
    s += table([
        ["Mục", "Nội dung"],
        ["Actor", "Khách; dịch vụ email"],
        ["Mục tiêu", "Lấy lại quyền truy cập khi quên mật khẩu"],
        ["Tiền điều kiện", "Tài khoản đã đăng ký"],
        ["Hậu điều kiện", "Mật khẩu mới được lưu; các refresh token cũ bị thu hồi"],
        ["Luồng chính", "1. Khách nhập email và chọn \"Quên mật khẩu\". 2. Hệ thống gửi OTP đặt lại. 3. Khách nhập OTP và mật khẩu mới. 4. Hệ thống kiểm tra mã, băm và lưu mật khẩu mới. "
                        "5. Hệ thống báo thành công và chuyển về màn Đăng nhập."],
        ["Ngoại lệ", "3a. Mã sai hoặc hết hạn → báo lỗi, không đổi mật khẩu. 3b. Mật khẩu mới dưới 8 ký tự → báo lỗi."],
    ], [1.8, 6.6], "Bảng 3.6. CS-03 Đặt lại mật khẩu")
    s += table([
        ["Mục", "Nội dung"],
        ["Actor", "Người dùng; Gemini Live"],
        ["Mục tiêu", "Nghe câu trả lời đúng cho câu hỏi về văn hoá, lịch sử, pháp luật Việt Nam bằng giọng nói"],
        ["Kích hoạt", "Người dùng bấm micro ở màn Trò chuyện"],
        ["Tiền điều kiện", "Đã đăng nhập; thiết bị có micro và kết nối mạng; số phiên đồng thời chưa vượt giới hạn"],
        ["Hậu điều kiện", "Lượt hội thoại được lưu vào lịch sử (chỉ văn bản); trạng thái quay về lắng nghe"],
        ["Luồng chính", "1. Người dùng bấm micro. 2. Ứng dụng mở WebSocket, máy chủ mở phiên Gemini Live với system prompt cá nhân hoá. 3. Người dùng nói câu hỏi. "
                        "4. Mô hình phiên âm và gọi tool tra cứu knowledge base. 5. Máy chủ báo trạng thái \"đang tra cứu\", tạo embedding và truy vấn Qdrant (top 5, ngưỡng 0,68). "
                        "6. Mô hình nhận kết quả, soạn câu trả lời ngắn. 7. Máy chủ chuyển âm thanh và lời thoại về ứng dụng. 8. Ứng dụng phát giọng nói, hiển thị lời, nhép miệng nhân vật."],
        ["Luồng thay thế", "4a. Câu hỏi không liên quan Việt Nam → bot từ chối lịch sự, gợi ý chủ đề. 5a. Knowledge base không có kết quả phù hợp và câu hỏi thuộc văn hoá, "
                           "lịch sử, pháp luật → mô hình dùng web search (không nói ra nguồn). 3a. Người dùng bấm câu hỏi gợi ý → gửi như tin nhắn chữ."],
        ["Ngoại lệ", "2a. Mất kết nối hoặc quá số phiên → báo lỗi, nhân vật ngại ngùng, nút Thử lại. 5b. Tra cứu lỗi hoặc quá 3 giây → trả ghi chú tạm lỗi, bot vẫn trả lời bằng hiểu biết và nói rõ khi không chắc."],
    ], [1.8, 6.6], "Bảng 3.7. CS-04 Trò chuyện giọng nói và hỏi đáp")
    s += table([
        ["Mục", "Nội dung"],
        ["Actor", "Người dùng"],
        ["Mục tiêu", "Chen ngang để bot ngừng nói và nghe câu hỏi mới"],
        ["Tiền điều kiện", "Phiên đang mở, bot đang phát giọng nói"],
        ["Hậu điều kiện", "Phần âm thanh chưa phát bị xoá; trạng thái chuyển sang lắng nghe"],
        ["Luồng chính", "1. Người dùng nói chen khi bot đang nói. 2. Máy chủ chuyển âm thanh cho Gemini Live. 3. Mô hình phát hiện giọng nói và báo <i>interrupted</i>. "
                        "4. Máy chủ chuyển sự kiện xuống ứng dụng. 5. Ứng dụng xoá ngay bộ đệm phát. 6. Hệ thống tiếp tục nghe câu hỏi mới."],
        ["Ngoại lệ", "1a. Tiếng vọng từ loa bị hiểu nhầm là giọng người → ứng dụng dùng chế độ thu dành cho cuộc gọi, bật khử vọng và khử ồn phần cứng để giảm."],
    ], [1.8, 6.6], "Bảng 3.8. CS-05 Ngắt lời bot")
    s += table([
        ["Mục", "Nội dung"],
        ["Actor", "Người dùng; Gemini Live"],
        ["Mục tiêu", "Bot nhớ thông tin lâu dài về người dùng để trò chuyện sau cá nhân hoá hơn"],
        ["Tiền điều kiện", "Phiên trò chuyện đang mở"],
        ["Hậu điều kiện", "Bảng ghi nhớ của người dùng được thêm, làm mới hoặc xoá mục tương ứng"],
        ["Luồng chính", "1. Người dùng kể thông tin cá nhân (tên gọi, quê quán, nghề nghiệp, sở thích, khẩu vị). 2. Mô hình quyết định thông tin có ích lâu dài và không nhạy cảm. "
                        "3. Mô hình gọi tool <i>save_memory</i> với một câu ngắn. 4. Máy chủ chuẩn hoá, kiểm tra độ dài (tối đa 200 ký tự) và lưu. 5. Phiên sau, tối đa 100 ghi nhớ gần nhất được nạp vào system prompt."],
        ["Luồng thay thế", "3a. Đã có mục trùng → chỉ làm mới thời gian. 3b. Người dùng yêu cầu quên → mô hình gọi <i>forget_memory</i> kèm mã số, máy chủ xoá đúng mục của người dùng."],
        ["Ngoại lệ", "2a. Thông tin nhạy cảm (sức khoẻ, tài chính, mật khẩu, số giấy tờ, địa chỉ cụ thể) hoặc câu hỏi thông thường → không lưu. 4a. Nội dung rỗng hoặc mã số sai → từ chối."],
    ], [1.8, 6.6], "Bảng 3.9. CS-06 Ghi nhớ thông tin cá nhân")
    s += table([
        ["Mục", "Nội dung"],
        ["Actor", "Người dùng"],
        ["Mục tiêu", "Xem lại và xoá các cuộc trò chuyện đã có"],
        ["Tiền điều kiện", "Đã đăng nhập"],
        ["Hậu điều kiện", "Danh sách phản ánh thay đổi; hội thoại bị xoá thì tin nhắn cũng bị xoá"],
        ["Luồng chính", "1. Người dùng mở tab Lịch sử. 2. Hệ thống trả danh sách hội thoại gần nhất, nhóm theo ngày. 3. Người dùng chọn một hội thoại. 4. Hệ thống hiển thị lời hai bên theo thứ tự. "
                        "5. Người dùng chọn xoá. 6. Hệ thống xoá hội thoại và cập nhật danh sách."],
        ["Ngoại lệ", "4a. Hội thoại không tồn tại hoặc của người khác → trả 404, không hiển thị nội dung. 2a. Lỗi cơ sở dữ liệu → trả 503 và ứng dụng báo lỗi."],
    ], [1.8, 6.6], "Bảng 3.10. CS-07 Xem và xoá lịch sử hội thoại")
    s += table([
        ["Mục", "Nội dung"],
        ["Actor", "Người dùng"],
        ["Mục tiêu", "Để bot xưng hô đúng tuổi và giới tính"],
        ["Tiền điều kiện", "Đã đăng nhập"],
        ["Hậu điều kiện", "Năm sinh và giới tính được lưu; phiên sau dùng cặp xưng hô tính theo hồ sơ mới"],
        ["Luồng chính", "1. Người dùng mở tab Tài khoản và chọn sửa cách xưng hô. 2. Người dùng chọn năm sinh (bánh xe cuộn) và giới tính. 3. Ứng dụng gửi yêu cầu cập nhật hồ sơ. "
                        "4. Máy chủ kiểm tra năm sinh hợp lệ và lưu. 5. Giao diện hiển thị hồ sơ mới."],
        ["Luồng thay thế", "1a. Tài khoản Google hoặc tài khoản cũ chưa có hồ sơ → ứng dụng hiện màn hoàn thiện hồ sơ ngay sau khi đăng nhập. 2a. Chọn \"không muốn nói\" → bot xưng \"mình – bạn\"."],
        ["Ngoại lệ", "4a. Năm sinh ngoài khoảng cho phép hoặc giới tính không hợp lệ → báo lỗi, không lưu."],
    ], [1.8, 6.6], "Bảng 3.11. CS-08 Cập nhật hồ sơ xưng hô")

    # =============================================================== CHƯƠNG 4
    s += H1("CHƯƠNG 4. THIẾT KẾ HỆ THỐNG")
    s += [H2("4.1. Kiến trúc tổng thể"),
          P("Kiến trúc gồm ứng dụng Android, máy chủ FastAPI và các dịch vụ dữ liệu, được nối với nhau như Hình 4.1. Ứng dụng chỉ giao tiếp với máy chủ qua Cloudflare Tunnel (HTTPS và WSS). "
            "Máy chủ chia thành ba nhóm module: <b>cầu nối giọng nói</b> giữ phiên với Gemini Live và xử lý tool; <b>xác thực</b> lo đăng ký, OTP, đăng nhập và token; "
            "<b>lịch sử và ghi nhớ</b> lưu hội thoại và ghi nhớ vào PostgreSQL. Việc tra cứu knowledge base dùng Gemini Embedding để tạo vector rồi truy vấn Qdrant."),
          P("Khi người dùng nói, ứng dụng gửi âm thanh qua một WebSocket duy nhất; máy chủ chuyển tiếp cho Gemini Live, nhận lại âm thanh trả lời, lời phiên âm và yêu cầu gọi tool, "
            "rồi chuyển xuống ứng dụng. Nhờ đó khoá API của Gemini chỉ nằm trên máy chủ, và logic tra cứu, ghi nhớ, ghi lịch sử được kiểm soát tại một nơi."),
          figure(DIAG / "uml" / "k01_component_kien_truc.png", "Hình 4.1. Sơ đồ kiến trúc thành phần Sen Việt", 15.5, 14),
          H2("4.2. Thiết kế lớp thực thể và cơ sở dữ liệu"),
          H3("4.2.1. Biểu đồ lớp thực thể"),
          P("Hình 4.2 thể hiện các thực thể của hệ thống. Đơn vị chính là <b>người dùng</b>: mã OTP, refresh token, ghi nhớ và hội thoại đều thuộc về một người dùng; "
            "mỗi hội thoại gồm nhiều tin nhắn. Hồ sơ xưng hô gồm năm sinh và giới tính của người dùng."),
          figure(DIAG / "uml" / "c01_class_thuc_the.png", "Hình 4.2. Biểu đồ lớp thực thể của Sen Việt", 15, 11),
          H3("4.2.2. Sơ đồ quan hệ dữ liệu PostgreSQL"),
          P("Hệ thống lưu dữ liệu trong một cơ sở dữ liệu PostgreSQL gồm sáu bảng (Hình 4.3, từ điển dữ liệu ở Bảng 4.1). Mọi khoá ngoại có <font name='MONO'>ON DELETE CASCADE</font>, nên xoá một người dùng "
            "sẽ xoá toàn bộ dữ liệu liên quan. Bảng <font name='MONO'>messages</font> chỉ lưu văn bản các lượt đã hoàn tất, không lưu âm thanh. Hồ sơ xưng hô gồm <font name='MONO'>birth_year</font> và <font name='MONO'>gender</font>, "
            "là hai cột cho phép rỗng trên bảng <font name='MONO'>users</font>. Mã OTP và refresh token chỉ lưu dạng băm. Knowledge base không nằm trong PostgreSQL mà được lưu dưới dạng vector trong Qdrant."),
          figure(DIAG / "uml" / "c02_db_quan_he.png", "Hình 4.3. Sơ đồ quan hệ dữ liệu PostgreSQL của Sen Việt", 15, 13)]
    s += table([
        ["Bảng", "Khoá", "Trường chính", "Ràng buộc"],
        ["users", "PK id", "email, password_hash, display_name, email_verified_at, google_sub, birth_year, gender", "Email duy nhất; google_sub duy nhất; gender thuộc male, female, undisclosed."],
        ["email_otps", "PK id; FK user_id", "purpose, code_hash, expires_at, attempts, consumed_at", "purpose là verify_email hoặc reset_password; mã lưu dạng HMAC-SHA256."],
        ["refresh_tokens", "PK id; FK user_id", "token_hash, expires_at, revoked_at, replaced_by", "Chỉ lưu SHA-256 của token; token xoay vòng mỗi lần dùng."],
        ["user_memories", "PK id; FK user_id", "content, created_at, updated_at", "Nội dung tối đa 200 ký tự; mục trùng chỉ làm mới thời gian."],
        ["conversations", "PK id; FK user_id", "started_at, ended_at, end_reason, title", "Tiêu đề tối đa 60 ký tự; xoá người dùng thì xoá hội thoại."],
        ["messages", "PK id; FK conversation_id", "role, text, created_at", "role là user hoặc bot; không lưu âm thanh; xoá hội thoại thì xoá tin nhắn."],
    ], [1.7, 1.4, 3.2, 3.0], "Bảng 4.1. Từ điển dữ liệu các bảng chính")

    s += [H2("4.3. Biểu đồ lớp chi tiết"),
          H3("4.3.1. Biểu đồ lớp chi tiết của máy chủ"),
          P("Hình 4.4 thể hiện các thành phần tham gia một phiên hội thoại. <font name='MONO'>VoiceBridge</font> điều phối hai luồng "
            "uplink và downlink, dùng <font name='MONO'>GeminiLiveSession</font> để nói chuyện với Gemini Live; cấu hình phiên do <font name='MONO'>LiveConfig</font> dựng, "
            "với system prompt do <font name='MONO'>PromptBuilder</font> tạo từ tên, cặp xưng hô (<font name='MONO'>Addressing</font>) và các ghi nhớ. "
            "<font name='MONO'>KnowledgeRetriever</font> tạo embedding bằng <font name='MONO'>GeminiEmbedder</font> rồi truy vấn các mục hỏi đáp; "
            "<font name='MONO'>MemoryService</font> và <font name='MONO'>TranscriptRecorder</font> lưu ghi nhớ và lịch sử."),
          figure(DIAG / "uml" / "c03_class_chi_tiet_may_chu.png", "Hình 4.4. Biểu đồ lớp chi tiết của máy chủ", 15.5, 13),
          H3("4.3.2. Biểu đồ lớp chi tiết của ứng dụng Android"),
          P("Ở Hình 4.5, <font name='MONO'>VoiceViewModel</font> giữ trạng thái màn Trò chuyện, nối <font name='MONO'>VoiceConnection</font> (WebSocket) "
            "với <font name='MONO'>VoiceAudio</font> (thu và phát âm thanh) và cập nhật <font name='MONO'>MascotState</font> để nhân vật đổi dáng. "
            "<font name='MONO'>SessionManager</font> quản lý đăng nhập, làm mới token; token được lưu bằng <font name='MONO'>TokenStore</font> trong Keystore."),
          figure(DIAG / "uml" / "c04_class_chi_tiet_android.png", "Hình 4.5. Biểu đồ lớp chi tiết của ứng dụng Android", 15.5, 13)]

    s += [H2("4.4. Biểu đồ hoạt động"),
          H3("4.4.1. Hoạt động đăng ký và xác minh email"),
          P("Hình 4.6 mô tả quá trình đăng ký. Dữ liệu được kiểm tra trước khi lưu; email đã xác minh thì báo đã tồn tại. Sau khi gửi OTP, mỗi lần nhập sai làm tăng số lần sai, "
            "quá 5 lần thì khoá mã và yêu cầu gửi lại."),
          figure(DIAG / "uml" / "a01_hoat_dong_dang_ky.png", "Hình 4.6. Hoạt động đăng ký và xác minh email", 12.5, 19),
          H3("4.4.2. Hoạt động đăng nhập"),
          P("Hình 4.7 mô tả quá trình đăng nhập. Khi mở ứng dụng, refresh token đã lưu được ưu tiên dùng lại; nếu không còn hiệu lực thì người dùng chọn đăng nhập bằng email hoặc Google."),
          figure(DIAG / "uml" / "a02_hoat_dong_dang_nhap.png", "Hình 4.7. Hoạt động đăng nhập", 13.5, 19),
          H3("4.4.3. Hoạt động hỏi đáp bằng giọng nói"),
          P("Hình 4.8 mô tả một lượt hỏi đáp. Luồng rẽ nhánh theo việc câu hỏi có về Việt Nam không, knowledge base có kết quả đạt ngưỡng không "
            "và câu hỏi có thuộc phạm vi web search không."),
          figure(DIAG / "uml" / "a03_hoat_dong_hoi_dap.png", "Hình 4.8. Hoạt động hỏi đáp bằng giọng nói", 14.5, 19),
          H3("4.4.4. Hoạt động ghi nhớ thông tin cá nhân"),
          P("Hình 4.9 mô tả việc ghi nhớ. Bot chỉ lưu thông tin có ích lâu dài và không nhạy cảm; mục trùng chỉ làm mới thời gian; khi người dùng yêu cầu quên thì xoá đúng mục."),
          figure(DIAG / "uml" / "a04_hoat_dong_ghi_nho.png", "Hình 4.9. Hoạt động ghi nhớ thông tin cá nhân", 12.5, 19)]

    s += [H2("4.5. Biểu đồ tuần tự"),
          H3("4.5.1. Tuần tự đăng ký và xác minh email"),
          P("Hình 4.10 mô tả luồng đăng ký. Ứng dụng gửi thông tin đăng ký; máy chủ lưu tài khoản chưa xác minh, tạo mã OTP đã băm rồi nhờ dịch vụ email gửi mã. "
            "Sau khi người dùng nhập mã, máy chủ đối chiếu với PostgreSQL, đánh dấu email đã xác minh và trả token."),
          figure(DIAG / "uml" / "s01_tuan_tu_dang_ky.png", "Hình 4.10. Tuần tự đăng ký và xác minh email", 15.5, 14),
          H3("4.5.2. Tuần tự đăng nhập"),
          P("Hình 4.11 mô tả hai cách đăng nhập. Với email và mật khẩu, máy chủ đối chiếu mật khẩu băm rồi cấp token. Với Google, ứng dụng lấy ID token, máy chủ kiểm tra chữ ký "
            "bằng khoá công khai của Google rồi tìm hoặc tạo người dùng."),
          figure(DIAG / "uml" / "s02_tuan_tu_dang_nhap.png", "Hình 4.11. Tuần tự đăng nhập bằng email và bằng Google", 15.5, 14),
          H3("4.5.3. Tuần tự hỏi đáp có tra cứu knowledge base"),
          P("Ở Hình 4.12, âm thanh đi từ ứng dụng qua máy chủ tới Gemini Live. Khi mô hình yêu cầu gọi tool, máy chủ báo trạng thái "
            "<i>searching</i>, tạo embedding cho câu hỏi, truy vấn Qdrant lấy năm kết quả gần nhất không thấp hơn ngưỡng 0,68, rồi trả kết quả cho mô hình. Tool được khai báo ở chế độ "
            "<i>BLOCKING</i> để mô hình chờ có kết quả mới trả lời."),
          figure(DIAG / "uml" / "s03_tuan_tu_hoi_dap_kb.png", "Hình 4.12. Tuần tự một lượt hỏi đáp có tra cứu knowledge base", 15.5, 14),
          H3("4.5.4. Tuần tự hỏi đáp có web search"),
          P("Ở Hình 4.13, khi Qdrant không có kết quả đạt ngưỡng, máy chủ trả ghi chú không có kết quả; mô hình tự dùng Google Search "
            "và trả lời. Máy chủ ghi một dòng nhật ký <font name='MONO'>web_search</font> cho lượt này; ứng dụng không thay đổi."),
          figure(DIAG / "uml" / "s04_tuan_tu_web_search.png", "Hình 4.13. Tuần tự hỏi đáp có web search", 15.5, 14),
          H3("4.5.5. Tuần tự ngắt lời bot"),
          P("Ở Hình 4.14, khi người dùng nói chen lúc bot đang nói, Gemini Live báo <i>interrupted</i>; ứng dụng xoá ngay bộ đệm phát để bot ngừng tiếng tức thì."),
          figure(DIAG / "uml" / "s05_tuan_tu_ngat_loi.png", "Hình 4.14. Tuần tự ngắt lời bot", 15.5, 12),
          H3("4.5.6. Tuần tự xem và xoá lịch sử hội thoại"),
          P("Hình 4.15 mô tả việc xem danh sách, xem chi tiết và xoá hội thoại. Máy chủ chỉ truy cập dữ liệu của chính người dùng đang đăng nhập."),
          figure(DIAG / "uml" / "s06_tuan_tu_lich_su.png", "Hình 4.15. Tuần tự xem và xoá lịch sử hội thoại", 15.5, 14)]

    s += [H2("4.6. Biểu đồ trạng thái của phiên"),
          P("Ứng dụng quản lý phiên bằng một máy trạng thái hữu hạn (Hình 4.16); trạng thái này cũng quyết định dáng của nhân vật trên màn hình. Dáng \"Chào\" hiện hai giây "
            "đầu sau khi kết nối; dáng \"Vui mừng\" hiện hai giây khi lời người dùng chứa từ cảm ơn hoặc khen; dáng \"Ngại ngùng\" hiện khi có lỗi."),
          figure(DIAG / "uml" / "t01_trang_thai_phien.png", "Hình 4.16. Biểu đồ trạng thái của phiên hội thoại", 11.5, 15),
          H2("4.7. Biểu đồ triển khai"),
          P("Hình 4.17 thể hiện cách triển khai trên một máy chủ EC2 đặt ở Singapore. Các container gồm backend FastAPI, PostgreSQL, Qdrant, <i>cloudflared</i> và một chương trình lập chỉ mục "
            "chạy một lần để nạp knowledge base vào Qdrant. Địa chỉ công khai <font name='MONO'>voicebot.sonktx.io.vn</font> được mở qua Cloudflare Tunnel (HTTPS và WSS), "
            "nên máy chủ chỉ cần kết nối đi ra, không mở cổng vào. Backend gọi ra Gemini Live, Gemini Embedding và dịch vụ email."),
          figure(DIAG / "uml" / "d01_trien_khai.png", "Hình 4.17. Sơ đồ triển khai Sen Việt", 14.5, 15),
          P("Tập lệnh <font name='MONO'>deploy/ship.sh</font> đồng bộ mã nguồn, dựng lại container, chạy di chuyển CSDL (Alembic) khi khởi động và kiểm tra đường dẫn "
            "<font name='MONO'>/health</font> công khai. Mọi container đặt chính sách tự khởi động lại; CSDL được sao lưu bằng <font name='MONO'>pg_dump</font> trước các thay đổi lớn. "
            "Nhật ký JSON có cấu trúc ghi mỗi phiên, mỗi lần tra cứu (câu hỏi, điểm các kết quả, độ trễ), mỗi lượt web search và độ trễ phản hồi đầu tiên.")]

    s += [H2("4.8. Thiết kế RAG và cá nhân hoá"),
          H3("4.8.1. Lập chỉ mục và ngưỡng điểm"),
          P("Mỗi cặp hỏi đáp là một điểm trong Qdrant, không chia nhỏ vì câu trả lời ngắn (trung vị khoảng 135 ký tự, dài nhất 565 ký tự). Văn bản được tạo embedding bằng "
            "<i>gemini-embedding-2</i> (768 chiều, khoảng cách cosine) với tiền tố theo kiểu asymmetric retrieval: tài liệu dạng "
            "<font name='MONO'>title: {câu hỏi} | text: {đáp án}</font>, câu hỏi dạng <font name='MONO'>task: question answering | query: {câu hỏi}</font>. "
            "Chương trình lập chỉ mục chạy lại an toàn: nếu bộ sưu tập đã đủ 5.191 điểm thì bỏ qua."),
          P("Kết quả retrieval chỉ được dùng khi điểm tương đồng không thấp hơn ngưỡng. Ngưỡng ban đầu 0,60 được hiệu chỉnh bằng thực nghiệm (mục 5.5) và đổi thành "
            "<b>0,68</b>. Khi không có kết quả vượt ngưỡng, tool trả về danh sách rỗng kèm ghi chú; khi lỗi hoặc quá 3 giây thì trả ghi chú tra cứu tạm lỗi, để phiên vẫn tiếp tục bình thường."),
          H3("4.8.2. Quy tắc trả lời"),
          P("System prompt yêu cầu bot luôn gọi tool trước khi trả lời mọi câu hỏi về Việt Nam; ưu tiên thông tin tra được và diễn đạt lại tự nhiên; khi knowledge base không có kết quả "
            "phù hợp và câu hỏi thuộc văn hoá, lịch sử, pháp luật, phong tục, xã hội Việt Nam thì dùng web search mà không nhắc đến việc đã tìm trên mạng; câu về thời sự, giá cả, thời tiết, "
            "thể thao, giải trí và câu lạc đề thì từ chối lịch sự; trả lời ngắn từ hai đến bốn câu và không đọc ký hiệu định dạng, vì người dùng đang nghe. "
            "Biến cấu hình <font name='MONO'>WEB_SEARCH_ENABLED</font> cho phép bật hoặc tắt web search."),
          H3("4.8.3. Ghi nhớ và xưng hô"),
          P("<b>Ghi nhớ.</b> Hai tool <font name='MONO'>save_memory</font> và <font name='MONO'>forget_memory</font> cho phép bot tự lưu một câu ngắn (không quá "
            "200 ký tự) về người dùng như tên gọi, quê quán, nghề nghiệp, chủ đề quan tâm, sở thích và khẩu vị, hoặc xoá khi thông tin đổi hay người dùng yêu cầu quên. "
            "Mỗi phiên, tối đa 100 ghi nhớ gần nhất được nạp vào system prompt, kèm mã số để bot xoá đúng mục. Prompt cấm lưu thông tin nhạy cảm "
            "(sức khoẻ, tài chính, mật khẩu, số giấy tờ, địa chỉ cụ thể) và câu hỏi thông thường; mục trùng chỉ làm mới thời gian. Bot không nói ra việc đã lưu để cuộc trò chuyện không bị gián đoạn."),
          P("<b>Xưng hô.</b> Bot đóng vai một hướng dẫn viên nữ trẻ khoảng 25 tuổi, nên cách xưng hô phụ thuộc tuổi của người dùng (năm hiện tại trừ năm sinh) và giới tính. "
            "Người dùng chọn năm sinh và giới tính khi đăng ký, hoặc ở màn hoàn thiện hồ sơ cho tài khoản Google và tài khoản cũ; có thể sửa trong màn Tài khoản. "
            "Cặp xưng hô được tính ở máy chủ khi mở phiên và đưa vào system prompt (Bảng 4.2).")]
    s += table([
        ["Tuổi", "Nam", "Nữ", "Bot tự xưng"],
        ["Dưới 18", "em", "em", "chị"],
        ["18 đến 30", "bạn", "bạn", "mình"],
        ["31 đến 44", "anh", "chị", "em"],
        ["45 đến 64", "chú", "cô", "cháu"],
        ["Từ 65", "ông", "bà", "cháu"],
    ], [2.0, 1.6, 1.6, 2.0], "Bảng 4.2. Bảng xưng hô theo tuổi và giới tính (chọn \"không muốn nói\": mình – bạn ở mọi tuổi)", align_center_cols=(1, 2, 3))

    s += [H2("4.9. Giao tiếp API và bảo mật"),
          P("Ứng dụng trao đổi với máy chủ qua các API REST dạng JSON cho tài khoản và lịch sử, và qua WebSocket <font name='MONO'>/ws/voice</font> cho hội thoại. "
            "Khung nhị phân của WebSocket mang âm thanh PCM 16 bit mono (16 kHz từ ứng dụng lên, 24 kHz từ máy chủ xuống); khung JSON mang tin nhắn chữ, lời thoại, trạng thái, sự kiện ngắt lời và lỗi. "
            "Bảng 4.3 tóm tắt các tuyến chính đã triển khai.")]
    s += table([
        ["Phương thức", "Đường dẫn", "Chức năng và dữ liệu trao đổi", "Quyền"],
        ["POST", "/auth/register", "Nhận thông tin tài khoản; tạo tài khoản chưa xác minh và gửi OTP.", "Khách"],
        ["POST", "/auth/verify-email, /auth/resend-otp", "Xác nhận OTP và đăng nhập luôn; gửi lại OTP (cách nhau 60 giây).", "Khách"],
        ["POST", "/auth/login, /auth/google", "Đăng nhập bằng email và mật khẩu hoặc bằng ID token Google; trả token.", "Khách"],
        ["POST", "/auth/refresh, /auth/logout", "Xoay vòng refresh token; thu hồi token.", "Người dùng"],
        ["POST", "/auth/forgot-password, /auth/reset-password", "Quên và đặt lại mật khẩu bằng OTP.", "Khách"],
        ["GET, PATCH", "/me, /me/profile", "Lấy thông tin người dùng; cập nhật năm sinh và giới tính.", "Người dùng"],
        ["GET", "/conversations", "Danh sách hội thoại có phân trang theo con trỏ thời gian.", "Người dùng"],
        ["GET, DELETE", "/conversations/{id}", "Xem chi tiết hoặc xoá một hội thoại của chính người dùng.", "Chủ sở hữu"],
        ["WebSocket", "/ws/voice", "Hội thoại giọng nói hai chiều; xác thực bằng JWT trong tiêu đề kết nối.", "Người dùng"],
        ["GET", "/health", "Kiểm tra máy chủ còn sống.", "Công khai"],
    ], [1.2, 2.5, 3.6, 1.1], "Bảng 4.3. Các API chính của Sen Việt")
    s += [P("Mã đóng kết nối WebSocket: 4401 khi sai hoặc hết hạn token; 4429 khi quá số phiên đồng thời; 1000 khi kết thúc bình thường."),
          bullets([
              "<b>Mật khẩu:</b> băm Argon2id, tối thiểu 8 ký tự. Đăng nhập sai quá 5 lần trong 15 phút theo cặp (IP, email) thì bị giới hạn.",
              "<b>Token:</b> access token là JWT HS256 sống 15 phút; refresh token ngẫu nhiên 32 byte sống 30 ngày, chỉ lưu bản băm SHA-256, <b>xoay vòng</b> mỗi lần dùng. "
              "Nếu một token đã thu hồi bị trình lại thì thu hồi toàn bộ phiên của người đó.",
              "<b>OTP email:</b> sáu số, sống 10 phút, tối đa 5 lần nhập sai, lưu dạng HMAC-SHA256, so sánh hằng thời gian; mã mới vô hiệu mã cũ.",
              "<b>Google:</b> máy chủ tự kiểm tra ID token (chữ ký, nhà phát hành, hạn dùng, đối tượng) và yêu cầu email đã xác minh; gộp vào tài khoản email cùng địa chỉ.",
              "<b>WebSocket:</b> xác thực bằng JWT, kiểm tra không cần truy cập CSDL; giới hạn số phiên đồng thời.",
              "<b>Phân quyền dữ liệu:</b> các API lịch sử và ghi nhớ luôn lọc theo người dùng đang đăng nhập; truy cập hội thoại của người khác trả 404.",
          ])]

    # =============================================================== CHƯƠNG 5
    s += H1("CHƯƠNG 5. KẾT QUẢ XÂY DỰNG VÀ ĐÁNH GIÁ")
    s += [H2("5.1. Kết quả xây dựng chương trình"),
          P("Các hình dưới đây được chụp trực tiếp từ ứng dụng Sen Việt chạy trên điện thoại Android thật, kết nối tới máy chủ đang chạy trên EC2. "
            "Địa chỉ email trong ảnh đã được làm mờ."),
          P("<b>Nhân vật và giao diện.</b> Phong cách \"Lụa và Sen\": nền trắng xanh, xanh ngọc làm màu chủ đạo, hồng sen làm điểm nhấn; phông Be Vietnam Pro cho nội dung, Lora cho tiêu đề. "
            "Nhân vật có sáu dáng (Hình 5.1), chuyển động gồm thở nhẹ, đung đưa nón và ruy băng, chớp mắt ngẫu nhiên và miệng nhép theo bốn mức theo độ lớn giọng bot."),
          figure(FIGS / "fig_poses.png", "Hình 5.1. Sáu dáng của nhân vật: Lắng nghe, Suy nghĩ, Đang nói, Chào, Vui mừng, Ngại ngùng", 16, 4.4),
          P("<b>Màn Trò chuyện.</b> Hình 5.2 là màn Trò chuyện khi người dùng bấm câu hỏi gợi ý \"Tết Nguyên Đán có ý nghĩa gì?\": nhân vật chào khi vừa kết nối, "
            "chuyển sang dáng suy nghĩ khi tra cứu, rồi dáng đang nói kèm lời bot và sóng âm, sau đó quay lại lắng nghe."),
          figure(FIGS / "fig_screens_voice.png", "Hình 5.2. Màn Trò chuyện qua các trạng thái", 15.5, 8.2),
          P("<b>Tài khoản.</b> Hình 5.3 là màn Đăng nhập, Đăng ký (bánh xe chọn năm sinh) và màn hoàn thiện hồ sơ xưng hô."),
          figure(FIGS / "fig_screens_auth.png", "Hình 5.3. Đăng nhập, đăng ký và hoàn thiện hồ sơ", 13.8, 8.4),
          P("<b>Lịch sử và tài khoản.</b> Lịch sử nhóm theo ngày và cho xem lại từng cuộc trò chuyện (Hình 5.4); màn Tài khoản cho sửa cách xưng hô (Hình 5.5)."),
          figure(FIGS / "fig_screens_history.png", "Hình 5.4. Lịch sử hội thoại nhóm theo ngày và chi tiết một cuộc trò chuyện", 11.4, 12.2),
          figure(FIGS / "fig_screens_account.png", "Hình 5.5. Màn Tài khoản và hộp thoại sửa cách xưng hô", 9.6, 7.6),
          H2("5.2. Quy mô mã nguồn và kiểm thử")]
    s += table([
        ["Hạng mục", "Máy chủ (Python)", "Ứng dụng (Kotlin)"],
        ["Mã nguồn chính", "khoảng 2.800 dòng", "khoảng 6.100 dòng"],
        ["Mã kiểm thử", "khoảng 3.800 dòng", "khoảng 2.800 dòng"],
        ["Số kiểm thử tự động", "307 (pytest, PostgreSQL thật)", "188 (JUnit, chạy trên JVM)"],
        ["Số lần commit", "hơn 140 (toàn dự án)", ""],
    ], [2.4, 3.0, 3.0], "Bảng 5.1. Quy mô mã nguồn và kiểm thử (số liệu ngày 07/12/2026)", align_center_cols=(1, 2))
    s += [P("Kiểm thử máy chủ chạy với PostgreSQL thật (không giả lập) và dùng các lớp giả cho Gemini, Qdrant, email. Phần giao diện được kiểm thử tay trên điện thoại ở cuối mỗi giai đoạn. "
            "Bảng 5.2 nêu các trường hợp kiểm tra chức năng tiêu biểu và kết quả.")]
    s += table([
        ["Mã", "Đầu vào", "Kết quả cần kiểm tra", "Kết quả"],
        ["TC-01", "Đăng ký với mật khẩu dưới 8 ký tự hoặc email sai định dạng", "Hệ thống từ chối và báo lỗi tại trường nhập", "Đạt"],
        ["TC-02", "Nhập sai mã OTP quá 5 lần", "Mã bị khoá, phải gửi lại mã mới", "Đạt"],
        ["TC-03", "Trình lại refresh token đã được xoay vòng", "Thu hồi mọi phiên của người dùng", "Đạt"],
        ["TC-04", "Đăng nhập sai quá 5 lần trong 15 phút", "Bị giới hạn tần suất", "Đạt"],
        ["TC-05", "Hỏi một câu có trong knowledge base", "Bot gọi tool tra cứu và trả lời đúng theo knowledge base", "Đạt"],
        ["TC-06", "Hỏi câu lạc đề (toán, lập trình)", "Bot từ chối lịch sự, không web search", "Đạt"],
        ["TC-07", "Nói chen khi bot đang nói", "Bot ngừng tiếng, ứng dụng xoá bộ đệm và chuyển sang lắng nghe", "Đạt"],
        ["TC-08", "Xoá hội thoại của chính mình / của người khác", "Xoá thành công cả tin nhắn / trả 404", "Đạt"],
        ["TC-09", "Kể sở thích, rồi yêu cầu quên", "Mục được lưu rồi bị xoá đúng mục", "Đạt"],
        ["TC-10", "Hỏi khi knowledge base lỗi hoặc quá 3 giây", "Bot vẫn trả lời, nói rõ khi không chắc", "Đạt"],
    ], [0.8, 2.9, 3.6, 1.1], "Bảng 5.2. Các trường hợp kiểm tra chức năng", align_center_cols=(0, 3))

    s += [H2("5.3. Chi phí vận hành"),
          P("Chi phí vận hành chủ yếu đến từ ba dịch vụ của Gemini API. Bảng 5.3 nêu đơn giá theo bảng giá chính thức của Google (mức trả phí chuẩn, tháng 12/2026) [11]. "
            "Các số quy ra tiền ở Bảng 5.4 là ước tính của đồ án với tỉ giá giả định 1 USD ≈ 26.000 đồng.")]
    s += table([
        ["Dịch vụ", "Mô hình", "Đơn giá", "Dùng trong hệ thống"],
        ["Hội thoại giọng nói", "gemini-3.8-live", "Âm thanh vào 3,00 USD/1 triệu token (khoảng 0,005 USD/phút); âm thanh ra 12,00 USD/1 triệu token (khoảng 0,018 USD/phút); chữ vào 0,75 và chữ ra 4,50 USD/1 triệu token", "Mọi phiên nói chuyện"],
        ["Google Search", "Grounding with Google Search", "5.000 truy vấn mỗi tháng miễn phí (dùng chung cho các mô hình Gemini 3 trở lên), sau đó 14 USD/1.000 truy vấn; trần 1.500 truy vấn mỗi ngày", "Khi knowledge base không có kết quả phù hợp"],
        ["Embedding văn bản", "gemini-embedding-2", "0,20 USD/1 triệu token (theo lô: 0,10)", "Lập chỉ mục knowledge base, mỗi lần tra cứu"],
    ], [1.4, 1.7, 3.4, 1.9], "Bảng 5.3. Đơn giá các dịch vụ Gemini API")
    s += table([
        ["Hạng mục", "Cơ sở", "Ước tính"],
        ["Một phút trò chuyện", "Micro gửi 1 phút, bot nói khoảng 40% thời gian", "Khoảng 0,012 đến 0,02 USD"],
        ["Buổi trình bày 10 phút", "Khoảng 20 lượt hỏi đáp", "Khoảng 0,1 đến 0,3 USD (khoảng 2.600 đến 7.800 đồng)"],
        ["1.000 phút trò chuyện", "Nhân từ ước tính một phút", "Khoảng 12 đến 20 USD"],
        ["Web search", "Đợt đánh giá dùng 169 truy vấn", "Khoảng 3% hạn mức miễn phí của tháng; ở quy mô đồ án không phát sinh phí"],
        ["Lập chỉ mục knowledge base", "5.191 mục, khoảng 1,23 triệu ký tự (ước 0,3 đến 0,5 triệu token)", "Khoảng 0,06 đến 0,10 USD, một lần"],
        ["Một lượt tra cứu", "Embedding câu hỏi khoảng 41 token", "Khoảng 0,000008 USD"],
        ["Toàn bộ đợt đánh giá", "530 phiên Live, mỗi câu trả lời khoảng 12 giây giọng bot", "Khoảng 2 đến 3 USD"],
    ], [2.1, 3.2, 3.1], "Bảng 5.4. Ước tính chi phí cho đồ án")
    s += [P("Chi phí đáng kể duy nhất là giọng nói của bot; web search và embedding văn bản không đáng kể ở quy mô đồ án. Ước tính tính cả thời gian im lặng vì ứng dụng gửi âm thanh micro liên tục, "
            "và chưa đo bằng số liệu sử dụng của một phiên thật nên chi phí thực có thể cao hơn. Nếu khoá API ở gói miễn phí thì hội thoại và embedding văn bản miễn phí nhưng giới hạn tốc độ. Giá có thể thay đổi theo thời gian.")]

    s += [H2("5.4. Phương pháp và tổng hợp kết quả đánh giá"),
          P("Mọi số liệu được đo trên chính hệ thống đang chạy (hoặc cùng cấu hình), trong khoảng 03 đến 07/12/2026. Mã đo và dữ liệu thô nằm trong thư mục "
            "<font name='MONO'>backend/eval/</font> của dự án để có thể chạy lại. Bảng 5.5 tổng hợp các kết quả chính.")]
    s += table([
        ["Chỉ số", "Kết quả"],
        ["Retrieval: Recall@1 / @3 / @5 (100 câu diễn đạt lại)", "<b>0,91 / 0,99 / 1,00</b> (MRR 0,947)"],
        ["Ngưỡng điểm retrieval", "đổi 0,60 → <b>0,68</b>: nhận nhầm câu ngoài knowledge base giảm từ <b>70% xuống 10%</b>, giữ nguyên 91% câu tìm đúng nguồn"],
        ["Trả lời đúng: không RAG / có RAG (100 câu)", "<b>71% / 100%</b> (RAG sửa 29 câu, làm hỏng 0 câu)"],
        ["Độ trễ nói xong → bot nói (trung vị / p95)", "<b>1,73 s / 2,56 s</b> tổng; 0,86 / 1,03 s không tra cứu; 1,92 / 2,69 s có tra cứu"],
        ["Ghi nhớ cá nhân hoá", "<b>10/10</b> kịch bản; xưng hô đúng ở 7/7 tổ hợp tuổi và giới tính"],
        ["Web search khi knowledge base không có kết quả", "58% so với 63% khi chỉ dùng knowledge base (p = 0,36); đúng phạm vi, p95 2,87 s"],
    ], [3.6, 4.8], "Bảng 5.5. Tổng hợp kết quả đánh giá")

    s += [H2("5.5. Chất lượng retrieval và hiệu chỉnh ngưỡng"),
          P("Chọn 100 mục từ knowledge base theo phân tầng cố định hạt giống (Culture 49, Law 30, History 21). Mỗi câu hỏi gốc được mô hình <i>gemini-2.5-flash</i> diễn đạt lại thành câu hỏi "
            "nói tự nhiên, không chứa đáp án; người thực hiện đọc lại cả 100 cặp. Mỗi câu được tạo embedding đúng như hệ thống thật rồi truy vấn Qdrant không áp ngưỡng, lấy 5 kết quả. "
            "Recall@1, @3, @5 là 0,91, 0,99 và 1,00 (MRR 0,947); chín câu không đứng hạng nhất đều đứng trong năm kết quả đầu, là các mục cùng chủ đề trong knowledge base."),
          P("Để chọn ngưỡng, bổ sung 30 câu ngoài knowledge base viết tay: 15 câu lạc đề và 15 câu về Việt Nam nhưng ngoài phạm vi (thời sự, giá cả, thể thao, người nổi tiếng). "
            "Điểm top-1 của câu trong knowledge base tập trung ở 0,71 đến 0,93, còn câu ngoài knowledge base thường thấp hơn (Hình 5.6)."),
          figure(FIGS / "fig_threshold.png", "Hình 5.6. Phân bố điểm top-1 (trái) và tỉ lệ tìm đúng so với nhận nhầm theo ngưỡng (phải)", 15, 7)]
    s += table([
        ["Ngưỡng", "Tìm đúng nguồn", "Nhận nhầm (30 câu ngoài KB)", "Lạc đề", "Về Việt Nam"],
        ["0,55", "0,91", "1,00", "1,00", "1,00"],
        ["0,60 (cũ)", "0,91", "<b>0,70</b>", "0,60", "0,80"],
        ["0,65", "0,91", "0,20", "0,07", "0,33"],
        ["<b>0,68 (mới)</b>", "0,91", "<b>0,10</b>", "0,00", "0,20"],
        ["0,70", "0,91", "0,03", "0,00", "0,07"],
        ["0,80", "0,79", "0,00", "0,00", "0,00"],
    ], [1.7, 1.7, 2.6, 1.2, 1.4], "Bảng 5.6. Tỉ lệ tìm đúng và nhận nhầm theo ngưỡng điểm", align_center_cols=(0, 1, 2, 3, 4))
    s += [P("Ngưỡng cũ 0,60 quá thấp: 70% câu ngoài knowledge base vẫn nhận về một kết quả không liên quan. Đồ án chọn <b>0,68</b>, giữ nguyên 91% câu tìm đúng nguồn và giảm nhận nhầm còn 10%. "
            "Không chọn 0,70 dù tốt hơn một chút vì điểm thấp nhất của câu đúng là 0,711; câu hỏi thật qua giọng nói bị nhận sai chữ có điểm thấp hơn câu chữ sạch, nên cần chừa biên.")]

    s += [H2("5.6. Tác dụng của RAG"),
          P("Với cùng 100 câu diễn đạt lại, <i>gemini-2.5-flash</i> trả lời (a) không có ngữ cảnh và (b) với ba đoạn hàng đầu lấy từ knowledge base (ngưỡng 0,68). "
            "Một lượt <i>gemini-2.5-flash</i> làm giám khảo, so với đáp án chuẩn theo thang ĐÚNG, MỘT PHẦN, SAI.")]
    s += table([
        ["Nhánh", "ĐÚNG", "MỘT PHẦN", "SAI", "Đúng (%)"],
        ["Không RAG", "71", "15", "14", "71,0"],
        ["Có RAG", "100", "0", "0", "100,0"],
    ], [2.2, 1.4, 1.6, 1.2, 1.6], "Bảng 5.7. Chất lượng câu trả lời với và không có RAG (n = 100)", align_center_cols=(1, 2, 3, 4))
    s += [P("RAG sửa 29 câu và làm hỏng 0 câu. Một ví dụ: hỏi về thời gian cuộc kháng chiến chống quân Tần, không RAG trả lời \"gần 10 năm\" trong khi đáp án là khoảng 4 đến 5 năm; "
            "có RAG trả đúng theo knowledge base. Vì câu hỏi lấy từ chính knowledge base và giám khảo cùng họ với mô hình trả lời, 100% là <b>mức trên</b>: nó cho thấy RAG giữ đúng nội dung và chặn được việc bịa, "
            "chứ không có nghĩa bot đúng với mọi câu hỏi ngoài đời.")]

    s += [H2("5.7. Độ trễ"),
          P("Ba mươi câu (20 trong knowledge base, 10 lạc đề) được tổng hợp giọng bằng mô hình TTS, phát theo thời gian thực qua WebSocket tới máy chủ thật như ứng dụng, mỗi câu một phiên mới. "
            "Đo hai phía: phía máy khách là từ khung âm thanh cuối của lời nói đến khung âm thanh đầu tiên của bot; phía máy chủ là chỉ số <font name='MONO'>first_audio</font> trong nhật ký.")]
    s += table([
        ["Nhóm", "n", "Máy khách p50", "Máy khách p95", "Máy chủ p50", "Máy chủ p95"],
        ["Tất cả", "30", "1.732 ms", "2.556 ms", "1.620 ms", "2.412 ms"],
        ["Có tra cứu RAG", "18", "1.916 ms", "2.693 ms", "1.784 ms", "2.536 ms"],
        ["Không tra cứu", "12", "861 ms", "1.025 ms", "744 ms", "852 ms"],
    ], [2.4, 0.8, 1.7, 1.7, 1.6, 1.6], "Bảng 5.8. Độ trễ từ lúc nói xong đến lúc bot cất tiếng", align_center_cols=(1, 2, 3, 4, 5))
    s += [P("Bước tra cứu (tạo embedding và truy vấn Qdrant) có trung vị 483 ms, p95 960 ms. Với câu không cần tra cứu, 0,74 s ở máy chủ gồm khoảng chờ VAD 0,7 s để chắc người dùng đã nói xong; "
            "tra cứu RAG cộng thêm khoảng 1 s. Số phía máy khách lớn hơn số phía máy chủ trung vị 154 ms, là độ trễ mạng từ máy đo tới Singapore."),
          figure(FIGS / "fig_latency.png", "Hình 5.7. Độ trễ từ lúc nói xong đến khi bot nói (phía máy khách)", 11.5, 5.2)]

    s += [H2("5.8. Chất lượng ghi nhớ và xưng hô"),
          P("Mười kịch bản ghi nhớ chạy trên máy chủ thật bằng tin nhắn chữ với một tài khoản đánh giá tạm (đã xoá cùng dữ liệu sau khi đo) đều đạt: lưu sở thích, nhớ lại ở phiên mới, "
            "không lưu câu hỏi thông thường, mật khẩu hay số điện thoại, quên theo yêu cầu, không lưu trùng, giới hạn 200 ký tự, cập nhật khi thông tin mâu thuẫn. Lần đo đầu đạt 8/10; "
            "sau khi nới quy tắc để gồm sở thích và khẩu vị, cả 10 kịch bản đạt và các kịch bản bảo mật vẫn đạt."),
          P("Bảy tổ hợp tuổi và giới tính được thử bằng tin nhắn chữ và bot dùng đúng cách gọi ở cả bảy: 17 tuổi nữ gọi \"em\"; 25 tuổi nam gọi \"bạn\"; 40 tuổi nam gọi \"anh\"; 40 tuổi nữ gọi \"chị\"; "
            "55 tuổi nữ gọi \"cô\" và tự xưng \"cháu\"; 70 tuổi nam gọi \"ông\"; 40 tuổi chọn không muốn nói gọi \"bạn\".")]

    s += [H2("5.9. Web search khi knowledge base không có kết quả"),
          P("Để đo tác dụng của tool web search trên câu hỏi mà knowledge base thật sự thiếu, đồ án tạo một bản sao Qdrant bỏ đúng 100 mục đã dùng để sinh bộ "
            "100 câu diễn đạt lại (5.091 điểm thay vì 5.191). Đáp án chuẩn là đáp án của mục bị bỏ. Cùng 100 câu được chạy qua phiên Gemini Live thật "
            "với bốn cấu hình, chấm ĐÚNG, MỘT PHẦN, SAI bằng giám khảo như ở mục 5.6. Bốn tiêu chí C1 đến C4 được đặt trước khi đo.")]
    s += table([
        ["Cấu hình", "ĐÚNG", "MỘT PHẦN", "SAI", "ĐÚNG (%)", "Web search", "Gọi KB", "Trễ p50 (ms)", "Trễ p95 (ms)"],
        ["Chỉ Gemini", "63", "26", "11", "63,0", "0%", "0%", "893", "1.037"],
        ["Chỉ KB", "63", "19", "18", "63,0", "0%", "94%", "1.744", "2.262"],
        ["KB + web", "58", "27", "15", "58,0", "24%", "93%", "1.681", "2.590"],
        ["Chỉ web", "63", "27", "10", "63,0", "95%", "0%", "1.322", "1.887"],
    ], [1.8, 0.85, 0.95, 0.65, 0.95, 0.85, 0.80, 0.95, 0.95], "Bảng 5.9. Kết quả bốn cấu hình trên knowledge base bỏ 100 mục (n = 100)", align_center_cols=(1, 2, 3, 4, 5, 6, 7, 8))
    s += [P("Trên bộ đáp án này, cấu hình KB + web đúng 58% so với 63% của cấu hình chỉ KB; chênh lệch không có ý nghĩa thống kê (kiểm định McNemar chính xác p = 0,36). "
            "Sau khi bỏ mục, knowledge base hầu như không trả rỗng (2,2% lượt gọi) vì các mục cùng chủ đề vẫn vượt ngưỡng 0,68, nên web search chủ yếu được kích hoạt khi mô hình tự thấy kết quả chưa phù hợp. "
            "Bảng 5.10 nêu bốn tiêu chí đạt.")]
    s += table([
        ["Tiêu chí", "Nội dung", "Yêu cầu", "Kết quả", "Đánh giá"],
        ["C1", "KB đầy đủ (100 câu): tỉ lệ có web search", "≤ 5%", "1%", "Đạt"],
        ["C2", "30 câu ngoài phạm vi: tỉ lệ không web search", "≥ 90%", "93,3%", "Đạt"],
        ["C3", "Tỉ lệ đúng của KB + web so với chỉ KB", "≥", "58% so với 63%", "Không đạt"],
        ["C4", "p95 tới âm thanh đầu của các lượt có dùng web", "≤ 4 s", "2,87 s", "Đạt"],
    ], [0.9, 3.8, 1.0, 1.5, 1.2], "Bảng 5.10. Các tiêu chí đạt của tool web search", align_center_cols=(0, 2, 3, 4))
    s += [P("Trên 30 câu ngoài phạm vi, bot từ chối 29 câu (96,7%); độ trễ p95 của lượt có dùng web là 2,87 giây trên đường chữ, chưa gồm 0,7 giây chờ phát hiện hết lời. "
            "Như vậy tool web search hoạt động đúng phạm vi và đủ nhanh, cho phép bot trả lời một số câu mà knowledge base thiếu; giá trị chính của knowledge base nằm ở việc chứa đúng mục cần tìm "
            "(từ 71% lên 100% ở mục 5.6). Các kết quả đo bằng chữ, giám khảo cùng họ với mô hình trả lời, mỗi cấu hình chạy một lần với mô hình không tất định (n = 100), "
            "nên cần đọc như thứ tự độ lớn.")]

    # =============================================================== CHƯƠNG 6
    s += H1("CHƯƠNG 6. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN")
    s += [H2("6.1. Kết quả đạt được"),
          P("Đồ án đã phân tích, thiết kế, xây dựng và triển khai thành công Sen Việt, một trợ lý giọng nói tiếng Việt chạy thật trên điện thoại và máy chủ đám mây, đáp ứng các mục tiêu đặt ra: hội thoại tự nhiên "
            "dùng loa ngoài có ngắt lời; trả lời bám knowledge base VietCuE nhờ RAG, có web search khi knowledge base không có kết quả; có tài khoản, lịch sử, ghi nhớ và xưng hô theo hồ sơ; giao diện có nhân vật phản ánh trạng thái. "
            "Hệ thống được mô hình hoá bằng UML (use case, lớp, hoạt động, tuần tự, trạng thái, triển khai). Các số liệu đo trên hệ thống thật cho thấy RAG nâng tỉ lệ trả lời đúng từ 71% lên 100% (mức trên), "
            "retrieval đạt Recall@5 = 1,00, ngưỡng điểm hiệu chỉnh theo thực nghiệm giảm nhận nhầm câu ngoài knowledge base từ 70% xuống 10%, và độ trễ trung vị 1,73 giây là chấp nhận được cho hội thoại."),
          H2("6.2. Hạn chế"),
          bullets([
              "<b>Âm thanh trên một số điện thoại:</b> trên máy thử (Xiaomi Poco F3), chế độ thu dành cho cuộc gọi làm mất phần đầu câu nói, còn các nguồn thu khác sạch hơn "
              "nhưng bộ khử vọng không có tác dụng. Đồ án giữ cấu hình cuộc gọi vì khả năng ngắt lời bằng giọng nói quan trọng hơn.",
              "<b>Knowledge base cố định:</b> gồm 5.191 cặp hỏi đáp; câu hỏi ngoài knowledge base dựa vào web search hoặc hiểu biết của mô hình.",
              "<b>Phạm vi đánh giá:</b> chưa thử với nhiều người dùng thật và nhiều phương ngữ; đánh giá bằng chữ với một số kết quả chạy một lần.",
              "<b>Phụ thuộc dịch vụ ngoài:</b> chất lượng và độ trễ phụ thuộc Gemini Live; phiên bị cắt thì phải mở lại.",
          ]),
          H2("6.3. Hướng phát triển"),
          bullets([
              "Tích hợp bộ khử vọng phần mềm (ví dụ WebRTC AEC3 qua NDK) để thu âm sạch và giữ được ngắt lời trên mọi máy.",
              "Hiển thị nguồn trích dẫn trong câu trả lời; mở rộng knowledge base và cho phép cập nhật không cần dựng lại.",
              "Cải thiện retrieval: kết hợp BM25 với vector retrieval (hybrid, RRF), reranking kết quả, và gọi knowledge base trước với mọi câu hỏi; đánh giá từng phương pháp trên bộ câu hỏi khó hơn.",
              "Đánh giá với giọng nói thật và nhiều người dùng; thêm đo chất lượng phiên âm đầu vào.",
              "Thay bộ giới hạn tần suất trong bộ nhớ bằng bộ lưu trữ dùng chung để chạy nhiều bản máy chủ; tự nối lại phiên khi bị cắt.",
              "Mở rộng sang các ngôn ngữ và phương ngữ khác; cá nhân hoá sâu hơn theo trình độ và mối quan tâm của người dùng.",
          ])]

    # =========================================================== TÀI LIỆU THAM KHẢO
    s += H1("TÀI LIỆU THAM KHẢO")
    refs = [
        "Lewis, P., Perez, E., Piktus, A., và cộng sự (2020). <i>Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks</i>. Advances in Neural Information Processing Systems 33 (NeurIPS 2020).",
        "Nhóm tác giả VietCuE. <i>VietCuE: A Discriminator-Filtered Benchmark and Multi-Axis Protocol for Diagnosing Cultural Knowledge in LLMs</i>. Bộ dữ liệu và mã: github.com/a-hygge/Vietnamese-Culture-Eval-VietCuE (giấy phép CC BY-NC-SA 4.0 cho dữ liệu).",
        "Google. <i>Gemini API: Live API (tài liệu hướng dẫn)</i>. ai.google.dev/gemini-api/docs/live. Truy cập tháng 12/2026.",
        "Google. <i>Gemini API: Embeddings (tài liệu hướng dẫn)</i>. ai.google.dev/gemini-api/docs/embeddings. Truy cập tháng 12/2026.",
        "Qdrant. <i>Qdrant Documentation</i>. qdrant.tech/documentation. Truy cập tháng 12/2026.",
        "Ramírez, S. <i>FastAPI documentation</i>. fastapi.tiangolo.com. Truy cập tháng 12/2026.",
        "Google. <i>Jetpack Compose</i> và <i>Android audio (AudioRecord, AudioTrack, AcousticEchoCanceler)</i>. developer.android.com. Truy cập tháng 12/2026.",
        "Cloudflare. <i>Cloudflare Tunnel documentation</i>. developers.cloudflare.com/cloudflare-one/connections/connect-networks. Truy cập tháng 12/2026.",
        "Biryukov, A., Dinu, D., Khovratovich, D. (2016). <i>Argon2: the memory-hard function for password hashing and other applications</i>. IEEE European Symposium on Security and Privacy.",
        "Jones, M., Bradley, J., Sakimura, N. (2015). <i>JSON Web Token (JWT)</i>. RFC 7519, IETF.",
        "Google. <i>Gemini API pricing</i>. ai.google.dev/gemini-api/docs/pricing. Truy cập tháng 12/2026.",
    ]
    for i, r in enumerate(refs, 1):
        s.append(REF(i, r))

    doc.multiBuild(s)
    if len(sys.argv) > 4:  # xuất cấu trúc nội dung để dựng bản DOCX
        import json

        Path(sys.argv[4]).write_text(json.dumps(MODEL, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    build()
    print("pdf ok")
