from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db
from models.user import Teacher, Student
from models.academic import Subject, ClassSection
from models.attendance import LectureSession
from services.qr_service import generate_challenge, render_qr_svg

teacher_bp = Blueprint("teacher", __name__, template_folder="../templates/teacher")

@teacher_bp.route("/")
@login_required
def dashboard():
    if current_user.role != "teacher":
        return redirect(url_for("auth.login"))
    
    teacher = current_user.teacher
    # Actually count the subjects assigned to this teacher
    subjects = Subject.query.filter_by(teacher_id=teacher.id).all()
    
    today = date.today()
    sessions_today = LectureSession.query.filter_by(teacher_id=teacher.id, lecture_date=today).count()
    
    stats = {
        "subjects": len(subjects),
        "sessions_today": sessions_today,
        "total_students": Student.query.count() # Total students in system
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
            status="active"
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
    
    # Generate the QR code
    qr_html = render_qr_svg(challenge.token)
    
    return render_template("teacher/live_qr.html", session=session, qr_html=qr_html, qr_code=qr_html, challenge=challenge)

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