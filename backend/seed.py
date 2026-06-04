from datetime import date, time, timedelta

from .extensions import db
from .models import Doctor, Patient, Role, Schedule, Specialty, User


def seed_demo_data():
    roles = {}
    for name in ("admin", "doctor", "patient"):
        roles[name] = Role.query.filter_by(name=name).first() or Role(name=name, description=f"{name.title()} role")
        db.session.add(roles[name])
    db.session.flush()

    specialties = {}
    for name in ("Cardiology", "Dermatology", "Neurology", "Pediatrics", "General Medicine"):
        specialties[name] = Specialty.query.filter_by(name=name).first() or Specialty(name=name, description=f"{name} consultations")
        db.session.add(specialties[name])
    db.session.flush()

    if not User.query.filter_by(email="admin@hospital.test").first():
        admin = User(role=roles["admin"], full_name="System Administrator", email="admin@hospital.test", phone="+10000000001", status="active", email_verified=True)
        admin.set_password("Admin12345!")
        db.session.add(admin)

    doctor_specs = [
        ("Dr. Amina Yusuf", "doctor@hospital.test", "Cardiology", "MBChB, MMed Cardiology", 12, 75),
        ("Dr. Daniel Otieno", "neuro@hospital.test", "Neurology", "MD Neurology", 9, 90),
        ("Dr. Priya Shah", "pediatric@hospital.test", "Pediatrics", "MBBS, DCH", 7, 55),
    ]
    for full_name, email, specialty, qualification, years, fee in doctor_specs:
        if User.query.filter_by(email=email).first():
            continue
        user = User(role=roles["doctor"], full_name=full_name, email=email, phone="+10000000002", status="active", email_verified=True)
        user.set_password("Doctor12345!")
        doctor = Doctor(
            user=user,
            specialty=specialties[specialty],
            qualification=qualification,
            experience_years=years,
            consultation_fee=fee,
            hospital_department=specialty,
            availability_status="available",
            approved=True,
            bio="Experienced consultant offering secure telemedicine and pre-admission guidance.",
        )
        db.session.add(doctor)
        db.session.flush()
        for offset in range(1, 6):
            db.session.add(
                Schedule(
                    doctor_id=doctor.id,
                    schedule_date=date.today() + timedelta(days=offset),
                    start_time=time(9, 0),
                    end_time=time(16, 0),
                    slot_minutes=30,
                    is_available=True,
                )
            )

    if not User.query.filter_by(email="patient@hospital.test").first():
        user = User(role=roles["patient"], full_name="Demo Patient", email="patient@hospital.test", phone="+10000000003", status="active", email_verified=True)
        user.set_password("Patient12345!")
        db.session.add(Patient(user=user, gender="other", blood_group="O+"))

    db.session.commit()

