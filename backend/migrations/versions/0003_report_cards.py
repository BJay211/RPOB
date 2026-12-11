"""Stable report-card identity per student and academic period.

Revision ID: 0003_report_cards
Revises: 0002_documents
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_report_cards"
down_revision = "0002_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "report_cards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("class_id_snapshot", sa.Integer(), sa.ForeignKey("classes.id"), nullable=False),
        sa.Column("session", sa.String(30), nullable=False),
        sa.Column("period", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "student_id", "session", "period", name="uq_report_card_student_period"
        ),
    )
    op.create_index("ix_report_cards_student_id", "report_cards", ["student_id"])


def downgrade() -> None:
    op.drop_table("report_cards")
