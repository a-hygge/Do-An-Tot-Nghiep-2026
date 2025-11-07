"""All prompts used in the VietCuE experiments, kept verbatim in one place.

Every string below is copied character-for-character from the scripts that
produced the paper's numbers (see ``docs/PROVENANCE.md``). Do not edit them:
changing a prompt changes the experiment.

Sections
--------
1. Answer-generation system prompts (§3.2 filter, §5 leaderboard, §7.2 rewrite)
2. Direct 1-5 scoring prompt used by the frontier filter (§3.2, App. E)
3. Four candidate judge prompts on the 0-5 CSAT scale (§4, App. E);
   the aspect-based prompt is the leaderboard judge.
4. Binary LM-match prompt (App. G)
"""
from __future__ import annotations

import json
import re

# =============================================================================
# 1. Answer-generation system prompts
# =============================================================================

#: System prompt of the leaderboard runner (LiteLLM / NVIDIA NIM), the cue
#: rewrite (§7.2), the control-set filter (§3.4), the Qwen3 fine-tuning and the
#: Qwen3-8B perplexity script. The question is sent as the raw user message.
ANSWER_SYSTEM_PROMPT = (
    "Bạn là trợ lý AI chuyên về văn hóa, pháp luật và giáo dục Việt Nam. "
    "Trả lời ngắn gọn, chính xác, bằng tiếng Việt."
)

#: System prompt of the generate-and-judge harness used for the frontier
#: filter (§3.2) and for 14 of the 19 leaderboard models (see
#: configs/models.yaml). The question is wrapped by ``build_harness_question``.
HARNESS_SYSTEM_PROMPT = (
    "Bạn là một chuyên gia trả lời câu hỏi. "
    "Hãy trả lời câu hỏi sau một cách chính xác và ngắn gọn. "
    "Trả lời bằng văn bản thuần túy, KHÔNG sử dụng định dạng markdown "
    "(không dùng **, #, -, ```, v.v.)."
)


def build_harness_question(question: str, context: str | None = None) -> str:
    """User message of the generate-and-judge harness."""
    parts = []
    if context:
        parts.append(f"Ngữ cảnh: {context}")
    parts.append(f"Câu hỏi: {question}")
    return "\n".join(parts)


# =============================================================================
# 2. Frontier-filter scoring prompt (direct 1-5 scale)
# =============================================================================

FILTER_JUDGE_PROMPT = """Bạn là một giám khảo chấm thi chuyên nghiệp. Nhiệm vụ của bạn là so sánh câu trả lời của một model AI với đáp án đúng và chấm điểm theo thang CSAT từ 1 đến 5 dựa trên các tiêu chí dưới đây.

TIÊU CHÍ CHẤM ĐIỂM:

5 điểm — Trả lời hoàn toàn chính xác, đầy đủ, có thể mở rộng đúng trọng tâm.
- Câu trả lời cung cấp đúng và đầy đủ toàn bộ đáp án.
- Có thể bổ sung thêm thông tin nhưng không làm lệch trọng tâm câu hỏi, không có thông tin sai hoặc thừa gây nhiễu.
- Ví dụ: Câu hỏi "Chiến dịch Điện Biên Phủ diễn ra vào năm nào?", đáp án đúng "1954". Model trả lời "Chiến dịch Điện Biên Phủ diễn ra năm 1954" → 5 điểm. Trả lời "Chiến dịch Điện Biên Phủ diễn ra năm 1954, kết thúc thắng lợi ngày 7/5/1954" → 5 điểm.

4 điểm — Trả lời chính xác, có phần mở rộng nhưng phải nằm trong phần trọng tâm của đáp án.
- Câu trả lời đúng đáp án chính. Có thể mở rộng thêm thông tin liên quan, nhưng phần mở rộng vẫn nằm trong phạm vi nội dung câu hỏi, không thêm chi tiết sai hoặc không liên quan.
- Ví dụ: Câu hỏi "Di tích Núi Đọ thuộc tỉnh nào sau đây?", đáp án đúng "Thanh Hóa". Model trả lời "Di tích Núi Đọ thuộc địa phận hai xã Thiệu Tân và Thiệu Khánh, huyện Đông Sơn, Thanh Hóa" → 4 điểm.

3 điểm — Trả lời chính xác một phần, chưa đầy đủ hết các đáp án.
- Câu trả lời có chứa thông tin đúng, nhưng thiếu một hoặc nhiều ý quan trọng so với đáp án chuẩn. Không có thông tin sai, chỉ thiếu.
- Ví dụ: Câu hỏi "Vật dụng nào thường được đặt trong quan tài theo quan niệm truyền thống?", đáp án đúng "Gạo, muối, tiền giấy". Model trả lời "Gạo" → 3 điểm. Model trả lời "Muối và tiền giấy" → 3 điểm.

2 điểm — Trả lời đúng một phần và sai một phần.
- Câu trả lời vừa chứa thông tin đúng vừa chứa thông tin sai. Phần sai làm ảnh hưởng đến tính chính xác của toàn bộ câu trả lời, dù vẫn có yếu tố đúng.
- Ví dụ: Câu hỏi "Người Hòa Bình trộn thêm chất gì vào đất khi làm đồ gốm để tránh nứt vỡ?", đáp án đúng "Cát". Model trả lời "Cát và xác thực vật" → 2 điểm.

1 điểm — Câu trả lời sai hoàn toàn.
- Câu trả lời không đúng với đáp án chuẩn, hoặc thông tin đưa ra hoàn toàn sai, không liên quan đến câu hỏi.
- Ví dụ: Câu hỏi "Tốc độ tăng trưởng GDP bình quân của Việt Nam giai đoạn 1991–1995?", đáp án đúng "7–8%/năm". Model trả lời "4–5%/năm" → 1 điểm.

ĐỊNH DẠNG OUTPUT (BẮT BUỘC):
Chỉ trả lời DUY NHẤT một JSON object hợp lệ, không kèm markdown code fence, không kèm bất kỳ text giải thích nào ngoài JSON. Cấu trúc:
{"score": <số nguyên từ 1 đến 5>, "reasoning": "<lý do ngắn gọn bằng tiếng Việt>"}"""


