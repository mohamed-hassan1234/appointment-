# MediBridge API Documentation

Base URL: `http://127.0.0.1:5000`

Authentication uses JWT bearer tokens returned by `/api/auth/login`.

## Auth

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| POST | `/api/auth/patient/signup` | Public | Register patient account |
| POST | `/api/auth/login` | Public | Login as admin, doctor, or patient |
| GET | `/api/auth/me` | Authenticated | Current user profile |
| POST | `/api/auth/forgot-password` | Public | Send password reset email |
| POST | `/api/auth/reset-password` | Public | Reset password with token |
| GET | `/api/auth/verify-email` | Public | Verify email token |
| POST | `/api/auth/logout` | Authenticated | Log logout activity |

Login body:

```json
{
  "email": "patient@hospital.test",
  "password": "Patient12345!",
  "role": "patient"
}
```

## Doctors

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/api/doctors` | Public | Search/filter approved doctors |
| GET | `/api/doctors/specialties` | Public | List specialties |
| GET | `/api/doctors/me` | Doctor | Current doctor profile |
| GET | `/api/doctors/{id}` | Public | Doctor profile |
| GET | `/api/doctors/{id}/schedules` | Public | Doctor availability |
| PUT | `/api/doctors/me/profile` | Doctor | Update doctor profile |
| POST | `/api/doctors/me/schedules` | Doctor | Create availability |
| PUT | `/api/doctors/me/schedules/{id}` | Doctor | Update availability |

## Patients

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/api/patients/me` | Patient | Patient profile |
| GET | `/api/patients/{id}` | Admin/Doctor/Patient | Patient profile by id, scoped by role |
| PUT | `/api/patients/me` | Patient | Update profile |
| POST | `/api/patients/me/complaints` | Patient | Record complaint |
| GET | `/api/patients/me/complaints` | Patient | List complaints |
| POST | `/api/patients/me/medical-history` | Patient | Save history and upload files |

## Appointments

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| POST | `/api/appointments` | Patient | Book appointment |
| GET | `/api/appointments` | Admin/Doctor/Patient | List scoped appointments |
| GET | `/api/appointments/{id}` | Admin/Doctor/Patient | Appointment detail, scoped by role |
| PUT | `/api/appointments/{id}/status` | Admin/Doctor | Update appointment status |

Booking body:

```json
{
  "doctor_id": 1,
  "date": "2026-05-20",
  "time": "09:30",
  "reason": "Chest pain follow-up"
}
```

Appointment status lifecycle:

```text
pending_payment -> pending -> confirmed -> completed
                 -> cancelled
```

## Payments

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| POST | `/api/payments` | Patient | Simulate consultation fee payment |
| GET | `/api/payments` | Admin/Doctor/Patient | List scoped payments |
| GET | `/api/payments/{id}` | Admin/Doctor/Patient | Payment detail, scoped by role |

Payment body:

```json
{
  "appointment_id": 1,
  "currency": "USD",
  "method": "card"
}
```

## Reports

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| POST | `/api/reports` | Doctor | Create diagnosis report and PDF |
| GET | `/api/reports` | Admin/Doctor/Patient | List scoped reports |
| GET | `/api/reports/{id}` | Admin/Doctor/Patient | Report detail, scoped by role |
| GET | `/api/reports/{id}/download` | Admin/Doctor/Patient | Download report PDF |

Report body:

```json
{
  "appointment_id": 1,
  "title": "Diagnosis Report",
  "diagnosis_summary": "Stable condition after consultation.",
  "treatment_plan": "Medication and follow-up in 2 weeks.",
  "recommendations": "Avoid strenuous activity.",
  "patient_status": "treatable_locally",
  "diagnoses": [
    {
      "condition_name": "Hypertension",
      "severity": "moderate",
      "notes": "Monitor blood pressure daily."
    }
  ],
  "prescriptions": [
    {
      "medicine": "Amlodipine",
      "dosage": "5mg",
      "frequency": "Once daily",
      "duration": "30 days",
      "instructions": "Take after breakfast."
    }
  ]
}
```

