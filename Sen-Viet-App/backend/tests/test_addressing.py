import pytest

from app.addressing import NEUTRAL, Address, address_for, given_name, valid_birth_year

NOW = 2026


def by_age(age: int) -> int:
    return NOW - age


@pytest.mark.parametrize(
    "age,gender,expected",
    [
        (5, "male", Address("chị", "em")),
        (17, "male", Address("chị", "em")),
        (17, "female", Address("chị", "em")),
        (18, "male", Address("mình", "bạn")),
        (18, "female", Address("mình", "bạn")),
        (30, "male", Address("mình", "bạn")),
        (31, "male", Address("em", "anh")),
        (31, "female", Address("em", "chị")),
        (44, "male", Address("em", "anh")),
        (44, "female", Address("em", "chị")),
        (45, "male", Address("cháu", "chú")),
        (45, "female", Address("cháu", "cô")),
        (64, "male", Address("cháu", "chú")),
        (64, "female", Address("cháu", "cô")),
        (65, "male", Address("cháu", "ông")),
        (65, "female", Address("cháu", "bà")),
        (96, "female", Address("cháu", "bà")),
    ],
)
def test_address_by_age_and_gender(age, gender, expected):
    assert address_for(by_age(age), gender, NOW) == expected


@pytest.mark.parametrize("age", [10, 17, 25, 40, 50, 70])
def test_undisclosed_is_always_neutral(age):
    assert address_for(by_age(age), "undisclosed", NOW) == NEUTRAL


def test_missing_profile_is_neutral():
    assert address_for(None, None, NOW) == NEUTRAL
    assert address_for(2000, None, NOW) == NEUTRAL
    assert address_for(None, "female", NOW) == NEUTRAL
    assert address_for(2000, "khác", NOW) == NEUTRAL


def test_neutral_pair():
    assert NEUTRAL == Address("mình", "bạn")


def test_valid_birth_year_bounds():
    assert valid_birth_year(1930, NOW)
    assert not valid_birth_year(1929, NOW)
    assert valid_birth_year(NOW - 5, NOW)
    assert not valid_birth_year(NOW - 4, NOW)


@pytest.mark.parametrize(
    "display,expected",
    [
        ("Nguyễn Văn Nam", "Nam"),
        ("Lan", "Lan"),
        ("  Trần   Thị  Hoa  ", "Hoa"),
        ("", ""),
        ("   ", ""),
    ],
)
def test_given_name(display, expected):
    assert given_name(display) == expected
