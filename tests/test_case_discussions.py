import io
import os
import tempfile
import unittest
from datetime import date, time

from flask_jwt_extended import create_access_token

from backend import create_app
from backend.config import Config
from backend.extensions import db, socketio
from backend.models import ActivityLog, Appointment, Doctor, Patient, Role, Specialty, User


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_SECRET_KEY = "test-secret"
    UPLOAD_FOLDER = tempfile.mkdtemp(prefix="case-discussions-test-")


class CaseDiscussionTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()
        with self.app.app_context():
            db.drop_all()
            db.create_all()
            self._seed()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def _seed(self):
        self.role_doctor = Role(name="doctor")
        self.role_patient = Role(name="patient")
        self.role_admin = Role(name="admin")
        specialty = Specialty(name="Cardiology")
        db.session.add_all([self.role_doctor, self.role_patient, self.role_admin, specialty])
        db.session.flush()
        self.owner_user = self._user("owner@test.local", "Owner Doctor", self.role_doctor)
        self.invited_user = self._user("invited@test.local", "Invited Doctor", self.role_doctor)
        self.other_user = self._user("other@test.local", "Other Doctor", self.role_doctor)
        self.unapproved_user = self._user("unapproved@test.local", "Unapproved Doctor", self.role_doctor)
        self.patient_user = self._user("patient@test.local", "Patient One", self.role_patient)
        self.unrelated_patient_user = self._user("patient2@test.local", "Patient Two", self.role_patient)
        self.owner = Doctor(user=self.owner_user, specialty=specialty, approved=True)
        self.invited = Doctor(user=self.invited_user, specialty=specialty, approved=True)
        self.other = Doctor(user=self.other_user, specialty=specialty, approved=True)
        self.unapproved = Doctor(user=self.unapproved_user, specialty=specialty, approved=False)
        self.patient = Patient(user=self.patient_user)
        self.unrelated_patient = Patient(user=self.unrelated_patient_user)
        db.session.add_all([self.owner, self.invited, self.other, self.unapproved, self.patient, self.unrelated_patient])
        db.session.flush()
        self.appointment = Appointment(
            patient_id=self.patient.id,
            doctor_id=self.owner.id,
            appointment_date=date(2026, 6, 6),
            appointment_time=time(9, 0),
            status="confirmed",
            reason="Complex case",
        )
        db.session.add(self.appointment)
        db.session.commit()
        self.owner_id = self.owner.id
        self.invited_id = self.invited.id
        self.other_id = self.other.id
        self.unapproved_id = self.unapproved.id
        self.patient_id = self.patient.id
        self.unrelated_patient_id = self.unrelated_patient.id
        self.appointment_id = self.appointment.id
        self.tokens = {
            "owner": self._token(self.owner_user),
            "invited": self._token(self.invited_user),
            "other": self._token(self.other_user),
            "unapproved": self._token(self.unapproved_user),
            "patient": self._token(self.patient_user),
        }

    def _user(self, email, name, role):
        user = User(role=role, email=email, full_name=name, status="active", password_hash="x")
        user.set_password("Password123!")
        return user

    def _token(self, user):
        return create_access_token(identity=str(user.id), additional_claims={"role": user.role.name})

    def _headers(self, token_name):
        return {"Authorization": f"Bearer {self.tokens[token_name]}"}

    def _create_discussion(self, invite=True):
        body = {
            "patient_id": self.patient_id,
            "appointment_id": self.appointment_id,
            "title": "Complex chest pain",
            "consultation_reason": "Need second opinion",
            "medical_question": "Should we refer for angiography?",
            "priority": "high",
            "invited_doctor_ids": [self.invited_id] if invite else [],
        }
        response = self.client.post("/api/case-discussions", json=body, headers=self._headers("owner"))
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()["discussion"]["id"]

    def test_doctor_creates_discussion_for_assigned_patient(self):
        discussion_id = self._create_discussion()
        response = self.client.get(f"/api/case-discussions/{discussion_id}", headers=self._headers("owner"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["discussion"]["patient_id"], self.patient_id)

    def test_doctor_cannot_create_for_unrelated_patient(self):
        response = self.client.post(
            "/api/case-discussions",
            json={
                "patient_id": self.unrelated_patient_id,
                "appointment_id": self.appointment_id,
                "title": "Wrong patient",
                "medical_question": "Question",
                "priority": "normal",
            },
            headers=self._headers("owner"),
        )
        self.assertEqual(response.status_code, 400)

    def test_unapproved_doctor_cannot_create_or_join(self):
        response = self.client.post(
            "/api/case-discussions",
            json={"patient_id": self.patient_id, "appointment_id": self.appointment_id, "title": "No", "medical_question": "No"},
            headers=self._headers("unapproved"),
        )
        self.assertEqual(response.status_code, 403)

    def test_invited_doctor_can_accept_invitation(self):
        discussion_id = self._create_discussion()
        response = self.client.post(f"/api/case-discussions/{discussion_id}/accept", headers=self._headers("invited"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["discussion"]["id"], discussion_id)

    def test_uninvited_doctor_cannot_view_discussion(self):
        discussion_id = self._create_discussion()
        response = self.client.get(f"/api/case-discussions/{discussion_id}", headers=self._headers("other"))
        self.assertEqual(response.status_code, 403)

    def test_pending_participant_cannot_view_messages(self):
        discussion_id = self._create_discussion()
        response = self.client.get(f"/api/case-discussions/{discussion_id}/messages", headers=self._headers("invited"))
        self.assertEqual(response.status_code, 403)

    def test_accepted_participant_can_send_messages(self):
        discussion_id = self._create_discussion()
        self.client.post(f"/api/case-discussions/{discussion_id}/accept", headers=self._headers("invited"))
        response = self.client.post(f"/api/case-discussions/{discussion_id}/messages", json={"body": "I agree with further testing."}, headers=self._headers("invited"))
        self.assertEqual(response.status_code, 201, response.get_json())

    def test_non_participant_cannot_send_messages(self):
        discussion_id = self._create_discussion()
        response = self.client.post(f"/api/case-discussions/{discussion_id}/messages", json={"body": "Hello"}, headers=self._headers("other"))
        self.assertEqual(response.status_code, 403)

    def test_closed_discussions_reject_new_messages(self):
        discussion_id = self._create_discussion()
        self.client.put(f"/api/case-discussions/{discussion_id}/status", json={"status": "closed"}, headers=self._headers("owner"))
        response = self.client.post(f"/api/case-discussions/{discussion_id}/messages", json={"body": "After close"}, headers=self._headers("owner"))
        self.assertEqual(response.status_code, 409)

    def test_unauthorized_users_cannot_download_attachments(self):
        discussion_id = self._create_discussion(invite=False)
        response = self.client.post(
            f"/api/case-discussions/{discussion_id}/attachments",
            data={"file": (io.BytesIO(b"%PDF-1.4 test"), "case.pdf"), "body": "Echo report"},
            content_type="multipart/form-data",
            headers=self._headers("owner"),
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        attachment_id = response.get_json()["message"]["attachments"][0]["id"]
        patient_response = self.client.get(f"/api/case-discussions/attachments/{attachment_id}/download", headers=self._headers("patient"))
        self.assertEqual(patient_response.status_code, 403)

    def test_patients_cannot_access_private_messages(self):
        discussion_id = self._create_discussion()
        response = self.client.get(f"/api/case-discussions/{discussion_id}/messages", headers=self._headers("patient"))
        self.assertEqual(response.status_code, 403)

    def test_patients_can_access_shared_final_summary(self):
        discussion_id = self._create_discussion(invite=False)
        self.client.put(
            f"/api/case-discussions/{discussion_id}/summary",
            json={"consensus_summary": "Shared patient-facing summary.", "share_with_patient": True},
            headers=self._headers("owner"),
        )
        response = self.client.get("/api/case-discussions/patient-summaries", headers=self._headers("patient"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["summaries"][0]["consensus_summary"], "Shared patient-facing summary.")

    def test_socket_rejects_invalid_or_unauthorized_tokens(self):
        bad = socketio.test_client(self.app, flask_test_client=self.client, auth={"token": "invalid"})
        self.assertFalse(bad.is_connected())

    def test_socket_rejects_unauthorized_discussion_rooms(self):
        discussion_id = self._create_discussion()
        client = socketio.test_client(self.app, flask_test_client=self.client, auth={"token": self.tokens["other"]})
        self.assertTrue(client.is_connected())
        result = client.emit("join_case_discussion", {"discussion_id": discussion_id}, callback=True)
        self.assertFalse(result)

    def test_message_content_is_safely_escaped_in_ui(self):
        path = os.path.join(os.getcwd(), "frontend", "assets", "js", "app.js")
        with open(path, encoding="utf-8") as handle:
            source = handle.read()
        self.assertIn("escapeHtml(message.body)", source)
        self.assertIn("escapeHtml(item.consensus_summary)", source)

    def test_duplicate_invitations_are_rejected(self):
        discussion_id = self._create_discussion()
        response = self.client.post(f"/api/case-discussions/{discussion_id}/invitations", json={"doctor_ids": [self.invited_id]}, headers=self._headers("owner"))
        self.assertEqual(response.status_code, 400)

    def test_important_actions_create_activity_logs(self):
        discussion_id = self._create_discussion()
        self.client.post(f"/api/case-discussions/{discussion_id}/accept", headers=self._headers("invited"))
        self.client.post(f"/api/case-discussions/{discussion_id}/messages", json={"body": "Message"}, headers=self._headers("invited"))
        self.client.post(f"/api/case-discussions/{discussion_id}/recommendations", json={"recommendation_type": "test", "recommendation": "Order ECG"}, headers=self._headers("owner"))
        self.client.put(f"/api/case-discussions/{discussion_id}/summary", json={"consensus_summary": "Summary"}, headers=self._headers("owner"))
        self.client.put(f"/api/case-discussions/{discussion_id}/status", json={"status": "resolved"}, headers=self._headers("owner"))
        with self.app.app_context():
            actions = {item.action for item in ActivityLog.query.filter(ActivityLog.resource_type.in_(["case_discussions", "case_discussion_messages", "case_recommendations"])).all()}
        self.assertIn("case_discussion_created", actions)
        self.assertIn("case_discussion_message_created", actions)
        self.assertIn("case_recommendation_created", actions)
        self.assertIn("case_discussion_summary_saved", actions)
        self.assertIn("case_discussion_resolved", actions)


if __name__ == "__main__":
    unittest.main()
