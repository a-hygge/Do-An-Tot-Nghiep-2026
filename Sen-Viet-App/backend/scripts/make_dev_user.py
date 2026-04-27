"""Tạo (hoặc đặt lại mật khẩu) một tài khoản ĐÃ XÁC MINH trong DB đang chạy, không cần OTP qua email.

Dùng (từ thư mục backend):
  DATABASE_URL=postgresql+asyncpg://voicebot:voicebot@localhost:5433/voicebot \
  PYTHONPATH=. .venv/Scripts/python scripts/make_dev_user.py EMAIL MẬT_KHẨU [TÊN]
"""
import asyncio
import os
import sys
from datetime import datetime, timezone

from sqlalchemy import select

from app.auth.passwords import hash_password
from app.db import make_engine, make_session_factory
from app.models import User


async def main(email: str, password: str, name: str) -> None:
    factory = make_session_factory(make_engine(os.environ["DATABASE_URL"]))
    email = email.strip().lower()
    async with factory() as session:
        user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user is None:
            user = User(email=email, display_name=name)
            session.add(user)
        user.password_hash = hash_password(password)
        user.email_verified_at = user.email_verified_at or datetime.now(timezone.utc)
        await session.commit()
    print(f"OK: {email}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "Dev"))
