"""audit logs

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-19

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.UUID(as_uuid=True), nullable=True),
        sa.Column("conversation_id", sa.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column(
            "detail",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_audit_user_time", "audit_logs", ["user_id", "created_at"], unique=False
    )
    op.create_index(
        "idx_audit_action_time", "audit_logs", ["action", "created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("idx_audit_action_time", table_name="audit_logs")
    op.drop_index("idx_audit_user_time", table_name="audit_logs")
    op.drop_table("audit_logs")
