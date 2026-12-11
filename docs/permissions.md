# Role and Permission Matrix

Legend: **Manage** = create/update/deactivate within scope; **Own** = only own assigned work; **Review** = review and decide only when assigned by policy; **Read** = read permitted records; **—** = no access. All cells are enforced by the backend. Administrator access is permission-based and may be narrowed; no frontend-only controls are security controls.

| Capability | School Admin | Principal | Academic Reviewer / HOD | Class Teacher | Subject Teacher |
|---|---|---|---|---|---|
| School settings / academic configuration | Manage | Read (optional) | Read scoped | — | — |
| Users, roles, account activation/reset | Manage | — or delegated | — | — | — |
| Students and enrollment | Manage | Read | Read scoped | Read assigned arm | Read assigned offering roster |
| Classes, arms, subjects, offerings | Manage | Read | Read scoped | Read assigned | Read assigned |
| Teacher assignments | Manage | Read | Read scoped | — | — |
| Upload source sheet / extraction | Manage/override | Read | Read assigned | Read assigned arm | Own assigned offering only |
| Edit extraction draft / resolve matches | Manage/override | — | Review if configured | Review if configured | Own batch before confirmation |
| Confirm and submit result batch | Manage/override | — | — | If delegated only | Own assigned offering only |
| Verify/review submissions | Review if assigned | Review if configured | Review assigned | Review assigned | — (cannot approve own work) |
| Final approve/publish | Only if policy grants; separation of duties | Review/approve if configured | Review if configured | — | — |
| Corrections | Approve/manage | Approve if configured | Review/approve if configured | Request/comment | Request correction; no silent edit |
| Report cards | Read/manage all; generate | Read/approve/publish if configured | Read assigned | Read assigned arm | Read subject-specific scope only |
| Submission monitoring / reminders | Manage all | Read all | Read scoped | Read assigned arm | Own submissions |
| Announcements / notifications | Manage | Manage if granted | Read | Read | Read |
| Audit logs | Read all | Read if granted | Read scoped if granted | — | Own activity only if policy grants |

## Permission design notes

- Implement permission codes (e.g. `students.read`, `students.manage`, `results.submit`, `results.review`, `results.approve`, `reports.publish`, `settings.manage`) mapped to roles, with resource-level scope checks.
- Teacher scope is derived from active `teacher_assignments` and explicit class-teacher responsibility at the academic period in question. Query filters are mandatory server-side.
- A class teacher is not automatically authorized to edit subject scores. A subject teacher is not automatically authorized to view unrelated subjects or classes.
- Temporary delegation is explicit, time-bounded, scoped to offering/period, and audited; it does not modify permanent teacher assignments.
- Approval policy determines enabled stages, role/permission, order, and whether the submitter can participate in later stages. Default safe policy: a submitter cannot approve their own submission.
- Administrators cannot impersonate users through ordinary login. Password reset invalidates relevant sessions and is audited.
