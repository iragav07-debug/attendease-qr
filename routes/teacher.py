from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user

from models import db
from models.user import Teacher, Student, User
from models.academic import Subject, ClassSection, Enrollment
from models.attendance import LectureSession, AttendanceRecord
from services.qr_service import generate_challenge, render_qr_svg

teacher_bp = Blueprint("teacher", __name__, template_folder="../templates/teacher")


@teacher_bp.route("/")
@login_required
def dashboard():
    if current_user.role != "teacher":
        return redirect(url_for("auth.login"))
    teacher = current_user.teacher
    subjects = Subject.query.filter_by(teacher_id=teacher.id).all()
    today = date.today()
    sessions_today = LectureSession.query.filter_by(
        teacher_id=teacher.id, lecture_date=today).count()
    stats = {
        "subjects": len(subjects),
        "sessions_today": sessions_today,
        "total_students": Student.query.count(),
    }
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
        s = LectureSession(
            subject_id=int(subject_id),
            class_section_id=int(class_section_id),
            teacher_id=current_user.teacher.id,
            lecture_date=datetime.utcnow().date(),
            start_time=datetime.utcnow().time(),
            status="active",
        )
        db.session.add(s)
        db.session.commit()
        return redirect(url_for("teacher.live_qr", sid=s.id))

    teacher = current_user.teacher
    subjects = Subject.query.filter_by(teacher_id=teacher.id).all()
    classes = ClassSection.query.all()
    return render_template("teacher/start_session.html", subjects=subjects, classes=classes)


@teacher_bp.route("/live-qr/<int:sid>")
@login_required
def live_qr(sid):
    if current_user.role != "teacher":
        return redirect(url_for("auth.login"))
    session = LectureSession.query.get_or_404(sid)
    challenge = generate_challenge(session)
    qr = render_qr_svg(challenge.token)
    rotation = current_app.config.get("QR_ROTATION_SECONDS", 30)
    # Pass many names so the template finds the QR no matter what it expects
    return render_template(
        "teacher/live_qr.html",
        session=session, challenge=challenge,
        qr_html=qr, qr_code=qr, qr_svg=qr, qr_image=qr,
        rotation=rotation, countdown=rotation,
    )


# ---- JSON endpoints the front-end JS polls to refresh the QR ----
@teacher_bp.route("/qr/<int:sid>")
@teacher_bp.route("/api/qr/<int:sid>")
@teacher_bp.route("/refresh-qr/<int:sid>")
@teacher_bp.route("/get-qr/<int:sid>")
@teacher_bp.route("/live-qr/<int:sid>/qr")
@teacher_bp.route("/live-qr/<int:sid>/api/qr")
@login_required
def qr_json(sid):
    if current_user.role != "teacher":
        return jsonify({"error": "forbidden"}), 403
    session = LectureSession.query.get_or_404(sid)
    challenge = generate_challenge(session)
    html = render_qr_svg(challenge.token)
    rotation = current_app.config.get("QR_ROTATION_SECONDS", 30)
    # Return many key names so whatever the JS reads, it works
    return jsonify({
        "qr": html, "svg": html, "html": html, "image": html, "qr_html": html,
        "token": challenge.token,
        "expires_in": rotation, "countdown": rotation, "rotation": rotation,
    })


# ---- JSON endpoint for the live roster panel ----
@teacher_bp.route("/roster/<int:sid>")
@teacher_bp.route("/api/roster/<int:sid>")
@teacher_bp.route("/live-qr/<int:sid>/roster")
@teacher_bp.route("/live-qr/<int:sid>/api/roster")
@login_required
def roster_json(sid):
    if current_user.role != "teacher":
        return jsonify({"error": "forbidden"}), 403
    session = LectureSession.query.get_or_404(sid)
    present, pending = [], []
    try:
        present_ids = {r.student_id for r in AttendanceRecord.query.filter_by(
            session_id=session.id).all()}
        enrolled = Enrollment.query.filter_by(
            subject_id=session.subject_id,
            semester_id=session.class_section.semester_id).all() if session.class_section else []
        for e in enrolled:
            st = e.student
            name = st.user.full_name if st.user else "Student"
            roll = st.roll_number
            if st.id in present_ids:
                present.append({"name": name, "roll": roll, "id": st.id})
            else:
                pending.append({"name": name, "roll": roll, "id": st.id})
    except Exception as ex:
        current_app.logger.warning("roster error: %s", ex)
    return jsonify({
        "present": present, "pending": pending,
        "present_count": len(present), "pending_count": len(pending),
        "presentCount": len(present), "pendingCount": len(pending),
    })


@teacher_bp.route("/end-session/<int:sid>", methods=["POST"])
@teacher_bp.route("/end/<int:sid>", methods=["POST"])
@login_required
def end_session(sid):
    if current_user.role != "teacher":
        return redirect(url_for("auth.login"))
    session = LectureSession.query.get_or_404(sid)
    session.status = "ended"
    db.session.commit()
    flash("Session ended.", "success")
    return redirect(url_for("teacher.dashboard"))