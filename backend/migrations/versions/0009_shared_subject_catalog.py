"""Normalize subjects into shared courses with per-class offerings.

Revision ID: 0009_shared_subject_catalog
Revises: 0008_teacher_assignment_requests
"""

import sqlalchemy as sa
from alembic import op

revision = "0009_shared_subject_catalog"
down_revision = "0008_teacher_assignment_requests"
branch_labels = None
depends_on = None


def _normalized_name(name: str) -> str:
    return " ".join(name.split()).casefold()


def upgrade() -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    tables = set(inspector.get_table_names())
    if "courses" not in tables:
        op.create_table(
            "courses",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=100), nullable=False, unique=True),
            sa.Column("normalized_name", sa.String(length=100), nullable=False, unique=True),
        )
    if "ix_courses_normalized_name" not in {
        index["name"] for index in sa.inspect(connection).get_indexes("courses")
    }:
        op.create_index("ix_courses_normalized_name", "courses", ["normalized_name"], unique=True)
    subject_columns = {column["name"] for column in sa.inspect(connection).get_columns("subjects")}
    if "course_id" not in subject_columns:
        op.add_column("subjects", sa.Column("course_id", sa.Integer(), nullable=True))
    if "ix_subjects_course_id" not in {
        index["name"] for index in sa.inspect(connection).get_indexes("subjects")
    }:
        op.create_index("ix_subjects_course_id", "subjects", ["course_id"])

    courses = sa.table(
        "courses",
        sa.column("id", sa.Integer()),
        sa.column("name", sa.String()),
        sa.column("normalized_name", sa.String()),
    )
    subjects = sa.table("subjects", sa.column("id", sa.Integer()), sa.column("name", sa.String()))
    course_ids = {
        normalized: course_id
        for course_id, normalized in connection.execute(
            sa.select(courses.c.id, courses.c.normalized_name)
        )
    }
    for subject_id, subject_name in connection.execute(
        sa.select(subjects.c.id, subjects.c.name).order_by(subjects.c.id)
    ):
        name = " ".join(subject_name.split())
        normalized = _normalized_name(name)
        course_id = course_ids.get(normalized)
        if course_id is None:
            course_id = connection.execute(
                courses.insert()
                .values(name=name, normalized_name=normalized)
                .returning(courses.c.id)
            ).scalar_one()
            course_ids[normalized] = course_id
        connection.execute(
            sa.text("UPDATE subjects SET course_id = :course_id WHERE id = :subject_id"),
            {"course_id": course_id, "subject_id": subject_id},
        )

    inspector = sa.inspect(connection)
    existing_forekeys = inspector.get_foreign_keys("subjects")
    has_course_foreign_key = any(
        foreign_key.get("referred_table") == "courses"
        and foreign_key.get("constrained_columns") == ["course_id"]
        for foreign_key in existing_forekeys
    )
    course_column = next(
        column for column in inspector.get_columns("subjects") if column["name"] == "course_id"
    )
    if not has_course_foreign_key or course_column["nullable"]:
        with op.batch_alter_table("subjects") as batch_op:
            if not has_course_foreign_key:
                batch_op.create_foreign_key(
                    "fk_subjects_course_id_courses", "courses", ["course_id"], ["id"]
                )
            if course_column["nullable"]:
                batch_op.alter_column("course_id", existing_type=sa.Integer(), nullable=False)


def downgrade() -> None:
    with op.batch_alter_table("subjects") as batch_op:
        batch_op.drop_constraint("fk_subjects_course_id_courses", type_="foreignkey")
        batch_op.drop_column("course_id")
    op.drop_index("ix_courses_normalized_name", table_name="courses")
    op.drop_table("courses")
