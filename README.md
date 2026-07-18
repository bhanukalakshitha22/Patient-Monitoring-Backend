# Patient Monitoring Backend

FastAPI backend for the patient monitoring platform. This is the first delivery:
staff authentication/authorization, nurse patient setup, nurse report upload
(PDF/image), Gemini-based extraction into structured fields, and a nurse
confirmation safety gate — all backed by PostgreSQL with an audit trail.

See `docs/` or ask the project owner for the full phased requirements list
(M1/M2/M3). Deferred in this delivery: monitoring plan generation, patient
check-in chat, the status/danger rules engine, urgent/bed-request workflow,
nurse dashboard UI, multi-language content, and patient self-serve upload
(needs its own patient-facing auth model).

## Stack

- FastAPI + Uvicorn
- PostgreSQL via SQLAlchemy 2.0 (async) + Alembic migrations
- JWT auth (nurse / doctor / admin roles), bcrypt password hashing
- Gemini (`google-genai`) for report classification + field extraction
- Local disk storage for uploaded files, encrypted at rest with Fernet

## Project layout

```
app/
  core/       settings, JWT + password hashing, file encryption
  api/        FastAPI routers and dependencies (auth, RBAC)
  db/         SQLAlchemy models, session/engine
  schemas/    Pydantic request/response models
  services/
    storage/    pluggable file storage (local disk today)
    extraction/ Gemini classification + extraction pipeline
    crud/       plain DB-access functions per model
    audit.py    audit log writer
alembic/      migrations
scripts/      create_admin.py — seed the first admin account
tests/        pytest + httpx smoke tests (Gemini calls are mocked)
```

## Setup

### 1. Prerequisites

- Python 3.11+
- A running PostgreSQL instance (locally installed, or any reachable server)
- A Gemini API key (https://aistudio.google.com/apikey)

### 2. Create a virtualenv and install dependencies

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Fill in `.env`:
- `DATABASE_URL` — e.g. `postgresql+asyncpg://postgres:postgres@localhost:5432/patient_monitoring`
  (create the database first: `createdb patient_monitoring`)
- `JWT_SECRET` — generate with `python -c "import secrets; print(secrets.token_urlsafe(64))"`
- `FILE_ENCRYPTION_KEY` — generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
- `GEMINI_API_KEY` — your Gemini API key

### 4. Run migrations

```bash
alembic upgrade head
```

### 5. Seed the first admin account

There's no open self-registration endpoint on purpose. Seed one admin, who can
create nurse/doctor accounts later through an account-management endpoint
(not built in this pass):

```bash
python scripts/create_admin.py
```

### 6. Run the server

```bash
uvicorn app.main:app --reload
```

Swagger UI: http://127.0.0.1:8000/docs

## Example flow (via `/docs` or curl)

```bash
# 1. Login
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -d "username=admin@example.com&password=yourpassword"
# -> { "access_token": "...", ... }

TOKEN="paste access_token here"

# 2. Create a patient (records consent)
curl -X POST http://127.0.0.1:8000/api/v1/patients \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"full_name":"Jane Doe","contact":"+1-555-0100","condition":"Hypertension","language":"en","consent_given":true}'
# -> { "id": "<patient_id>", ... }

# 3. Upload a report (PDF or PNG/JPEG)
curl -X POST http://127.0.0.1:8000/api/v1/patients/<patient_id>/reports \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/report.pdf"
# -> { "id": "<report_id>", "extraction_status": "pending", ... }
# Extraction runs in the background — poll GET /reports/<report_id> until
# extraction_status is "extracted" or "needs_review".

# 4. Nurse reviews and confirms
curl -X PATCH http://127.0.0.1:8000/api/v1/reports/<report_id>/confirm \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"confirmed_data": {"prescribing_doctor": "Dr. Smith"}}'
```

Every upload and confirmation is written to `audit_logs`.

## Tests

```bash
pytest
```

Tests run against an isolated SQLite file DB and never call the real Gemini
API — `gemini_client.generate_structured` is monkeypatched in the extraction
tests.

## Notes / follow-ups for the next phase

- The per-report-type field schemas in `app/services/extraction/report_types.py`
  are placeholders to prove out the pipeline end-to-end. Have a clinician
  review the real field sets before this touches real patient data.
- Extraction runs via FastAPI `BackgroundTasks`. If upload volume grows, swap
  in a real task queue (Celery/RQ) behind the same `pipeline.run()` call.
- Patient self-serve upload needs its own auth model (e.g. magic link/OTP)
  and hasn't been designed yet.
- OCR for scanned reports/photos (M2) doesn't need new plumbing — files are
  already sent to Gemini as raw bytes, not pre-processed locally.
