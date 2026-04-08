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
