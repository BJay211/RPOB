# Database Schema and ER Diagram

PostgreSQL is the source of truth. UUID primary keys are recommended for externally referenced records; timestamps are UTC. `created_at`, `updated_at`, and appropriate `status` fields are omitted from some descriptions below for readability. Use restrictive foreign keys for historical records; deactivate rather than cascade-delete academic entities. JSONB is appropriate for audit snapshots/provider metadata and configurable non-core attributes, not as a substitute for relational academic records.

## Entity relationship diagram

```mermaid
erDiagram
  USERS ||--o{ USER_ROLES : has
  ROLES ||--o{ USER_ROLES : assigned
  ROLES ||--o{ ROLE_PERMISSIONS : grants
  PERMISSIONS ||--o{ ROLE_PERMISSIONS : included
  USERS o|--o| TEACHERS : profile
  USERS ||--o{ AUDIT_LOGS : performs
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ ANNOUNCEMENTS : authors
  CLASSES ||--o{ CLASS_ARMS : contains
  STUDENTS ||--o{ STUDENT_CLASS_ENROLMENTS : enrolls
  CLASS_ARMS ||--o{ STUDENT_CLASS_ENROLMENTS : roster
  ACADEMIC_PERIODS ||--o{ STUDENT_CLASS_ENROLMENTS : period
  SUBJECTS ||--o{ SUBJECT_OFFERINGS : offered
  CLASS_ARMS ||--o{ SUBJECT_OFFERINGS : for_arm
  ACADEMIC_PERIODS ||--o{ SUBJECT_OFFERINGS : during
  TEACHERS ||--o{ TEACHER_ASSIGNMENTS : assigned
  SUBJECT_OFFERINGS ||--o{ TEACHER_ASSIGNMENTS : taught
  SUBJECT_OFFERINGS ||--o{ ASSESSMENT_COMPONENTS : configures
  STUDENTS ||--o{ REPORT_CARDS : owns
  ACADEMIC_PERIODS ||--o{ REPORT_CARDS : period
  CLASS_ARMS ||--o{ REPORT_CARDS : snapshot_arm
  REPORT_CARDS ||--o{ STUDENT_SUBJECT_RESULTS : contains
  SUBJECT_OFFERINGS ||--o{ STUDENT_SUBJECT_RESULTS : result_for
  STUDENT_SUBJECT_RESULTS ||--o{ ASSESSMENT_SCORES : has
  ASSESSMENT_COMPONENTS ||--o{ ASSESSMENT_SCORES : scored_on
  GRADING_SCALES ||--o{ GRADING_SCALE_RANGES : defines
  ACADEMIC_PERIODS ||--o{ RESULT_UPLOAD_BATCHES : period
  TEACHERS ||--o{ RESULT_UPLOAD_BATCHES : uploads
  RESULT_UPLOAD_BATCHES ||--o{ UPLOADED_DOCUMENTS : contains
  RESULT_UPLOAD_BATCHES ||--o{ EXTRACTED_RESULT_ROWS : extracts
  EXTRACTED_RESULT_ROWS ||--o{ EXTRACTED_SCORE_VALUES : parses
  ASSESSMENT_COMPONENTS ||--o{ EXTRACTED_SCORE_VALUES : identifies
  RESULT_UPLOAD_BATCHES ||--o{ RESULT_SUBMISSIONS : submitted_as
  RESULT_SUBMISSIONS ||--o{ RESULT_APPROVALS : reviewed_by
  STUDENT_SUBJECT_RESULTS ||--o{ RESULT_CORRECTION_REQUESTS : corrected_by
  REPORT_CARDS ||--o{ REPORT_CARD_COMMENTS : comments
  STUDENTS ||--o{ ATTENDANCE_RECORDS : attendance
  ACADEMIC_PERIODS ||--o{ ATTENDANCE_RECORDS : during
```

## Tables and important columns

### Identity, access, school

- `users`: `id PK`, `email UNIQUE`, `username UNIQUE NULL`, `password_hash`, `active`, `last_login_at`.
- `roles`: `id PK`, `code UNIQUE`, `name`, `system_role`; `permissions`: `id PK`, `code UNIQUE`; `user_roles(user_id FK, role_id FK, UNIQUE(user_id,role_id))`; `role_permissions(role_id FK, permission_id FK, UNIQUE(role_id,permission_id))`.
- `teachers`: `id PK`, `user_id UNIQUE FK`, name fields, phone, employee identifier UNIQUE NULL, active.
- `school_settings`: singleton row (enforce a stable key/check), name, address/contact/motto, logo object key, branding JSONB, locale/time zone, configurable report options.
- `audit_logs`: actor FK nullable for system events, action, entity type/id, old/new JSONB, reason, request/correlation ID, timestamp; index `(entity_type, entity_id, created_at)`.
- `notifications`: recipient FK, type, title/body, payload JSONB, read timestamp; `announcements`: author FK, content, audience/role targeting, publish window.

### Academic structure

