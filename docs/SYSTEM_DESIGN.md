# System Design

MediBridge is an online doctor consultation and patient pre-admission system. It supports patient registration, doctor discovery, appointment booking, simulated payments, scheduled video consultation metadata, diagnosis reports, prescriptions, notifications, and admin operations.

## Goals

- Let patients find approved doctors, submit medical information, book appointments, pay fees, join consultations, and download reports.
- Let doctors manage availability, review appointments, open video sessions, create diagnosis reports, and update patient status.
- Let admins manage users, doctor approval, specialties, announcements, logs, and analytics.
- Keep the backend simple enough for local development while remaining MySQL-ready for deployment.

## User Roles

| Role | Main Responsibilities |
| --- | --- |
| Patient | Sign up, manage profile, submit complaints/history, book and pay for appointments, join meetings, view reports and notifications |
| Doctor | Maintain profile and schedules, review paid appointments, confirm/cancel visits, join meetings, write reports and prescriptions |
| Admin | Manage users, approve doctors, manage specialties, view analytics/logs, send announcements |

## High-Level Context

```mermaid
flowchart LR
    Patient[Patient Browser] --> Web[Flask Web App]
    Doctor[Doctor Browser] --> Web
    Admin[Admin Browser] --> Web
    Web --> API[REST API Blueprints]
    Web --> Static[HTML, CSS, JS Assets]
    API --> DB[(SQL Database)]
    API --> Uploads[(Uploads Folder)]
    API --> Mail[SMTP Mail Server]
    API --> PDF[PDF Generator]
    API --> Realtime[Socket.IO Events]
```

## Application Architecture

```mermaid
flowchart TB
    Browser[Browser UI]
    Pages[Flask-rendered HTML pages]
    JS[Vanilla JS API client]
    Routes[Flask route blueprints]
    Services[Utility modules]
    Models[SQLAlchemy models]
    Database[(SQLite/MySQL)]
    Files[(uploads/)]

    Browser --> Pages
    Browser --> JS
    JS --> Routes
    Pages --> Routes
    Routes --> Services
    Routes --> Models
    Models --> Database
    Services --> Files
```

## Code Organization

| Path | Responsibility |
| --- | --- |
| `run.py` | App entry point |
| `backend/__init__.py` | Flask app factory, extension setup, blueprint registration, page routes |
| `backend/config.py` | Environment-based configuration |
| `backend/extensions.py` | SQLAlchemy, JWT, Mail, CORS, Migrate, optional Socket.IO |
| `backend/models.py` | Database entities and serialization helpers |
| `backend/schema.py` | Local SQLite compatibility schema helper |
| `backend/routes/` | REST API blueprints grouped by business domain |
| `backend/utils/` | Security, activity logging, notifications, email, upload, PDF helpers |
| `frontend/pages/` | HTML pages and dashboards |
| `frontend/assets/css/` | Global styling |
| `frontend/assets/js/` | Browser behavior and API integration |
| `database/schema.sql` | MySQL schema script |
| `docs/` | Architecture, API, database, UI, and diagram documentation |

## Runtime Components

| Component | Technology | Notes |
| --- | --- | --- |
| Web framework | Flask | Serves pages and JSON APIs |
| ORM | Flask-SQLAlchemy | Maps models to SQLite/MySQL |
| Auth | Flask-JWT-Extended | JWT bearer tokens with role claims |
| CORS | Flask-CORS | Configured for `/api/*` |
| Mail | Flask-Mail + itsdangerous | Verification and password reset emails |
| Migrations | Flask-Migrate | Installed and initialized, migration files not currently committed |
| Realtime | Flask-SocketIO, optional | Used when installed for video room events |
| PDF | ReportLab | Generates diagnosis report PDFs |
| Frontend | Bootstrap 5 + vanilla JavaScript | Server-rendered pages with API-driven dashboards |

## Main Workflows

### Patient Registration And Login

```mermaid
sequenceDiagram
    actor Patient
    participant UI as Web UI
    participant Auth as Auth API
    participant DB as Database
    participant Mail as Mail Service

    Patient->>UI: Submit signup form
    UI->>Auth: POST /api/auth/patient/signup
    Auth->>DB: Create user and patient profile
    Auth->>Mail: Send verification link
    Auth-->>UI: Return created account
    Patient->>UI: Submit login form
    UI->>Auth: POST /api/auth/login
    Auth->>DB: Validate password and status
    Auth-->>UI: Return JWT and dashboard URL
```

### Appointment Booking And Payment

