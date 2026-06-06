# MediBridge

Online Doctor Consultation and Patient Pre-Admission System built with Flask, MySQL-ready SQLAlchemy models, Bootstrap 5, and vanilla JavaScript.

## Features

- Patient signup/login, doctor/admin login, JWT authentication, password hashing, forgot/reset password, email verification, account status, login logs.
- Patient portal for doctor search, booking, complaints, medical history, payments, notifications, reports, PDF download, and video room UI.
- Doctor dashboard for profile, availability, appointment review, multidisciplinary case discussions, consultation chat metadata, diagnosis reports, prescriptions, treatment plans, and patient status decisions.
- Secure doctor-to-doctor case discussions with invitations, accepted participant access, private messages, protected attachments, structured recommendations, final consensus summaries, patient-shared summaries, notifications, audit logs, and Socket.IO updates.
- Admin dashboard for users, doctors, patients, appointments, payments, reports, analytics, logs, specialties, and announcements.
- MySQL schema, Draw.io diagrams, API documentation, and Figma UI specification.

## Project Structure

```text
backend/
  routes/
  utils/
  config.py
  extensions.py
  models.py
  seed.py
frontend/
  assets/css
  assets/js
  components
  pages
database/
  schema.sql
migrations/
  versions/
docs/
  API.md
  ARCHITECTURE.md
  DATABASE.md
  FIGMA-UI-SPEC.md
  SYSTEM_DESIGN.md
  diagrams/
run.py
requirements.txt
```

## Documentation

| Document | Purpose |
| --- | --- |
| `docs/SYSTEM_DESIGN.md` | Overall system goals, actors, workflows, deployment view, and risks |
| `docs/ARCHITECTURE.md` | Backend/frontend architecture, layers, request flow, modules, security |
| `docs/DATABASE.md` | Database entities, relationships, table design, indexes, lifecycle rules |
| `docs/API.md` | REST endpoint reference |
| `docs/FIGMA-UI-SPEC.md` | UI specification for the frontend pages |
| `docs/diagrams/` | Editable Draw.io ERD, architecture, and system-flow diagrams |

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

For MySQL, create the database and update `.env`:

```text
DATABASE_URL=mysql+pymysql://telemed_user:telemed_password@localhost:3306/telemedicine_db
```

For quick local development, leave `DATABASE_URL` unset to use SQLite.

## Initialize Demo Data

```bash
flask --app run.py init-db
```

Demo accounts:

- Admin: `admin@hospital.test` / `Admin12345!`
- Doctor: `doctor@hospital.test` / `Doctor12345!`
- Patient: `patient@hospital.test` / `Patient12345!`

## Run

```bash
python run.py
```

Open `http://127.0.0.1:5000`.

## Production Checklist

- Use HTTPS.
- Set strong `SECRET_KEY` and `JWT_SECRET_KEY`.
- Use MySQL or managed SQL with migrations.
- Configure SMTP for verification/reset emails.
- Replace simulated payment logic with a real gateway service.
- Add WebRTC signaling, Agora, or Zoom credentials for production video sessions.
- Store uploads and case discussion attachments in private object storage.
- Add a production-grade distributed rate limiter for case discussion messages and uploads when running multiple workers.
- Run behind Gunicorn/uWSGI and a reverse proxy.
