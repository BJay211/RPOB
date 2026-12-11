import hashlib
import re
import unicodedata
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import current_user, get_db, require_roles
from app.core.config import get_settings
from app.core.security import hash_password, issue_token, verify_password
from app.db.models import (
    Course,
    ReportCard,
    ResultDocument,
    SchoolClass,
    Student,
    StudentResult,
    Subject,
    TeacherAssignmentRequest,
    User,
)
from app.schemas import (
    AccountStatusUpdate,
    AssignTeacher,
    ClassCreate,
    LoginRequest,
    PrincipalSignup,
    ResultBatch,
    StudentCreate,
    SubjectCreate,
    TeacherSignup,
    UserCreate,
    UserView,
)
from app.services.result_sheet import extract_result_sheet

router = APIRouter()
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_DOCUMENT_TYPES = {
    "image/jpeg",
    "image/png",
    "application/pdf",
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@router.post("/auth/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    identifier = body.username.strip().lower()
    user = db.scalar(select(User).where((User.username == identifier) | (User.email == identifier)))
    if not user or not user.active or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return {
        "access_token": issue_token(user.id),
        "token_type": "bearer",
        "user": UserView.model_validate(user),
    }


@router.post("/auth/teacher-signup", status_code=201)
def teacher_signup(body: TeacherSignup, db: Session = Depends(get_db)):
    username = body.username.strip().lower()
    email = body.email.strip().lower()
    if db.scalar(select(User.id).where((User.username == username) | (User.email == email))):
        raise HTTPException(409, "That username or email is already registered")
    selections: list[dict] = []
    seen_classes: set[tuple[str, str]] = set()
    for selection in body.assignments:
        cleaned_subject_names = (
            " ".join(name.split()) for name in selection.subjects if name.strip()
        )
        subject_names = list(dict.fromkeys(cleaned_subject_names))
        if not selection.class_teacher and not subject_names and not selection.subject_ids:
            continue
        if selection.class_id is not None:
            school_class = db.get(SchoolClass, selection.class_id)
            if not school_class:
                raise HTTPException(422, "One of the selected classes no longer exists")
        else:
            class_name = " ".join((selection.class_name or "").split())
            class_arm = " ".join((selection.class_arm or "").split())
            if not class_name or not class_arm:
                raise HTTPException(422, "Enter both a class name and arm for a new class")
            school_class = db.scalar(
                select(SchoolClass).where(
                    func.lower(SchoolClass.name) == class_name.casefold(),
                    func.lower(SchoolClass.arm) == class_arm.casefold(),
                )
            )
            if school_class is None:
                school_class = SchoolClass(name=class_name, arm=class_arm)
                db.add(school_class)
                db.flush()
        class_key = (school_class.name.casefold(), school_class.arm.casefold())
        if class_key in seen_classes:
            raise HTTPException(422, "Choose each class only once in your assignment requests")
        seen_classes.add(class_key)
        selected_offerings = db.scalars(
            select(Subject).where(
                Subject.id.in_(selection.subject_ids or [-1]),
                Subject.school_class_id == school_class.id,
            )
        ).all()
        if len(selected_offerings) != len(set(selection.subject_ids)):
            raise HTTPException(422, "Choose subjects that belong to the selected class")
        offerings_by_name = {
            offering.course.normalized_name: offering for offering in selected_offerings
        }
        for subject_name in subject_names:
            normalized_name = subject_name.casefold()
            course = db.scalar(select(Course).where(Course.normalized_name == normalized_name))
            if course is None:
                course = Course(name=subject_name, normalized_name=normalized_name)
                db.add(course)
                db.flush()
            offering = db.scalar(
                select(Subject).where(
                    Subject.course_id == course.id,
                    Subject.school_class_id == school_class.id,
                )
            )
            if offering is None:
                offering = Subject(
                    name=course.name,
                    course_id=course.id,
                    school_class_id=school_class.id,
                )
                db.add(offering)
                db.flush()
            offerings_by_name[normalized_name] = offering
        all_offerings = list(offerings_by_name.values())
        if not selection.class_teacher and not all_offerings:
            continue
        selections.append(
            {
                "class_id": school_class.id,
                "class_name": f"{school_class.name} {school_class.arm}",
                "class_teacher": selection.class_teacher,
                "subjects": [{"id": subject.id, "name": subject.name} for subject in all_offerings],
            }
        )
    user = User(
        username=username,
        full_name=body.full_name.strip(),
        email=email,
        password_hash=hash_password(body.password),
        role="teacher",
        active=True,
    )
    db.add(user)
    db.flush()
    if selections:
        db.add(TeacherAssignmentRequest(teacher_id=user.id, assignments=selections))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "That username or email is already registered") from exc
    db.refresh(user)
    return {
        "access_token": issue_token(user.id),
        "token_type": "bearer",
        "user": UserView.model_validate(user),
        "assignment_status": "pending" if selections else None,
    }


@router.get("/public/registration-options")
def registration_options(db: Session = Depends(get_db)):
    classes = db.scalars(select(SchoolClass).order_by(SchoolClass.name, SchoolClass.arm)).all()
    subjects = db.scalars(select(Subject).order_by(Subject.name)).all()
    by_class: dict[int, list[dict]] = {row.id: [] for row in classes}
    for subject in subjects:
        by_class.setdefault(subject.school_class_id, []).append(
            {"id": subject.id, "name": subject.name}
        )
    return [
        {
            "id": row.id,
            "name": row.name,
            "arm": row.arm,
            "subjects": by_class.get(row.id, []),
        }
        for row in classes
    ]


@router.get("/teacher-assignment-requests")
def list_teacher_assignment_requests(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "principal")),
):
    requests = (
        db.scalars(
            select(TeacherAssignmentRequest)
            .options(joinedload(TeacherAssignmentRequest.teacher))
            .where(TeacherAssignmentRequest.status == "pending")
            .order_by(TeacherAssignmentRequest.id)
        )
        .unique()
        .all()
    )
    return [
        {
            "id": request_row.id,
            "teacher": {
                "id": request_row.teacher.id,
                "full_name": request_row.teacher.full_name,
                "email": request_row.teacher.email,
            },
            "assignments": request_row.assignments,
            "status": request_row.status,
        }
        for request_row in requests
    ]


