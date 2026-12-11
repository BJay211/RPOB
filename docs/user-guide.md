# Admin and Teacher Quick Guide

## Administrator

1. Run the secure bootstrap command once to create the first admin account.
2. Teachers use the sign-in page's **Create an account** link and create an account with their name, email, username, and password. During signup they can choose existing classes or enter new class/arm names, request class-teacher roles, and list multiple subjects. The system creates missing classes and shared subjects; an Admin/Principal reviews the requested teaching assignments before access is granted.
3. A principal can create an account immediately from the Principal registration page using name, email, username, and password. The first top-level Admin is provisioned during startup.
4. Sign in to the Principal/Admin portal. Newly registered teachers appear automatically in the **Registered teachers** directory with their names and email addresses.
5. Create class/arm records such as `SS1` + `A`.
6. Register students with unique admission numbers. Add each shared subject once, then select every class/arm where it is offered (for example, Biology for SS1, SS2, and SS3). Teacher assignments and results remain specific to each class offering.
7. Review **Teacher assignment requests** and approve or decline them. You can also use **School setup & teacher assignments** to assign a class teacher to each class/arm and teachers to subject offerings. A shared subject (for example Biology) is one subject across levels, but its teacher can vary by class.
8. Approve a student's full report card only after every subject offered in that class has a submitted result. Approval updates all subjects together; a single subject cannot be approved on its own.
9. Open **Results by class** to choose a class, browse its student names, and open an individual report sheet. The sheet can be filtered by session and term.
10. Use **Account management** to delete (deactivate) or restore staff accounts. Deactivation prevents sign-in and keeps the teacher's historical results intact; the last active Principal/Admin account cannot be deactivated.

## Principal

1. A principal creates an account from the Principal registration page. Admin accounts are provisioned by the startup/bootstrap process.
2. Sign in to the Principal portal to monitor student result completion by class and period.
3. Review submitted subject scores and approve them. A principal cannot approve a result they submitted themselves. Approved results contribute to report-card completion.
4. Print the overview or use the Teacher portal's class-teacher view for individual student printouts.

## Teacher result generation

1. Open **Generate results** and select the assigned class, subject, academic session, and term. A Teacher account may have both class-teacher and multiple subject assignments.
2. Upload a marked Excel/CSV sheet or snap/upload an image. Excel/CSV columns can use headings such as `Name`, `CA 1`, `CA 2`, and `Exams`, or the template headings `admission_number`, `student_name`, `CA1`, `CA2`, and `Exam`. The importer scans workbook sheets and the first 30 rows for headings. Image OCR is best-effort and needs Tesseract installed on the backend and available on `PATH`; PDF uploads are stored as evidence but need manual score entry.
3. Review every extracted student match and mark. Correct OCR errors or fill missing rows before submitting. Marks are CA1 / 20 + CA2 / 20 + Exam / 60 = 100.
4. Submission updates the existing student records (it does not create duplicate students). New subjects appear on each student's consolidated class report when submitted. Duplicate submissions are rejected rather than silently overwriting results.
5. Class teachers can download an Excel workbook from their class results page; each student has a separate worksheet. The Principal can download the same workbook from results overview.

## Class teacher

1. Sign in and choose the class/arm assigned by the administrator.
2. If assigned as a class teacher, open **Class results** to browse only students in that class and open their report sheets across all subjects. Subject-only teachers see results only for their assigned subjects.
3. Download the per-student Excel workbook or print the class report. The Principal can review/approve submitted scores from the results overview.

## Sharing with parents

The application does not store parent contacts or send email/SMS. The class teacher can save an individual result as PDF and share it through the school's approved channel, while following the school's privacy policy.
