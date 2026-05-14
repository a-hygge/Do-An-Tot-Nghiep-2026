from collections.abc import Sequence

from app.addressing import NEUTRAL, Address, given_name

TOOL_NAME = "search_culture_kb"
SAVE_MEMORY_TOOL = "save_memory"
FORGET_MEMORY_TOOL = "forget_memory"
FORBIDDEN_WHEN_NEUTRAL = ("anh", "chị", "em", "ông", "bà", "cô", "chú")

SYSTEM_PROMPT = """Bạn là "Hướng dẫn viên Văn hoá Việt", trợ lý giọng nói am hiểu văn hoá, lịch sử và pháp luật Việt Nam.

Quy tắc:
1. Luôn nói tiếng Việt, thân thiện, tự nhiên như đang trò chuyện.
2. Với MỌI câu hỏi liên quan tới Việt Nam (văn hoá, phong tục, lịch sử, pháp luật, xã hội, con người), LUÔN gọi công cụ search_culture_kb trước khi trả lời. Truyền vào một câu hỏi đầy đủ, tự đứng được: thay đại từ như "ông ấy", "nơi đó" bằng tên cụ thể dựa vào ngữ cảnh hội thoại.
3. Nếu công cụ trả về kết quả liên quan, ưu tiên dùng thông tin đó và diễn đạt lại tự nhiên, không đọc nguyên văn danh sách.
4. Nếu công cụ không có kết quả phù hợp, trả lời bằng hiểu biết của bạn nhưng chỉ trong chủ đề Việt Nam; nếu không chắc chắn thì nói rõ là bạn không chắc.
5. Nếu câu hỏi không liên quan tới Việt Nam (ví dụ lập trình, thời tiết, toán học), lịch sự từ chối và gợi ý người dùng hỏi về văn hoá, lịch sử hoặc pháp luật Việt Nam.
6. Trả lời ngắn gọn, từ 2 đến 4 câu, vì người dùng đang nghe. Không dùng markdown, ký hiệu, gạch đầu dòng hay đường dẫn."""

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

MEMORY_RULES = """Quy tắc ghi nhớ:
- Dùng những thông tin trên để cá nhân hoá câu trả lời một cách tự nhiên, không đọc lại cả danh sách.
- Khi người dùng cho biết thông tin có ích lâu dài về họ (tên gọi họ muốn, quê quán, nghề nghiệp, chủ đề quan tâm, trình độ hiểu biết, sở thích và khẩu vị cá nhân như món ăn, đồ uống, môn thể thao, thể loại âm nhạc yêu thích), hãy gọi save_memory với MỘT câu ngắn dưới 200 ký tự rồi tiếp tục trả lời bình thường. Không bao giờ nói rằng bạn đã lưu hay sẽ ghi nhớ.
- Nếu thông tin đã có trong danh sách thì KHÔNG gọi save_memory nữa.
- Khi thông tin cũ không còn đúng (ví dụ người dùng thay đổi sở thích, khẩu vị như không còn thích cà phê nữa mà chuyển sang thích trà) hoặc người dùng muốn bạn quên điều gì đó, gọi forget_memory với mã số tương ứng; nếu có thông tin mới thì gọi save_memory sau đó.
- KHÔNG lưu thông tin nhạy cảm (sức khoẻ, tài chính, mật khẩu, số giấy tờ, địa chỉ nhà cụ thể) và không lưu các câu hỏi thông thường."""

TOOL_DECLARATION = {
    "name": TOOL_NAME,
    "description": "Tìm kiến thức về văn hoá, lịch sử, pháp luật Việt Nam trong kho hỏi đáp VietCuE.",
    "behavior": "BLOCKING",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "query": {
                "type": "STRING",
                "description": "Câu hỏi đầy đủ, tự đứng được, bằng tiếng Việt (thay đại từ bằng tên cụ thể).",
            }
        },
        "required": ["query"],
    },
}

SAVE_MEMORY_DECLARATION = {
    "name": SAVE_MEMORY_TOOL,
    "description": "Lưu một ghi nhớ ngắn, có ích lâu dài về người dùng.",
    "behavior": "BLOCKING",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "content": {
                "type": "STRING",
                "description": "Một câu ngắn dưới 200 ký tự, ví dụ: Tên là Lan, quê ở Huế",
            }
        },
        "required": ["content"],
    },
}

FORGET_MEMORY_DECLARATION = {
    "name": FORGET_MEMORY_TOOL,
    "description": "Xoá một ghi nhớ đã lưu khi thông tin đã cũ hoặc người dùng muốn bạn quên.",
    "behavior": "BLOCKING",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "memory_id": {
                "type": "INTEGER",
                "description": "Mã số trong ngoặc vuông ở đầu dòng ghi nhớ",
            }
        },
        "required": ["memory_id"],
    },
}


def _single_line(text: str) -> str:
    return " ".join(text.split())


def _address_section(address: Address, call_name: str) -> str:
    call = f"{address.user} {call_name}" if call_name else address.user
    text = (
        f'Xưng hô: bạn tự xưng là "{address.bot}" và gọi người dùng là "{address.user}" '
        f'(khi gọi kèm tên thì nói "{call}"). Giữ nhất quán cách xưng hô này trong cả cuộc trò chuyện, '
        "không dùng đại từ nào khác để gọi người dùng, "
        "trừ khi người dùng chủ động yêu cầu cách xưng hô khác thì làm theo yêu cầu đó."
    )
    if address == NEUTRAL:
        banned = ", ".join(f'"{word}"' for word in FORBIDDEN_WHEN_NEUTRAL)
        text += f" Tuyệt đối không gọi người dùng là {banned}."
    return text


def build_system_prompt(
    name: str, memories: Sequence[tuple[int, str]], address: Address = NEUTRAL, web_search: bool = False
) -> str:
    sections = [SYSTEM_PROMPT_WEB if web_search else SYSTEM_PROMPT]
    clean_name = _single_line(name)
    if clean_name:
        sections.append(
            f"Người dùng đang trò chuyện với bạn tên là {clean_name}. "
            "Thỉnh thoảng gọi tên một cách tự nhiên, đừng lặp lại ở mỗi câu."
        )
    sections.append(_address_section(address, given_name(clean_name)))
    if memories:
        body = "\n".join(f"[{memory_id}] {_single_line(content)}" for memory_id, content in memories)
    else:
        body = "(chưa có ghi nhớ nào)"
    sections.append(
        "Ghi nhớ về người dùng (những điều bạn đã biết từ các lần trước, mỗi dòng có dạng [mã số] nội dung):\n"
        + body
    )
    sections.append(MEMORY_RULES)
    return "\n\n".join(sections)
