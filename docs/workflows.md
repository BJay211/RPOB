# Result, OCR, Report Card, and Approval Workflows

## Result processing lifecycle

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Processing: upload accepted
  Processing --> NeedsReview: OCR complete / warnings
  Processing --> NeedsReview: OCR unavailable or failed
  NeedsReview --> Draft: teacher edits / reprocess
  NeedsReview --> Submitted: assigned teacher confirms
  Submitted --> UnderReview: policy review starts
  Submitted --> Verified: no verification stage
  UnderReview --> CorrectionRequested: reviewer requests changes
  CorrectionRequested --> Draft: teacher corrects and resubmits
  UnderReview --> Verified: reviewer verifies
  Verified --> Approved: authorized approval
  Verified --> Published: approval stage disabled and publish allowed
  Approved --> Published: authorized publication
  UnderReview --> Rejected: reviewer rejects with reason
  Submitted --> Rejected: authorized rejection with reason
  Published --> CorrectionRequested: audited correction request
```

The concrete allowed transitions are configuration/policy controlled and enforced transactionally. The submission/batch workflow status is distinct from an individual report card status.

## OCR upload and verification

1. Teacher selects an academic period, assigned class arm/subject offering, and either one/more assessment components or a combined-sheet mode. The API verifies the period is open and teacher is assigned.
2. Client requests an upload authorization; backend validates file count, type/signature, size and session permissions, then stores each original in private object storage and records checksums/metadata. Camera capture uses the same upload route.
3. Create an idempotent batch in `Processing`. Queue extraction; response reports batch ID and status. Validate pages/images, normalize orientation/quality safely, and invoke configured OCR adapter. Provider credentials remain server-side.
4. OCR output is normalized into extracted rows and fields, including raw text, parsed values, confidence, source file/page/coordinates, and warnings. Assessment columns must map to active configured assessment components. Unmapped or missing values remain unresolved; scores outside the configured maximum are flagged.
5. Match by exact normalized admission number first. If absent, offer roster-scoped name candidates. Ambiguous, no-match, conflicting, duplicate, or low-confidence matches are flagged and never silently attached. Teacher manually selects a roster student for unresolved rows.
6. Review screen shows original image alongside editable extraction table, row/field confidence, missing/invalid values, duplicate/conflicting rows, and roster omissions. Editing a value retains extraction provenance and records reviewer edits. The teacher may remove invalid rows or mark an expected student absent according to school policy.
7. Before confirmation, validate all mapped rows, student roster membership, component max, duplicate rows, existing confirmed scores, and upload/submission policy. If a result exists, route to explicit correction/replacement; never overwrite on a retry. Confirmation requires an explicit user action and reason when replacing/correcting.
8. In one database transaction, create/find each report card by `(student_id, period_id)`, using period enrollment to snapshot class/arm; create/update the unique subject result and component scores only when policy permits; record submission, audit events, and status transitions. A transaction failure rolls back all writes. The retained source documents remain linked to the batch.
9. Notify reviewers and update progress. Reviewer decisions, corrections, approval, and publication create immutable audit history. Final PDFs are generated from approved/published state and can be regenerated reproducibly using the stored configuration version.

### Combined and separate assessment sheets

- Combined sheet: identify/map each column to configured assessment components; write each extracted component value into the editable extraction review, then persist scores together on explicit confirmation.
- Separate sheet: each batch may carry a single component. Confirmed component values update the same unique subject result and report card. Missing other components remain incomplete; no duplicate report card is created.
- Multiple images: batch groups pages, preserves per-row source coordinates, detects repeated student/component entries, and reports identical repeats vs conflicting values. Conflicts require teacher resolution before confirmation.

## Report card identity and calculations

For each confirmed subject result, resolve the student enrollment for the selected academic period and transactionally `INSERT ... ON CONFLICT` the report-card identity using the unique `(student_id, academic_period_id)` key. Never use upload/batch ID as report-card identity. The report card keeps the period's class-arm/enrollment snapshot. Then upsert the subject result keyed by report card and offering, and assessment scores keyed by subject result and component. Constraints are the last line of defense against concurrent duplicates.

Totals are computed from active configured components and their versioned weights/contribution rules. The system validates scale/maximum consistency and uses decimal arithmetic. Grades and average are derived from the configured scale. Class ranking is optional and only computed after required results are complete, using a documented tie policy. Missing/incomplete results are distinct from zero. A report card is complete only when all required offerings for that period/arm are in the required final status, or an authorized exception with reason is recorded.

## Approval and correction

Approval stages are configured by the school and period, for example submission → academic verification → principal approval → publication. Each decision records actor, timestamp, stage, decision and reason. A user must hold the relevant permission and scoped assignment; forbidden self-approval is checked server-side. Rejection/correction request returns the submission to an actionable state without erasing prior submitted versions. A correction request records old/new proposal, reason, requester, approver, and outcome; approval applies the mutation and audit log atomically. PDFs are regenerated/invalidated when a permitted correction changes published information.

## Monitoring and completeness

Submission progress is derived from required subject offerings and their submission/approval status for the class arm and period. Pending, rejected, correction-requested and approved counts are separately visible. Reminders are in-app notifications in the first release. An administrator exception for missing subject results is explicit, reasoned, permission-checked, and visible on the report card/audit trail.