@router.get("/teacher-assignment-requests/mine")
def my_teacher_assignment_request(
    db: Session = Depends(get_db), teacher: User = Depends(require_roles("teacher"))
):
    assignment_request = db.scalar(
        select(TeacherAssignmentRequest).where(TeacherAssignmentRequest.teacher_id == teacher.id)
    )
    if not assignment_request:
        return None
    return {
        "status": assignment_request.status,
        "assignments": assignment_request.assignments,
    }


@router.post("/teacher-assignment-requests/{request_id}/{decision}")
def decide_teacher_assignment_request(
    request_id: int,
    decision: str,
    db: Session = Depends(get_db),
    reviewer: User = Depends(require_roles("admin", "principal")),
):
    if decision not in {"approve", "reject"}:
        raise HTTPException(404, "Assignment request action not found")
    assignment_request = db.get(TeacherAssignmentRequest, request_id)
    if not assignment_request or assignment_request.status != "pending":
        raise HTTPException(404, "Pending assignment request not found")
    if decision == "approve":
        for assignment in assignment_request.assignments:
            school_class = db.get(SchoolClass, assignment["class_id"])
            if not school_class:
                raise HTTPException(409, "A requested class no longer exists")
            if assignment["class_teacher"]:
                if school_class.class_teacher_id not in (None, assignment_request.teacher_id):
                    raise HTTPException(
                        409,
                        f"{assignment['class_name']} already has a different class teacher.",
                    )
                school_class.class_teacher_id = assignment_request.teacher_id
            for subject_selection in assignment["subjects"]:
                subject = db.get(Subject, subject_selection["id"])
                if not subject or subject.school_class_id != school_class.id:
                    raise HTTPException(409, "A requested subject no longer exists in that class")
                if subject.teacher_id not in (None, assignment_request.teacher_id):
                    raise HTTPException(
                        409,
                        f"{assignment['class_name']} · {subject.name} is assigned "
                        "to another teacher.",
                    )
                subject.teacher_id = assignment_request.teacher_id
    assignment_request.status = "approved" if decision == "approve" else "rejected"
    assignment_request.reviewed_by = reviewer.id
    assignment_request.reviewed_at = datetime.now(UTC)
    db.commit()
    return {"id": assignment_request.id, "status": assignment_request.status}


@router.post("/auth/principal-signup", status_code=201)
def principal_signup(body: PrincipalSignup, db: Session = Depends(get_db)):
    username = body.username.strip().lower()
    email = body.email.strip().lower()
    if db.scalar(select(User.id).where((User.username == username) | (User.email == email))):
        raise HTTPException(409, "That username or email is already registered")
    user = User(
        username=username,
        email=email,
        full_name=body.full_name.strip(),
        password_hash=hash_password(body.password),
        role="principal",
        active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "That username or email is already registered") from exc
    db.refresh(user)
    return {
        "access_token": issue_token(user.id),
        "token_type": "bearer",
        "user": UserView.model_validate(user),
    }


@router.get("/auth/me", response_model=UserView)
def me(user: User = Depends(current_user)):
    return user


