import traceback
from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app, Response
from flask_login import login_required, current_user

from models import db
from models.user import Teacher, Student, User
from models.academic import Subject, ClassSection, Enrollment
from models.attendance import LectureSession, AttendanceRecord
from services.qr_service import generate_challenge, render_qr_svg

import qrcode
from io import BytesIO

teacher_bp = Blueprint("teacher", __name__, template_folder="../templates/teacher")

@teacher_bp.route("/")
@login_required
def dashboard():
    if current_user.role != "teacher":
        return redirect(url_for("auth.login"))
    teacher = current_user.teacher
    subjects = Subject.query.filter_by(teacher_id=teacher.id).all()
    today = date.today()
    sessions_today = LectureSession.query.filter_by(teacher_id=teacher.id, lecture_date=today).count()
    stats = {"subjects": len(subjects), "sessions_today": sessions_today, "total_students": Student.query.count()}
    return render_template("teacher/dashboard.html", stats=stats, subjects=subjects)

@teacher_bp.route("/start", methods=["GET", "POST"])
@login_required
def start_session():
    if current_user.role != "teacher":
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        subject_id = request.form.get("subject_id")
        class_section_id = request.form.get("class_section_id")
        if not subject_id or not class_section_id:
            flash("Please select both subject and class.", "error")
            return redirect(url_for("teacher.start_session"))
        s = LectureSession(subject_id=int(subject_id), class_section_id=int(class_section_id),
                           teacher_id=current_user.teacher.id, lecture_date=datetime.utcnow().date(),
                           start_time=datetime.utcnow().time(), status="active")
        db.session.add(s); db.session.commit()
        return redirect(url_for("teacher.live_qr", sid=s.id))
    teacher = current_user.teacher
    subjects = Subject.query.filter_by(teacher_id=teacher.id).all()
    classes = ClassSection.query.all()
    return render_template("teacher/start_session.html", subjects=subjects, classes=classes)

@teacher_bp.route("/live-qr/<int:sid>")
@login_required
def live_qr(sid):
    try:
        if current_user.role != "teacher":
            return redirect(url_for("auth.login"))
        session = LectureSession.query.get_or_404(sid)
        challenge = generate_challenge(session)
        rotation = current_app.config.get("QR_ROTATION_SECONDS", 30)
        present_ids = {r.student_id for r in AttendanceRecord.query.filter_by(session_id=session.id).all()}
        try:
            enrolled = Enrollment.query.filter_by(subject_id=session.subject_id, semester_id=session.class_section.semester_id).all()
            total = len(enrolled)
        except Exception: 
            total = 0
        return render_template("teacher/live_qr.html", session=session, challenge=challenge,
                               rotation=rotation,
                               present_count=len(present_ids), pending_count=max(total - len(present_ids), 0))
    except Exception as e:
        # THIS IS THE MAGIC PART: It prints the real error on the screen
        error_details = traceback.format_exc()
        print("LIVE QR CRASH:", error_details)
        return f"<h1 style='color:red'>QR Page Crashed!</h1><h3>Error: {e}</h3><pre>{error_details}</pre>", 500

@teacher_bp.route("/qr-image/<int:sid>")
@login_required
def qr_image(sid):
    try:
        session = LectureSession.query.get_or_404(sid)
        challenge = generate_challenge(session)
        q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
        q.add_data(challenge.token)
        q.make(fit=True)
        im = q.make_image(fill_color="black", back_color="white")
        buf = BytesIO()
        im.save(buf, format="PNG")
        return Response(buf.getvalue(), mimetype="image/png")
    except Exception as e:
        error_details = traceback.format_exc()
        print("QR IMAGE CRASH:", error_details)
        return f"<h1 style='color:red'>Image Crashed!</h1><h3>Error: {e}</h3><pre>{error_details}</pre>", 500

@teacher_bp.route("/end-session/<int:sid>", methods=["POST"])
@login_required
def end_session(sid):
    if current_user.role != "teacher":
        return redirect(url_for("auth.login"))
    session = LectureSession.query.get_or_404(sid)
    session.status = "ended"
    db.session.commit()
    flash("Session ended.", "success")
    return redirect(url_for("teacher.dashboard"))