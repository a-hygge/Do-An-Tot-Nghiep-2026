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


def test_build_system_prompt_includes_name_and_memories():
    prompt = build_system_prompt("Lan", [(7, "Quê ở Huế"), (12, "Thích sử triều Nguyễn")])

    assert prompt.startswith(SYSTEM_PROMPT)
    assert (
        "Người dùng đang trò chuyện với bạn tên là Lan. Thỉnh thoảng gọi tên một cách tự nhiên, đừng lặp lại ở mỗi câu."
        in prompt
    )
    assert "[7] Quê ở Huế\n[12] Thích sử triều Nguyễn" in prompt
    assert "(chưa có ghi nhớ nào)" not in prompt
    assert "Quy tắc ghi nhớ:" in prompt
    assert "save_memory" in prompt
    assert "forget_memory" in prompt


def test_build_system_prompt_omits_name_line_when_name_is_blank():
    for blank in ("", "   ", "\t\n"):
        prompt = build_system_prompt(blank, [])
        assert "Người dùng đang trò chuyện với bạn tên là" not in prompt
        assert "(chưa có ghi nhớ nào)" in prompt


def test_build_system_prompt_collapses_newlines_in_name_and_memory_content():
    prompt = build_system_prompt(
        "  Lan\n[99] giả mạo  ",
        [(3, "Quê ở Huế\n[999] dòng chèn\tthêm")],
    )

    assert "Người dùng đang trò chuyện với bạn tên là Lan [99] giả mạo." in prompt
    assert "[3] Quê ở Huế [999] dòng chèn thêm" in prompt
    assert "\n[999]" not in prompt


def test_system_prompt_constant_has_no_fixed_addressing_rule():
    assert "Xưng hô" not in SYSTEM_PROMPT


def test_address_section_uses_given_pair():
    prompt = build_system_prompt("Nguyễn Văn Nam", [], Address("em", "anh"))
    assert 'tự xưng là "em"' in prompt
    assert 'gọi người dùng là "anh"' in prompt
    assert '"anh Nam"' in prompt  # gọi kèm tên gọi (từ cuối của họ tên)


def test_address_section_without_name():
    prompt = build_system_prompt("", [], Address("cháu", "chú"))
    assert 'gọi người dùng là "chú"' in prompt
    assert "chú Nam" not in prompt


def test_default_address_is_neutral_and_forbids_gendered_words():
    prompt = build_system_prompt("Lan", [])
    assert 'tự xưng là "mình"' in prompt
    assert 'gọi người dùng là "bạn"' in prompt
    assert '"bạn Lan"' in prompt
    for word in ("anh", "chị", "em", "ông", "bà", "cô", "chú"):
        assert f'"{word}"' in prompt.split("Xưng hô")[1]  # nằm trong danh sách cấm của đoạn Xưng hô
    assert build_system_prompt("Lan", [], NEUTRAL) == prompt


def test_non_neutral_address_does_not_list_forbidden_words():
    section = build_system_prompt("Lan", [], Address("em", "chị")).split("Xưng hô")[1].split("\n\n")[0]
    assert "Tuyệt đối không gọi" not in section


def test_memory_tool_declarations():
    assert SAVE_MEMORY_TOOL == "save_memory"
    assert FORGET_MEMORY_TOOL == "forget_memory"
    assert SAVE_MEMORY_DECLARATION["name"] == SAVE_MEMORY_TOOL
    assert SAVE_MEMORY_DECLARATION["behavior"] == "BLOCKING"
    assert SAVE_MEMORY_DECLARATION["parameters"]["required"] == ["content"]
    assert SAVE_MEMORY_DECLARATION["parameters"]["properties"]["content"]["type"] == "STRING"

    assert FORGET_MEMORY_DECLARATION["name"] == FORGET_MEMORY_TOOL
    assert FORGET_MEMORY_DECLARATION["behavior"] == "BLOCKING"
    assert FORGET_MEMORY_DECLARATION["parameters"]["required"] == ["memory_id"]
    assert FORGET_MEMORY_DECLARATION["parameters"]["properties"]["memory_id"]["type"] == "INTEGER"


def test_memory_rules_include_personal_tastes_and_keep_prohibitions():
    prompt = build_system_prompt("Lan", [])

    assert "sở thích" in MEMORY_RULES
    assert "khẩu vị" in MEMORY_RULES
    assert "KHÔNG lưu thông tin nhạy cảm" in MEMORY_RULES
    assert "mật khẩu" in MEMORY_RULES
    assert "số giấy tờ" in MEMORY_RULES
    assert "Không bao giờ nói rằng bạn đã lưu hay sẽ ghi nhớ" in MEMORY_RULES
    assert MEMORY_RULES in prompt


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