```mermaid
sequenceDiagram
    actor Patient
    participant API as Appointments API
    participant Pay as Payments API
    participant DB as Database
    participant Notify as Notifications

    Patient->>API: POST /api/appointments
    API->>DB: Create pending_payment appointment
    API->>Notify: Notify patient and doctor
    Patient->>Pay: POST /api/payments
    Pay->>DB: Create paid payment and transaction
    Pay->>DB: Move appointment to pending
    Pay->>Notify: Notify doctor for approval
```

### Doctor Confirmation And Video Session

```mermaid
sequenceDiagram
    actor Doctor
    actor Patient
    participant API as Appointments/Video API
    participant DB as Database
    participant RT as Socket.IO

    Doctor->>API: PUT /api/appointments/{id}/status confirmed
    API->>DB: Create consultation and scheduled video session
    Patient->>API: POST /api/video/appointments/{id}/session
    API-->>Patient: Return meeting metadata
    Patient->>API: POST /api/video/meetings/{meeting_id}/join
    Doctor->>API: POST /api/video/meetings/{meeting_id}/join
    API->>RT: Emit meeting events when available
```

### Diagnosis Report

```mermaid
sequenceDiagram
    actor Doctor
    participant API as Reports API
    participant DB as Database
    participant PDF as PDF Utility
    participant Notify as Notifications

    Doctor->>API: POST /api/reports
    API->>DB: Create report, diagnoses, prescriptions
    API->>DB: Mark appointment completed and update patient status
    API->>PDF: Generate report PDF
    API->>Notify: Notify patient report is ready
```

## Security Design

- Passwords are hashed with Werkzeug.
- Authenticated APIs require JWT bearer tokens.
- JWT claims include the user role.
- `role_required()` protects role-specific operations.
- Login checks account status before token issuance.
- Email verification and password reset use signed timed tokens.
- SQLAlchemy parameterizes database access.
- Upload helpers validate file types.
- Responses include baseline browser security headers.
- Activity and login logs are stored for admin review.

## Data Storage Design

| Storage | Contents |
| --- | --- |
| SQL database | Users, profiles, appointments, payments, reports, notifications, logs |
| `uploads/medical-documents` | Patient-submitted documents |
| `uploads/test-reports` | Patient test reports |
| `uploads/consultation-files` | Chat file attachments |
| `uploads/reports` | Generated diagnosis PDFs |

See `docs/DATABASE.md` for table-level design.

## API Boundaries

| Blueprint | Prefix | Domain |
| --- | --- | --- |
| `auth_bp` | `/api/auth` | Signup, login, password reset, email verification |
| `doctors_bp` | `/api/doctors` | Doctor search, profile, schedules, specialties |
| `patients_bp` | `/api/patients` | Patient profile, complaints, medical history |
| `appointments_bp` | `/api/appointments` | Booking and appointment status |
| `payments_bp` | `/api/payments` | Simulated payment and payment history |
| `reports_bp` | `/api/reports` | Diagnosis reports and downloads |
| `notifications_bp` | `/api/notifications` | Notifications and announcements |
| `video_bp` | `/api/video` | Video session metadata, join/end, messages, files |
| `admin_bp` | `/api/admin` | Admin analytics, users, doctors, patients, logs |

See `docs/API.md` for endpoint details.

## Deployment View

```mermaid
flowchart LR
    Client[Browser] --> HTTPS[HTTPS Reverse Proxy]
    HTTPS --> App[Flask App Server]
    App --> MySQL[(MySQL Database)]
    App --> Storage[(Private File Storage)]
    App --> SMTP[SMTP Provider]
    App --> VideoProvider[WebRTC/Agora/Zoom Provider]
```

Production recommendations:

- Run behind HTTPS so camera and microphone permissions work reliably.
- Use MySQL or a managed SQL service.
- Store uploaded files in private object storage instead of the code directory.
- Replace simulated payments with a real gateway integration.
- Use a real video signaling service or provider SDK for production video calls.
- Configure SMTP credentials and strong secret keys.
- Use Gunicorn/uWSGI plus a reverse proxy.

## Operational Risks And Improvements

| Area | Current State | Recommended Improvement |
| --- | --- | --- |
| Database migrations | Flask-Migrate installed, migration files absent | Add versioned Alembic migrations before production |
| Payments | Simulated success transaction | Integrate real gateway and webhook verification |
| Video | Provider-neutral metadata and optional Socket.IO events | Add full signaling or third-party SDK |
| File storage | Local `uploads/` folder | Move to private object storage with signed URLs |
| Audit | Activity and login logs exist | Add retention policy and export capability |
| Testing | Manual/local validation expected | Add automated API and model tests |
