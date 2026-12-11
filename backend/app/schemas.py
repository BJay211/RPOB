from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    full_name: str = Field(min_length=2, max_length=160)
    email: str | None = Field(default=None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=12, max_length=128)
    role: str = Field(pattern="^(admin|principal|teacher)$")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=254)
    password: str


class TeacherSignup(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=12, max_length=128)
    assignments: list["TeacherAssignmentSelection"] = Field(default_factory=list, max_length=30)


class TeacherAssignmentSelection(BaseModel):
    class_id: int | None = None
    class_name: str | None = Field(default=None, max_length=60)
    class_arm: str | None = Field(default=None, max_length=20)
    class_teacher: bool = False
    subject_ids: list[int] = Field(default_factory=list, max_length=30)
    subjects: list[str] = Field(default_factory=list, max_length=30)


class PrincipalSignup(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=12, max_length=128)


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: str
    email: str | None = None
    role: str


class ClassCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    arm: str = Field(min_length=1, max_length=20)


class StudentCreate(BaseModel):
    admission_number: str = Field(min_length=1, max_length=60)
    full_name: str = Field(min_length=2, max_length=160)
    school_class_id: int


class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    school_class_id: int | None = None
    class_ids: list[int] = Field(default_factory=list, max_length=30)
    teacher_id: int | None = None


class AssignTeacher(BaseModel):
    teacher_id: int


class AccountStatusUpdate(BaseModel):
    active: bool


class ResultInput(BaseModel):
    student_id: int | None = None
    student_name: str | None = Field(default=None, max_length=160)
    admission_number: str | None = Field(default=None, max_length=60)
    ca1_score: int = Field(ge=0, le=20)
    ca2_score: int = Field(ge=0, le=20)
    exam_score: int = Field(ge=0, le=60)


class ResultBatch(BaseModel):
    session: str = Field(min_length=4, max_length=30)
    period: str = Field(min_length=1, max_length=40)
    scores: list[ResultInput] = Field(min_length=1)
    document_id: int | None = None


class ScoreView(BaseModel):
    id: int
    admission_number: str
    student_name: str
    subject: str
    test_score: int | None
    ca1_score: int | None
    ca2_score: int | None
    exam_score: int | None
    total: int | None
    status: str
    session: str
    period: str
    submitted_at: datetime | None
