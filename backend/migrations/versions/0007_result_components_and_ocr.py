"""Split continuous assessment into CA1/CA2 and persist OCR review data.

Revision ID: 0007_result_components
Revises: 0006_unified_teacher
"""

import sqlalchemy as sa
from alembic import op

revision = "0007_result_components"
down_revision = "0006_unified_teacher"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("student_results", sa.Column("ca1_score", sa.Integer(), nullable=True))
    op.add_column("student_results", sa.Column("ca2_score", sa.Integer(), nullable=True))
    op.add_column("result_documents", sa.Column("ocr_text", sa.Text(), nullable=True))
    op.add_column("result_documents", sa.Column("extracted_scores", sa.JSON(), nullable=True))
    connection = op.get_bind()
    connection.execute(sa.text("UPDATE student_results SET ca1_score = test_score, ca2_score = 0"))


def downgrade() -> None:
    op.drop_column("result_documents", "extracted_scores")
    op.drop_column("result_documents", "ocr_text")
    op.drop_column("student_results", "ca2_score")
    op.drop_column("student_results", "ca1_score")
