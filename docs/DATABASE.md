# Database Design

MediBridge uses SQLAlchemy models in `backend/models.py` and a MySQL deployment script in `database/schema.sql`. Local development defaults to SQLite at `instance/telemedicine_dev.db` when `DATABASE_URL` is not set.

## Database Engine

| Environment | Engine | Configuration |
| --- | --- | --- |
| Local development | SQLite | Default `SQLALCHEMY_DATABASE_URI=sqlite:///telemedicine_dev.db` |
| Production | MySQL | `DATABASE_URL=mysql+pymysql://user:password@host:3306/telemedicine_db` |

The Flask app calls `ensure_runtime_schema()` during startup. This creates tables and applies small additive SQLite compatibility changes for development databases. Production deployments should use `database/schema.sql` or proper Flask-Migrate migration files.

## Main Data Domains

| Domain | Tables | Purpose |
| --- | --- | --- |
| Access control | `roles`, `permissions`, `role_permissions`, `users` | Users, role assignment, optional permission mapping |
| Patient records | `patients`, `medical_histories`, `complaints` | Patient profile, health history, symptoms, uploaded documents |
| Doctor management | `doctors`, `specialties`, `schedules` | Doctor profile, specialty catalog, availability slots |
| Appointment flow | `appointments`, `consultations`, `video_sessions`, `messages` | Booking, consultation lifecycle, video room metadata, chat/files |
| Case collaboration | `case_discussions`, `case_discussion_participants`, `case_discussion_messages`, `case_discussion_attachments`, `case_recommendations` | Private doctor-to-doctor patient case discussions |
| Clinical output | `reports`, `diagnoses`, `prescriptions` | Diagnosis report, treatment plan, prescriptions, patient outcome |
| Billing | `payments`, `transactions` | Consultation fee payment and gateway transaction reference |
| Communication | `notifications`, `announcements` | User notifications and admin broadcasts |
| Audit | `activity_logs`, `login_logs` | User activity and authentication logs |

## Entity Relationship Summary

```mermaid
erDiagram
    roles ||--o{ users : assigns
    roles }o--o{ permissions : grants
    users ||--o| patients : owns
    users ||--o| doctors : owns
    specialties ||--o{ doctors : classifies
    doctors ||--o{ schedules : publishes
    patients ||--o{ appointments : books
    doctors ||--o{ appointments : receives
    schedules ||--o{ appointments : reserves
    appointments ||--o| consultations : opens
    appointments ||--o| video_sessions : schedules
    consultations ||--o| video_sessions : hosts
    consultations ||--o{ messages : contains
    patients ||--o{ case_discussions : discussed
    appointments ||--o{ case_discussions : contextualizes
    case_discussions ||--o{ case_discussion_participants : invites
    case_discussions ||--o{ case_discussion_messages : contains
    case_discussion_messages ||--o{ case_discussion_attachments : includes
    case_discussions ||--o{ case_recommendations : records
    appointments ||--o{ reports : produces
    reports ||--o{ diagnoses : includes
    reports ||--o{ prescriptions : includes
    appointments ||--o{ payments : bills
    payments ||--o{ transactions : records
    users ||--o{ notifications : receives
    users ||--o{ activity_logs : creates
    users ||--o{ login_logs : creates
```

The editable Draw.io ERD is stored at `docs/diagrams/erd.drawio`.

## Core Tables

### `roles`

Stores system roles such as `admin`, `doctor`, and `patient`.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `name` | String(40) | Unique role name |
| `description` | String(255) | Optional role description |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `permissions`

Stores named permissions for future fine-grained access control.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `name` | String(80) | Unique permission name |
| `description` | String(255) | Optional permission description |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `role_permissions`

Join table between `roles` and `permissions`.

| Column | Type | Notes |
| --- | --- | --- |
| `role_id` | Integer | Foreign key to `roles.id` |
| `permission_id` | Integer | Foreign key to `permissions.id` |

