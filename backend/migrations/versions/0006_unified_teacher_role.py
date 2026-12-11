"""Make teacher class/subject responsibilities assignment-based.

Revision ID: 0006_unified_teacher
Revises: 0005_principal_email
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_unified_teacher"
down_revision = "0005_principal_email"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text(
            "UPDATE users SET role = 'teacher' WHERE role IN ('class_teacher', 'subject_teacher')"
        )
    )


def downgrade() -> None:
    # Responsibilities are assignments, so they cannot be split back into the
    # old mutually exclusive account roles without losing information.
    pass