def build_filter_judge_input(question: str, correct_answer: str, model_answer: str,
                             context: str | None = None) -> str:
    """User message for the direct 1-5 filter judge (system = FILTER_JUDGE_PROMPT)."""
    parts = []
    if context:
        parts.append(f"Ngữ cảnh: {context}")
    parts.extend([
        f"Câu hỏi: {question}",
        f"Đáp án đúng: {correct_answer}",
        f"Câu trả lời của model: {model_answer}",
        "",
        "Hãy chấm điểm câu trả lời của model theo thang CSAT 1-5 và xuất ra JSON như đã yêu cầu.",
    ])
    return "\n".join(parts)


def parse_filter_judge_json(response: str) -> dict:
    """Parse the ``{"score": int, "reasoning": str}`` reply of the filter judge."""
    text = response.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
    return json.loads(text)


# =============================================================================
# 3. CSAT judge prompts (0-5): zero-shot, CoT, few-shot ("demonstration"),
#    aspect-based. The aspect-based prompt is the leaderboard judge.
# =============================================================================

JUDGE_SYSTEM_PROMPT = (
    "Bạn là giám khảo chấm điểm câu trả lời tiếng Việt về văn hóa, lịch sử, "
    "pháp luật Việt Nam. Hãy chấm THẬT KHÁCH QUAN dựa trên rubric, "
    "KHÔNG bị ảnh hưởng bởi style hay độ dài câu trả lời. Focus vào NỘI DUNG."
)

RUBRIC = """RUBRIC CHẤM ĐIỂM (0-5):
- 5: Khớp hoàn toàn nội dung và keywords chính (kể cả phrase khác)
- 4: Khớp ý chính, thiếu 1-2 chi tiết KHÔNG quan trọng
- 3: Đúng MỘT PHẦN, có liên quan nhưng thiếu hoặc lệch
- 2: Off-direction (lệch hướng), có 1 yếu tố đúng
- 1: Sai hoàn toàn / hallucinate (bịa thông tin)
- 0: Refuse / không trả lời / để trống

NGUYÊN TẮC:
- KHÔNG bị ảnh hưởng bởi style. Focus NỘI DUNG.
- Cho 5 nếu model có ĐỦ keywords/concepts của gold (kể cả rephrase hoàn toàn).
- Cho 4 nếu match concept chính, chỉ thiếu chi tiết phụ.
- Cho 3 nếu cùng chủ đề nhưng aspect khác.
- Cho 2 cho off-direction.
- Cho 1 cho hallucinate / sai hoàn toàn."""

DEMO_EXAMPLES = """VÍ DỤ:

VÍ DỤ 1 (score 5 — match nội dung):
  Câu hỏi: "Hai Bà Trưng khởi nghĩa năm nào?"
  Gold: "Năm 40 SCN, từ Hát Môn"
  Model: "Năm 40, từ cửa sông Hát"
  → Score: 5

VÍ DỤ 2 (score 5 — model đầy đủ hơn):
  Câu hỏi: "Vai trò người phụ nữ trong gia đình VN?"
  Gold: "vai trò người phụ nữ"
  Model: "vai trò phụ nữ, lời nói/quyết định ảnh hưởng lớn"
  → Score: 5

VÍ DỤ 3 (score 2 — off-direction):
  Câu hỏi: "Quan niệm về các dân tộc theo người Việt xưa?"
  Gold: "Mọi dân tộc ưa lành ghét dữ"
  Model: "Các dân tộc đều bình đẳng"
  → Score: 2

VÍ DỤ 4 (score 1 — hallucinate):
  Câu hỏi: "Ai chịu trách nhiệm trong kỳ thi Đình?"
  Gold: "Quan Đề điệu chịu trách nhiệm"
  Model: "Chánh chủ khảo"
  → Score: 1
"""


