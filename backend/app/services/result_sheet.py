from __future__ import annotations

import io
import re
from difflib import SequenceMatcher
from typing import Any

import pandas as pd


def _key(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def _text(value: Any) -> str:
    return "" if value is None or pd.isna(value) else str(value).strip()


def _number(value: Any) -> int | None:
    if pd.isna(value) or str(value).strip() == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return int(parsed) if parsed.is_integer() else None


def _empty_rows(roster: list[dict]) -> list[dict]:
    return [
        {
            **student,
            "ca1_score": None,
            "ca2_score": None,
            "exam_score": None,
            "matched": False,
        }
        for student in roster
    ]


def _match_student(row: dict, roster: list[dict]) -> dict | None:
    admission = _key(row.get("admission_number", row.get("admission no", "")))
    name = _key(row.get("student_name", row.get("full_name", row.get("name", ""))))
    if admission:
        matches = [student for student in roster if _key(student["admission_number"]) == admission]
        if len(matches) == 1:
            return matches[0]
        return None
    if name:
        matches = [student for student in roster if _key(student["full_name"]) == name]
        if len(matches) == 1:
            return matches[0]
    return None


def parse_tabular_sheet(content: bytes, extension: str, roster: list[dict]) -> list[dict]:
    aliases = {
        "admission_number": {
            "admissionnumber",
            "admissionno",
            "admissionid",
            "studentid",
            "rollno",
            "regno",
        },
        "student_name": {
            "studentname",
            "studentsname",
            "fullname",
            "name",
            "student",
            "learnername",
            "pupilname",
            "candidate",
        },
        "ca1_score": {"ca1", "ca1score", "firstca", "firstassessment", "cat1", "continuous1"},
        "ca2_score": {"ca2", "ca2score", "secondca", "secondassessment", "cat2", "continuous2"},
        "exam_score": {"exam", "exams", "examscore", "examination", "exammark", "finalexam"},
    }
    if extension == ".csv":
        sheets = {"CSV": pd.read_csv(io.BytesIO(content), header=None, dtype=str)}
    else:
        sheets = pd.read_excel(
            io.BytesIO(content), sheet_name=None, header=None, engine="openpyxl", dtype=str
        )
    result = _empty_rows(roster)
    by_id = {student["id"]: student for student in result}
    seen: set[int] = set()
    candidates: list[dict] = []
    candidate_indexes: dict[str, list[int]] = {}
    parsed_sheet = False
    for frame in sheets.values():
        header = None
        header_row = -1
        for row_index in range(min(len(frame), 30)):
            mapped = {}
            for column_index, value in enumerate(frame.iloc[row_index].tolist()):
                normalized = _key(value)
                for field, names in aliases.items():
                    if normalized in names and field not in mapped:
                        mapped[field] = column_index
            if all(field in mapped for field in ("ca1_score", "ca2_score", "exam_score")) and (
                "admission_number" in mapped or "student_name" in mapped
            ):
                header, header_row = mapped, row_index
                break
        if header is None:
            continue
        parsed_sheet = True
        for _, source in frame.iloc[header_row + 1 :].iterrows():
            source_row = {
                field: source.iloc[index]
                for field, index in header.items()
                if field in {"admission_number", "student_name"} and index < len(source)
            }
            student = _match_student(source_row, roster)
            values = {
                field: _number(source.iloc[header[field]])
                for field in ("ca1_score", "ca2_score", "exam_score")
            }
            if not student:
                full_name = _text(source_row.get("student_name"))
                admission_number = _text(source_row.get("admission_number"))
                if not full_name:
                    continue
                key = _key(admission_number) or _key(full_name)
                duplicate_indexes = candidate_indexes.setdefault(key, [])
                if duplicate_indexes:
                    for duplicate_index in duplicate_indexes:
                        candidates[duplicate_index]["ambiguous"] = True
                candidate_index = len(candidates)
                duplicate_indexes.append(candidate_index)
                candidates.append(
                    {
                        "id": None,
                        "full_name": full_name,
                        "admission_number": admission_number,
                        **values,
                        "matched": False,
                        "is_new": True,
                        "ambiguous": bool(duplicate_indexes[:-1]),
                    }
                )
                continue
            if student["id"] in seen:
                by_id[student["id"]]["ambiguous"] = True
                continue
            row = by_id[student["id"]]
            row.update(values)
            row["matched"] = all(value is not None for value in values.values())
            row["ambiguous"] = False
            row["is_new"] = False
            seen.add(student["id"])
    if not parsed_sheet:
        raise ValueError(
            "Could not identify the result columns. Include Name or Admission No., "
            "CA1, CA2, and Exam headings."
        )
    return result + candidates


def _ocr_image(content: bytes) -> str:
    try:
        import pytesseract
        from PIL import Image

        image = Image.open(io.BytesIO(content))
        return pytesseract.image_to_string(image, config="--psm 6")
    except (ImportError, OSError, RuntimeError) as exc:
        raise RuntimeError(
            "Image OCR is unavailable on this server. Upload an Excel/CSV sheet or enter "
            "the marks manually."
        ) from exc
    except Exception as exc:
        # pytesseract raises TesseractNotFoundError if its system executable is absent.
        if exc.__class__.__name__ == "TesseractNotFoundError":
            raise RuntimeError(
                "Tesseract OCR is not installed on this server. Upload an Excel/CSV sheet "
                "or enter the marks manually."
            ) from exc
        raise


def parse_image_text(text: str, roster: list[dict]) -> list[dict]:
    result = _empty_rows(roster)
    by_id = {student["id"]: student for student in result}
    for line in text.splitlines():
        cleaned = re.sub(r"[^a-z0-9 ]", " ", line.lower())
        cleaned = " ".join(cleaned.split())
        tokens = re.findall(r"\d{1,3}", line)
        if len(tokens) < 3:
            continue
        candidates = []
        for student in roster:
            name = " ".join(re.sub(r"[^a-z0-9 ]", " ", student["full_name"].lower()).split())
            similarity = SequenceMatcher(None, name, cleaned).ratio()
            if name and (name in cleaned or similarity >= 0.78):
                candidates.append((similarity, student))
        if not candidates:
            continue
        candidates.sort(key=lambda pair: pair[0], reverse=True)
        if len(candidates) > 1 and candidates[0][0] - candidates[1][0] < 0.08:
            continue
        student = candidates[0][1]
        values = [_number(value) for value in tokens[-3:]]
        row = by_id[student["id"]]
        if student["id"] in {r["id"] for r in result if r["matched"]}:
            continue
        if all(value is not None for value in values):
            row.update(ca1_score=values[0], ca2_score=values[1], exam_score=values[2], matched=True)
    return result


def extract_result_sheet(
    content: bytes, media_type: str, filename: str, roster: list[dict]
) -> tuple[str, list[dict]]:
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension in {"csv", "xlsx"}:
        rows = parse_tabular_sheet(content, f".{extension}", roster)
        return "", rows
    if media_type in {"image/jpeg", "image/png"}:
        text = _ocr_image(content)
        return text, parse_image_text(text, roster)
    return "", _empty_rows(roster)
