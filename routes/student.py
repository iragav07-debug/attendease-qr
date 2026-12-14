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
        
        # Get the threshold from config (default 80%)
        threshold = int(current_app.config.get("ATTENDANCE_THRESHOLD", 0.80) * 100)
        
        # Create the 'overall' object the template is looking for
        overall = SimpleNamespace(
            percentage=percentage,
            attended=attended_sessions,
            total=total_sessions,
            threshold=threshold
        )
        
        return render_template("student/dashboard.html", 
                               subjects=[e.subject for e in enrollments if e.subject], 
                               overall=overall,
                               percentage=percentage, 
                               attended=attended_sessions, 
                               total=total_sessions,
                               threshold=threshold,
                               threshold_pct=threshold)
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
            # Check both 'token' (from scanner) and 'token_manual' (from paste box)
            token = request.form.get("token") or request.form.get("token_manual")
            print(f"🔍 [DEBUG] Received Token: {token}")

            if not token:
                flash("No QR code data detected. Please scan again.", "error")
                return render_template("student/scan.html")

            success, reason, challenge = verify_challenge(token)
            print(f"🔍 [DEBUG] Verify Result: Success={success}, Reason={reason}")

            if not success:
                flash(f"❌ Scan failed: {reason}", "error")
                return render_template("student/scan.html")

            session = LectureSession.query.get(challenge.session_id)
            student = current_user.student

            if not session or not student:
                flash("Invalid session or student profile.", "error")
                return render_template("student/scan.html")

            # Check enrollment (slightly more forgiving)
            is_enrolled = Enrollment.query.filter_by(
                student_id=student.id,
                subject_id=session.subject_id
            ).first()

            if not is_enrolled:
                flash("⚠️ You are not enrolled in this subject.", "error")
                return render_template("student/scan.html")

            existing = AttendanceRecord.query.filter_by(
                student_id=student.id, session_id=session.id
            ).first()

            if existing:
                flash(f"✅ You are already marked present for {session.subject.name}.", "success")
            else:
                # Create the record
                record = AttendanceRecord(
                    student_id=student.id,
                    session_id=session.id,
                    status="present",
                    source="qr_scan"
                )
                db.session.add(record)
                db.session.commit()
                print(f"✅ [DEBUG] Attendance saved for student {student.id} in session {session.id}")
                flash(f"🎉 SUCCESS! Attendance marked present for {session.subject.name}!", "success")

            return redirect(url_for("student.dashboard"))

        return render_template("student/scan.html")
    except Exception as e:
        error_details = traceback.format_exc()
        print("STUDENT SCAN CRASH:", error_details)
        return f"<h1 style='color:red'>Student Scan Crashed!</h1><h3>Error: {e}</h3><pre>{error_details}</pre>", 500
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