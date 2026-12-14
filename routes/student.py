import traceback
from types import SimpleNamespace
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user

from models import db
from models.user import User, Student
from models.academic import Enrollment, Subject, ClassSection
from models.attendance import LectureSession, AttendanceRecord
from services.qr_service import verify_challenge

student_bp = Blueprint("student", __name__, template_folder="../templates/student")

@student_bp.route("/")
@login_required
def dashboard():
    try:
        if current_user.role != "student":
            return redirect(url_for("auth.login"))
        
        student = current_user.student
        enrollments = Enrollment.query.filter_by(student_id=student.id).all()
        
        total_sessions = 0
        attended_sessions = 0
        
        for e in enrollments:
            sessions = LectureSession.query.filter_by(subject_id=e.subject_id, status="ended").all()
            total_sessions += len(sessions)
            for s in sessions:
                if AttendanceRecord.query.filter_by(student_id=student.id, session_id=s.id, status="present").first():
                    attended_sessions += 1
                    
        percentage = int((attended_sessions / total_sessions * 100)) if total_sessions > 0 else 0
        
        # Create the 'overall' object the template is looking for
        overall = SimpleNamespace(
            percentage=percentage,
            attended=attended_sessions,
            total=total_sessions
        )
        
        return render_template("student/dashboard.html", 
                               subjects=[e.subject for e in enrollments if e.subject], 
                               overall=overall,
                               percentage=percentage, 
                               attended=attended_sessions, 
                               total=total_sessions)
    except Exception as e:
        error_details = traceback.format_exc()
        print("STUDENT DASHBOARD CRASH:", error_details)
        return f"<h1 style='color:red'>Student Dashboard Crashed!</h1><h3>Error: {e}</h3><pre>{error_details}</pre>", 500

@student_bp.route("/scan", methods=["GET", "POST"])
@login_required
def scan():
    try:
        if current_user.role != "student":
            return redirect(url_for("auth.login"))

        if request.method == "POST":
            token = request.form.get("token") 
            if not token and request.is_json:
                token = request.json.get("token")
            if not token:
                token = request.args.get("token")

            if not token:
                flash("No QR code data detected. Please scan again.", "error")
                return render_template("student/scan.html")

            success, reason, challenge = verify_challenge(token)

            if not success:
                flash(f"❌ Scan failed: {reason}", "error")
                return render_template("student/scan.html")

            session = LectureSession.query.get(challenge.session_id)
            student = current_user.student

            if not session or not student:
                flash("Invalid session or student profile.", "error")
                return render_template("student/scan.html")

            is_enrolled = Enrollment.query.filter_by(
                student_id=student.id,
                subject_id=session.subject_id
            ).first()

            if not is_enrolled:
                flash("⚠️ You are not enrolled in this class section.", "error")
                return render_template("student/scan.html")

            existing = AttendanceRecord.query.filter_by(
                student_id=student.id, session_id=session.id
            ).first()

            if existing:
                flash(f"✅ You are already marked present for {session.subject.name}.", "success")
            else:
                record = AttendanceRecord(
                    student_id=student.id,
                    session_id=session.id,
                    status="present",
                    source="qr_scan"
                )
                db.session.add(record)
                db.session.commit()
                flash(f"🎉 SUCCESS! Attendance marked present for {session.subject.name}!", "success")

            return redirect(url_for("student.dashboard"))

        return render_template("student/scan.html")
    except Exception as e:
        error_details = traceback.format_exc()
        print("STUDENT SCAN CRASH:", error_details)
        return f"<h1 style='color:red'>Student Scan Crashed!</h1><h3>Error: {e}</h3><pre>{error_details}</pre>", 500

@student_bp.route("/attendance")
@login_required
def attendance():
    try:
        if current_user.role != "student":
            return redirect(url_for("auth.login"))
        student = current_user.student
        records = AttendanceRecord.query.filter_by(student_id=student.id).all()
        return render_template("student/attendance.html", records=records)
    except Exception as e:
        error_details = traceback.format_exc()
        print("STUDENT ATTENDANCE CRASH:", error_details)
        return f"<h1 style='color:red'>Attendance Crashed!</h1><h3>Error: {e}</h3><pre>{error_details}</pre>", 500

@student_bp.route("/analytics")
@login_required
def analytics():
    try:
        return render_template("student/analytics.html")
    except Exception:
        return "<h1>📈 Analytics</h1><p>Analytics page is under construction. Please check your Attendance history for now.</p>"

@student_bp.route("/profile")
@login_required
def profile():
    try:
        return render_template("student/profile.html")
    except Exception:
        student = current_user.student
        return f"<h1>👤 Profile</h1><p>Name: {student.user.full_name}<br>Roll: {student.roll_number}</p>"