Primary key: `role_id`, `permission_id`.

### `users`

Stores shared account data for all roles.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `role_id` | Integer | Foreign key to `roles.id` |
| `full_name` | String(120) | Required |
| `email` | String(160) | Required, unique, indexed |
| `phone` | String(35) | Optional, indexed in the ORM |
| `password_hash` | String(255) | Werkzeug password hash |
| `status` | Enum | `active`, `inactive`, `pending`, `suspended` |
| `email_verified` | Boolean | Email verification flag |
| `last_login_at` | DateTime | Last successful login |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `patients`

Stores patient-specific profile and case status.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | Integer | Unique foreign key to `users.id` |
| `date_of_birth` | Date | Optional |
| `gender` | Enum | `female`, `male`, `other` |
| `address` | String(255) | Optional |
| `emergency_contact` | String(120) | Optional |
| `blood_group` | String(5) | Optional |
| `status` | Enum | `new`, `treatable_locally`, `cannot_cure_locally`, `travel_abroad`, `advanced_treatment` |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `doctors`

Stores doctor-specific profile, specialty, approval, and fee data.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | Integer | Unique foreign key to `users.id` |
| `specialty_id` | Integer | Foreign key to `specialties.id` |
| `qualification` | String(255) | Optional |
| `experience_years` | Integer | Defaults to `0` |
| `consultation_fee` | Numeric(10,2) | Defaults to `0` |
| `hospital_department` | String(120) | Optional |
| `bio` | Text | Optional |
| `profile_image` | String(255) | Optional path |
| `availability_status` | Enum | `available`, `busy`, `offline` |
| `approved` | Boolean | Admin approval flag |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `specialties`

Stores medical specialties used to classify doctors.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `name` | String(120) | Required, unique |
| `description` | Text | Optional |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `schedules`

Stores doctor availability windows.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `doctor_id` | Integer | Foreign key to `doctors.id` |
| `schedule_date` | Date | Availability date |
| `start_time` | Time | Window start |
| `end_time` | Time | Window end |
| `slot_minutes` | Integer | Defaults to `30` |
| `is_available` | Boolean | Whether patients can book it |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

Index: `ix_schedule_doctor_date` on `doctor_id`, `schedule_date`.

## Patient Medical Tables

### `medical_histories`

Stores patient-submitted history and uploaded document paths.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `patient_id` | Integer | Foreign key to `patients.id` |
| `previous_diseases` | Text | Optional |
| `previous_medications` | Text | Optional |
| `allergies` | Text | Optional |
| `surgeries` | Text | Optional |
| `document_path` | String(255) | Uploaded document path |
| `test_report_path` | String(255) | Uploaded test report path |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `complaints`

Stores symptom complaints before or around booking.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `patient_id` | Integer | Foreign key to `patients.id` |
| `symptoms` | Text | Required |
| `description` | Text | Optional |
| `emergency_level` | Enum | `low`, `medium`, `high`, `critical` |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

## Appointment And Consultation Tables

### `appointments`

Stores the booking between one patient and one doctor.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `patient_id` | Integer | Foreign key to `patients.id` |
| `doctor_id` | Integer | Foreign key to `doctors.id` |
| `schedule_id` | Integer | Optional foreign key to `schedules.id` |
| `appointment_date` | Date | Consultation date |
| `appointment_time` | Time | Consultation time |
| `status` | Enum | `pending_payment`, `pending`, `confirmed`, `cancelled`, `completed` |
| `reason` | Text | Patient reason for visit |
| `confirmation_code` | String(40) | Unique booking code |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

Status lifecycle:

```text
pending_payment -> pending -> confirmed -> completed
                 -> cancelled
```

`pending_payment` is created after booking. `pending` is set after simulated payment. `confirmed` is set by a doctor or admin and creates video room metadata. `completed` is set when a report is created or a doctor/admin closes the appointment.

### `consultations`

