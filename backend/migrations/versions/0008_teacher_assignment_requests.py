"""Store teacher-requested class and subject assignments.

Revision ID: 0008_teacher_assignment_requests
Revises: 0007_result_components
"""

import sqlalchemy as sa
from alembic import op

revision = "0008_teacher_assignment_requests"
down_revision = "0007_result_components"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "teacher_assignment_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "teacher_id",
            sa.Integer(),
            sa.ForeignKey("users.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("assignments", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_teacher_assignment_requests_teacher_id",
        "teacher_assignment_requests",
        ["teacher_id"],
        unique=True,
    )
    op.create_index(
        "ix_teacher_assignment_requests_status",
        "teacher_assignment_requests",
        ["status"],
    )


def downgrade() -> None:
    op.drop_index("ix_teacher_assignment_requests_status", table_name="teacher_assignment_requests")
    op.drop_index(
        "ix_teacher_assignment_requests_teacher_id", table_name="teacher_assignment_requests"
    )
    op.drop_table("teacher_assignment_requests")
