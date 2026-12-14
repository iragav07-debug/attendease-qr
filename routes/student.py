from flask import Blueprint, render_template, redirect, url_for, abort, current_app
from flask_login import login_required, current_user
from models.user import Student
from models.academic import Subject
from models.attendance import AttendanceRecord
from services import analytics_service

student_bp = Blueprint("student", __name__, template_folder="../templates/student")

def _student():
    if current_user.role != "student": abort(403)
    return Student.query.filter_by(user_id=current_user.id).first_or_404()

@student_bp.before_request
def _gate():
    if not current_user.is_authenticated: return redirect(url_for("auth.login"))
    if current_user.role != "student": abort(403)

@student_bp.route("/")
def dashboard():
    st = _student(); ov = analytics_service.overall_stats(st.id)
    T = current_app.config["ATTENDANCE_THRESHOLD"]
    return render_template("student/dashboard.html", student=st, overall=ov,
                           threshold=int(T*100))

@student_bp.route("/scan")
def scan():
    return render_template("student/scanner.html", student=_student())

@student_bp.route("/analytics")
def analytics():
    st = _student(); ov = analytics_service.overall_stats(st.id)
    trend = analytics_service.monthly_trend(st.id)
    T = current_app.config["ATTENDANCE_THRESHOLD"]
    rows = []
    for s in ov["subjects"]:
        subj = Subject.query.get(s["subject_id"])
        rows.append({"subject":subj, "stats":s,
                     "needed":analytics_service.recovery_needed(s["attended"], s["conducted"]),
                     "safe":analytics_service.safe_absences(s["attended"], s["conducted"]),
                     "upcoming":analytics_service.upcoming_lectures(st.id, s["subject_id"], 5)})
    return render_template("student/analytics.html", student=st, overall=ov,
                           rows=rows, trend=trend, threshold=int(T*100))

@student_bp.route("/profile")
def profile():
    return render_template("student/profile.html", student=_student())

@student_bp.route("/result/<int:rid>")
def result(rid):
    st = _student(); r = AttendanceRecord.query.get_or_404(rid)
    if r.student_id != st.id: abort(403)
    return render_template("student/result.html", record=r)
