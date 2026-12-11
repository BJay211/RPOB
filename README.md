# School Results Management System

Single-school web application foundation with separate Admin, Principal, and Teacher portals. Teachers and principals can self-register; Principal/Admin assigns each teacher's class and subjects after signup.

**Assessment rule:** CA1 is out of 20, CA2 is out of 20, and the exam is out of 60 (100 total). Scores are validated by the API.

## Project structure

```text
RPOB/                         Project root
├── backend/
│   ├── app/api/               FastAPI routes and authorization dependencies
│   ├── app/core/              Settings and password/token security
│   ├── app/db/                SQLAlchemy models and database session
│   ├── migrations/            Alembic migrations
│   ├── scripts/               Secure initial-admin bootstrap
│   └── tests/                 API and result workflow tests
├── frontend/
│   └── src/pages/             Login, registration, admin, principal, teacher workspaces
├── docs/                      Architecture, schema, permissions, workflow, guides
├── docker-compose.yml         Local PostgreSQL service
└── .env.example               Local environment template
```

## Run locally on Windows

1. Install Python 3.12+ and Node.js 20+.
2. Double-click `start-dev.bat` or run `powershell -ExecutionPolicy Bypass -File .\start-dev.ps1` from this folder.
3. The script uses SQLite by default, installs dependencies, applies migrations, prompts to create the first admin when needed, and opens backend/frontend windows.
4. Open `http://127.0.0.1:5173`. API documentation is at `http://localhost:8000/docs`.

The frontend development server proxies `/api` requests to FastAPI at `127.0.0.1:8000`, so the browser registration/login requests use the same origin and avoid local CORS mismatches. Keep both service windows open while using the app.

For PostgreSQL instead, use `powershell -ExecutionPolicy Bypass -File .\start-dev.ps1 -UsePostgres` with Docker Desktop installed and running. Set a fresh `SECRET_KEY` in `.env` before any shared or production use. In development, the frontend uses `/api/v1` through the Vite proxy; set `VITE_API_URL` to the full API base URL when frontend and backend are deployed separately.

## Deploy frontend and backend separately on Vercel

Create two Vercel projects connected to this repository. Set the Frontend project's **Root Directory** to `frontend` and the Backend project's **Root Directory** to `backend`. The frontend's `vercel.json` proxies `/api/v1/*` to `https://rpob.vercel.app/api/v1/*` and routes browser URLs back to the SPA, so registration pages work when loaded directly. The backend exposes the FastAPI app from `app.main:app`; Vercel uses Python 3.12 as pinned in `backend/.python-version`.

The frontend uses the same `/api/v1` path in development and production. For another backend deployment, update the API rewrite destination in `frontend/vercel.json` and redeploy the frontend.

Set these Backend project environment variables before deploying:

- `APP_ENV=production`
- `DATABASE_URL` to a reachable managed PostgreSQL database (Vercel's local filesystem and SQLite are not durable across serverless invocations)
- `SECRET_KEY` to a unique, long random value

Apply database migrations against that production database with `cd backend; alembic upgrade head` from an environment that has the production `DATABASE_URL` before using registration. Never put production credentials in `.env.example`, source control, or frontend variables. Local file uploads are not durable on Vercel; use persistent object storage before relying on uploaded result documents in production.

The sign-in page links to Teacher and Principal registration pages. Teacher signup creates one generic active **Teacher** account immediately, with no class/subject assignments until Principal/Admin assigns them. Class-teacher responsibility is assigned to a class/arm; subject-teacher responsibility is assigned separately per subject offering, so one teacher can hold both responsibilities and multiple subject offerings. Principal signup asks for name, email, username, and password and activates immediately. The initial Admin is provisioned once through the startup script; public admin signup is not exposed. Principal/Admin have school-management, teacher-assignment, and account-deactivation permissions. Deleting an account deactivates access while retaining academic history. After sign-in, accounts are routed to `/admin`, `/principal`, or `/teacher` based on role.

To stop, press Ctrl+C in each service window. The virtual environment, installed packages, SQLite development database, and `.env` are retained for the next run.

Uploaded source sheets are stored under the backend's local `uploads/` directory in this development setup. Back up and restrict that directory. Production should replace local storage with private object storage and configure HTTPS, secret management, monitoring, and automated encrypted database/file backups.

## Current limitations

- Teachers can upload Excel/CSV sheets for roster matching or snap/upload images for best-effort Tesseract OCR. Extracted marks are drafts and teachers must verify all student matches and marks before submission. Image OCR requires the Tesseract system executable; otherwise the portal falls back to manual entry. PDF evidence can be uploaded, but PDF OCR is not enabled.
- Submitting a subject creates/updates results on the existing roster students. Class reports aggregate subjects as they arrive. Principal/class teachers can export an Excel workbook with one worksheet per student; browser-printable reports can also be saved as PDF.
- No parent portal, parent contact directory, email/SMS sending, or direct result delivery to parents is implemented. The class teacher can print/save the individual result to share using the school's approved process.
- This is a development implementation, not production-ready. Academic-session administration, configurable assessments/grading, configurable approval stages, correction requests, imports, report-card comments, production object storage, rate limits, password reset, and broader audit history remain to be built.
- The bearer token is held in browser `sessionStorage` for this initial implementation. Before production, replace it with hardened secure-cookie/session handling and CSRF controls as appropriate.

## Test status

Backend automated tests run with `cd backend; .\.venv\Scripts\python.exe -m pytest -q`; migrations are applied by `start-dev.ps1`. Frontend checks run with `cd frontend; npm run build; npm run lint`. Docker was unavailable here, so PostgreSQL itself has not been exercised in this workspace.

## Design and user documentation

- [Architecture](docs/architecture.md)
- [Database schema and ER diagram](docs/database-schema.md)
- [Role and permission matrix](docs/permissions.md)
- [Result/OCR/report-card workflows](docs/workflows.md)
- [API design](docs/api-documentation.md)
- [Admin and teacher quick guide](docs/user-guide.md)
- [Implementation roadmap](docs/implementation-roadmap.md)
