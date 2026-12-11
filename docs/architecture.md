# School Results Management System — Architecture

## Goals and boundaries

The first release is a single-school, modular web application for managing academic structure, student and teacher records, assessment scores, result review/approval, and report cards. There is no school tenant identifier, school switching, parent portal, student portal, fee module, attendance module, or timetable module in this release. School identity and preferences live in one `school_settings` record. Modules are separated so future portals and school services can be added without changing the results domain.

## Application architecture

```mermaid
flowchart LR
  U[Admin / Teacher browser] -->|HTTPS, React SPA| FE[React + TypeScript + Vite]
  FE -->|JSON REST /api/v1, secure session| API[FastAPI]
  API --> AUTH[Auth + RBAC]
  API --> ADMIN[Administration services]
  API --> RESULT[Results + workflow services]
  API --> OCR[OCR adapter / job worker]
  API --> REPORT[Report + PDF service]
  AUTH --> DB[(PostgreSQL)]
  ADMIN --> DB
  RESULT --> DB
  REPORT --> DB
  API --> OBJ[(Private object storage)]
  OCR --> OBJ
  OCR --> PROVIDER[OCR provider]
  API --> JOBS[Background job queue]
  JOBS --> OCR
  JOBS --> REPORT
  API --> OBS[Logs / metrics / error monitoring]
```

### Components and responsibilities

- **Frontend:** TypeScript, React, Vite, Tailwind, accessible component primitives, React Router, TanStack Query, React Hook Form + Zod, Recharts. It renders only capabilities allowed by the server and never serves as the security boundary.
- **API:** Python + FastAPI, Pydantic, SQLAlchemy 2.x, Alembic. Versioned REST API. Domain services own authorization-sensitive operations and transaction boundaries.
- **Database:** PostgreSQL. Normalized academic records, foreign keys, unique constraints, indexes, and immutable audit history. No academic source of truth in browser storage or JSON files.
- **Background work:** OCR and large PDF/batch jobs run asynchronously. API requests expose job state; failures are retryable and idempotent. Queue technology is an implementation choice during setup (e.g. Redis-backed worker); do not add it until needed, but keep processing behind a job interface.
- **Object storage:** Private S3-compatible storage for original source sheets, student photos, school logo, and generated PDFs. Database stores opaque object keys and metadata. Serve time-limited authorized URLs only after backend permission checks.
- **OCR adapter:** Provider-independent contract accepts source document(s), expected roster/context, and assessment configuration; returns rows, fields, confidence/uncertainty, page/image coordinates, and provider metadata. Provider output is untrusted input and always requires review before confirmation.
- **PDF service:** Server-generated printable report cards from approved database state. Keep template/layout separate from calculation and workflow logic.

## Core domain and invariants

1. A student is identified by stable internal `student_id`; admission number is unique but can be corrected through audited administration.
2. Enrollment is period-specific history. A report card snapshots the class/arm enrollment that applies to that academic period; promotion never rewrites prior records.
3. A subject offering identifies one subject delivered to a class/arm in an academic period, including required/optional state and assigned teacher(s).
4. One report card exists per student + academic session + academic period, regardless of how many subject results arrive. Its class and arm are captured from enrollment at creation.
5. A subject result is unique per student + subject offering. Each configured assessment component has at most one score per subject result.
6. Scores must be within the configured component maximum. Totals and grades are derived using the applicable versioned assessment/grading configuration; derived values are recalculated, not independently entered as authoritative facts.
7. OCR extraction rows are drafts. They are never final scores until an authorized assigned teacher has reviewed identities and values and confirms the batch.
8. Submitted/verified/approved data is not silently overwritten. Corrections are reasoned, authorized, and audited. Approval and publication are separate states where the school enables them.
9. Historical records are retained. Deactivation is preferred over deletion for referenced entities.

## Authentication and authorization

Use server-side password hashing (Argon2id), short-lived secure session cookies (HttpOnly, Secure in production, SameSite) with CSRF protection for cookie-authenticated mutations, login throttling, session revocation, and generic authentication errors. Password reset tokens are single-use, short-lived, and stored hashed. No self-service public account creation; administrators provision accounts. Permission checks run in FastAPI services/endpoints and scope teacher queries to active assignments. Do not trust user IDs, class IDs, or role claims supplied by the client.

Roles are assignable permissions, not hard-coded UI identities. Initial roles can include School Administrator, Principal, Academic Reviewer, Head of Department, Class Teacher, Subject Teacher. A user may hold multiple roles. Approval policy is configurable per school/period; separation-of-duties rules (for example, prohibit self-approval) are enforced on the server.

## Data handling and security

- Validate MIME type and actual file signature, size, dimensions/page count, and image/PDF processing limits. Quarantine and safely decode uploads; do not execute uploaded content. Use randomized storage keys and private buckets.
- Keep secrets in environment/managed secret storage. Never include OCR or storage credentials in frontend assets.
- Enforce HTTPS, strict CORS, secure headers, request size limits, rate limits, parameterized ORM queries, output encoding, and safe error responses.
- Audit user, action, entity, record ID, timestamp, reason, and old/new values for consequential changes. Avoid storing passwords, access tokens, or unnecessary sensitive OCR content in logs.
- Define retention/backup policy with the school before production. Encrypt backups and storage, test restoration, and restrict operational access.

## Technical risks and mitigations

| Risk | Mitigation |
|---|---|
| Handwritten OCR is uncertain and varies by image quality | OCR is assistive only; confidence and unreadable fields are explicit; teacher must review/confirm every row; preserve source image and provenance; run representative local tests before claiming support. |
| Wrong student match | Admission number first; roster-scoped fuzzy name suggestions only; ambiguous/no-match rows require manual selection; no automatic uncertain assignment. |
| Duplicate/retried uploads | Idempotency key and content hash; detect same/conflicting batch and existing submitted results; unique DB constraints; explicit correction/replacement workflow. |
| Concurrent subject submissions | Transactional upserts for report card identity and unique result constraints; lock/version conflicts surfaced for review. |
| Configuration changes alter historical totals | Version assessment/grading configuration by period and snapshot relevant rules/labels when a period opens or results are created; prohibit unreviewed changes after submission. |
| Unauthorized access to documents/results | Backend row-level scope checks, private object storage, short-lived download URLs, role/assignment tests, audit events. |
| Large image/PDF jobs block API | Asynchronous job boundary, limits, progress/status, retries and failure queues. |
| Deployment secrets or data loss | Managed secrets, TLS, least privilege, encrypted automated backups, documented restore drill and monitoring. |

## Decisions still required before production

- School name/profile, required student fields, admission-number format, class/arm structure, grading rules, assessment components and weights.
- Whether class teacher, reviewer, principal, and publication stages are enabled, and self-approval policy.
- OCR provider and data residency/retention approval. Start with an adapter and a clearly labeled development stub; select a real provider only after representative image trials, privacy review, and cost comparison. Do not claim OCR is connected until credentials and tests are in place.
- Production hosting region, object-storage provider, email/notification provider (email is not in initial release), recovery objectives, and retention period.

## Recommended initial deployment topology

Deploy the static frontend to Vercel or equivalent; FastAPI as a separately deployed container/service; managed PostgreSQL; private S3-compatible object storage; managed secrets; TLS/custom domain; scheduled encrypted backups; centralized application/error logs and health monitoring. OCR/PDF workers can run as a separate worker process using the same backend image and queue. Run Alembic migrations as a controlled release step, not on every application startup. Seed the first administrator through a one-time secure CLI command, never a committed default password.
