"""Initial school and results schema.

Revision ID: 0001_initial
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(80), nullable=False),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])
    op.create_table(
        "classes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("arm", sa.String(20), nullable=False),
        sa.Column("class_teacher_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.UniqueConstraint("name", "arm", name="uq_class_arm"),
    )
    op.create_index("ix_classes_name", "classes", ["name"])
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("admission_number", sa.String(60), nullable=False),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("school_class_id", sa.Integer(), sa.ForeignKey("classes.id"), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_students_admission_number", "students", ["admission_number"], unique=True)
    op.create_index("ix_students_full_name", "students", ["full_name"])
    op.create_index("ix_students_school_class_id", "students", ["school_class_id"])
    op.create_table(
        "subjects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("school_class_id", sa.Integer(), sa.ForeignKey("classes.id"), nullable=False),
        sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.UniqueConstraint("school_class_id", "name", name="uq_subject_class"),
    )
    op.create_index("ix_subjects_school_class_id", "subjects", ["school_class_id"])
    op.create_table(
        "student_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("session", sa.String(30), nullable=False, server_default="2026/2027"),
        sa.Column("period", sa.String(40), nullable=False, server_default="First Term"),
        sa.Column("test_score", sa.Integer()),
        sa.Column("exam_score", sa.Integer()),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("submitted_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint(
            "student_id", "subject_id", "session", "period", name="uq_student_subject_period"
        ),
    )
    op.create_index("ix_student_results_student_id", "student_results", ["student_id"])
    op.create_index("ix_student_results_subject_id", "student_results", ["subject_id"])
    op.create_index("ix_student_results_session", "student_results", ["session"])
    op.create_index("ix_student_results_period", "student_results", ["period"])
    op.create_index("ix_student_results_status", "student_results", ["status"])


def downgrade() -> None:
    op.drop_table("student_results")
    op.drop_table("subjects")
    op.drop_table("students")
    op.drop_table("classes")
    op.drop_table("users")
