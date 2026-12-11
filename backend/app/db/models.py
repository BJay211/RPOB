from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str | None] = mapped_column(String(254), unique=True, index=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(30), index=True)  # admin, principal, teacher
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class RegistrationRequest(Base):
    """Legacy table retained for compatibility; current signup creates users directly."""

    __tablename__ = "registration_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str | None] = mapped_column(String(254), unique=True, index=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    requested_role: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    review_note: Mapped[str | None] = mapped_column(String(500), nullable=True)


class TeacherAssignmentRequest(Base):
    __tablename__ = "teacher_assignment_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    assignments: Mapped[list[dict]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    teacher: Mapped[User] = relationship(foreign_keys=[teacher_id])
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by])


class SchoolClass(Base):
    __tablename__ = "classes"
    __table_args__ = (UniqueConstraint("name", "arm", name="uq_class_arm"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), index=True)
    arm: Mapped[str] = mapped_column(String(20), default="A")
    class_teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    class_teacher: Mapped[User | None] = relationship(foreign_keys=[class_teacher_id])
    students: Mapped[list["Student"]] = relationship(back_populates="school_class")
    subjects: Mapped[list["Subject"]] = relationship(back_populates="school_class")


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    admission_number: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160), index=True)
    school_class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    school_class: Mapped[SchoolClass] = relationship(back_populates="students")
    results: Mapped[list["StudentResult"]] = relationship(back_populates="student")
    report_cards: Mapped[list["ReportCard"]] = relationship(back_populates="student")


class Course(Base):
    """One school subject that may be offered to several classes/levels."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    normalized_name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    offerings: Mapped[list["Subject"]] = relationship(back_populates="course")


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (UniqueConstraint("school_class_id", "name", name="uq_subject_class"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    school_class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    school_class: Mapped[SchoolClass] = relationship(back_populates="subjects")
    course: Mapped[Course] = relationship(back_populates="offerings")
    teacher: Mapped[User | None] = relationship(foreign_keys=[teacher_id])
    results: Mapped[list["StudentResult"]] = relationship(back_populates="subject")


class StudentResult(Base):
    __tablename__ = "student_results"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "subject_id", "session", "period", name="uq_student_subject_period"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"), index=True)
    session: Mapped[str] = mapped_column(String(30), default="2026/2027", index=True)
    period: Mapped[str] = mapped_column(String(40), default="First Term", index=True)
    test_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ca1_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ca2_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    exam_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True)
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    student: Mapped[Student] = relationship(back_populates="results")
    subject: Mapped[Subject] = relationship(back_populates="results")


class ReportCard(Base):
    __tablename__ = "report_cards"
    __table_args__ = (
        UniqueConstraint("student_id", "session", "period", name="uq_report_card_student_period"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    class_id_snapshot: Mapped[int] = mapped_column(ForeignKey("classes.id"))
    session: Mapped[str] = mapped_column(String(30))
    period: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    student: Mapped[Student] = relationship(back_populates="report_cards")


class ResultDocument(Base):
    __tablename__ = "result_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"), index=True)
    session: Mapped[str] = mapped_column(String(30))
    period: Mapped[str] = mapped_column(String(40))
    original_name: Mapped[str] = mapped_column(String(255))
    storage_name: Mapped[str] = mapped_column(String(80), unique=True)
    media_type: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(30), default="received")
    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_scores: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