@router.post("/users", response_model=UserView, status_code=201)
def create_user(
    body: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "principal")),
):
    user = User(
        username=body.username.strip().lower(),
        email=body.email.strip().lower() if body.email else None,
        full_name=body.full_name,
        role=body.role,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Username or email already exists") from exc
    db.refresh(user)
    return user


@router.get("/users", response_model=list[UserView])
def list_teachers(
    db: Session = Depends(get_db), _: User = Depends(require_roles("admin", "principal"))
):
    return list(
        db.scalars(
            select(User)
            .where(User.active.is_(True), User.role == "teacher")
            .order_by(User.full_name)
        )
    )


@router.get("/accounts")
def list_accounts(
    db: Session = Depends(get_db), _: User = Depends(require_roles("admin", "principal"))
):
    accounts = db.scalars(select(User).order_by(User.role, User.full_name)).all()
    return [
        {
            "id": account.id,
            "username": account.username,
            "full_name": account.full_name,
            "email": account.email,
            "role": account.role,
            "active": account.active,
        }
        for account in accounts
    ]


@router.delete("/accounts/{account_id}")
def deactivate_account(
    account_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("admin", "principal")),
):
    account = db.get(User, account_id)
    if not account:
        raise HTTPException(404, "Account not found")
    if account.id == actor.id:
        raise HTTPException(409, "You cannot deactivate your own account")
    if account.active and account.role in ("admin", "principal"):
        authority_count = db.scalar(
            select(func.count(User.id)).where(
                User.active.is_(True), User.role.in_(("admin", "principal"))
            )
        )
        if authority_count <= 1:
            raise HTTPException(409, "The last active Admin/Principal account cannot be deleted")
    account.active = False
    if account.role == "teacher":
        db.execute(
            update(SchoolClass)
            .where(SchoolClass.class_teacher_id == account.id)
            .values(class_teacher_id=None)
        )
        db.execute(update(Subject).where(Subject.teacher_id == account.id).values(teacher_id=None))
    db.commit()
    return {
        "id": account.id,
        "active": False,
        "message": "Account deactivated; academic history was retained.",
    }


@router.patch("/accounts/{account_id}/status")
def update_account_status(
    account_id: int,
    body: AccountStatusUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("admin", "principal")),
):
    account = db.get(User, account_id)
    if not account:
        raise HTTPException(404, "Account not found")
    if account.id == actor.id and not body.active:
        raise HTTPException(409, "You cannot deactivate your own account")
    if not body.active and account.active and account.role in ("admin", "principal"):
        authority_count = db.scalar(
            select(func.count(User.id)).where(
                User.active.is_(True), User.role.in_(("admin", "principal"))
            )
        )
        if authority_count <= 1:
            raise HTTPException(
                409, "The last active Admin/Principal account cannot be deactivated"
            )
    account.active = body.active
    if not body.active and account.role == "teacher":
        db.execute(
            update(SchoolClass)
            .where(SchoolClass.class_teacher_id == account.id)
            .values(class_teacher_id=None)
        )
        db.execute(update(Subject).where(Subject.teacher_id == account.id).values(teacher_id=None))
    db.commit()
    return {"id": account.id, "active": account.active}


@router.post("/classes", status_code=201)
def create_class(
    body: ClassCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "principal")),
):
    row = SchoolClass(name=body.name, arm=body.arm)
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Class and arm already exist") from exc
    db.refresh(row)
    return {
        "id": row.id,
        "name": row.name,
        "arm": row.arm,
        "class_teacher_id": row.class_teacher_id,
    }


@router.get("/classes")
def list_classes(db: Session = Depends(get_db), user: User = Depends(current_user)):
    query = (
        select(SchoolClass)
        .options(joinedload(SchoolClass.class_teacher))
        .order_by(SchoolClass.name, SchoolClass.arm)
    )
    if user.role == "teacher":
        query = query.outerjoin(Subject, Subject.school_class_id == SchoolClass.id).where(
            or_(SchoolClass.class_teacher_id == user.id, Subject.teacher_id == user.id)
        )
    rows = db.scalars(query).unique().all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "arm": c.arm,
            "class_teacher_id": c.class_teacher_id,
            "class_teacher": c.class_teacher.full_name if c.class_teacher else None,
        }
        for c in rows
    ]


@router.put("/classes/{class_id}/class-teacher")
def assign_class_teacher(
    class_id: int,
    body: AssignTeacher,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "principal")),
):
    row, teacher = db.get(SchoolClass, class_id), db.get(User, body.teacher_id)
    if not row:
        raise HTTPException(404, "Class not found")
    if not teacher or not teacher.active or teacher.role != "teacher":
        raise HTTPException(422, "Select an active teacher account")
    row.class_teacher_id = teacher.id
    db.commit()
    return {"status": "assigned", "class_id": row.id, "teacher_id": teacher.id}


