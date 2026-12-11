"""Staff registration requests awaiting administrator approval.

Revision ID: 0004_reg_requests
Revises: 0003_report_cards
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_reg_requests"
down_revision = "0003_report_cards"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "registration_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(80), nullable=False, unique=True),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("requested_role", sa.String(30), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("review_note", sa.String(500)),
    )
    op.create_index(
        "ix_registration_requests_username", "registration_requests", ["username"], unique=True
    )
    op.create_index("ix_registration_requests_status", "registration_requests", ["status"])


def downgrade() -> None:
    op.drop_table("registration_requests")
