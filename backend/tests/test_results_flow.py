from io import BytesIO
from types import SimpleNamespace

import pandas as pd


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_secondary_school_column_headings_and_title_rows_are_detected():
    from app.services.result_sheet import parse_tabular_sheet

    content = BytesIO()
    with pd.ExcelWriter(content, engine="openpyxl") as writer:
        pd.DataFrame(
            [
                ["Biology SS2 A - Simple Score Sheet", None, None, None],
                ["Name", "CA 1", "CA 2", "Exams"],
                ["Student Alpha", 15, 17, 39],
            ]
        ).to_excel(writer, index=False, header=False)
    roster = [{"id": 1, "full_name": "Student Alpha", "admission_number": "SS2-001"}]

    results = parse_tabular_sheet(content.getvalue(), ".xlsx", roster)

    assert results == [
        {
            "id": 1,
            "full_name": "Student Alpha",
            "admission_number": "SS2-001",
            "ca1_score": 15,
            "ca2_score": 17,
            "exam_score": 39,
            "matched": True,
            "ambiguous": False,
            "is_new": False,
        }
    ]


def test_login_and_admin_setup_and_assignment(client, token):
    assert client.get("/api/v1/auth/me", headers=auth(token)).json()["role"] == "admin"
    teacher = client.post(
        "/api/v1/users",
        headers=auth(token),
        json={
            "username": "another",
            "full_name": "Another Teacher",
            "password": "secure-password-123",
            "role": "teacher",
        },
    )
    assert teacher.status_code == 201
    school_class = client.post(
        "/api/v1/classes", headers=auth(token), json={"name": "SS1", "arm": "A"}
    )
    assert school_class.status_code == 201
    student = client.post(
        "/api/v1/students",
        headers=auth(token),
        json={
            "admission_number": "SCH001",
            "full_name": "Student One",
            "school_class_id": school_class.json()["id"],
        },
    )
    assert student.status_code == 201
    subject = client.post(
        "/api/v1/subjects",
        headers=auth(token),
        json={
            "name": "Mathematics",
            "school_class_id": school_class.json()["id"],
        },
    )
    assigned = client.put(
        f"/api/v1/subjects/{subject.json()['id']}/teacher",
        headers=auth(token),
        json={"teacher_id": teacher.json()["id"]},
    )
    assert assigned.status_code == 200


