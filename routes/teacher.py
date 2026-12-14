from datetime import date, datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify, current_app
from flask_login import login_required, current_user
from models import db
from models.user import Teacher, User
from models.academic import Subject, ClassSection, Enrollment, TimetableSlot
from models.user import Student as StudentModel
from models.attendance import LectureSession, AttendanceRecord
from services import qr_service, attendance_service
from services.audit_service import log_audit

teacher_bp = Blueprint("teacher", __name__, template_folder="../templates/teacher")

def _teacher():
    if current_user.role != "teacher": abort(403)
    return Teacher.query.filter_by(user_id=current_user.id).first_or_404()

@teacher_bp.before_request
def _gate():
    if not current_user.is_authenticated: return redirect(url_for("auth.login"))
    if current_user.role != "teacher": abort(403)

@teacher_bp.route("/")
def dashboard():
    t = _teacher(); today = date.today()
    subs = Subject.query.filter_by(teacher_id=t.id).all()
    slots = TimetableSlot.query.filter_by(teacher_id=t.id, weekday=today.isoweekday())\
        .order_by(TimetableSlot.start_time).all()
    active = LectureSession.query.filter_by(teacher_id=t.id, status="active").first()
    recent = LectureSession.query.filter_by(teacher_id=t.id)\
        .order_by(LectureSession.lecture_date.desc()).limit(10).all()
    return render_template("teacher/dashboard.html", teacher=t, subjects=subs,
                           todays_slots=slots, active=active, recent=recent, today=today)

@teacher_bp.route("/start", methods=["GET","POST"])
def start_session():
    t = _teacher()
    if request.method=="POST":
        sid = int(request.form["subject_id"]); cid = int(request.form["class_section_id"])
        subj = Subject.query.get_or_404(sid)
        if subj.teacher_id != t.id: abort(403)
        s = LectureSession(subject_id=sid, class_section_id=cid, teacher_id=t.id,
                           lecture_date=date.today(), start_time=datetime.utcnow().time(), status="active")
        db.session.add(s); db.session.commit()
        log_audit(user_id=current_user.id, action="session_started", target_id=s.id)
    return redirect(url_for("teacher.live_qr", sid=s.id))
    return render_template("teacher/start_session.html",
                           subjects=Subject.query.filter_by(teacher_id=t.id).all(),
                           classes=ClassSection.query.all())

@teacher_bp.route("/live/<int:sid>")
def live_qr(sid):
    t = _teacher(); s = LectureSession.query.get_or_404(sid)
    if s.teacher_id != t.id: abort(403)
    if s.status != "active":
        flash("Session ended.","warning"); return redirect(url_for("teacher.dashboard"))
    return render_template("teacher/live_qr.html", session=s)

@teacher_bp.route("/session/<int:sid>/challenge")
def session_challenge(sid):
    t = _teacher(); s = LectureSession.query.get_or_404(sid)
    if s.teacher_id!=t.id or s.status!="active":
        return jsonify({"ok":False,"error":"inactive"}), 403
    c = qr_service.generate_challenge(s)
    return jsonify({"ok":True, "expires_at":c.expires_at.isoformat()+"Z",
                    "rotation":current_app.config["QR_ROTATION_SECONDS"],
                    "svg":qr_service.render_qr_svg(c.token)})

@teacher_bp.route("/session/<int:sid>/status")
def session_status(sid):
    t = _teacher(); s = LectureSession.query.get_or_404(sid)
    if s.teacher_id != t.id: abort(403)
    total = Enrollment.query.join(StudentModel).filter(Enrollment.subject_id==s.subject_id,
                                                       StudentModel.class_section_id==s.class_section_id).count()
    present = AttendanceRecord.query.filter_by(session_id=s.id, status="present").count()
    return jsonify({"status":s.status,"total":total,"present":present,"pending":total-present})

@teacher_bp.route("/session/<int:sid>/roster")
def session_roster(sid):
    t = _teacher(); s = LectureSession.query.get_or_404(sid)
    if s.teacher_id != t.id: abort(403)
    enrolled = Enrollment.query.join(StudentModel).join(User, User.id==StudentModel.user_id)\
        .filter(Enrollment.subject_id==s.subject_id, StudentModel.class_section_id==s.class_section_id).all()
    present_ids = {r.student_id for r in AttendanceRecord.query.filter_by(session_id=s.id).all()}
    rows = sorted([{"roll":e.student.roll_number,"name":e.student.user.full_name,
                    "present":e.student.id in present_ids} for e in enrolled], key=lambda x:x["name"])
    return jsonify({"rows":rows})

@teacher_bp.route("/session/<int:sid>/end", methods=["POST"])
def end_session(sid):
    t = _teacher(); s = LectureSession.query.get_or_404(sid)
    if s.teacher_id != t.id: abort(403)
    attendance_service.end_session(s)
    log_audit(user_id=current_user.id, action="session_ended", target_id=s.id)
    flash("Session ended.","success"); return redirect(url_for("teacher.dashboard"))