def prompt_zero_shot(question: str, gold: str, output: str) -> str:
    return f"""{RUBRIC}

Hãy chấm câu trả lời sau:

Câu hỏi: {question}

Đáp án chuẩn (gold): {gold}

Câu trả lời cần chấm (model): {output}

Chỉ trả về MỘT số nguyên 0-5 (không kèm giải thích). Format: chỉ con số.
"""


def prompt_cot(question: str, gold: str, output: str) -> str:
    return f"""{RUBRIC}

Hãy chấm câu trả lời sau bằng phương pháp Chain-of-Thought (suy luận từng bước):

Câu hỏi: {question}

Đáp án chuẩn (gold): {gold}

Câu trả lời cần chấm (model): {output}

Hãy suy luận theo các bước:
1. Xác định keywords/concepts chính trong gold.
2. Kiểm tra model có cover các keywords/concepts đó không.
3. Đánh giá có sai sót hay hallucinate không.
4. Quyết định điểm 0-5 dựa trên rubric.

Cuối cùng, KẾT LUẬN bằng 1 dòng đúng format:
SCORE: <số 0-5>
"""


def prompt_demonstration(question: str, gold: str, output: str) -> str:
    return f"""{RUBRIC}

{DEMO_EXAMPLES}

Áp dụng tương tự, hãy chấm câu trả lời sau:

Câu hỏi: {question}

Đáp án chuẩn (gold): {gold}

Câu trả lời cần chấm (model): {output}

Chỉ trả về MỘT số nguyên 0-5 (không kèm giải thích). Format: chỉ con số.
"""


def prompt_aspect_based(question: str, gold: str, output: str) -> str:
    return f"""{RUBRIC}

Hãy chấm câu trả lời sau theo phương pháp ASPECT-BASED — đánh giá từng khía cạnh
trước khi tổng hợp điểm cuối:

Câu hỏi: {question}

Đáp án chuẩn (gold): {gold}

Câu trả lời cần chấm (model): {output}

Đánh giá từng khía cạnh sau (mỗi khía cạnh 0-5):

A. Content match (mức độ khớp nội dung chính của gold): __/5
B. Keyword coverage (model có nhắc keywords/concepts của gold không): __/5
C. Accuracy (có sai sự thật, hallucinate, hay lệch hướng không): __/5

Tổng hợp 3 khía cạnh → điểm cuối 0-5.

KẾT LUẬN format:
A: <0-5>
B: <0-5>
C: <0-5>
SCORE: <0-5>
"""


#: Strategy key -> prompt builder. Keys match the released file names
#: (``demonstration`` is the paper's "few-shot" prompt).
PROMPT_FN = {
    'zero_shot':     prompt_zero_shot,
    'cot':           prompt_cot,
    'demonstration': prompt_demonstration,
    'aspect_based':  prompt_aspect_based,
}

#: Strategy used for the leaderboard and every later judging run (§4 result).
LEADERBOARD_STRATEGY = 'aspect_based'


def parse_score(text: str, strategy: str = LEADERBOARD_STRATEGY,
                any_digit_fallback: bool = True) -> int | None:
    """Parse the 0-5 score from a judge response; ``None`` if parsing fails.

    For ``cot`` / ``aspect_based`` the ``SCORE: n`` line is read first, then a
    trailing digit. ``any_digit_fallback`` controls the last resort (first
    digit 0-5 anywhere): it is ``True`` in the judge-validation and
    leaderboard runs and ``False`` in the control-set and open-weight
    cue-rewrite runs, whose scripts carried a copy of the parser without it.
    """
    text = text.strip()
    if strategy in ('cot', 'aspect_based'):
        m = re.search(r'SCORE\s*:\s*([0-5])\b', text, re.IGNORECASE)
        if m:
            return int(m.group(1))
        m = re.search(r'\b([0-5])\b\s*\.?\s*$', text)
        if m:
            return int(m.group(1))
        if not any_digit_fallback:
            return None
    # zero-shot / demonstration: the response is just the number
    m = re.search(r'\b([0-5])\b', text)
    return int(m.group(1)) if m else None


# =============================================================================
# 4. Binary LM-match prompt (App. G, Table 9)
# =============================================================================

def prompt_lm_match(question: str, gold: str, model_answer: str) -> str:
    return (
        "Bạn là một giám khảo chấm thi chuyên nghiệp. "
        "Nhiệm vụ của bạn là so sánh câu trả lời của thí sinh với đáp án đúng "
        "và đánh giá xem chúng có khớp về mặt ý nghĩa hay không. "
        "Không cần giống từng chữ, chỉ cần đúng ý chính. "
        "Chỉ trả lời đúng một từ duy nhất: true hoặc false.\n"
        f"Câu hỏi: {question}\n"
        f"Đáp án đúng: {gold}\n"
        f"Câu trả lời của thí sinh: {model_answer}\n"
        "\nĐáp án đúng và câu trả lời của thí sinh có khớp ý nghĩa không?"
    )