def test_result_submission_validates_ca1_ca2_exam_and_class_teacher_can_view(client, token):
    headers = auth(token)
    class_id = client.post(
        "/api/v1/classes", headers=headers, json={"name": "SS1", "arm": "A"}
    ).json()["id"]
    student = client.post(
        "/api/v1/students",
        headers=headers,
        json={
            "admission_number": "SCH002",
            "full_name": "Student Two",
            "school_class_id": class_id,
        },
    ).json()
    subject = client.post(
        "/api/v1/subjects", headers=headers, json={"name": "English", "school_class_id": class_id}
    ).json()
    teachers = client.get("/api/v1/users", headers=headers).json()
    teacher_id = next(row["id"] for row in teachers if row["username"] == "math")
    client.put(
        f"/api/v1/subjects/{subject['id']}/teacher",
        headers=headers,
        json={"teacher_id": teacher_id},
    )
    class_teacher_id = next(row["id"] for row in teachers if row["username"] == "class")
    client.put(
        f"/api/v1/classes/{class_id}/class-teacher",
        headers=headers,
        json={"teacher_id": class_teacher_id},
    )
    teacher_login = client.post(
        "/api/v1/auth/login", json={"username": "math", "password": "test-password-123"}
    ).json()
    response = client.post(
        f"/api/v1/subjects/{subject['id']}/results",
        headers=auth(teacher_login["access_token"]),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "scores": [
                {"student_id": student["id"], "ca1_score": 18, "ca2_score": 19, "exam_score": 55}
            ],
        },
    )
    assert response.status_code == 200
    assert response.json()["maximum_total"] == 100
    class_login = client.post(
        "/api/v1/auth/login", json={"username": "class", "password": "test-password-123"}
    ).json()
    reports = client.get(
        f"/api/v1/classes/{class_id}/report-cards", headers=auth(class_login["access_token"])
    )
    assert reports.status_code == 200
    assert reports.json()[0]["subjects"][0]["total"] == 92
    first_report_card = reports.json()[0]["report_card_id"]
    second_subject = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={"name": "Mathematics", "school_class_id": class_id},
    ).json()
    client.put(
        f"/api/v1/subjects/{second_subject['id']}/teacher",
        headers=headers,
        json={"teacher_id": teacher_id},
    )
    second_result = client.post(
        f"/api/v1/subjects/{second_subject['id']}/results",
        headers=auth(teacher_login["access_token"]),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "scores": [
                {"student_id": student["id"], "ca1_score": 15, "ca2_score": 14, "exam_score": 50}
            ],
        },
    )
    assert second_result.status_code == 200
    assigned_subjects = client.get("/api/v1/subjects", headers=auth(teacher_login["access_token"]))
    assert len(assigned_subjects.json()) == 2
    combined = client.get(
        f"/api/v1/classes/{class_id}/report-cards", headers=auth(class_login["access_token"])
    ).json()[0]
    assert combined["report_card_id"] == first_report_card
    assert len(combined["subjects"]) == 2
    assert combined["subjects"][1]["total"] == 79
    principal = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "principal",
            "full_name": "School Principal",
            "password": "principal-password-123",
            "role": "principal",
        },
    )
    assert principal.status_code == 201
    principal_login = client.post(
        "/api/v1/auth/login",
        json={"username": "principal", "password": "principal-password-123"},
    ).json()
    principal_headers = auth(principal_login["access_token"])
    decision = client.post(
        f"/api/v1/report-cards/{combined['report_card_id']}/approve", headers=principal_headers
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"
    approved_reports = client.get(
        f"/api/v1/classes/{class_id}/report-cards", headers=principal_headers
    ).json()
    assert approved_reports[0]["complete"] is True


def test_report_card_cannot_be_approved_until_every_class_subject_is_submitted(client, token):
    admin_headers = auth(token)
    class_id = client.post(
        "/api/v1/classes", headers=admin_headers, json={"name": "SS3", "arm": "A"}
    ).json()["id"]
    student = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "admission_number": "APPROVE-01",
            "full_name": "Ready Student",
            "school_class_id": class_id,
        },
    ).json()
    teacher = next(
        row
        for row in client.get("/api/v1/users", headers=admin_headers).json()
        if row["username"] == "math"
    )
    teacher_headers = auth(
        client.post(
            "/api/v1/auth/login",
            json={"username": teacher["username"], "password": "test-password-123"},
        ).json()["access_token"]
    )
    subjects = []
    for name in ("Biology", "Chemistry"):
        subject = client.post(
            "/api/v1/subjects",
            headers=admin_headers,
            json={"name": name, "school_class_id": class_id},
        ).json()
        client.put(
            f"/api/v1/subjects/{subject['id']}/teacher",
            headers=admin_headers,
            json={"teacher_id": teacher["id"]},
        )
        subjects.append(subject)
    first_result = client.post(
        f"/api/v1/subjects/{subjects[0]['id']}/results",
        headers=teacher_headers,
        json={
            "session": "2026/2027",
            "period": "First Term",
            "scores": [
                {"student_id": student["id"], "ca1_score": 12, "ca2_score": 13, "exam_score": 50}
            ],
        },
    )
    assert first_result.status_code == 200
    report = client.get(f"/api/v1/classes/{class_id}/report-cards", headers=admin_headers).json()[0]
    created_principal = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "approval-principal",
            "full_name": "Approval Principal",
            "password": "approval-principal-123",
            "role": "principal",
        },
    )
    assert created_principal.status_code == 201
    principal_headers = auth(
        client.post(
            "/api/v1/auth/login",
            json={"username": "approval-principal", "password": "approval-principal-123"},
        ).json()["access_token"]
    )
    premature = client.post(
        f"/api/v1/report-cards/{report['report_card_id']}/approve", headers=principal_headers
    )
    assert premature.status_code == 409
    assert "Chemistry" in premature.json()["detail"]

    second_result = client.post(
        f"/api/v1/subjects/{subjects[1]['id']}/results",
        headers=teacher_headers,
        json={
            "session": "2026/2027",
            "period": "First Term",
            "scores": [
                {"student_id": student["id"], "ca1_score": 14, "ca2_score": 15, "exam_score": 52}
            ],
        },
    )
    assert second_result.status_code == 200
    approved = client.post(
        f"/api/v1/report-cards/{report['report_card_id']}/approve", headers=principal_headers
    )
    assert approved.status_code == 200
    assert approved.json()["approved_subjects"] == 2


