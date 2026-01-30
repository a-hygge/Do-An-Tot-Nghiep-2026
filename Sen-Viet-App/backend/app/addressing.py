"""Cách xưng hô của bot theo năm sinh và giới tính của người dùng (spec 2026-12-05-ho-so-xung-ho)."""
from dataclasses import dataclass

GENDERS = ("male", "female", "undisclosed")
MIN_BIRTH_YEAR = 1930
MIN_AGE = 5


@dataclass(frozen=True)
class Address:
    bot: str  # bot tự xưng
    user: str  # bot gọi người dùng


NEUTRAL = Address("mình", "bạn")


def valid_birth_year(year: int, now_year: int) -> bool:
    return MIN_BIRTH_YEAR <= year <= now_year - MIN_AGE


def address_for(birth_year: int | None, gender: str | None, now_year: int) -> Address:
    """Bot đóng vai hướng dẫn viên nữ trẻ: ngang tuổi thì mình – bạn, lớn tuổi hơn thì em/cháu – anh/chị/chú/cô/ông/bà."""
    if birth_year is None or gender not in ("male", "female"):
        return NEUTRAL
    age = now_year - birth_year
    male = gender == "male"
    if age < 18:
        return Address("chị", "em")
    if age <= 30:
        return NEUTRAL
    if age <= 44:
        return Address("em", "anh" if male else "chị")
    if age <= 64:
        return Address("cháu", "chú" if male else "cô")
    return Address("cháu", "ông" if male else "bà")


def given_name(display_name: str) -> str:
    """Người Việt gọi bằng tên (từ cuối của họ tên)."""
    parts = display_name.split()
    return parts[-1] if parts else ""