@router.post("/students", status_code=201)
def create_student(
    body: StudentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "principal")),
):
    if not db.get(SchoolClass, body.school_class_id):
        raise HTTPException(404, "Class not found")
    row = Student(
        admission_number=body.admission_number.strip(),
        full_name=body.full_name,
        school_class_id=body.school_class_id,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Admission number already exists") from exc
    db.refresh(row)
    return {
        "id": row.id,
        "admission_number": row.admission_number,
        "full_name": row.full_name,
        "school_class_id": row.school_class_id,
    }


@router.get("/students")
def list_students(
    class_id: int | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    stmt = select(Student).where(Student.active.is_(True)).order_by(Student.full_name)
    if user.role == "teacher":
        stmt = (
            stmt.join(SchoolClass)
            .outerjoin(Subject, Subject.school_class_id == SchoolClass.id)
            .where(or_(SchoolClass.class_teacher_id == user.id, Subject.teacher_id == user.id))
        )
    if class_id is not None:
        stmt = stmt.where(Student.school_class_id == class_id)
    return [
        {
            "id": s.id,
            "admission_number": s.admission_number,
            "full_name": s.full_name,
            "school_class_id": s.school_class_id,
        }
        for s in db.scalars(stmt).unique().all()
    ]


@router.post("/subjects", status_code=201)
def create_subject(
    body: SubjectCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "principal")),
):
    selected_class_ids = body.class_ids or (
        [body.school_class_id] if body.school_class_id is not None else []
    )
    class_ids = list(dict.fromkeys(selected_class_ids))
    if not class_ids:
        raise HTTPException(422, "Select at least one class for this subject")
    classes = db.scalars(select(SchoolClass).where(SchoolClass.id.in_(class_ids))).all()
    if len(classes) != len(class_ids):
        raise HTTPException(404, "One or more selected classes were not found")
    if body.teacher_id:
        teacher = db.get(User, body.teacher_id)
        if not teacher or not teacher.active or teacher.role != "teacher":
            raise HTTPException(422, "Invalid teacher")
    name = " ".join(body.name.split())
    normalized_name = name.casefold()
    course = db.scalar(select(Course).where(Course.normalized_name == normalized_name))
    if course is None:
        course = Course(name=name, normalized_name=normalized_name)
        db.add(course)
        db.flush()
    existing_offerings = db.scalars(
        select(Subject).where(
            Subject.course_id == course.id, Subject.school_class_id.in_(class_ids)
        )
    ).all()
    offerings_by_class = {offering.school_class_id: offering for offering in existing_offerings}
    offerings = []
    for class_id in class_ids:
        offering = offerings_by_class.get(class_id)
        if offering is None:
            offering = Subject(
                name=course.name,
                course_id=course.id,
                school_class_id=class_id,
                teacher_id=body.teacher_id,
            )
            db.add(offering)
        elif body.teacher_id is not None:
            offering.teacher_id = body.teacher_id
        offerings.append(offering)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            409, "Subject could not be added to one or more selected classes"
        ) from exc
    for offering in offerings:
        db.refresh(offering)
    return {
        "id": offerings[0].id,
        "course_id": course.id,
        "name": course.name,
        "school_class_id": class_ids[0] if len(class_ids) == 1 else None,
        "class_ids": class_ids,
        "offerings": [
            {
                "id": offering.id,
                "school_class_id": offering.school_class_id,
                "teacher_id": offering.teacher_id,
            }
            for offering in offerings
        ],
    }


@router.get("/subjects")
def list_subjects(
    class_id: int | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    stmt = select(Subject).options(
        joinedload(Subject.teacher), joinedload(Subject.school_class), joinedload(Subject.course)
    )
    if class_id is not None:
        stmt = stmt.where(Subject.school_class_id == class_id)
    if user.role == "teacher":
        stmt = stmt.where(Subject.teacher_id == user.id)
    rows = db.scalars(stmt.order_by(Subject.name)).unique().all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "course_id": s.course_id,
            "course_name": s.course.name,
            "school_class_id": s.school_class_id,
            "class_name": f"{s.school_class.name} {s.school_class.arm}",
            "teacher_id": s.teacher_id,
            "teacher_name": s.teacher.full_name if s.teacher else None,
        }
        for s in rows
    ]


@router.put("/subjects/{subject_id}/teacher")
def assign_subject_teacher(
    subject_id: int,
    body: AssignTeacher,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "principal")),
):
    subject, teacher = db.get(Subject, subject_id), db.get(User, body.teacher_id)
    if not subject:
        raise HTTPException(404, "Subject not found")
    if not teacher or not teacher.active or teacher.role != "teacher":
        raise HTTPException(422, "Select an active teacher account")
    subject.teacher_id = teacher.id
    db.commit()
    return {"status": "assigned", "subject_id": subject.id, "teacher_id": teacher.id}