def test_teacher_cannot_submit_out_of_range_or_unassigned(client, token):
    class_id = client.post(
        "/api/v1/classes", headers=auth(token), json={"name": "JSS1", "arm": "A"}
    ).json()["id"]
    student = client.post(
        "/api/v1/students",
        headers=auth(token),
        json={
            "admission_number": "SCH003",
            "full_name": "Student Three",
            "school_class_id": class_id,
        },
    ).json()
    subject = client.post(
        "/api/v1/subjects",
        headers=auth(token),
        json={"name": "Science", "school_class_id": class_id},
    ).json()
    teacher = client.post(
        "/api/v1/auth/login", json={"username": "math", "password": "test-password-123"}
    ).json()
    response = client.post(
        f"/api/v1/subjects/{subject['id']}/results",
        headers=auth(teacher["access_token"]),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "scores": [
                {"student_id": student["id"], "ca1_score": 22, "ca2_score": 21, "exam_score": 61}
            ],
        },
    )
    assert response.status_code == 422
    assert client.get("/api/v1/classes").status_code == 401


def test_assigned_teacher_can_upload_source_sheet(client, token, monkeypatch, tmp_path):
    from app.api import routes

    monkeypatch.setattr(
        routes, "get_settings", lambda: SimpleNamespace(upload_directory=str(tmp_path))
    )
    headers = auth(token)
    class_id = client.post(
        "/api/v1/classes", headers=headers, json={"name": "SS2", "arm": "B"}
    ).json()["id"]
    subject = client.post(
        "/api/v1/subjects", headers=headers, json={"name": "Physics", "school_class_id": class_id}
    ).json()
    teacher = client.get("/api/v1/users", headers=headers).json()
    teacher_id = next(row["id"] for row in teacher if row["username"] == "math")
    client.put(
        f"/api/v1/subjects/{subject['id']}/teacher",
        headers=headers,
        json={"teacher_id": teacher_id},
    )
    login = client.post(
        "/api/v1/auth/login", json={"username": "math", "password": "test-password-123"}
    ).json()
    response = client.post(
        f"/api/v1/subjects/{subject['id']}/documents?session=2026%2F2027&period=First%20Term",
        headers=auth(login["access_token"]),
        files={"file": ("sheet.jpg", b"\xff\xd8\xfftest-image", "image/jpeg")},
    )
    assert response.status_code == 201
    assert response.json()["status"] == "manual_entry_required"
    assert "Image OCR is unavailable" in response.json()["message"]