Stores the live consultation record for an appointment.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `appointment_id` | Integer | Unique foreign key to `appointments.id` |
| `started_at` | DateTime | Consultation start |
| `ended_at` | DateTime | Consultation end |
| `notes` | Text | Optional clinical notes |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `video_sessions`

Stores provider-neutral video room metadata.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `consultation_id` | Integer | Optional foreign key to `consultations.id` |
| `appointment_id` | Integer | Optional unique foreign key to `appointments.id` |
| `doctor_id` | Integer | Optional foreign key to `doctors.id` |
| `patient_id` | Integer | Optional foreign key to `patients.id` |
| `meeting_id` | String(80) | Unique meeting identifier |
| `room_name` | String(80) | Unique provider room name |
| `provider` | Enum | `webrtc`, `agora`, `zoom` |
| `status` | Enum | `scheduled`, `waiting`, `active`, `ended`, `cancelled` |
| `start_time` | DateTime | Scheduled start |
| `end_time` | DateTime | Scheduled or actual end |
| `started_at`, `ended_at` | DateTime | Actual session timing |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `messages`

Stores consultation chat messages and optional file metadata.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `consultation_id` | Integer | Foreign key to `consultations.id` |
| `sender_id` | Integer | Foreign key to `users.id` |
| `body` | Text | Message body |
| `file_path` | String(255) | Optional uploaded file path |
| `file_name` | String(255) | Optional original file name |
| `file_type` | String(120) | Optional MIME type |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

## Multidisciplinary Case Discussion Tables

### `case_discussions`

Stores the minimum patient context needed for a private doctor-to-doctor discussion.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `patient_id` | Integer | Foreign key to `patients.id` |
| `appointment_id` | Integer | Foreign key to `appointments.id`; must belong to the selected patient and creator |
| `created_by_doctor_id` | Integer | Owner doctor |
| `title` | String(180) | Required |
| `consultation_reason` | Text | Reason for requesting consultation |
| `medical_question` | Text | Required clinical question |
| `priority` | Enum | `low`, `normal`, `high`, `urgent` |
| `status` | Enum | `open`, `resolved`, `closed` |
| `consensus_summary` | Text | Final owner-authored summary |
| `share_with_patient` | Boolean | Allows patient summary endpoint access when true |
| `resolved_at`, `closed_at` | DateTime | Lifecycle timestamps |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `case_discussion_participants`

Tracks invitations, acceptance, and read state.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `discussion_id` | Integer | Foreign key to `case_discussions.id` |
| `doctor_id` | Integer | Invited or owner doctor |
| `invited_by_doctor_id` | Integer | Doctor who created the invitation |
| `invitation_status` | Enum | `pending`, `accepted`, `declined`, `removed` |
| `participant_role` | Enum | `owner`, `consultant` |
| `invited_at`, `responded_at`, `last_read_at` | DateTime | Invitation and unread tracking |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

Unique constraint: `discussion_id`, `doctor_id`.

### `case_discussion_messages`

Stores private discussion messages. Messages are redacted rather than deleted.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `discussion_id` | Integer | Foreign key to `case_discussions.id` |
| `sender_doctor_id` | Integer | Nullable for system messages |
| `message_type` | Enum | `text`, `recommendation`, `system` |
| `body` | Text | Message body or redaction placeholder source |
| `is_redacted` | Boolean | Redaction state |
| `redacted_by_user_id`, `redacted_at` | Integer/DateTime | Redaction audit metadata |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `case_discussion_attachments`

Stores private attachment metadata. `file_path` is never exposed through browser APIs.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `discussion_id` | Integer | Foreign key to `case_discussions.id` |
| `message_id` | Integer | Foreign key to `case_discussion_messages.id` |
| `uploaded_by_doctor_id` | Integer | Uploading doctor |
| `original_filename` | String(255) | Preserved display metadata |
| `stored_filename` | String(255) | Random storage name |
| `file_path` | String(500) | Private server path |
| `mime_type` | String(120) | Validated MIME type |
| `file_size` | Integer | Validated byte size |
| `created_at` | DateTime | Upload timestamp |

