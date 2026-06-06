# Architecture

MediBridge is a Flask application that serves server-rendered HTML pages, static frontend assets, and REST APIs from one deployable backend. It uses SQLAlchemy for persistence, JWT for API authentication, and provider-neutral video consultation metadata that can later be connected to WebRTC signaling, Agora, or Zoom.

For a broader workflow-level view, see `docs/SYSTEM_DESIGN.md`. For table-level design, see `docs/DATABASE.md`.

## Architecture Overview

```mermaid
flowchart TB
    Browser[Browser]
    HTML[Flask HTML routes]
    Assets[CSS and JavaScript assets]
    API[REST API blueprints]
    Auth[JWT and role checks]
    Utils[Utility services]
    ORM[SQLAlchemy models]
    DB[(SQLite or MySQL)]
    Uploads[(uploads/)]
    Mail[SMTP]

    Browser --> HTML
    Browser --> Assets
    Browser --> API
    API --> Auth
    API --> Utils
    API --> ORM
    ORM --> DB
    Utils --> Uploads
    Utils --> Mail
```

## Layers

| Layer | Location | Responsibility |
| --- | --- | --- |
| Presentation | `frontend/pages` | Public pages, auth pages, dashboards, details, video-call page |
| Static assets | `frontend/assets` | Shared CSS and browser JavaScript |
| App factory | `backend/__init__.py` | Flask setup, extension initialization, blueprint registration |
| API | `backend/routes` | Domain-specific REST endpoints |
| Domain model | `backend/models.py` | SQLAlchemy entities, relationships, serialization helpers |
| Infrastructure helpers | `backend/utils` | Auth helpers, activity logs, notifications, uploads, email, PDFs |
| Database schema | `database/schema.sql` | MySQL deployment schema |
| Documentation | `docs` | API, architecture, database, UI, and diagram files |

## Backend Components

| Component | Responsibility |
| --- | --- |
| `Config` | Reads environment variables and sets Flask, JWT, database, mail, upload, and base URL configuration |
| `db` | SQLAlchemy database extension |
| `migrate` | Flask-Migrate extension for future migration support |
| `jwt` | JWT token manager |
| `mail` | SMTP email extension |
| `cors` | CORS configuration for API routes |
| `socketio` | Optional realtime event layer for video room updates |
| `ensure_runtime_schema()` | Local SQLite compatibility helper for additive development schema changes |

## Route Blueprint Map

| Blueprint | Prefix | Main Features |
| --- | --- | --- |
| Auth | `/api/auth` | Patient signup, login, current user, password reset, email verification, logout |
| Doctors | `/api/doctors` | Doctor search, specialties, doctor profiles, schedules |
| Patients | `/api/patients` | Patient profile, complaints, medical history |
| Appointments | `/api/appointments` | Booking, listing, details, status changes |
| Payments | `/api/payments` | Simulated payment, receipt, transaction, payment history |
| Reports | `/api/reports` | Diagnosis report, diagnoses, prescriptions, PDF download |
| Case Discussions | `/api/case-discussions` | Doctor-to-doctor patient case collaboration, recommendations, private attachments, summaries |
| Notifications | `/api/notifications` | User notifications, read state, admin announcements |
| Video | `/api/video` | Meeting metadata, join/end workflow, consultation messages/files |
| Admin | `/api/admin` | Analytics, users, doctors, patients, specialties, logs |

## Request Flow

```mermaid
sequenceDiagram
    participant Browser
    participant Flask
    participant Blueprint
    participant Security
    participant Model
    participant DB

    Browser->>Flask: HTTP request
    Flask->>Blueprint: Route dispatch
    Blueprint->>Security: JWT and role validation when required
    Blueprint->>Model: Query or mutate SQLAlchemy models
    Model->>DB: SQL statements
    DB-->>Model: Rows
    Model-->>Blueprint: Domain objects
    Blueprint-->>Browser: JSON or rendered HTML
```

## Authentication And Authorization