def test_excel_upload_updates_existing_students_and_exports_one_sheet_per_student(
    client, token, monkeypatch, tmp_path
):
    from app.api import routes

    monkeypatch.setattr(
        routes, "get_settings", lambda: SimpleNamespace(upload_directory=str(tmp_path))
    )
    admin_headers = auth(token)
    class_id = client.post(
        "/api/v1/classes", headers=admin_headers, json={"name": "JSS3", "arm": "C"}
    ).json()["id"]
    student = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "admission_number": "XLS001",
            "full_name": "Excel Student",
            "school_class_id": class_id,
        },
    ).json()
    subject = client.post(
        "/api/v1/subjects",
        headers=admin_headers,
        json={"name": "Geography", "school_class_id": class_id},
    ).json()
    teacher = next(
        row
        for row in client.get("/api/v1/users", headers=admin_headers).json()
        if row["username"] == "math"
    )
    client.put(
        f"/api/v1/subjects/{subject['id']}/teacher",
        headers=admin_headers,
        json={"teacher_id": teacher["id"]},
    )
    teacher_token = client.post(
        "/api/v1/auth/login", json={"username": "math", "password": "test-password-123"}
    ).json()["access_token"]
    content = BytesIO()
    with pd.ExcelWriter(content, engine="openpyxl") as writer:
        pd.DataFrame(
            [
                {
                    "admission_number": "XLS001",
                    "student_name": "Excel Student",
                    "CA1": 16,
                    "CA2": 18,
                    "Exam": 54,
                }
            ]
        ).to_excel(writer, index=False)
    upload = client.post(
        f"/api/v1/subjects/{subject['id']}/documents?session=2026%2F2027&period=First%20Term",
        headers=auth(teacher_token),
        files={
            "file": (
                "marks.xlsx",
                content.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload.status_code == 201
    assert upload.json()["matched_count"] == 1
    extracted = upload.json()["scores"][0]
    assert extracted["id"] == student["id"]
    assert extracted["ca2_score"] == 18
    submitted = client.post(
        f"/api/v1/subjects/{subject['id']}/results",
        headers=auth(teacher_token),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "document_id": upload.json()["id"],
            "scores": [
                {
                    "student_id": student["id"],
                    "ca1_score": 16,
                    "ca2_score": 18,
                    "exam_score": 54,
                }
            ],
        },
    )
    assert submitted.status_code == 200
    report = client.get(f"/api/v1/classes/{class_id}/report-cards", headers=admin_headers).json()[0]
    assert len(report["subjects"]) == 1
    assert report["subjects"][0]["total"] == 88
    assert (
        client.get(f"/api/v1/classes/{class_id}/report-cards", headers=admin_headers).json()[0][
            "student"
        ]["id"]
        == student["id"]
    )
    workbook = client.get(
        f"/api/v1/classes/{class_id}/report-cards/export.xlsx", headers=admin_headers
    )
    assert workbook.status_code == 200
    sheets = pd.ExcelFile(BytesIO(workbook.content)).sheet_names
    assert len(sheets) == 1
    exported = pd.read_excel(BytesIO(workbook.content), sheet_name=sheets[0])
    assert exported.loc[0, "Total / 100"] == 88


def test_upload_creates_new_student_once_then_reuses_name_on_later_subjects(
    client, token, monkeypatch, tmp_path
):
    from app.api import routes

    monkeypatch.setattr(
        routes, "get_settings", lambda: SimpleNamespace(upload_directory=str(tmp_path))
    )
    admin_headers = auth(token)
    class_id = client.post(
        "/api/v1/classes", headers=admin_headers, json={"name": "SS2", "arm": "A"}
    ).json()["id"]
    teacher = next(
        row
        for row in client.get("/api/v1/users", headers=admin_headers).json()
        if row["username"] == "math"
    )
    teacher_token = client.post(
        "/api/v1/auth/login", json={"username": "math", "password": "test-password-123"}
    ).json()["access_token"]

    workbook_content = BytesIO()
    with pd.ExcelWriter(workbook_content, engine="openpyxl") as writer:
        pd.DataFrame(
            [{"Name": "Student From Sheet", "CA 1": 15, "CA 2": 17, "Exams": 39}]
        ).to_excel(writer, index=False)

    def create_subject_and_upload(name: str):
        subject = client.post(
            "/api/v1/subjects",
            headers=admin_headers,
            json={"name": name, "school_class_id": class_id},
        ).json()
        client.put(
            f"/api/v1/subjects/{subject['id']}/teacher",
            headers=admin_headers,
            json={"teacher_id": teacher["id"]},
        )
        upload = client.post(
            f"/api/v1/subjects/{subject['id']}/documents?session=2026%2F2027&period=First%20Term",
            headers=auth(teacher_token),
            files={
                "file": (
                    "SS2_A_result.xlsx",
                    workbook_content.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        return subject, upload

    biology, first_upload = create_subject_and_upload("Biology")
    assert first_upload.status_code == 201
    assert first_upload.json()["matched_count"] == 0
    assert first_upload.json()["new_student_count"] == 1
    assert client.get(f"/api/v1/students?class_id={class_id}", headers=admin_headers).json() == []
    candidate = first_upload.json()["scores"][0]
    submitted = client.post(
        f"/api/v1/subjects/{biology['id']}/results",
        headers=auth(teacher_token),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "document_id": first_upload.json()["id"],
            "scores": [
                {
                    "student_id": candidate["id"],
                    "student_name": candidate["full_name"],
                    "admission_number": candidate["admission_number"],
                    "ca1_score": candidate["ca1_score"],
                    "ca2_score": candidate["ca2_score"],
                    "exam_score": candidate["exam_score"],
                }
            ],
        },
    )
    assert submitted.status_code == 200
    assert submitted.json()["created_students"] == 1

    chemistry, second_upload = create_subject_and_upload("Chemistry")
    assert second_upload.json()["matched_count"] == 1
    assert second_upload.json()["new_student_count"] == 0
    existing = second_upload.json()["scores"][0]
    assert existing["id"] is not None
    submitted_again = client.post(
        f"/api/v1/subjects/{chemistry['id']}/results",
        headers=auth(teacher_token),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "document_id": second_upload.json()["id"],
            "scores": [
                {
                    "student_id": existing["id"],
                    "student_name": existing["full_name"],
                    "admission_number": existing["admission_number"],
                    "ca1_score": existing["ca1_score"],
                    "ca2_score": existing["ca2_score"],
                    "exam_score": existing["exam_score"],
                }
            ],
        },
    )
    assert submitted_again.status_code == 200
    roster = client.get(f"/api/v1/students?class_id={class_id}", headers=admin_headers).json()
    assert len(roster) == 1


def test_five_subject_uploads_fill_one_report_for_fifteen_students(
    client, token, monkeypatch, tmp_path
):
    from app.api import routes

    monkeypatch.setattr(
        routes, "get_settings", lambda: SimpleNamespace(upload_directory=str(tmp_path))
    )
    admin_headers = auth(token)
    school_class = client.post(
        "/api/v1/classes", headers=admin_headers, json={"name": "SS2", "arm": "A"}
    ).json()
    class_id = school_class["id"]
    course_names = ["Biology", "Chemistry", "Physics", "Mathematics", "English"]
    created = client.post(
        "/api/v1/subjects",
        headers=admin_headers,
        json={"name": course_names[0], "class_ids": [class_id]},
    )
    assert created.status_code == 201
    for course_name in course_names[1:]:
        response = client.post(
            "/api/v1/subjects",
            headers=admin_headers,
            json={"name": course_name, "class_ids": [class_id]},
        )
        assert response.status_code == 201
    subjects = client.get(f"/api/v1/subjects?class_id={class_id}", headers=admin_headers).json()
    teacher = next(
        row
        for row in client.get("/api/v1/users", headers=admin_headers).json()
        if row["username"] == "math"
    )
    teacher_token = client.post(
        "/api/v1/auth/login",
        json={"username": teacher["username"], "password": "test-password-123"},
    ).json()["access_token"]
    teacher_headers = auth(teacher_token)
    for subject in subjects:
        assigned = client.put(
            f"/api/v1/subjects/{subject['id']}/teacher",
            headers=admin_headers,
            json={"teacher_id": teacher["id"]},
        )
        assert assigned.status_code == 200

    names = [
        "Adebayo Daniel",
        "Okafor Chiamaka",
        "Ibrahim Musa",
        "Eze Favour",
        "Olawale Samuel",
        "Bello Zainab",
        "Nwosu Precious",
        "Adeyemi David",
        "Abubakar Maryam",
        "Ojo Emmanuel",
        "Uche Esther",
        "Garba Hassan",
        "Balogun Deborah",
        "Onyeka Michael",
        "Yusuf Aisha",
    ]
    for subject_index, subject in enumerate(subjects):
        content = BytesIO()
        with pd.ExcelWriter(content, engine="openpyxl") as writer:
            pd.DataFrame(
                [
                    {
                        "Name": name,
                        "CA 1": 10 + (student_index + subject_index) % 11,
                        "CA 2": 9 + (student_index * 2 + subject_index) % 12,
                        "Exams": 40 + (student_index * 3 + subject_index) % 21,
                    }
                    for student_index, name in enumerate(names)
                ]
            ).to_excel(writer, index=False)
        upload = client.post(
            f"/api/v1/subjects/{subject['id']}/documents?session=2026%2F2027&period=First%20Term",
            headers=teacher_headers,
            files={
                "file": (
                    f"SS2_A_{subject['name']}.xlsx",
                    content.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert upload.status_code == 201
        if subject_index == 0:
            assert upload.json()["new_student_count"] == 15
            assert (
                client.get(f"/api/v1/students?class_id={class_id}", headers=admin_headers).json()
                == []
            )
        else:
            assert upload.json()["matched_count"] == 15
            assert upload.json()["new_student_count"] == 0
        scores = upload.json()["scores"]
        submitted = client.post(
            f"/api/v1/subjects/{subject['id']}/results",
            headers=teacher_headers,
            json={
                "session": "2026/2027",
                "period": "First Term",
                "document_id": upload.json()["id"],
                "scores": [
                    {
                        "student_id": score["id"],
                        "student_name": score["full_name"],
                        "admission_number": score["admission_number"],
                        "ca1_score": score["ca1_score"],
                        "ca2_score": score["ca2_score"],
                        "exam_score": score["exam_score"],
                    }
                    for score in scores
                ],
            },
        )
        assert submitted.status_code == 200

    reports = client.get(
        f"/api/v1/classes/{class_id}/report-cards?session=2026%2F2027&period=First%20Term",
        headers=admin_headers,
    ).json()
    assert len(reports) == 15
    assert all(len(report["subjects"]) == 5 for report in reports)
    assert all(report["ready_for_approval"] for report in reports)
    assert all(
        result["total"] == result["ca1_score"] + result["ca2_score"] + result["exam_score"]
        for report in reports
        for result in report["subjects"]
    )


def test_teacher_self_signup_is_immediate_then_principal_assigns_work(client, token):
    signup = client.post(
        "/api/v1/auth/teacher-signup",
        json={
            "username": "new-teacher",
            "full_name": "New Teacher",
            "email": "new.teacher@gmail.com",
            "password": "teacher-registration-123",
        },
    )
    assert signup.status_code == 201
    assert signup.json()["user"]["email"] == "new.teacher@gmail.com"
    assert signup.json()["user"]["role"] == "teacher"
    email_login = client.post(
        "/api/v1/auth/login",
        json={"username": "new.teacher@gmail.com", "password": "teacher-registration-123"},
    )
    assert email_login.status_code == 200
    assigned_classes = client.get("/api/v1/classes", headers=auth(signup.json()["access_token"]))
    assert assigned_classes.status_code == 200
    assert assigned_classes.json() == []
    directory = client.get("/api/v1/users", headers=auth(token))
    registered = next(row for row in directory.json() if row["username"] == "new-teacher")
    assert registered["email"] == "new.teacher@gmail.com"
    class_id = client.post(
        "/api/v1/classes", headers=auth(token), json={"name": "JSS2", "arm": "A"}
    ).json()["id"]
    student = client.post(
        "/api/v1/students",
        headers=auth(token),
        json={
            "admission_number": "NEW001",
            "full_name": "Roster Student",
            "school_class_id": class_id,
        },
    ).json()
    subject = client.post(
        "/api/v1/subjects",
        headers=auth(token),
        json={"name": "Basic Science", "school_class_id": class_id},
    ).json()
    denied = client.post(
        f"/api/v1/subjects/{subject['id']}/results",
        headers=auth(signup.json()["access_token"]),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "scores": [
                {"student_id": student["id"], "ca1_score": 10, "ca2_score": 11, "exam_score": 40}
            ],
        },
    )
    assert denied.status_code == 403
    assigned = client.put(
        f"/api/v1/subjects/{subject['id']}/teacher",
        headers=auth(token),
        json={"teacher_id": signup.json()["user"]["id"]},
    )
    assert assigned.status_code == 200
    visible_subjects = client.get("/api/v1/subjects", headers=auth(signup.json()["access_token"]))
    assert [row["name"] for row in visible_subjects.json()] == ["Basic Science"]


def test_teacher_signup_requests_multiple_assignments_and_class_teacher_sees_all_results(
    client, token
):
    admin_headers = auth(token)
    class_id = client.post(
        "/api/v1/classes", headers=admin_headers, json={"name": "SS2", "arm": "A"}
    ).json()["id"]
    biology = client.post(
        "/api/v1/subjects",
        headers=admin_headers,
        json={"name": "Biology", "school_class_id": class_id},
    ).json()
    chemistry = client.post(
        "/api/v1/subjects",
        headers=admin_headers,
        json={"name": "Chemistry", "school_class_id": class_id},
    ).json()
    student = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "admission_number": "SS2-ASSIGN-01",
            "full_name": "Assignment Test Student",
            "school_class_id": class_id,
        },
    ).json()
    signup = client.post(
        "/api/v1/auth/teacher-signup",
        json={
            "username": "multi-class-teacher",
            "full_name": "Multi Class Teacher",
            "email": "multi.teacher@example.com",
            "password": "multi-teacher-password-123",
            "assignments": [
                {
                    "class_id": class_id,
                    "class_teacher": True,
                    "subject_ids": [biology["id"]],
                }
            ],
        },
    )
    assert signup.status_code == 201
    teacher_headers = auth(signup.json()["access_token"])
    assert signup.json()["assignment_status"] == "pending"
    assert client.get("/api/v1/classes", headers=teacher_headers).json() == []
    requests = client.get("/api/v1/teacher-assignment-requests", headers=admin_headers)
    assignment_request = next(
        row for row in requests.json() if row["teacher"]["email"] == "multi.teacher@example.com"
    )
    approved = client.post(
        f"/api/v1/teacher-assignment-requests/{assignment_request['id']}/approve",
        headers=admin_headers,
    )
    assert approved.json()["status"] == "approved"
    assert client.get("/api/v1/subjects", headers=teacher_headers).json()[0]["name"] == "Biology"

    other_teacher = client.get("/api/v1/users", headers=admin_headers).json()[0]
    client.put(
        f"/api/v1/subjects/{chemistry['id']}/teacher",
        headers=admin_headers,
        json={"teacher_id": other_teacher["id"]},
    )
    other_token = client.post(
        "/api/v1/auth/login",
        json={"username": other_teacher["username"], "password": "test-password-123"},
    ).json()["access_token"]
    result = client.post(
        f"/api/v1/subjects/{chemistry['id']}/results",
        headers=auth(other_token),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "scores": [
                {
                    "student_id": student["id"],
                    "ca1_score": 12,
                    "ca2_score": 13,
                    "exam_score": 50,
                }
            ],
        },
    )
    assert result.status_code == 200
    class_reports = client.get(
        f"/api/v1/classes/{class_id}/report-cards?session=2026%2F2027&period=First%20Term",
        headers=teacher_headers,
    )
    assert [row["subject"] for row in class_reports.json()[0]["subjects"]] == ["Chemistry"]
    student_report = client.get(
        f"/api/v1/students/{student['id']}/report-card", headers=teacher_headers
    )
    report_subjects = student_report.json()["results"]
    assert [row["subject"] for row in report_subjects] == ["Biology", "Chemistry"]
    assert report_subjects[0]["status"] == "awaiting results"


def test_one_shared_subject_can_be_offered_to_multiple_classes(client, token):
    headers = auth(token)
    class_ids = [
        client.post(
            "/api/v1/classes",
            headers=headers,
            json={"name": level, "arm": "A"},
        ).json()["id"]
        for level in ("SS1", "SS2", "SS3")
    ]

    response = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={"name": "Biology", "class_ids": class_ids},
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Biology"
    assert response.json()["class_ids"] == class_ids
    assert len(response.json()["offerings"]) == 3
    offerings = client.get("/api/v1/subjects", headers=headers).json()
    biology = [subject for subject in offerings if subject["name"] == "Biology"]
    assert len(biology) == 3
    assert len({subject["course_id"] for subject in biology}) == 1

    added_again = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={"name": " biology ", "class_ids": class_ids},
    )
    assert added_again.status_code == 201
    assert len(client.get("/api/v1/subjects", headers=headers).json()) == 3


def test_teacher_signup_can_request_a_new_class_and_shared_subject(client, token):
    signup = client.post(
        "/api/v1/auth/teacher-signup",
        json={
            "username": "biology-teacher",
            "full_name": "Biology Teacher",
            "email": "biology.teacher@example.com",
            "password": "biology-teacher-password-123",
            "assignments": [
                {
                    "class_name": "SS2",
                    "class_arm": "B",
                    "class_teacher": True,
                    "subjects": ["Biology", "Chemistry"],
                }
            ],
        },
    )
    assert signup.status_code == 201
    assert signup.json()["assignment_status"] == "pending"
    admin_headers = auth(token)
    classes = client.get("/api/v1/classes", headers=admin_headers).json()
    created_class = next(row for row in classes if row["name"] == "SS2" and row["arm"] == "B")
    offerings = client.get(
        f"/api/v1/subjects?class_id={created_class['id']}", headers=admin_headers
    ).json()
    assert {subject["name"] for subject in offerings} == {"Biology", "Chemistry"}
    assert client.get("/api/v1/classes", headers=auth(signup.json()["access_token"])).json() == []


def test_principal_self_signup_is_immediate_and_can_manage_classes(client):
    signup = client.post(
        "/api/v1/auth/principal-signup",
        json={
            "username": "head-principal",
            "full_name": "Head Principal",
            "email": "principal@gmail.com",
            "password": "principal-password-123",
        },
    )
    assert signup.status_code == 201
    assert signup.json()["user"]["role"] == "principal"
    headers = auth(signup.json()["access_token"])
    created_class = client.post(
        "/api/v1/classes", headers=headers, json={"name": "SS3", "arm": "A"}
    )
    assert created_class.status_code == 201
    teacher = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "principal-teacher",
            "full_name": "Assigned Teacher",
            "email": "assigned.teacher@gmail.com",
            "password": "assigned-teacher-password",
            "role": "teacher",
        },
    )
    class_assignment = client.put(
        f"/api/v1/classes/{created_class.json()['id']}/class-teacher",
        headers=headers,
        json={"teacher_id": teacher.json()["id"]},
    )
    assert class_assignment.status_code == 200
    student = client.post(
        "/api/v1/students",
        headers=headers,
        json={
            "admission_number": "CT001",
            "full_name": "Class Teacher Student",
            "school_class_id": created_class.json()["id"],
        },
    ).json()
    subject = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={"name": "Biology", "school_class_id": created_class.json()["id"]},
    ).json()
    subject_assignment = client.put(
        f"/api/v1/subjects/{subject['id']}/teacher",
        headers=headers,
        json={"teacher_id": teacher.json()["id"]},
    )
    assert subject_assignment.status_code == 200
    teacher_login = client.post(
        "/api/v1/auth/login",
        json={"username": "assigned.teacher@gmail.com", "password": "assigned-teacher-password"},
    ).json()
    submitted = client.post(
        f"/api/v1/subjects/{subject['id']}/results",
        headers=auth(teacher_login["access_token"]),
        json={
            "session": "2026/2027",
            "period": "First Term",
            "scores": [
                {"student_id": student["id"], "ca1_score": 17, "ca2_score": 18, "exam_score": 52}
            ],
        },
    )
    assert submitted.status_code == 200
    class_reports = client.get(
        f"/api/v1/classes/{created_class.json()['id']}/report-cards",
        headers=auth(teacher_login["access_token"]),
    )
    assert class_reports.status_code == 200
    assert class_reports.json()[0]["subjects"][0]["subject"] == "Biology"
    assert class_reports.json()[0]["subjects"][0]["total"] == 87
    email_login = client.post(
        "/api/v1/auth/login",
        json={"username": "principal@gmail.com", "password": "principal-password-123"},
    )
    assert email_login.status_code == 200