@router.post("/subjects/{subject_id}/documents", status_code=201)
async def upload_result_document(
    subject_id: int,
    session: str,
    period: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("teacher")),
):
    subject = db.get(Subject, subject_id)
    if not subject:
        raise HTTPException(404, "Subject not found")
    if subject.teacher_id != user.id:
        raise HTTPException(403, "You are not assigned to this subject")
    if file.content_type not in ALLOWED_DOCUMENT_TYPES:
        raise HTTPException(415, "Upload a JPEG, PNG, or PDF document")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content or len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File is empty or exceeds the 10 MB limit")
    extension = Path(file.filename or "").suffix.lower()
    valid_signature = (
        (file.content_type == "image/jpeg" and content.startswith(b"\xff\xd8\xff"))
        or (file.content_type == "image/png" and content.startswith(b"\x89PNG\r\n\x1a\n"))
        or (file.content_type == "application/pdf" and content.startswith(b"%PDF-"))
        or (extension == ".csv" and file.content_type in {"text/csv", "application/vnd.ms-excel"})
        or (
            extension == ".xlsx"
            and file.content_type
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            and content.startswith(b"PK")
        )
    )
    if not valid_signature:
        raise HTTPException(415, "The file content does not match its declared type")
    suffix = (
        extension
        if extension in {".csv", ".xlsx"}
        else (".pdf" if file.content_type == "application/pdf" else ".image")
    )
    storage_name = f"{uuid4().hex}{suffix}"
    roster_rows = db.scalars(
        select(Student)
        .where(Student.school_class_id == subject.school_class_id, Student.active.is_(True))
        .order_by(Student.full_name)
    ).all()
    roster = [
        {
            "id": student.id,
            "full_name": student.full_name,
            "admission_number": student.admission_number,
        }
        for student in roster_rows
    ]
    try:
        ocr_text, extracted_scores = extract_result_sheet(
            content, file.content_type, file.filename or "", roster
        )
        ocr_status = "ready_for_review"
        message = "Sheet read. Review every mark and student match before submitting the results."
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        ocr_text, extracted_scores = (
            "",
            [
                {
                    **student,
                    "ca1_score": None,
                    "ca2_score": None,
                    "exam_score": None,
                    "matched": False,
                }
                for student in roster
            ],
        )
        ocr_status = "manual_entry_required"
        message = f"{exc} The uploaded sheet was saved; you can enter marks below."
    except Exception as exc:
        raise HTTPException(
            422, "Could not read the uploaded sheet. Check the file and required columns."
        ) from exc
    matched_count = sum(bool(row.get("matched")) for row in extracted_scores)
    new_student_count = sum(bool(row.get("is_new")) for row in extracted_scores)
    detected_count = sum(bool(row.get("matched") or row.get("is_new")) for row in extracted_scores)
    if new_student_count:
        message = (
            f"Sheet read: {matched_count} existing students matched and {new_student_count} "
            "new student names detected. New records will be created when you submit."
        )
    directory = Path(get_settings().upload_directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / storage_name).write_bytes(content)
    document = ResultDocument(
        uploader_id=user.id,
        subject_id=subject.id,
        session=session,
        period=period,
        original_name=(file.filename or "result-sheet")[:255],
        storage_name=storage_name,
        media_type=file.content_type,
        status=ocr_status,
        ocr_text=ocr_text or None,
        extracted_scores=extracted_scores,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return {
        "id": document.id,
        "status": document.status,
        "message": message,
        "ocr_text": document.ocr_text,
        "scores": document.extracted_scores,
        "matched_count": matched_count,
        "new_student_count": new_student_count,
        "roster_count": detected_count,
    }


@router.get("/subjects/{subject_id}/result-template.xlsx")
def result_template(
    subject_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("teacher")),
):
    subject = db.get(Subject, subject_id)
    if not subject:
        raise HTTPException(404, "Subject not found")
    if subject.teacher_id != user.id:
        raise HTTPException(403, "You are not assigned to this subject")
    roster = db.scalars(
        select(Student)
        .where(Student.school_class_id == subject.school_class_id, Student.active.is_(True))
        .order_by(Student.full_name)
    ).all()
    frame = pd.DataFrame(
        [
            {
                "admission_number": student.admission_number,
                "student_name": student.full_name,
                "CA1": "",
                "CA2": "",
                "Exam": "",
            }
            for student in roster
        ],
        columns=["admission_number", "student_name", "CA1", "CA2", "Exam"],
    )
    workbook = BytesIO()
    with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name="Marks")
    workbook.seek(0)
    return StreamingResponse(
        workbook,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": (
                f'attachment; filename="subject-{subject.id}-result-template.xlsx"'
            )
        },
    )