- Public pages and selected APIs are available without login.
- Protected APIs require a JWT bearer token.
- Login creates a JWT with the user id as the identity and the role in claims.
- Role-restricted endpoints use `role_required()`.
- Route logic applies ownership checks for patient, doctor, appointment, payment, report, and video resources.
- Account status is checked before login succeeds.

## Data Architecture

The system uses a relational data model with one shared `users` table and role-specific `patients` and `doctors` tables. Most business records link back to patient, doctor, appointment, or user rows.

Primary data paths:

- Patient account -> patient profile -> complaints and medical history.
- Patient plus doctor -> appointment -> payment -> confirmation.
- Confirmed appointment -> consultation -> video session -> messages/files.
- Assigned patient appointment -> case discussion -> accepted doctor participants -> private messages, attachments, recommendations, and optional patient-shared summary.
- Completed consultation -> report -> diagnoses and prescriptions.
- System actions -> notifications, activity logs, and login logs.

## Video Module

The video module currently stores meeting metadata and enforces the consultation schedule. A meeting is created when an appointment is confirmed or when a confirmed appointment opens a video session.

Supported states:

```text
scheduled -> waiting -> active -> ended
scheduled -> cancelled
```

The module is provider-neutral. `VideoSession.provider` can be `webrtc`, `agora`, or `zoom`, which allows production integration without changing the rest of the appointment flow.

## Case Discussion Module

The multidisciplinary case discussion module is separate from patient-doctor consultation chat. A doctor can create a discussion only for a patient connected to one of their appointments. The creator is added as the accepted owner; invited doctors remain pending until they accept. Private messages, attachments, recommendations, and read state are scoped to accepted participants.

Patient-facing access is intentionally narrow: patients can call only the shared summary endpoint, and it returns discussions where `share_with_patient` is true and a consensus summary exists. Admins can view metadata and audit logs through a metadata endpoint but do not receive private messages or attachment paths.

Attachments are stored under `uploads/case-discussions/{discussion_id}/` and are returned only through authenticated download endpoints. API serializers expose `download_url` but never `file_path`.

Realtime case rooms use Socket.IO with JWT connection authentication. Joining a case discussion room requires an active, approved doctor profile and an accepted participant row. Clients cannot broadcast messages directly into case rooms; messages and recommendations are persisted through REST first, then broadcast by the server.

## Payment Module

The current payment endpoint simulates a successful payment. It creates a `payments` row, creates a linked `transactions` row, generates a receipt number, and moves the appointment from `pending_payment` to `pending`.

For production, replace the simulation with:

- Gateway payment intent creation.
- Server-side callback or webhook verification.
- Idempotent transaction updates.
- Failure and refund handling.

The existing `payments` and `transactions` tables are designed to support that replacement.

## Report Module

Doctors create reports after a consultation. A report can include:

- Diagnosis summary.
- Treatment plan.
- Recommendations.
- Structured diagnoses.
- Prescriptions.
- Patient status decision.
- Generated PDF path.

Creating a report marks the appointment as `completed` and updates the patient status.

## Security Controls

- Werkzeug password hashing.
- JWT authentication with role claims.
- Role-based decorators that reload the active database user, plus ownership checks.
- Account status checks on login.
- Email verification and password reset tokens via `itsdangerous`.
- SQLAlchemy ORM parameterization.
- File extension allowlist for uploads.
- Private case attachment MIME/extension/size validation, protected download endpoints, and an in-process message/upload rate-limit integration point.
- Socket.IO connection JWT authentication and server-side room authorization for video and case discussion events.
- Baseline browser security headers on every response.
- Activity and login logs.

## Deployment Notes

- Use MySQL in production with `DATABASE_URL=mysql+pymysql://...`.
- Run behind HTTPS so camera and microphone permissions work reliably.
- Set strong `SECRET_KEY` and `JWT_SECRET_KEY`.
- Configure SMTP credentials for verification and password reset emails.
- Store uploaded medical documents outside the code directory or in managed object storage.
- Replace simulated payment logic with a real gateway.
- Add production video signaling or a provider SDK.
- Generate and review database migrations before production schema changes.