def test_development_cors_allows_vite_localhost_origins(client):
    response = client.options(
        "/api/v1/auth/teacher-signup",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_account_delete_deactivates_and_can_be_restored(client, token):
    signup = client.post(
        "/api/v1/auth/teacher-signup",
        json={
            "username": "remove-me",
            "full_name": "Teacher To Deactivate",
            "email": "remove.me@gmail.com",
            "password": "deactivation-test-123",
        },
    )
    account_id = signup.json()["user"]["id"]
    removed = client.delete(f"/api/v1/accounts/{account_id}", headers=auth(token))
    assert removed.status_code == 200
    assert removed.json()["active"] is False
    visible_teachers = client.get("/api/v1/users", headers=auth(token)).json()
    assert all(row["id"] != account_id for row in visible_teachers)
    denied_login = client.post(
        "/api/v1/auth/login",
        json={"username": "remove.me@gmail.com", "password": "deactivation-test-123"},
    )
    assert denied_login.status_code == 401
    restored = client.patch(
        f"/api/v1/accounts/{account_id}/status",
        headers=auth(token),
        json={"active": True},
    )
    assert restored.status_code == 200
    allowed_login = client.post(
        "/api/v1/auth/login",
        json={"username": "remove-me", "password": "deactivation-test-123"},
    )
    assert allowed_login.status_code == 200