@router.get("/result-documents/{document_id}/download")
def download_result_document(
    document_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    document = db.get(ResultDocument, document_id)
    if not document:
        raise HTTPException(404, "Document not found")
    subject = db.get(Subject, document.subject_id)
    school_class = db.get(SchoolClass, subject.school_class_id) if subject else None
    allowed = (
        user.role == "admin"
        or document.uploader_id == user.id
        or (user.role == "teacher" and school_class and school_class.class_teacher_id == user.id)
        or (user.role == "teacher" and subject and subject.teacher_id == user.id)
    )
    if not allowed:
        raise HTTPException(403, "You cannot access this source document")
    path = Path(get_settings().upload_directory).resolve() / document.storage_name
    if not path.is_file():
        raise HTTPException(404, "Stored source document is unavailable")
    return FileResponse(path, media_type=document.media_type, filename=document.original_name)


def _student_name_key(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", normalized.casefold())


def _generated_admission_number(db: Session, class_id: int, full_name: str) -> str:
    digest = hashlib.sha256(_student_name_key(full_name).encode()).hexdigest()[:10].upper()
    base = f"AUTO-{class_id}-{digest}"
    candidate = base
    suffix = 2
    while db.scalar(select(Student.id).where(Student.admission_number == candidate)) is not None:
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


@router.post("/subjects/{subject_id}/results")
def submit_results(
    subject_id: int,
    body: ResultBatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("teacher")),
):
    subject = db.get(Subject, subject_id)
    if not subject:
        raise HTTPException(404, "Subject not found")
    if subject.teacher_id != user.id:
        raise HTTPException(403, "You are not assigned to this subject")
    source_document = None
    if body.document_id is not None:
        source_document = db.get(ResultDocument, body.document_id)
        if (
            not source_document
            or source_document.uploader_id != user.id
            or source_document.subject_id != subject.id
            or source_document.session != body.session
            or source_document.period != body.period
        ):
            raise HTTPException(
                422, "The uploaded sheet does not match this teacher, subject, and period"
            )
        if source_document.status == "results_submitted":
            raise HTTPException(409, "This uploaded sheet has already been submitted")
    try:
        class_roster = db.scalars(
            select(Student).where(
                Student.school_class_id == subject.school_class_id,
                Student.active.is_(True),
            )
        ).all()
        initial_student_ids = {roster_student.id for roster_student in class_roster}
        students_by_name: dict[str, list[Student]] = {}
        for roster_student in class_roster:
            students_by_name.setdefault(_student_name_key(roster_student.full_name), []).append(
                roster_student
            )

        resolved_students: list[Student] = []
        created_students = 0
        for score in body.scores:
            name = (score.student_name or "").strip()
            admission_number = (score.admission_number or "").strip()
            student = db.get(Student, score.student_id) if score.student_id is not None else None
            if score.student_id is not None and (
                not student
                or not student.active
                or student.school_class_id != subject.school_class_id
            ):
                raise HTTPException(
                    422, "One or more students are not in the assigned class roster"
                )

            if student is None and admission_number:
                student = db.scalar(
                    select(Student).where(Student.admission_number == admission_number)
                )
                if student and (
                    not student.active or student.school_class_id != subject.school_class_id
                ):
                    raise HTTPException(
                        409, "That admission number belongs to another class/student"
                    )
                if (
                    student
                    and name
                    and _student_name_key(student.full_name) != _student_name_key(name)
                ):
                    raise HTTPException(409, "Admission number and student name do not match")

            if student is None and name:
                matches = students_by_name.get(_student_name_key(name), [])
                existing_matches = [match for match in matches if match.id in initial_student_ids]
                if admission_number and existing_matches:
                    raise HTTPException(
                        409, "The supplied admission number does not match the existing student"
                    )
                if not admission_number and len(matches) > 1:
                    raise HTTPException(
                        409,
                        f"More than one student is named {name}. "
                        "Add admission numbers to distinguish them.",
                    )
                if not admission_number and matches:
                    student = matches[0]

            if student is None:
                if not name:
                    raise HTTPException(422, "Every result row needs a student name or roster ID")
                if not admission_number:
                    admission_number = _generated_admission_number(
                        db, subject.school_class_id, name
                    )
                student = Student(
                    admission_number=admission_number,
                    full_name=name,
                    school_class_id=subject.school_class_id,
                )
                db.add(student)
                db.flush()
                students_by_name.setdefault(_student_name_key(name), []).append(student)
                created_students += 1
            resolved_students.append(student)

        student_ids = [student.id for student in resolved_students]
        if len(student_ids) != len(set(student_ids)):
            raise HTTPException(422, "Duplicate student rows in submission")

        report_cards_created: set[int] = set()
        for score, student in zip(body.scores, resolved_students, strict=True):
            if student.id not in report_cards_created:
                report_card = db.scalar(
                    select(ReportCard).where(
                        ReportCard.student_id == student.id,
                        ReportCard.session == body.session,
                        ReportCard.period == body.period,
                    )
                )
                if not report_card:
                    db.add(
                        ReportCard(
                            student_id=student.id,
                            class_id_snapshot=subject.school_class_id,
                            session=body.session,
                            period=body.period,
                        )
                    )
                report_cards_created.add(student.id)
            row = db.scalar(
                select(StudentResult).where(
                    StudentResult.student_id == student.id,
                    StudentResult.subject_id == subject.id,
                    StudentResult.session == body.session,
                    StudentResult.period == body.period,
                )
            )
            if row and row.status in ("submitted", "approved", "published"):
                raise HTTPException(
                    409,
                    f"Result for student ID {student.id} already submitted; "
                    "correction workflow required",
                )
            if not row:
                row = StudentResult(
                    student_id=student.id,
                    subject_id=subject.id,
                    session=body.session,
                    period=body.period,
                )
                db.add(row)
            row.test_score = score.ca1_score  # legacy field retained for existing integrations
            row.ca1_score, row.ca2_score, row.exam_score = (
                score.ca1_score,
                score.ca2_score,
                score.exam_score,
            )
            row.status, row.submitted_by = "submitted", user.id
            row.submitted_at = datetime.now(UTC)
        if source_document:
            source_document.status = "results_submitted"
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {
        "status": "submitted",
        "students": len(student_ids),
        "created_students": created_students,
        "maximum_total": 100,
        "session": body.session,
        "period": body.period,
    }


@router.post("/report-cards/{report_card_id}/approve")
def approve_report_card(
    report_card_id: int,
    db: Session = Depends(get_db),
    reviewer: User = Depends(require_roles("principal", "admin")),
):
    report_card = db.get(ReportCard, report_card_id)
    if not report_card:
        raise HTTPException(404, "Report card not found")
    subjects = db.scalars(
        select(Subject).where(Subject.school_class_id == report_card.class_id_snapshot)
    ).all()
    if not subjects:
        raise HTTPException(409, "This class has no subject offerings to approve")
    results = db.scalars(
        select(StudentResult).where(
            StudentResult.student_id == report_card.student_id,
            StudentResult.session == report_card.session,
            StudentResult.period == report_card.period,
            StudentResult.subject_id.in_([subject.id for subject in subjects]),
        )
    ).all()
    results_by_subject = {result.subject_id: result for result in results}
    missing = [
        subject.name
        for subject in subjects
        if subject.id not in results_by_subject
        or results_by_subject[subject.id].status not in ("submitted", "approved", "published")
    ]
    if missing:
        raise HTTPException(
            409,
            "Cannot approve this report card yet. Results are still missing for: "
            + ", ".join(missing),
        )
    if any(result.submitted_by == reviewer.id for result in results):
        raise HTTPException(403, "You cannot approve a report card containing your own submission")
    for result in results:
        if result.status == "submitted":
            result.status = "approved"
    db.commit()
    return {
        "report_card_id": report_card.id,
        "status": "approved",
        "approved_subjects": len(subjects),
    }


@router.post("/results/{result_id}/approve")
def approve_single_result_is_not_allowed(
    result_id: int,
    _: User = Depends(require_roles("principal", "admin")),
):
    raise HTTPException(
        409,
        "Approve the student's complete report card after all class subject results are submitted.",
    )


def _score_dict(result: StudentResult) -> dict:
    ca1 = result.ca1_score if result.ca1_score is not None else result.test_score
    ca2 = result.ca2_score or 0
    return {
        "id": result.id,
        "subject_id": result.subject_id,
        "admission_number": result.student.admission_number,
        "student_name": result.student.full_name,
        "subject": result.subject.name,
        "test_score": ca1,
        "ca1_score": ca1,
        "ca2_score": ca2,
        "exam_score": result.exam_score,
        "total": ca1 + ca2 + result.exam_score
        if ca1 is not None and result.exam_score is not None
        else None,
        "status": result.status,
        "session": result.session,
        "period": result.period,
        "submitted_at": result.submitted_at,
    }


@router.get("/classes/{class_id}/report-cards")
def class_report_cards(
    class_id: int,
    session: str = "2026/2027",
    period: str = "First Term",
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    school_class = db.get(SchoolClass, class_id)
    if not school_class:
        raise HTTPException(404, "Class not found")
    is_class_teacher = school_class.class_teacher_id == user.id
    is_subject_teacher = (
        db.scalar(
            select(Subject.id).where(
                Subject.school_class_id == class_id, Subject.teacher_id == user.id
            )
        )
        is not None
    )
    if user.role == "teacher" and not (is_class_teacher or is_subject_teacher):
        raise HTTPException(403, "You are not assigned to this class")
    students = db.scalars(
        select(Student)
        .where(Student.school_class_id == class_id, Student.active.is_(True))
        .order_by(Student.full_name)
    ).all()
    subject_query = select(Subject).where(Subject.school_class_id == class_id)
    result_query = (
        select(StudentResult)
        .options(joinedload(StudentResult.student), joinedload(StudentResult.subject))
        .join(Student)
        .where(
            Student.school_class_id == class_id,
            StudentResult.session == session,
            StudentResult.period == period,
        )
    )
    if user.role == "teacher" and not is_class_teacher:
        subject_query = subject_query.where(Subject.teacher_id == user.id)
        result_query = result_query.join(Subject).where(Subject.teacher_id == user.id)
    subjects = db.scalars(subject_query.order_by(Subject.name)).all()
    results = db.scalars(result_query).all()
    by_student: dict[int, list[dict]] = {student.id: [] for student in students}
    for result in results:
        by_student.setdefault(result.student_id, []).append(_score_dict(result))
    report_card_ids = {
        row.student_id: row.id
        for row in db.scalars(
            select(ReportCard).where(
                ReportCard.student_id.in_([student.id for student in students]),
                ReportCard.session == session,
                ReportCard.period == period,
            )
        )
    }
    return [
        {
            "report_card_id": report_card_ids.get(student.id),
            "student": {
                "id": student.id,
                "full_name": student.full_name,
                "admission_number": student.admission_number,
            },
            "class": f"{school_class.name} {school_class.arm}",
            "session": session,
            "period": period,
            "subjects": by_student.get(student.id, []),
            "required_subjects": [s.name for s in subjects],
            "ready_for_approval": bool(subjects)
            and all(
                any(
                    r["subject"] == subject.name
                    and r["status"] in ("submitted", "approved", "published")
                    for r in by_student.get(student.id, [])
                )
                for subject in subjects
            ),
            "complete": bool(subjects)
            and all(
                any(
                    r["subject"] == subject.name and r["status"] in ("approved", "published")
                    for r in by_student.get(student.id, [])
                )
                for subject in subjects
            ),
        }
        for student in students
    ]


@router.get("/classes/{class_id}/report-cards/export.xlsx")
def export_class_report_cards(
    class_id: int,
    session: str = "2026/2027",
    period: str = "First Term",
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    school_class = db.get(SchoolClass, class_id)
    if not school_class:
        raise HTTPException(404, "Class not found")
    is_class_teacher = school_class.class_teacher_id == user.id
    if user.role == "teacher" and not is_class_teacher:
        assigned = db.scalar(
            select(Subject.id).where(
                Subject.school_class_id == class_id, Subject.teacher_id == user.id
            )
        )
        if not assigned:
            raise HTTPException(403, "You are not assigned to this class")
    students = db.scalars(
        select(Student)
        .where(Student.school_class_id == class_id, Student.active.is_(True))
        .order_by(Student.full_name)
    ).all()
    subjects_query = select(Subject).where(Subject.school_class_id == class_id)
    results_query = (
        select(StudentResult)
        .options(joinedload(StudentResult.student), joinedload(StudentResult.subject))
        .join(Student)
        .where(
            Student.school_class_id == class_id,
            StudentResult.session == session,
            StudentResult.period == period,
        )
    )
    if user.role == "teacher" and not is_class_teacher:
        subjects_query = subjects_query.where(Subject.teacher_id == user.id)
        results_query = results_query.join(Subject).where(Subject.teacher_id == user.id)
    subjects = db.scalars(subjects_query.order_by(Subject.name)).all()
    results = db.scalars(results_query.order_by(Student.full_name, StudentResult.subject_id)).all()
    results_by_student: dict[int, list[StudentResult]] = {student.id: [] for student in students}
    for result in results:
        results_by_student.setdefault(result.student_id, []).append(result)

    workbook = BytesIO()
    with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
        if not students:
            pd.DataFrame(
                columns=[
                    "Student",
                    "Admission number",
                    "Class",
                    "Session",
                    "Period",
                    "Subject",
                    "CA1 / 20",
                    "CA2 / 20",
                    "Exam / 60",
                    "Total / 100",
                    "Status",
                ]
            ).to_excel(writer, index=False, sheet_name="No students")
        used_names: set[str] = set()
        for student in students:
            safe_name = re.sub(r"[:\\/?*\[\]]", "-", student.full_name)
            sheet = f"{safe_name}-{student.admission_number}"[:31] or f"Student-{student.id}"
            base_sheet, suffix = sheet, 2
            while sheet in used_names:
                sheet = f"{base_sheet[:27]}-{suffix}"
                suffix += 1
            used_names.add(sheet)
            student_results = {
                row.subject_id: row for row in results_by_student.get(student.id, [])
            }
            sheet_rows = []
            for subject in subjects:
                result = student_results.get(subject.id)
                values = _score_dict(result) if result else {}
                sheet_rows.append(
                    {
                        "Student": student.full_name,
                        "Admission number": student.admission_number,
                        "Class": f"{school_class.name} {school_class.arm}",
                        "Session": session,
                        "Period": period,
                        "Subject": subject.name,
                        "CA1 / 20": values.get("ca1_score"),
                        "CA2 / 20": values.get("ca2_score"),
                        "Exam / 60": values.get("exam_score"),
                        "Total / 100": values.get("total"),
                        "Status": values.get("status", "awaiting results"),
                    }
                )
            if not sheet_rows:
                sheet_rows = [
                    {
                        "Student": student.full_name,
                        "Admission number": student.admission_number,
                        "Class": f"{school_class.name} {school_class.arm}",
                        "Session": session,
                        "Period": period,
                        "Subject": "No subjects assigned",
                    }
                ]
            pd.DataFrame(sheet_rows).to_excel(writer, index=False, sheet_name=sheet)
    workbook.seek(0)
    return StreamingResponse(
        workbook,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="class-{class_id}-results.xlsx"'},
    )


@router.get("/students/{student_id}/report-card")
def student_report_card(
    student_id: int,
    session: str = "2026/2027",
    period: str = "First Term",
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(404, "Student not found")
    school_class = db.get(SchoolClass, student.school_class_id)
    is_class_teacher = bool(school_class and school_class.class_teacher_id == user.id)
    if user.role == "teacher" and not is_class_teacher:
        assigned = db.scalar(
            select(Subject.id).where(
                Subject.school_class_id == student.school_class_id, Subject.teacher_id == user.id
            )
        )
        if not assigned:
            raise HTTPException(403, "You are not assigned to this student")
    subject_query = select(Subject).where(Subject.school_class_id == student.school_class_id)
    result_query = (
        select(StudentResult)
        .options(joinedload(StudentResult.student), joinedload(StudentResult.subject))
        .where(
            StudentResult.student_id == student_id,
            StudentResult.session == session,
            StudentResult.period == period,
        )
    )
    if user.role == "teacher" and not is_class_teacher:
        subject_query = subject_query.where(Subject.teacher_id == user.id)
        result_query = result_query.join(Subject).where(Subject.teacher_id == user.id)
    subjects = db.scalars(subject_query.order_by(Subject.name)).all()
    results = db.scalars(result_query).all()
    results_by_subject = {result.subject_id: result for result in results}
    report_rows = []
    for subject in subjects:
        result = results_by_subject.get(subject.id)
        if result:
            report_rows.append(_score_dict(result))
        else:
            report_rows.append(
                {
                    "id": None,
                    "subject_id": subject.id,
                    "student_id": student.id,
                    "student_name": student.full_name,
                    "subject": subject.name,
                    "test_score": None,
                    "ca1_score": None,
                    "ca2_score": None,
                    "exam_score": None,
                    "total": None,
                    "status": "awaiting results",
                    "session": session,
                    "period": period,
                    "submitted_at": None,
                }
            )
    return {
        "student": {
            "id": student.id,
            "full_name": student.full_name,
            "admission_number": student.admission_number,
        },
        "class": f"{school_class.name} {school_class.arm}" if school_class else None,
        "results": report_rows,
        "maximum_per_subject": 100,
    }