### `case_recommendations`

Stores structured doctor recommendations separate from free-text messages.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `discussion_id` | Integer | Foreign key to `case_discussions.id` |
| `doctor_id` | Integer | Recommending doctor |
| `recommendation_type` | Enum | `diagnosis`, `treatment`, `medication`, `test`, `referral`, `other` |
| `recommendation` | Text | Required recommendation |
| `rationale` | Text | Optional reasoning |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

## Clinical Output Tables

### `reports`

Stores doctor diagnosis reports.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `appointment_id` | Integer | Foreign key to `appointments.id` |
| `doctor_id` | Integer | Foreign key to `doctors.id` |
| `patient_id` | Integer | Foreign key to `patients.id` |
| `title` | String(160) | Required |
| `diagnosis_summary` | Text | Required |
| `treatment_plan` | Text | Optional |
| `recommendations` | Text | Optional |
| `patient_status` | Enum | `treatable_locally`, `cannot_cure_locally`, `travel_abroad`, `advanced_treatment` |
| `pdf_path` | String(255) | Generated PDF path |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `diagnoses`

Stores structured diagnoses attached to a report.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `report_id` | Integer | Foreign key to `reports.id` |
| `condition_name` | String(160) | Required |
| `severity` | Enum | `mild`, `moderate`, `severe`, `critical` |
| `notes` | Text | Optional |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `prescriptions`

Stores prescribed medication attached to a report.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `report_id` | Integer | Foreign key to `reports.id` |
| `medicine` | String(160) | Required |
| `dosage` | String(120) | Required |
| `frequency` | String(120) | Optional |
| `duration` | String(120) | Optional |
| `instructions` | Text | Optional |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

## Billing Tables

### `payments`

Stores patient payment records.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `appointment_id` | Integer | Foreign key to `appointments.id` |
| `patient_id` | Integer | Foreign key to `patients.id` |
| `amount` | Numeric(10,2) | Required |
| `currency` | String(10) | Defaults to `USD` |
| `method` | Enum | `card`, `mobile_money`, `bank`, `cash` |
| `status` | Enum | `pending`, `paid`, `failed`, `refunded` |
| `receipt_number` | String(60) | Unique receipt number |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `transactions`

Stores payment gateway transaction attempts.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `payment_id` | Integer | Foreign key to `payments.id` |
| `gateway_reference` | String(120) | Unique gateway reference |
| `status` | Enum | `initiated`, `success`, `failed` |
| `raw_response` | Text | Provider payload or simulation text |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

## Communication And Audit Tables

### `notifications`

Stores user notifications.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | Integer | Recipient foreign key to `users.id` |
| `sender_id` | Integer | Optional sender foreign key to `users.id` |
| `receiver_id` | Integer | Optional recipient mirror for UI compatibility |
| `title` | String(160) | Required |
| `body` | Text | Required |
| `message` | Text | Optional body mirror for UI compatibility |
| `notification_type` | String(60) | Example: `system`, `appointment`, `payment`, `report`, `video` |
| `resource_type` | String(80) | Optional target resource type |
| `resource_id` | Integer | Optional target resource id |
| `action_url` | String(255) | Optional UI target URL |
| `is_read` | Boolean | Read flag |
| `read_status` | Boolean | Read flag mirror for UI compatibility |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `announcements`

Stores admin broadcasts.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `admin_id` | Integer | Foreign key to `users.id` |
| `title` | String(160) | Required |
| `body` | Text | Required |
| `audience` | Enum | `all`, `patients`, `doctors`, `admins` |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `activity_logs`

Stores business actions for audit and admin review.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | Integer | Optional foreign key to `users.id` |
| `action` | String(120) | Action name |
| `resource_type` | String(80) | Entity name |
| `resource_id` | Integer | Entity id |
| `ip_address` | String(45) | Request IP |
| `user_agent` | String(255) | Request user agent |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

