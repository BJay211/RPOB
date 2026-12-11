# API Design (Initial Contract)

Base path: `/api/v1`. FastAPI OpenAPI/Swagger is the generated contract and must document request/response schemas, status codes, and permissions. JSON responses use stable IDs, UTC ISO-8601 timestamps, pagination, and consistent validation/error envelopes. Use secure cookie sessions and CSRF tokens for browser mutations. Mutating routes accept an idempotency key where retries could duplicate work.

## Endpoint groups

| Group | Initial routes |
|---|---|
| Auth | `POST /auth/login`, `POST /auth/teacher-signup` (active account, assignment required), `POST /auth/principal-signup` (immediate principal account), `POST /auth/logout`, `POST /auth/refresh` (if refresh is needed), `POST /auth/forgot-password`, `POST /auth/reset-password`, `GET /auth/me` |
| Users / access | `GET/POST /users`, `GET/PATCH /users/{id}`, `PUT /users/{id}/roles`, `POST /users/{id}/reset-password` (admin permission) |
| Students | `GET/POST /students`, `GET/PUT /students/{id}`, `PATCH /students/{id}/status`, `GET /students/{id}/academic-history`, `POST /students/import/validate`, `POST /students/import/commit`, `GET /students/import/template` |
| Teachers | `GET/POST /teachers`, `GET/PUT /teachers/{id}`, `GET /teachers/{id}/assignments`, `POST /teachers/{id}/assignments`, `DELETE`/deactivate assignment route (audited) |
| Classes | `GET/POST /classes`, `GET/PATCH /classes/{id}`, `GET/POST /classes/{id}/arms`, `GET /class-arms/{id}/students`, enrollment/promote/transfer routes |
| Subjects | `GET/POST /subjects`, `GET/PATCH /subjects/{id}`, `GET/POST /subject-offerings`, `GET/PATCH /subject-offerings/{id}`, assignment routes |
| Academics | `GET/POST /academic-sessions`, `PATCH /academic-sessions/{id}`, `POST /academic-sessions/{id}/periods`, `PATCH /academic-periods/{id}`, open/close/reopen routes with authorization |
| Configuration | assessment component CRUD/version routes, grading scale/range CRUD/validation routes, approval policy routes |
| Results | `GET /results`, `POST /result-upload-batches`, `GET /result-upload-batches/{id}`, `POST /result-upload-batches/{id}/process`, `GET/PUT /result-upload-batches/{id}/extraction`, `POST /result-upload-batches/{id}/confirm`, `POST /result-submissions/{id}/submit` |
| Approvals | `POST /results/{id}/approve` (principal/admin in current MVP); configurable verify/reject stages and correction-request routes are planned |
| Report cards | `GET /report-cards`, `GET /report-cards/{id}`, `GET /report-cards/{id}/pdf`, `GET /students/{id}/report-cards`, `GET /class-arms/{id}/report-cards`, batch export job routes |
| Notifications | `GET /notifications`, `PATCH /notifications/{id}/read`, `POST /announcements`, `GET /announcements` |
| Monitoring / audit | `GET /submission-progress`, `GET /audit-logs` (scoped/admin-only) |
| Settings | `GET/PATCH /school-settings` |
| Results import/export | `POST /subjects/{id}/documents` (image/PDF/CSV/XLSX extraction draft), `GET /subjects/{id}/result-template.xlsx`, `POST /subjects/{id}/results` (CA1/CA2/Exam), `GET /classes/{id}/report-cards/export.xlsx` (one worksheet per student) |

## API behavior requirements

- List routes support bounded `limit`, cursor/offset pagination, search/filter, and stable sort. Do not allow unrestricted bulk fetches.
- Resource IDs are opaque. Backend checks role permission and object scope on every read and write.
- Upload uses an authorized upload flow to private object storage or streaming API upload with strict limits. Never accept a client-supplied storage key as proof of authorization.
- Extraction updates use optimistic version (`ETag`/`If-Match` or version field) to prevent lost edits. Confirmation validates the full batch and performs result persistence in one transaction.
- Error codes distinguish validation, permission denied, not found, conflict/duplicate, locked period, and OCR processing failure without leaking protected data.
- `POST .../confirm`, import commit, submission, approval, and correction decisions are idempotent or reject duplicate replay safely.
- Provide generated Swagger at a non-publicly exposed or authenticated production location according to deployment policy.
