import os

from flask import current_app
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def build_report_pdf(report):
    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], "reports")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"report-{report.id}.pdf")
    pdf = canvas.Canvas(path, pagesize=A4)
    width, height = A4
    y = height - 60
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(50, y, "Diagnosis Report")
    y -= 35
    pdf.setFont("Helvetica", 10)
    lines = [
        f"Title: {report.title}",
        f"Patient: {report.patient.user.full_name}",
        f"Doctor: {report.doctor.user.full_name}",
        f"Status: {report.patient_status}",
        "",
        "Diagnosis Summary:",
        report.diagnosis_summary or "",
        "",
        "Treatment Plan:",
        report.treatment_plan or "",
        "",
        "Recommendations:",
        report.recommendations or "",
    ]
    for line in lines:
        for chunk in _wrap(line, 95):
            if y < 60:
                pdf.showPage()
                y = height - 60
                pdf.setFont("Helvetica", 10)
            pdf.drawString(50, y, chunk)
            y -= 16
    pdf.save()
    return path.replace("\\", "/")


def _wrap(text, width):
    if not text:
        return [""]
    return [text[index : index + width] for index in range(0, len(text), width)]