### `login_logs`

Stores login attempt outcomes.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | Integer | Foreign key to `users.id` |
| `ip_address` | String(45) | Request IP |
| `user_agent` | String(255) | Request user agent |
| `success` | Boolean | Whether login succeeded |
| `message` | String(255) | Result message |
| `created_at`, `updated_at` | DateTime | Audit timestamps |

## Indexing Strategy

Important lookup fields are indexed in the SQLAlchemy models or SQL script:

| Table | Indexed Fields | Reason |
| --- | --- | --- |
| `users` | `role_id`, `email`, `phone` | Login, admin filtering, profile lookup |
| `doctors` | `specialty_id` | Doctor search and filtering |
| `schedules` | `doctor_id`, `schedule_date` | Availability lookup |
| `appointments` | `patient_id`, `doctor_id`, `appointment_date`, `schedule_id`, `confirmation_code` | Scoped appointment lists and booking lookup |
| `video_sessions` | `consultation_id`, `appointment_id`, `doctor_id`, `patient_id`, `meeting_id`, `start_time` | Meeting access and scheduling |
| `messages` | `consultation_id` | Consultation chat history |
| `case_discussions` | `patient_id`, `appointment_id`, `created_by_doctor_id`, `status` | Discussion lists and access checks |
| `case_discussion_participants` | `discussion_id`, `doctor_id`, `invited_by_doctor_id` | Participant authorization, invitations, unread counts |
| `case_discussion_messages` | `discussion_id`, `sender_doctor_id` | Paginated message history |
| `case_discussion_attachments` | `discussion_id`, `message_id`, `uploaded_by_doctor_id` | Secure attachment downloads |
| `case_recommendations` | `discussion_id`, `doctor_id` | Structured recommendation lists |
| `reports` | `appointment_id`, `doctor_id`, `patient_id` | Report listing by role |
| `payments` | `appointment_id`, `patient_id`, `receipt_number` | Payment history and receipt lookup |
| `transactions` | `payment_id`, `gateway_reference` | Gateway reconciliation |
| `notifications` | `user_id`, `sender_id`, `receiver_id` | Inbox queries |
| `activity_logs` | `user_id` | Admin audit filtering |
| `login_logs` | `user_id` | Account security review |

## Data Integrity Rules

- `users.email`, `roles.name`, `permissions.name`, `specialties.name`, payment receipts, gateway references, and meeting identifiers are unique.
- `users` cascade deletes the linked `patients` or `doctors` ORM record.
- Patient histories and complaints cascade when a patient is deleted.
- Schedules cascade when a doctor is deleted.
- Consultations and messages are deleted with their parent appointment or consultation where configured.
- Reports, payments, and audit logs preserve business history unless explicitly deleted by an admin workflow.
- Appointment access is scoped by role in the route layer: patients see their own records, doctors see assigned records, and admins see all records.
- Case discussion access is scoped by accepted participant rows. Pending, declined, removed, uninvited, unapproved, inactive, and patient users cannot access private messages or attachments.
- Patients can see only final consensus summaries where `share_with_patient` is true.

## Seed Data

Run this command to create tables and load demo records:

```bash
flask --app run.py init-db
```

Demo accounts:

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@hospital.test` | `Admin12345!` |
| Doctor | `doctor@hospital.test` | `Doctor12345!` |
| Patient | `patient@hospital.test` | `Patient12345!` |

## Migration Notes

The project includes Flask-Migrate but does not currently include versioned migration files. For production:

1. Treat `backend/models.py` as the application model source.
2. Keep `database/schema.sql` aligned with model changes.
3. Generate Alembic migrations before changing production databases.
4. Back up data before applying schema changes.
5. Avoid relying on `ensure_runtime_schema()` outside local SQLite development.