## Notifications

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/api/notifications` | Authenticated | User notifications |
| PUT | `/api/notifications/{id}/read` | Authenticated | Mark read |
| POST | `/api/notifications/announcements` | Admin | Broadcast announcement |

## Multidisciplinary Case Discussions

All private case discussion endpoints require an active, approved doctor account unless noted otherwise. Accepted participants can view private messages and attachments. Pending invitees can only accept or decline.

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| POST | `/api/case-discussions` | Doctor | Create a discussion for an assigned patient appointment |
| GET | `/api/case-discussions` | Doctor | List accepted discussions and pending invitations for the current doctor |
| GET | `/api/case-discussions/{id}` | Accepted doctor | Discussion detail, participants, patient case summary, and consensus summary |
| PUT | `/api/case-discussions/{id}` | Owner | Update title, reason, question, priority, or patient-sharing setting |
| POST | `/api/case-discussions/{id}/invitations` | Owner | Invite one or more active, approved doctors |
| POST | `/api/case-discussions/{id}/accept` | Invited doctor | Accept a pending invitation |
| POST | `/api/case-discussions/{id}/decline` | Invited doctor | Decline a pending invitation |
| DELETE | `/api/case-discussions/{id}/participants/{doctor_id}` | Owner | Remove a participant |
| GET | `/api/case-discussions/{id}/messages` | Accepted doctor | List private discussion messages with pagination |
| POST | `/api/case-discussions/{id}/messages` | Accepted doctor | Send a private doctor-to-doctor message |
| POST | `/api/case-discussions/{id}/attachments` | Accepted doctor | Upload an allowed private attachment and create a message |
| GET | `/api/case-discussions/attachments/{attachment_id}/download` | Accepted doctor | Download an attachment through authorization checks |
| PUT | `/api/case-discussions/{id}/messages/{message_id}/redact` | Sender/Owner | Redact a message while preserving its audit record |
| GET | `/api/case-discussions/{id}/recommendations` | Accepted doctor | List structured recommendations |
| POST | `/api/case-discussions/{id}/recommendations` | Accepted doctor | Add a structured recommendation |
| PUT | `/api/case-discussions/{id}/summary` | Owner | Save the final consensus summary and patient-sharing flag |
| PUT | `/api/case-discussions/{id}/status` | Owner | Mark open, resolved, or closed |
| PUT | `/api/case-discussions/{id}/read` | Accepted doctor | Update current participant read timestamp |
| GET | `/api/case-discussions/patient-summaries` | Patient | List only explicitly shared final summaries for the current patient |
| GET | `/api/case-discussions/admin/metadata` | Admin | View metadata and audit log references without private messages or attachments |

Create discussion body:

```json
{
  "patient_id": 1,
  "appointment_id": 3,
  "title": "Persistent chest pain differential",
  "consultation_reason": "Second opinion before referral",
  "medical_question": "Should this patient receive angiography?",
  "priority": "high",
  "invited_doctor_ids": [2, 4]
}
```

Recommendation body:

```json
{
  "recommendation_type": "test",
  "recommendation": "Order ECG and troponin series.",
  "rationale": "Symptoms and risk factors warrant cardiac rule-out."
}
```

Socket.IO case events require a JWT in the connection auth payload: `io({ auth: { token } })`. Supported events are `join_case_discussion`, `leave_case_discussion`, `case_message_created`, `case_recommendation_created`, `case_participant_joined`, `case_discussion_updated`, `case_typing_started`, and `case_typing_stopped`.

## Video Consultation

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| POST | `/api/video/appointments/{id}/session` | Doctor/Patient | Create or open WebRTC room metadata |
| GET | `/api/video/sessions` | Admin/Doctor/Patient | List scoped video sessions |
| GET | `/api/video/meetings/{meeting_id}` | Doctor/Patient | Meeting metadata |
| POST | `/api/video/meetings/{meeting_id}/join` | Doctor/Patient | Join unlocked meeting |
| POST | `/api/video/meetings/{meeting_id}/end` | Doctor/Patient | End meeting |
| POST | `/api/video/consultations/{id}/messages` | Doctor/Patient | Send chat message |
| GET | `/api/video/consultations/{id}/messages` | Doctor/Patient | List chat messages |
| POST | `/api/video/consultations/{id}/files` | Doctor/Patient | Upload file message |
| GET | `/api/video/messages/{message_id}/download` | Doctor/Patient | Download an attached consultation chat file through authorization checks |

Meeting rooms stay locked until the scheduled appointment time. A confirmed appointment creates or returns a `VideoSession` with a `meeting_id`.

## Admin

| Method | Endpoint | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/api/admin/analytics` | Admin | Dashboard metrics |
| GET | `/api/admin/users` | Admin | List users |
| POST | `/api/admin/users` | Admin | Add user |
| PUT | `/api/admin/users/{id}` | Admin | Edit user |
| DELETE | `/api/admin/users/{id}` | Admin | Delete user |
| GET | `/api/admin/doctors` | Admin | List doctors |
| PUT | `/api/admin/doctors/{id}/approval` | Admin | Approve/deactivate doctor |
| POST | `/api/admin/specialties` | Admin | Add specialty |
| GET | `/api/admin/patients` | Admin | List patients |
| GET | `/api/admin/logs` | Admin | Activity and login logs |
