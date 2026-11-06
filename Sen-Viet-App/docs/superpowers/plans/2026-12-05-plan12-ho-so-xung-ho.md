# Plan 12: Hồ sơ xưng hô (năm sinh, giới tính) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Trong dự án này việc code được giao cho `agy` (xem "Cách thực thi").

**Goal:** Người dùng khai năm sinh và giới tính (đăng ký, màn hồ sơ một lần, màn Tài khoản); backend tính cặp xưng hô theo bảng trong spec và đưa vào prompt để cô Hương xưng hô đúng thay vì gọi mọi người là "anh".

**Architecture:** Backend thêm hai cột `birth_year`, `gender` vào `users`, một hàm thuần `address_for` tính cặp xưng hô, và dựng đoạn "Xưng hô" trong prompt của mỗi phiên. Android thêm hai thành phần chọn dùng chung (bánh xe năm sinh kiểu iOS, chọn giới tính) gắn vào form đăng ký, một màn "Hoàn thiện hồ sơ" bắt buộc một lần cho ai chưa có, và một dòng sửa trong màn Tài khoản.

**Tech Stack:** Python/FastAPI/SQLAlchemy/Alembic/pytest; Kotlin/Jetpack Compose/JUnit.

**Spec:** `docs/superpowers/specs/2026-12-05-ho-so-xung-ho-design.md` (đọc trước khi làm; bảng xưng hô ở mục 3).

## Cách thực thi

Việc code giao cho `agy` chạy nền theo ba lượt, mỗi lượt một commit cho mỗi task:

- Lượt A (backend): Task 1, 2, 3.
- Lượt B (Android nền tảng): Task 4, 5, 6.
- Lượt C (Android màn hình): Task 7, 8.
- Task 9 (Claude): kiểm chứng độc lập, deploy, thử thực tế.

Quy tắc cho agy: không sửa `docs/`; không in hay commit bí mật hoặc `.env`; **gặp kết quả bất ngờ thì DỪNG và báo cáo**, không tự xoay xở; mỗi task một commit; cuối lượt in `git log --oneline` và dòng tổng kết test. Lệnh test backend: `cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest -q` (cần Docker Desktop và Postgres dev đang chạy; báo lỗi kết nối DB thì dừng). Lệnh test Android: `cd android && ./gradlew.bat testDebugUnitTest`. Số test hiện có: 233 backend, 170 Android.

## Cấu trúc tệp

Backend:
- Tạo `backend/app/addressing.py`: `Address`, `NEUTRAL`, `GENDERS`, `valid_birth_year`, `address_for`, `given_name`.
- Tạo `backend/migrations/versions/0004_profile.py`.
- Sửa `backend/app/models.py` (User), `backend/app/auth/service.py` (payload, register, update_profile), `backend/app/auth/routes.py`, `backend/app/prompts.py`, `backend/app/main.py`.
- Tests: tạo `backend/tests/test_addressing.py`; sửa `test_auth_service.py`, `test_auth_routes.py`, `test_prompts.py`, `test_main.py`, `test_db_schema.py` (nếu cần).

Android (đường dẫn gốc `android/app/src/main/java/com/example/vnculturevoicebot/`, viết tắt `…/`):
- Tạo `…/auth/Gender.kt`, `…/ui/components/BirthYearRange.kt`, `…/ui/components/BirthYearWheel.kt`, `…/ui/components/GenderSelector.kt`, `…/ui/auth/CompleteProfileViewModel.kt`, `…/ui/auth/CompleteProfileScreen.kt`, `…/ui/account/ProfileEditDialog.kt`.
- Sửa `…/auth/AuthModels.kt`, `…/auth/AuthApi.kt`, `…/auth/AuthRepository.kt`, `…/auth/SessionManager.kt`, `…/ui/auth/RegisterViewModel.kt`, `…/ui/auth/RegisterScreen.kt`, `…/ui/AppRoot.kt`, `…/ui/HomeScreen.kt`, `…/ui/account/AccountScreen.kt`.
- Tests dưới `android/app/src/test/java/com/example/vnculturevoicebot/` (viết tắt `test/…`): `auth/HttpAuthApiTest.kt`, `auth/AuthRepositoryTest.kt`, `auth/SessionManagerTest.kt`, `auth/Fakes.kt`, `ui/auth/FakeAuthRepository.kt`, `ui/auth/RegisterViewModelTest.kt`, tạo `ui/components/BirthYearRangeTest.kt`, `ui/auth/CompleteProfileViewModelTest.kt`.

---

## Lượt A: Backend

### Task 1: Hàm xưng hô `addressing.py`

**Files:**
- Create: `backend/app/addressing.py`
- Test: `backend/tests/test_addressing.py`

- [ ] **Step 1: Viết test (sẽ lỗi vì chưa có module)**

Tạo `backend/tests/test_addressing.py`:

```python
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
```

- [ ] **Step 2: Chạy để thấy lỗi**

Run: `cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_addressing.py -q`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.addressing'`.

- [ ] **Step 3: Viết `backend/app/addressing.py`**

```python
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
```

- [ ] **Step 4: Chạy test, phải đạt**

