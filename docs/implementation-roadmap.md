# Development Roadmap and Phase 1 Checklist

## Phase 1 — System planning (this phase)

- [x] Define single-school boundaries, architecture, security and data invariants.
- [x] Draw the ER diagram and document relational entities/constraints.
- [x] Define role and permission matrix.
- [x] Specify upload, OCR review, confirmation, approval, correction, and report-card workflows.
- [x] Outline versioned API and deployment topology.
- [x] Record open decisions, risks, and implementation order.
- [ ] Confirm school-specific grading/assessment policy, academic calendar, workflow stages, OCR privacy/provider, data retention, and deployment region before production configuration.

## Phases 2–14 — Build checklist

1. **Project setup:** initialize frontend/backend, PostgreSQL configuration, SQLAlchemy/Alembic, env validation, lint/format/type/test tooling, local development instructions.
2. **Authentication and permissions:** secure session/auth flows, password hashing/reset, RBAC, seed-admin CLI, scoped API tests.
3. **School setup:** school settings, sessions/periods, classes/arms, subject catalog/offerings, students/enrollments, teachers/assignments, imports with validation.
4. **Assessment setup:** versioned assessment components, grading scales, configuration validation and fixtures.
5. **Teacher portal:** scoped dashboard, assignment/roster views, submission history, responsive navigation.
6. **OCR capture:** secure multi-file upload, job status, provider adapter, extraction schema, manual matching/edit review, validation; test representative documents before claiming extraction quality.
7. **Results engine:** idempotent transactional confirmation, uniqueness, calculation, completeness, report-card identity/update, correction history.
8. **Approvals:** configurable stages, permission/self-approval controls, rejection/correction handling, audit trail and notifications.
9. **Report cards:** branded printable template, PDF generation, individual/batch export from approved results.
10. **Admin reporting:** dashboard metrics, submission completion, reminders/announcements, audit and activity views.
11. **Verification:** backend unit/integration tests, frontend/component/E2E tests, end-to-end 30-student multi-subject scenario, OCR edge cases, authorization, security and mobile checks.
12. **Deployment:** separate frontend/API/worker, managed DB/storage, TLS/secrets, migration release process, backups/restore drill, monitoring and health checks.
13. **Documentation/handover:** install/configuration, admin and teacher guides, API, deployment/backup/recovery, known OCR limitations, roadmap.

## Release gates

- Never mark an implementation phase complete based only on pages loading; report executed test commands/results honestly.
- Do not enable production OCR until a provider is configured, privacy is reviewed, and representative handwriting/print samples are evaluated.
- Do not publish final reports until approval/completeness policy is satisfied or an authorized exception is recorded.
- Do not deploy until secrets, HTTPS, backup restoration, role-scope tests, and file access controls are verified.

## Open requirements to settle with the school

1. Exact required student and teacher fields, class names/arms, admission-number normalization, and import templates.
2. Session/period dates, whether students may have multiple enrollment changes in one period, and how transfer timing determines the report-card roster snapshot.
3. Assessment components, maximums, weights, optional subjects, rounding rules, grading boundaries/gaps, overall grade, rank/tie policy, and incomplete-result handling.
4. Which review/approval/publish stages apply, permitted roles, separation-of-duties rule, and exception authority.
5. OCR provider, regional processing/data residency, acceptable cost, document retention, and whether source images may be sent to a third party.
6. Production cloud/region, backup frequency and recovery targets, logo/report layout, and any required record-retention period.