- `academic_sessions`: `id PK`, name UNIQUE, start/end dates, status, active flag; partial unique index allowing at most one active session.
- `academic_periods`: `id PK`, `session_id FK`, name, sequence, dates, submission status/open/close times; `UNIQUE(session_id, name)` and `UNIQUE(session_id, sequence)`; prevent multiple active periods if policy requires.
- `classes`: `id PK`, name UNIQUE, sequence, active.
- `class_arms`: `id PK`, `class_id FK`, name, active, `UNIQUE(class_id,name)`.
- `students`: `id PK`, `admission_number UNIQUE`, names, optional gender/DOB/photo/admission date, active/status, optional configurable fields JSONB.
- `student_class_enrolments`: `id PK`, student FK, class_arm FK, academic_period FK, start/end/status; `UNIQUE(student_id, academic_period_id)` for one roster placement per period. Preserve transfer history using effective dates/events or enrollment status, with an exclusion/validation rule preventing overlapping active placements. Report cards snapshot the enrollment's class arm.
- `subjects`: `id PK`, code UNIQUE, name, description, active.
- `subject_offerings`: `id PK`, subject FK, class_arm FK, academic_period FK, required flag, assessment/grading configuration version references, active; `UNIQUE(subject_id,class_arm_id,academic_period_id)`.
- `teacher_assignments`: `id PK`, teacher FK, offering FK, assignment role, effective dates, active; unique active assignment per teacher/offering/role (use partial unique index where appropriate). Class-teacher responsibility may use an explicit `class_teacher_assignments` table keyed by arm + period.

### Assessment configuration and results

- `assessment_components`: `id PK`, offering FK (or offering configuration FK), code/name, max_score DECIMAL > 0, weight/contribution, display_order, active, input type; unique `(offering_id, code)`. Once results exist, edits create a new version rather than mutating historical maxima.
- `grading_scales`: `id PK`, name, version, active; `grading_scale_ranges`: `id PK`, scale FK, minimum and maximum inclusive numeric bounds, grade, remark, display order. Validate range bounds/order/gaps in a transaction/service and preferably a DB exclusion constraint for overlap. Store a scale version reference for reproducibility.
- `report_cards`: `id PK`, student FK, academic_period FK, class_arm snapshot FK, enrollment FK, status, calculated totals/average snapshot optional, config-version references, published timestamp; **UNIQUE(student_id, academic_period_id)**. Use transactionally created/upserted identity; do not create per subject.
- `student_subject_results`: `id PK`, report_card FK, subject_offering FK, status, submitted/approved metadata, version; **UNIQUE(report_card_id, subject_offering_id)**. Verify offering's period/arm agrees with the report-card period/arm in service logic (or denormalize period/arm with composite FK if warranted).
- `assessment_scores`: `id PK`, subject_result FK, assessment_component FK, score DECIMAL >= 0, source extracted-row FK nullable, confirmed_by FK, confirmed_at; **UNIQUE(subject_result_id, assessment_component_id)** and score <= component maximum enforced in transactional service (cross-table CHECK is not available in ordinary PostgreSQL constraints). Store corrections as events, not silent score replacement.
- `report_card_comments`: report card FK, author FK, kind (subject/class/principal), text, status, timestamps; unique per report card/kind/author as policy requires.
- `attendance_records`: future-ready relation to student/enrollment and date/status; not exposed as a full first-release module.

### Upload, extraction, workflow

- `result_upload_batches`: uploader teacher FK, offering FK, academic period FK, assessment mode, status, idempotency key, content fingerprint, OCR provider/version, timestamps; unique `(uploader_id,idempotency_key)` when supplied. Persist offering/period and verify consistency.
- `uploaded_documents`: batch FK, private object key UNIQUE, original filename, media type, byte size, checksum, page/image index, processing metadata, access classification.
- `extracted_result_rows`: batch FK, source document FK, row index, raw name/admission no, matched student FK nullable, match status, row confidence, review status, coordinates, warnings JSONB. Never treat this table as confirmed score storage.
- `extracted_score_values`: extracted row FK, assessment component FK nullable (unmapped column requires review), raw value, normalized numeric value nullable, confidence, status, source coordinates.
- `result_submissions`: batch FK and/or offering/period, submitted by, status, submitted timestamp, version; prevent duplicate active submission for the same offering/period unless a correction/replacement is authorized.
- `result_approvals`: submission FK, stage, decision, reviewer FK, reason, timestamp; enforce configured sequence and self-approval rules in transaction/service.
- `result_correction_requests`: subject result/score reference, old/new values, reason, requester, approver, decision, timestamps; approved mutation and audit event occur atomically.

## Required uniqueness and integrity rules

| Rule | Constraint / enforcement |
|---|---|
| Unique admission number | `UNIQUE(students.admission_number)`; case/whitespace normalization policy documented. |
| One report card per student per period | `UNIQUE(report_cards.student_id, report_cards.academic_period_id)`. |
| One subject result per report card/offering | `UNIQUE(student_subject_results.report_card_id, student_subject_results.subject_offering_id)`. |
| One score per component/result | `UNIQUE(assessment_scores.student_subject_result_id, assessment_scores.assessment_component_id)`. |
| One student roster placement per period | `UNIQUE(student_class_enrolments.student_id, student_class_enrolments.academic_period_id)`; transfers represented with effective history and explicit current placement. |
| One subject offering per subject/arm/period | `UNIQUE(subject_id,class_arm_id,academic_period_id)`. |
| Nonnegative valid scores | DB `CHECK(score >= 0)` plus service validation `score <= configured maximum`, in same transaction. |
| No overlapping grading ranges | Service validation plus PostgreSQL range exclusion constraint where representation permits; explicit policy for allowed gaps and inclusive boundaries. |
| One active session | Partial unique index on active session rows. |
| Idempotent batch retry | Unique uploader/idempotency key and content fingerprint duplicate detection; conflicting content is never silently applied. |

Use explicit indexes for all foreign keys used in scopes and list views, including `(offering_id, period/status)`, `(teacher_id, active)`, `(student_id, academic_period_id)`, `(report_card_id, status)`, and upload status/time. ORM relationships must not enable cascading deletion of historical academic records.