Run: `cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_addressing.py -q`
Expected: tất cả PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/addressing.py backend/tests/test_addressing.py
git commit -m "feat(backend): hàm tính cặp xưng hô theo năm sinh và giới tính"
```

### Task 2: Cột hồ sơ, đăng ký và API cập nhật

**Files:**
- Create: `backend/migrations/versions/0004_profile.py`
- Modify: `backend/app/models.py` (class `User`), `backend/app/auth/service.py` (`_user_payload`, `register`, thêm `update_profile`), `backend/app/auth/routes.py` (`RegisterBody`, thêm `ProfileBody` và `PATCH /me/profile`)
- Test: `backend/tests/test_auth_service.py`, `backend/tests/test_auth_routes.py`, `backend/tests/test_db_schema.py`

- [ ] **Step 1: Migration**

Tạo `backend/migrations/versions/0004_profile.py`:

```python
"""profile: users.birth_year, users.gender

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("birth_year", sa.SmallInteger(), nullable=True))
    op.add_column("users", sa.Column("gender", sa.String(12), nullable=True))
    op.create_check_constraint(
        "ck_users_gender", "users", "gender IS NULL OR gender IN ('male','female','undisclosed')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_gender", "users", type_="check")
    op.drop_column("users", "gender")
    op.drop_column("users", "birth_year")
```

- [ ] **Step 2: Model**

Trong `backend/app/models.py`, thêm vào `User` (sau `google_sub`) và `__table_args__` (class `User` hiện chưa có `__table_args__`, thêm mới giống `EmailOtp`):

```python
    __table_args__ = (
        CheckConstraint("gender IS NULL OR gender IN ('male','female','undisclosed')", name="ck_users_gender"),
    )
    ...
    birth_year: Mapped[int | None] = mapped_column(SmallInteger)
    gender: Mapped[str | None] = mapped_column(String(12))
```

và thêm `SmallInteger` vào dòng `from sqlalchemy import ...`. Đọc `backend/tests/conftest.py` và `test_db_schema.py` để biết schema test dựng bằng `Base.metadata` hay bằng alembic; giữ hai nơi khớp nhau.

- [ ] **Step 3: Viết test service và route (sẽ lỗi)**

Trong `backend/tests/test_auth_service.py` và `test_auth_routes.py`: mọi chỗ gọi `register(...)` hoặc POST `/auth/register` hiện có phải thêm `birth_year=2000, gender="female"` (service) hay `"birth_year": 2000, "gender": "female"` (route, kể cả hàm `register_and_login`). Thêm các test sau (điều chỉnh tên fixture cho khớp tệp):

```python
# test_auth_routes.py
async def test_register_requires_valid_profile(api, mailer):
    base = {"email": EMAIL, "password": PASSWORD, "display_name": "Lan"}
    assert (await api.post("/auth/register", json=base)).status_code == 400  # thiếu hồ sơ
    bad_year = {**base, "birth_year": 1900, "gender": "female"}
    assert (await api.post("/auth/register", json=bad_year)).status_code == 400
    this_year = datetime.now(timezone.utc).year
    too_young = {**base, "birth_year": this_year, "gender": "female"}
    assert (await api.post("/auth/register", json=too_young)).status_code == 400
    bad_gender = {**base, "birth_year": 2000, "gender": "khac"}
    assert (await api.post("/auth/register", json=bad_gender)).status_code == 400


async def test_profile_is_saved_and_returned(api, mailer):
    tokens = await register_and_login(api, mailer)  # đã đăng ký với 2000 / female
    assert tokens["user"]["birth_year"] == 2000
    assert tokens["user"]["gender"] == "female"
    assert tokens["user"]["profile_complete"] is True
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    me = (await api.get("/me", headers=headers)).json()
    assert me["birth_year"] == 2000 and me["gender"] == "female" and me["profile_complete"] is True


async def test_patch_profile(api, mailer):
    tokens = await register_and_login(api, mailer)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await api.patch("/me/profile", json={"birth_year": 1975, "gender": "male"}, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["birth_year"] == 1975 and body["gender"] == "male" and body["profile_complete"] is True
    assert (await api.get("/me", headers=headers)).json()["birth_year"] == 1975


async def test_patch_profile_rejects_bad_values_and_bad_token(api, mailer):
    tokens = await register_and_login(api, mailer)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert (await api.patch("/me/profile", json={"birth_year": 1800, "gender": "male"}, headers=headers)).status_code == 400
    assert (await api.patch("/me/profile", json={"birth_year": 1990, "gender": "x"}, headers=headers)).status_code == 400
    assert (await api.patch("/me/profile", json={"birth_year": 1990, "gender": "male"})).status_code == 401


async def test_google_user_has_incomplete_profile(api):
    response = await api.post("/auth/google", json={"id_token": "x"})
    assert response.status_code == 200
    user = response.json()["user"]
    assert user["birth_year"] is None and user["gender"] is None and user["profile_complete"] is False
```

Trong `test_auth_service.py` thêm test đăng ký lại tài khoản chưa xác minh sẽ cập nhật hồ sơ (đăng ký hai lần cùng email, lần hai đổi `birth_year`/`gender`, xác minh email rồi kiểm tra payload có giá trị lần hai). Nếu route Google dùng `FakeGoogle` ở fixture `api` khác với ví dụ trên thì chỉnh cho đúng cách tệp hiện làm.

- [ ] **Step 4: Chạy để thấy lỗi**

Run: `cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_auth_routes.py tests/test_auth_service.py -q`
Expected: FAIL (thiếu tham số, thiếu trường).

- [ ] **Step 5: Sửa service**

Trong `backend/app/auth/service.py`:

```python
from app.addressing import GENDERS, valid_birth_year
```

Sửa `_user_payload`:

```python
def _user_payload(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "birth_year": user.birth_year,
        "gender": user.gender,
        "profile_complete": user.birth_year is not None and user.gender is not None,
    }
```

Đổi chữ ký và thân `register`:

```python
    async def register(
        self, email: str, password: str, display_name: str, birth_year: int, gender: str, ip: str
    ) -> None:
        email = email.strip().lower()
        name = display_name.strip()
        if not 1 <= len(name) <= MAX_NAME_LENGTH:
            raise AuthError("invalid_request")
        self._check_profile(birth_year, gender)
        ...
            if user is None:
                user = User(
                    email=email, display_name=name, password_hash=password_hash,
                    birth_year=birth_year, gender=gender,
                )
                session.add(user)
                await session.flush()
            else:
                user.password_hash = password_hash
                user.display_name = name
                user.birth_year = birth_year
                user.gender = gender
```

Thêm vào phần "hồ sơ":

```python
    def _check_profile(self, birth_year: int, gender: str) -> None:
        if gender not in GENDERS or not valid_birth_year(birth_year, self._clock().year):
            raise AuthError("invalid_request")

    async def update_profile(self, user_id: uuid.UUID, birth_year: int, gender: str) -> dict:
        self._check_profile(birth_year, gender)
        async with self._sf() as session:
            user = await session.get(User, user_id)
            if user is None:
                raise AuthError("invalid_token")
            user.birth_year = birth_year
            user.gender = gender
            await session.commit()
            return _user_payload(user)
```

(Giữ nguyên mọi phần còn lại của `register`; `self._clock()` trả `datetime` có múi giờ UTC.)

- [ ] **Step 6: Sửa routes**

Trong `backend/app/auth/routes.py`:

```python
class RegisterBody(BaseModel):
    email: EmailStr
    password: str
    display_name: str
    birth_year: int
    gender: Literal["male", "female", "undisclosed"]


class ProfileBody(BaseModel):
    birth_year: int
    gender: Literal["male", "female", "undisclosed"]
```

Sửa lời gọi trong route `register`:

```python
    await _service(request).register(
        body.email, body.password, body.display_name, body.birth_year, body.gender, ip=client_ip(request)
    )
```

Tách phần xác thực của `/me` thành hàm dùng chung và thêm route:

```python
def _user_id(request: Request) -> uuid.UUID:
    try:
        claims = authenticate_header(request.headers.get("authorization"), request.app.state.settings.jwt_secret)
    except TokenError as exc:
        raise AuthError("invalid_token") from exc
    return claims.user_id


@router.get("/me")
async def me(request: Request) -> dict:
    return await _service(request).get_user(_user_id(request))


@router.patch("/me/profile")
async def update_profile(body: ProfileBody, request: Request) -> dict:
    return await _service(request).update_profile(_user_id(request), body.birth_year, body.gender)
```

(thêm `import uuid` nếu chưa có). Kiểm tra `validation_error` handler hiện có trả 400 cho body sai kiểu; nếu trả mã khác thì các test ở Step 3 phải theo đúng mã hiện hành của `invalid_request`.

- [ ] **Step 7: Chạy toàn bộ test backend**

Run: `cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest -q`
Expected: tất cả PASS (233 cũ + test mới của Task 1 và 2). Chạy thêm vòng migration trên Postgres dev: `cd backend && .venv/Scripts/alembic -x ... upgrade head` theo cách `test_db_schema.py` hay `conftest.py` đang dùng, rồi `downgrade 0003` và `upgrade head` một lần để chắc downgrade chạy được.

- [ ] **Step 8: Commit**

```bash
git add backend/migrations/versions/0004_profile.py backend/app backend/tests
git commit -m "feat(backend): lưu năm sinh và giới tính, API cập nhật hồ sơ"
```

### Task 3: Đưa xưng hô vào prompt của phiên

**Files:**
- Modify: `backend/app/prompts.py`, `backend/app/main.py`
- Test: `backend/tests/test_prompts.py`, `backend/tests/test_main.py`

- [ ] **Step 1: Viết test prompt**

Trong `backend/tests/test_prompts.py`: xoá hai test của commit `1f359dc` (`test_system_prompt_enforces_neutral_addressing`, `test_build_system_prompt_name_section_keeps_neutral_addressing`) và thêm:

```python
from app.addressing import NEUTRAL, Address
from app.prompts import SYSTEM_PROMPT, build_system_prompt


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
```

Chỉnh các test cũ trong tệp nếu chúng giả định thứ tự đoạn hay nội dung đã đổi.

- [ ] **Step 2: Chạy để thấy lỗi**

Run: `cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_prompts.py -q`
Expected: FAIL.

- [ ] **Step 3: Sửa `backend/app/prompts.py`**

Xoá dòng quy tắc `7. Xưng hô trung tính ...` khỏi `SYSTEM_PROMPT` (giữ nguyên các quy tắc 1–6) và đoạn "Có thể gọi là ... KHÔNG dùng đại từ theo giới tính" trong `build_system_prompt`. Thêm:

```python
from app.addressing import NEUTRAL, Address, given_name

FORBIDDEN_WHEN_NEUTRAL = ("anh", "chị", "em", "ông", "bà", "cô", "chú")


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
```

Đổi chữ ký và thân:

```python
def build_system_prompt(name: str, memories: Sequence[tuple[int, str]], address: Address = NEUTRAL) -> str:
    sections = [SYSTEM_PROMPT]
    clean_name = _single_line(name)
    if clean_name:
        sections.append(
            f"Người dùng đang trò chuyện với bạn tên là {clean_name}. "
            "Thỉnh thoảng gọi tên một cách tự nhiên, đừng lặp lại ở mỗi câu."
        )
    sections.append(_address_section(address, given_name(clean_name)))
    ...  # phần ghi nhớ và MEMORY_RULES giữ nguyên
```

- [ ] **Step 4: Test nối vào phiên**

Đọc `backend/app/main.py` (khoảng dòng 100–170) và `backend/tests/test_main.py` để biết cách test hiện bắt `instruction` truyền cho `live_factory`. Sửa `main.py` ở chỗ dựng prompt:

```python
from datetime import datetime, timezone
from app.addressing import address_for, NEUTRAL

            profile: dict = {}
            try:
                profile = await app.state.auth.get_user(claims.user_id)
            except Exception as exc:
                log_event("profile_load_failed", session_id=session_id, error=type(exc).__name__)
            address = address_for(
                profile.get("birth_year"), profile.get("gender"), datetime.now(timezone.utc).year
            )
            ...
            instruction = build_system_prompt(claims.name, [(m.id, m.content) for m in items], address)
```

(thêm `address=f"{address.bot}/{address.user}"` vào `log_event("session_start", ...)`, không ghi năm sinh hay giới tính). Nếu `app.state.auth` có thể vắng trong test, bọc bằng `getattr(app.state, "auth", None)`. Thêm test trong `test_main.py` theo mẫu các test WebSocket hiện có: tạo người dùng có hồ sơ (qua service hay trực tiếp DB: năm sinh `năm_nay − 40`, giới tính `male`), mở `/ws/voice`, bắt `instruction` và khẳng định chứa `gọi người dùng là "anh"`; thêm một test người dùng không có hồ sơ → chứa `gọi người dùng là "bạn"`.

- [ ] **Step 5: Chạy toàn bộ test backend**

Run: `cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest -q`
Expected: tất cả PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app backend/tests
git commit -m "feat(backend): xưng hô theo hồ sơ người dùng trong prompt của phiên"
```

---

## Lượt B: Android nền tảng

### Task 4: Mô hình, API, repository, session

**Files:**
- Create: `…/auth/Gender.kt`
- Modify: `…/auth/AuthModels.kt`, `…/auth/AuthApi.kt`, `…/auth/AuthRepository.kt`, `…/auth/SessionManager.kt`
- Test: `test/…/auth/HttpAuthApiTest.kt`, `AuthRepositoryTest.kt`, `SessionManagerTest.kt`, `Fakes.kt`, `ui/auth/FakeAuthRepository.kt`

- [ ] **Step 1: `Gender.kt`**

```kotlin
package com.example.vnculturevoicebot.auth

enum class Gender(val wire: String, val label: String) {
    MALE("male", "Nam"),
    FEMALE("female", "Nữ"),
    UNDISCLOSED("undisclosed", "Không muốn nói");

    companion object {
        fun fromWire(value: String?): Gender? = entries.firstOrNull { it.wire == value }
    }
}
```

- [ ] **Step 2: `UserDto`**

Trong `AuthModels.kt`:

```kotlin
@Serializable
data class UserDto(
    val id: String,
    val email: String,
    @SerialName("display_name") val displayName: String,
    @SerialName("birth_year") val birthYear: Int? = null,
    val gender: String? = null,
    @SerialName("profile_complete") val profileComplete: Boolean = false,
)
```

Thêm vào `AuthMessages`: `const val GENDER_REQUIRED = "Vui lòng chọn giới tính."`.

- [ ] **Step 3: Viết test (sẽ lỗi vì chưa biên dịch được)**

- `HttpAuthApiTest`: thêm test `register` gửi thân JSON chứa `"birth_year":2001` và `"gender":"female"`; test `updateProfile` gửi `PATCH /me/profile` với header `Authorization: Bearer abc`, thân `{"birth_year":1975,"gender":"male"}`, và phân tích phản hồi có `birth_year`, `gender`, `profile_complete`; test phân tích `UserDto` khi phản hồi không có ba trường mới (mặc định null/false). Theo đúng cách các test hiện có trong tệp dựng MockWebServer.
- `SessionManagerTest`: thêm test `updateUser` thay `user` khi đang `LoggedIn` và không làm gì khi `LoggedOut`.
- `AuthRepositoryTest`: thêm test `register` truyền năm sinh, giới tính xuống API; test `updateProfile` lấy access token, gọi API rồi gọi `session.updateUser` với kết quả; test gặp 401 thì làm mới token và thử lại một lần (theo mẫu `HistoryRepositoryTest` nếu có).
- Cập nhật `Fakes.kt` (fake `AuthApi`) và `FakeAuthRepository` cho chữ ký mới (xem bước sau).

- [ ] **Step 4: Sửa `AuthApi.kt`**

```kotlin
interface AuthApi {
    suspend fun register(email: String, password: String, displayName: String, birthYear: Int, gender: String)
    ...
    suspend fun updateProfile(accessToken: String, birthYear: Int, gender: String): UserDto
}
```

Trong `HttpAuthApi`:

```kotlin
    override suspend fun register(email: String, password: String, displayName: String, birthYear: Int, gender: String) {
        post(
            "/auth/register",
            buildJsonObject {
                put("email", email)
                put("password", password)
                put("display_name", displayName)
                put("birth_year", birthYear)
                put("gender", gender)
            },
        )
    }

    override suspend fun updateProfile(accessToken: String, birthYear: Int, gender: String): UserDto {
        val body = buildJsonObject {
            put("birth_year", birthYear)
            put("gender", gender)
        }
        val request = Request.Builder()
            .url(base + "/me/profile")
            .header("Authorization", "Bearer $accessToken")
            .patch(body.toString().toRequestBody(jsonType))
            .build()
        val text = client.executeApi(request, json)
        return try {
            json.decodeFromString(UserDto.serializer(), text)
        } catch (e: SerializationException) {
            throw ApiException(CODE_BAD_RESPONSE, AuthMessages.GENERIC)
        }
    }
```

(thêm import `kotlinx.serialization.json.put` nếu cần cho `Int`.)

- [ ] **Step 5: Sửa `AuthRepository.kt` và `SessionManager.kt`**

`AuthRepository` interface:

```kotlin
    suspend fun register(email: String, password: String, displayName: String, birthYear: Int, gender: Gender)
    suspend fun updateProfile(birthYear: Int, gender: Gender)
```

`DefaultAuthRepository`:

```kotlin
    override suspend fun register(email: String, password: String, displayName: String, birthYear: Int, gender: Gender) {
        api.register(email, password, displayName, birthYear, gender.wire)
    }

    override suspend fun updateProfile(birthYear: Int, gender: Gender) {
        val user = authed { api.updateProfile(it, birthYear, gender.wire) }
        session.updateUser(user)
    }

    /** 401 thì làm mới access token và thử lại đúng một lần (cùng cách `DefaultHistoryRepository`). */
    private suspend fun <T> authed(call: suspend (String) -> T): T {
        try {
            return call(session.accessToken(false))
        } catch (e: ApiException) {
            if (e.status != 401) throw e
        }
        return call(session.accessToken(true))
    }
```

`SessionManager`:

```kotlin
    /** Cập nhật thông tin người dùng đang đăng nhập (ví dụ sau khi sửa hồ sơ). */
    suspend fun updateUser(user: UserDto) {
        mutex.withLock {
            if (_state.value is AuthState.LoggedIn) _state.value = AuthState.LoggedIn(user)
        }
    }
```

`FakeAuthRepository`: cập nhật `register` ghi `record("register:$email:$displayName:$birthYear:${gender.wire}")` và thêm `updateProfile` ghi `record("profile:$birthYear:${gender.wire}")`. Sửa mọi chỗ khác gọi `register(...)` trong test và code để biên dịch (RegisterViewModel sẽ được hoàn thiện ở Task 6; tạm truyền `birthYear = 2000, gender = Gender.UNDISCLOSED` để biên dịch được, Task 6 thay bằng giá trị thật).

- [ ] **Step 6: Chạy test**

Run: `cd android && ./gradlew.bat testDebugUnitTest`
Expected: PASS toàn bộ.

- [ ] **Step 7: Commit**

```bash
git add android
git commit -m "feat(android): mô hình, API và repository cho hồ sơ năm sinh, giới tính"
```

### Task 5: Thành phần chọn năm sinh và giới tính

**Files:**
- Create: `…/ui/components/BirthYearRange.kt`, `…/ui/components/BirthYearWheel.kt`, `…/ui/components/GenderSelector.kt`
- Test: `test/…/ui/components/BirthYearRangeTest.kt`

- [ ] **Step 1: Viết test logic (sẽ lỗi)**

```kotlin
package com.example.vnculturevoicebot.ui.components

import org.junit.Assert.assertEquals
import org.junit.Test

class BirthYearRangeTest {
    @Test
    fun rangeFollowsCurrentYear() {
        val years = BirthYearRange.years(2026)
        assertEquals(1930, years.first())
        assertEquals(2021, years.last())
        assertEquals(92, years.size)
    }

    @Test
    fun indexAndYearRoundTrip() {
        assertEquals(0, BirthYearRange.indexOf(1930, 2026))
        assertEquals(70, BirthYearRange.indexOf(2000, 2026))
        assertEquals(2000, BirthYearRange.yearAt(70, 2026))
        assertEquals(91, BirthYearRange.indexOf(2021, 2026))
    }

    @Test
    fun outOfRangeIsClamped() {
        assertEquals(0, BirthYearRange.indexOf(1900, 2026))
        assertEquals(91, BirthYearRange.indexOf(2026, 2026))
        assertEquals(1930, BirthYearRange.yearAt(-3, 2026))
        assertEquals(2021, BirthYearRange.yearAt(500, 2026))
    }

    @Test
    fun defaultYearIsInsideRange() {
        assertEquals(2000, BirthYearRange.defaultYear(2026))
        assertEquals(2000, BirthYearRange.defaultYear(2023))
        assertEquals(1990, BirthYearRange.defaultYear(1995)) // 2000 vượt năm lớn nhất (1990) nên bị kẹp
    }
}
```

- [ ] **Step 2: Chạy để thấy lỗi** — `cd android && ./gradlew.bat testDebugUnitTest --tests "*BirthYearRangeTest*"` → lỗi biên dịch.

- [ ] **Step 3: `BirthYearRange.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

/** Phạm vi năm sinh cho bánh xe chọn: từ 1930 đến (năm hiện tại − 5), khớp với backend. */
object BirthYearRange {
    const val MIN_YEAR = 1930
    const val MIN_AGE = 5
    private const val PREFERRED_DEFAULT = 2000

    fun maxYear(currentYear: Int): Int = currentYear - MIN_AGE

    fun years(currentYear: Int): List<Int> = (MIN_YEAR..maxYear(currentYear)).toList()

    fun defaultYear(currentYear: Int): Int = PREFERRED_DEFAULT.coerceIn(MIN_YEAR, maxYear(currentYear))

    fun indexOf(year: Int, currentYear: Int): Int = year.coerceIn(MIN_YEAR, maxYear(currentYear)) - MIN_YEAR

    fun yearAt(index: Int, currentYear: Int): Int = (MIN_YEAR + index).coerceIn(MIN_YEAR, maxYear(currentYear))
}
```


- [ ] **Step 4: `BirthYearWheel.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.snapping.rememberSnapFlingBehavior
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.vnculturevoicebot.ui.theme.Background
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Primary
import kotlinx.coroutines.flow.distinctUntilChanged
import java.time.Year
import kotlin.math.abs

private val ItemHeight = 44.dp
private const val VisibleItems = 5

/** Bánh xe chọn năm sinh kiểu iOS: cuộn dọc, dòng giữa là giá trị đang chọn, tự bắt vào dòng gần nhất. */
@Composable
fun BirthYearWheel(
    year: Int,
    onYearChange: (Int) -> Unit,
    modifier: Modifier = Modifier,
    currentYear: Int = Year.now().value,
) {
    val years = remember(currentYear) { BirthYearRange.years(currentYear) }
    val listState = rememberLazyListState(initialFirstVisibleItemIndex = BirthYearRange.indexOf(year, currentYear))
    val fling = rememberSnapFlingBehavior(lazyListState = listState)
    val haptic = LocalHapticFeedback.current
    val itemHeightPx = with(LocalDensity.current) { ItemHeight.toPx() }
    val centered by remember {
        derivedStateOf {
            val extra = if (listState.firstVisibleItemScrollOffset > itemHeightPx / 2) 1 else 0
            (listState.firstVisibleItemIndex + extra).coerceIn(0, years.lastIndex)
        }
    }

    LaunchedEffect(centered) {
        val picked = BirthYearRange.yearAt(centered, currentYear)
        if (picked != year) {
            haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
            onYearChange(picked)
        }
    }

    Box(
        modifier = modifier
            .fillMaxWidth()
            .height(ItemHeight * VisibleItems),
        contentAlignment = Alignment.Center,
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(ItemHeight)
                .padding(horizontal = 8.dp)
                .background(Primary.copy(alpha = 0.10f), RoundedCornerShape(12.dp)),
        )
        LazyColumn(
            state = listState,
            flingBehavior = fling,
            modifier = Modifier.fillMaxWidth().height(ItemHeight * VisibleItems),
            contentPadding = androidx.compose.foundation.layout.PaddingValues(vertical = ItemHeight * (VisibleItems / 2)),
        ) {
            itemsIndexed(years) { index, value ->
                val distance = abs(index - centered)
                Box(
                    modifier = Modifier.fillMaxWidth().height(ItemHeight),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = value.toString(),
                        style = MaterialTheme.typography.titleLarge.copy(
                            fontSize = if (distance == 0) 24.sp else 20.sp,
                            fontWeight = if (distance == 0) FontWeight.Bold else FontWeight.Normal,
                        ),
                        color = if (distance == 0) OnSurface else Muted,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.alpha(
                            when (distance) {
                                0 -> 1f
                                1 -> 0.7f
                                else -> 0.35f
                            },
                        ),
                    )
                }
            }
        }
        // Mờ dần ở hai đầu cho cảm giác bánh xe.
        Box(
            Modifier.fillMaxWidth().height(ItemHeight * 2).align(Alignment.TopCenter)
                .background(Brush.verticalGradient(listOf(Background, Background.copy(alpha = 0f)))),
        )
        Box(
            Modifier.fillMaxWidth().height(ItemHeight * 2).align(Alignment.BottomCenter)
                .background(Brush.verticalGradient(listOf(Background.copy(alpha = 0f), Background))),
        )
    }
}
```

Lưu ý khi thực thi: nếu `Background` không có trong `ui.theme`, dùng màu nền đúng của màn (xem `AccountScreen` import `Background`). Hai lớp mờ không nhận chạm (dùng `Modifier.pointerInput` không cần: `Box` không có bắt sự kiện cuộn nên cuộn xuyên qua; kiểm tra bằng cách cuộn thử trên máy ở Task 9). Biên dịch bằng `./gradlew.bat assembleDebug`, sửa các import thiếu (ví dụ `PaddingValues`, `align` trong `BoxScope`).

- [ ] **Step 5: `GenderSelector.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.auth.Gender
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnPrimary
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Outline
import com.example.vnculturevoicebot.ui.theme.Primary

/** Ba lựa chọn giới tính trên một hàng; `selected` null nghĩa là chưa chọn. */
@Composable
fun GenderSelector(
    selected: Gender?,
    onSelect: (Gender) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Gender.entries.forEach { gender ->
            GenderOption(gender, gender == selected, enabled) { onSelect(gender) }
        }
    }
}

@Composable
private fun RowScope.GenderOption(gender: Gender, isSelected: Boolean, enabled: Boolean, onClick: () -> Unit) {
    val shape = RoundedCornerShape(12.dp)
    Box(
        modifier = Modifier
            .weight(1f)
            .height(48.dp)
            .clip(shape)
            .background(if (isSelected) Primary else androidx.compose.ui.graphics.Color.Transparent)
            .border(BorderStroke(1.dp, if (isSelected) Primary else Outline), shape)
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = gender.label,
            style = MaterialTheme.typography.bodyMedium,
            color = if (isSelected) OnPrimary else if (enabled) OnSurface else Muted,
            textAlign = TextAlign.Center,
        )
    }
}
```

Nếu `OnPrimary` không có trong `ui.theme`, dùng `Color.White` hoặc màu chữ trên nút chính mà `AppButton` đang dùng.

- [ ] **Step 6: Chạy test và biên dịch**

Run: `cd android && ./gradlew.bat testDebugUnitTest --tests "*BirthYearRangeTest*"` rồi `./gradlew.bat assembleDebug`
Expected: test PASS; biên dịch thành công.

- [ ] **Step 7: Commit**

```bash
git add android
git commit -m "feat(android): bánh xe chọn năm sinh kiểu iOS và chọn giới tính"
```

### Task 6: Form đăng ký có năm sinh và giới tính

**Files:**
- Modify: `…/ui/auth/RegisterViewModel.kt`, `…/ui/auth/RegisterScreen.kt`
- Test: `test/…/ui/auth/RegisterViewModelTest.kt`

- [ ] **Step 1: Viết test (sẽ lỗi)**

Thêm vào `RegisterViewModelTest` (cập nhật hàm `fill` hiện có để gọi thêm `vm.onGenderChange(Gender.FEMALE)`):

```kotlin
    @Test
    fun requiresGender() {
        fill()
        vm.onGenderChange(null)
        vm.register()
        assertEquals(AuthMessages.GENDER_REQUIRED, vm.state.value.error)
        assertTrue(repository.calls.isEmpty())
    }

    @Test
    fun defaultBirthYearIs2000() {
        assertEquals(2000, vm.state.value.birthYear)
    }

    @Test
    fun registerSendsProfile() = runBlocking {
        fill()
        vm.onBirthYearChange(1975)
        vm.onGenderChange(Gender.MALE)
        vm.register()
        withTimeout(2000) { vm.events.first() }
        assertEquals(listOf("register:lan@example.com:Lan:1975:male"), repository.calls)
    }
```

(Cập nhật các test hiện có để kỳ vọng chuỗi lời gọi mới `register:...:2000:female`.)

- [ ] **Step 2: Sửa ViewModel**

```kotlin
data class RegisterUiState(
    val displayName: String = "",
    val email: String = "",
    val password: String = "",
    val birthYear: Int = BirthYearRange.defaultYear(Year.now().value),
    val gender: Gender? = null,
    val loading: Boolean = false,
    val error: String? = null,
)

    fun onBirthYearChange(value: Int) = _state.update { it.copy(birthYear = value, error = null) }
    fun onGenderChange(value: Gender?) = _state.update { it.copy(gender = value, error = null) }
```

Trong `register()`, sau kiểm tra mật khẩu:

```kotlin
        val gender = current.gender ?: return setError(AuthMessages.GENDER_REQUIRED)
        ...
                repository.register(email, current.password, name, current.birthYear, gender)
```

(import `java.time.Year`, `Gender`, `BirthYearRange`.)

- [ ] **Step 3: Sửa `RegisterScreen`**

Sau ô mật khẩu và trước `MessageText`, thêm:

```kotlin
        Text(
            text = "Năm sinh",
            style = MaterialTheme.typography.labelLarge,
            color = Muted,
        )
        BirthYearWheel(
            year = state.birthYear,
            onYearChange = viewModel::onBirthYearChange,
        )
        Text(
            text = "Giới tính (để Cô Hương xưng hô cho đúng)",
            style = MaterialTheme.typography.labelLarge,
            color = Muted,
        )
        GenderSelector(
            selected = state.gender,
            onSelect = viewModel::onGenderChange,
            enabled = !state.loading,
        )
```

(import `Muted` và hai thành phần.) Cuộn màn nếu `AuthLayout` chưa tự cuộn (kiểm tra; bánh xe cao 220 dp nên màn có thể tràn). Nếu `AuthLayout` không cuộn, bọc nội dung bằng `verticalScroll` theo cách nó đã làm cho các màn dài khác.

- [ ] **Step 4: Chạy test và biên dịch**

Run: `cd android && ./gradlew.bat testDebugUnitTest` rồi `./gradlew.bat assembleDebug`
Expected: PASS toàn bộ; biên dịch thành công.

- [ ] **Step 5: Commit**

```bash
git add android
git commit -m "feat(android): form đăng ký có năm sinh và giới tính"
```

---

## Lượt C: Android màn hình

### Task 7: Màn "Hoàn thiện hồ sơ" một lần

**Files:**
- Create: `…/ui/auth/CompleteProfileViewModel.kt`, `…/ui/auth/CompleteProfileScreen.kt`
- Modify: `…/ui/AppRoot.kt`
- Test: `test/…/ui/auth/CompleteProfileViewModelTest.kt`

- [ ] **Step 1: Viết test**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.Gender
import com.example.vnculturevoicebot.ui.MainDispatcherRule
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class CompleteProfileViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    private val repository = FakeAuthRepository()

    @Test
    fun startsFromExistingValues() {
        val vm = CompleteProfileViewModel(repository, initialBirthYear = 1988, initialGender = Gender.MALE)
        assertEquals(1988, vm.state.value.birthYear)
        assertEquals(Gender.MALE, vm.state.value.gender)
    }

    @Test
    fun startsFromDefaultWhenEmpty() {
        val vm = CompleteProfileViewModel(repository, initialBirthYear = null, initialGender = null)
        assertEquals(2000, vm.state.value.birthYear)
        assertEquals(null, vm.state.value.gender)
    }

    @Test
    fun requiresGender() {
        val vm = CompleteProfileViewModel(repository, null, null)
        vm.submit()
        assertEquals(AuthMessages.GENDER_REQUIRED, vm.state.value.error)
        assertTrue(repository.calls.isEmpty())
    }

    @Test
    fun submitSavesProfile() {
        val vm = CompleteProfileViewModel(repository, null, null)
        vm.onBirthYearChange(1995)
        vm.onGenderChange(Gender.FEMALE)
        vm.submit()
        assertEquals(listOf("profile:1995:female"), repository.calls)
        assertEquals(false, vm.state.value.loading)
    }

    @Test
    fun showsServerError() {
        repository.failure = ApiException("network", AuthMessages.NETWORK)
        val vm = CompleteProfileViewModel(repository, null, null)
        vm.onGenderChange(Gender.MALE)
        vm.submit()
        assertEquals(AuthMessages.NETWORK, vm.state.value.error)
    }
}
```

(Điều chỉnh khởi tạo `ApiException` đúng chữ ký thật trong `AuthModels.kt`; theo cách `RegisterViewModelTest` đã dựng lỗi.)

- [ ] **Step 2: ViewModel**

Xem `FormViewModel` (`launchAction`, `setLoading`, `setError`) và viết theo đúng mẫu `RegisterViewModel`:

```kotlin
package com.example.vnculturevoicebot.ui.auth

data class CompleteProfileUiState(
    val birthYear: Int,
    val gender: Gender?,
    val loading: Boolean = false,
    val error: String? = null,
)

class CompleteProfileViewModel(
    private val repository: AuthRepository,
    initialBirthYear: Int?,
    initialGender: Gender?,
) : FormViewModel() {
    private val _state = MutableStateFlow(
        CompleteProfileUiState(
            birthYear = initialBirthYear ?: BirthYearRange.defaultYear(Year.now().value),
            gender = initialGender,
        ),
    )
    val state: StateFlow<CompleteProfileUiState> = _state.asStateFlow()

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onBirthYearChange(value: Int) = _state.update { it.copy(birthYear = value, error = null) }
    fun onGenderChange(value: Gender?) = _state.update { it.copy(gender = value, error = null) }

    fun submit(onSaved: () -> Unit = {}) {
        val current = _state.value
        if (current.loading) return
        val gender = current.gender ?: return setError(AuthMessages.GENDER_REQUIRED)
        launchAction {
            repository.updateProfile(current.birthYear, gender)
            onSaved()
        }
    }
}
```

(Nếu `launchAction` chạy trên `viewModelScope` với dispatcher chính thì `MainDispatcherRule` làm test chạy đồng bộ như ở `RegisterViewModelTest`.)

- [ ] **Step 3: Màn hình**

`CompleteProfileScreen(viewModel)`: `AuthLayout(pose = MascotPose.GREET, onBack = null)`, tiêu đề "Làm quen nhé", đoạn mô tả "Cho Cô Hương biết năm sinh và giới tính để xưng hô cho đúng. Bạn có thể sửa lại trong mục Tài khoản.", `BirthYearWheel`, `GenderSelector`, `MessageText(error = state.error)`, `AppButton(text = "Tiếp tục", onClick = { viewModel.submit() }, loading = state.loading)`. Không có nút quay lại hay bỏ qua (bắt buộc).

- [ ] **Step 4: `AppRoot`**

Thêm `RootScreen.CompleteProfile` vào enum `RootScreen`; trong `when (auth)`:

```kotlin
        is AuthState.LoggedIn ->
            if ((auth as AuthState.LoggedIn).user.profileComplete) RootScreen.Home else RootScreen.CompleteProfile
```

và nhánh hiển thị:

```kotlin
                RootScreen.CompleteProfile -> {
                    val user = (auth as? AuthState.LoggedIn)?.user ?: lastUser
                    if (user != null) {
                        val vm: CompleteProfileViewModel = viewModel(
                            factory = viewModelFactory {
                                initializer {
                                    CompleteProfileViewModel(
                                        container.authRepository, user.birthYear, Gender.fromWire(user.gender),
                                    )
                                }
                            },
                        )
                        CompleteProfileScreen(vm)
                    }
                }
```

Khi lưu thành công, `SessionManager.updateUser` đổi `profileComplete = true` nên `AppRoot` tự chuyển sang `Home` (Crossfade).

- [ ] **Step 5: Chạy test và biên dịch**

Run: `cd android && ./gradlew.bat testDebugUnitTest` rồi `./gradlew.bat assembleDebug`
Expected: PASS; biên dịch thành công.

- [ ] **Step 6: Commit**

```bash
git add android
git commit -m "feat(android): màn hoàn thiện hồ sơ bắt buộc một lần sau đăng nhập"
```

### Task 8: Sửa hồ sơ trong màn Tài khoản

**Files:**
- Create: `…/ui/account/ProfileEditDialog.kt`
- Modify: `…/ui/account/AccountScreen.kt`, `…/ui/HomeScreen.kt`

- [ ] **Step 1: `ProfileEditDialog`**

Hộp thoại `AlertDialog` có `BirthYearWheel` (khởi đầu từ `user.birthYear ?: default`), `GenderSelector` (khởi đầu từ `Gender.fromWire(user.gender)`), dòng lỗi, nút "Lưu" (gọi `onSave(birthYear, gender)`, vô hiệu khi chưa chọn giới tính hay đang lưu) và "Huỷ". Chữ ký:

```kotlin
@Composable
fun ProfileEditDialog(
    user: UserDto,
    onSave: suspend (birthYear: Int, gender: Gender) -> Unit,
    onDismiss: () -> Unit,
)
```

Bên trong dùng `rememberCoroutineScope`, trạng thái `saving` và `error`; `onSave` ném `ApiException` thì hiển thị `e.message ?: AuthMessages.GENERIC`, thành công thì gọi `onDismiss()`.

- [ ] **Step 2: `AccountScreen`**

Đổi chữ ký thành `AccountScreen(user: UserDto, onUpdateProfile: suspend (Int, Gender) -> Unit, onLogout: () -> Unit)`. Trong `AppCard`, trước dòng "Giới thiệu ứng dụng", thêm một dòng cùng kiểu (icon `AppIcons.User`, chữ "Cách xưng hô", giá trị bên phải: `"${user.birthYear} · ${Gender.fromWire(user.gender)?.label}"` hoặc "Chưa cập nhật", mũi tên `ChevronRight`), kèm `HorizontalDivider`; bấm vào mở `ProfileEditDialog`. Thêm trạng thái `var showProfile by remember { mutableStateOf(false) }`.

- [ ] **Step 3: `HomeScreen`**

Truyền `onUpdateProfile = { year, gender -> container.authRepository.updateProfile(year, gender) }` vào `AccountScreen` (dòng 97 hiện tại).

- [ ] **Step 4: Chạy test và biên dịch**

Run: `cd android && ./gradlew.bat testDebugUnitTest` rồi `./gradlew.bat assembleDebug`
Expected: PASS (170 cũ + test mới của các task trước); biên dịch thành công.

- [ ] **Step 5: Commit**

```bash
git add android
git commit -m "feat(android): sửa năm sinh và giới tính trong màn Tài khoản"
```

---

## Task 9: Kiểm chứng và deploy (Claude làm)

- [ ] **Step 1:** Đọc `git log`, `git diff`, tự chạy `pytest -q` và `./gradlew.bat testDebugUnitTest`, đối chiếu từng yêu cầu trong spec mục 4–5.
- [ ] **Step 2:** Deploy backend bằng `bash deploy/ship.sh` (migration `0004` chạy khi container khởi động); kiểm tra `/health`.
- [ ] **Step 3:** Tạo tài khoản đánh giá tạm trên production, đặt hồ sơ ở các tổ hợp (17 nữ, 25 nam, 40 nam, 40 nữ, 55 nữ, 70 nam, 40 không muốn nói) bằng `PATCH /me/profile`, gửi tin nhắn chữ qua WebSocket và ghi lại cách bot xưng hô; sau đó xoá tài khoản tạm và dữ liệu của nó.
- [ ] **Step 4:** Cài APK lên máy Xiaomi; thử trên máy: đăng ký (bánh xe mượt, bắt đúng dòng giữa), đăng nhập Google tài khoản mới (hiện màn hoàn thiện hồ sơ), tài khoản cũ (hiện màn hoàn thiện hồ sơ), sửa trong Tài khoản, rồi nói chuyện thử xem bot xưng hô đúng.
- [ ] **Step 5:** Cập nhật `docs/demo/kich-ban-demo.md` (chuẩn bị tài khoản demo: tuổi và giới tính ảnh hưởng cách xưng hô) và tệp ghi nhớ dự án.

---

## Tự rà soát với spec

| Mục spec | Task |
|---|---|
| 3 Bảng xưng hô, tên gọi | Task 1 (`address_for`, `given_name`), Task 3 (đoạn "Xưng hô") |
| 4.1 Dữ liệu | Task 2 |
| 4.2 API (register, payload, PATCH, không đưa vào JWT) | Task 2 (token không đổi) |
| 4.3 Xưng hô trong prompt và `main.py`, log | Task 3 |
| 5.1 Mô hình, API, repository, session, `Gender` | Task 4 |
| 5.2 Thành phần chung | Task 5 |
| 5.3 Đăng ký, hoàn thiện hồ sơ, `AppRoot`, Tài khoản | Task 6, 7, 8 |
| 6 Kiểm thử và thử thực tế | Task 1–8 (test), Task 9 |
