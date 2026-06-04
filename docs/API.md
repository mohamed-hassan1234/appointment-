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
