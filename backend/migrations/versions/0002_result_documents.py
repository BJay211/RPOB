"""Record private source-sheet uploads.

Revision ID: 0002_documents
Revises: 0001_initial
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_documents"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "result_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("uploader_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("session", sa.String(30), nullable=False),
        sa.Column("period", sa.String(40), nullable=False),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("storage_name", sa.String(80), nullable=False, unique=True),
        sa.Column("media_type", sa.String(80), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="received"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_result_documents_uploader_id", "result_documents", ["uploader_id"])
    op.create_index("ix_result_documents_subject_id", "result_documents", ["subject_id"])


def downgrade() -> None:
    op.drop_table("result_documents")
