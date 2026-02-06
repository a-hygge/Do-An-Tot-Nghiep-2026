from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# Cấu hình Argon2id theo khuyến nghị OWASP: m=19 MiB, t=2, p=1 (nhẹ RAM cho t3.small).
_hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)
_dummy_hash: str | None = None


def configure_for_tests() -> None:
    """Tham số băm rất nhẹ để test chạy nhanh."""
    global _hasher, _dummy_hash
    _hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    _dummy_hash = None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def burn_hash(password: str) -> None:
    """Tốn thời gian tương đương một lần xác minh, dùng khi email không tồn tại (chống dò theo thời gian)."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _hasher.hash("dummy-password")
    verify_password(_dummy_hash, password)
