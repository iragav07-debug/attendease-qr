import traceback
from types import SimpleNamespace
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user

from models import db
from models.user import User, Student
from models.academic import Enrollment, Subject, ClassSection, Semester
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
            # FIX: Removed status="ended" so it counts active classes too!
            sessions = LectureSession.query.filter_by(subject_id=e.subject_id).all()
            total_sessions += len(sessions)
            for s in sessions:
                if AttendanceRecord.query.filter_by(student_id=student.id, session_id=s.id, status="present").first():
                    attended_sessions += 1
                    
        percentage = int((attended_sessions / total_sessions * 100)) if total_sessions > 0 else 0
        threshold = int(current_app.config.get("ATTENDANCE_THRESHOLD", 0.80) * 100)
        
        overall = SimpleNamespace(percentage=percentage, attended=attended_sessions, total=total_sessions, threshold=threshold)
        
        return render_template("student/dashboard.html", 
                               subjects=[e.subject for e in enrollments if e.subject], 
                               overall=overall, percentage=percentage, 
                               attended=attended_sessions, total=total_sessions,
                               threshold=threshold, threshold_pct=threshold)
    except Exception as e:
        error_details = traceback.format_exc()
        return f"<h1 style='color:red'>Student Dashboard Crashed!</h1><h3>Error: {e}</h3><pre>{error_details}</pre>", 500

@student_bp.route("/scan", methods=["GET", "POST"])
@login_required
def scan():
    try:
        if current_user.role != "student":
            return redirect(url_for("auth.login"))

        if request.method == "POST":
            token = request.form.get("token") or request.form.get("token_manual")
            if not token:
                flash("No QR code data detected.", "error")
                return render_template("student/scan.html")

            success, reason, challenge = verify_challenge(token)
            if not success:
                flash(f"❌ Scan failed: {reason}", "error")
                return render_template("student/scan.html")

            session = LectureSession.query.get(challenge.session_id)
            student = current_user.student
            if not session or not student:
                flash("Invalid session.", "error")
                return render_template("student/scan.html")

            is_enrolled = Enrollment.query.filter_by(student_id=student.id, subject_id=session.subject_id).first()
            if not is_enrolled:
                flash("⚠️ You are not enrolled in this subject.", "error")
                return render_template("student/scan.html")

            existing = AttendanceRecord.query.filter_by(student_id=student.id, session_id=session.id).first()
            if existing:
                flash(f"✅ Already marked present for {session.subject.name}.", "success")
            else:
                record = AttendanceRecord(student_id=student.id, session_id=session.id, status="present", source="qr_scan")
                db.session.add(record)
                db.session.commit()
                flash(f"🎉 SUCCESS! Attendance marked present for {session.subject.name}!", "success")

            return redirect(url_for("student.dashboard"))
        return render_template("student/scan.html")
    except Exception as e:
        return f"<h1 style='color:red'>Scan Crashed!</h1><h3>Error: {e}</h3><pre>{traceback.format_exc()}</pre>", 500

@student_bp.route("/attendance")
@login_required
def attendance():
    try:
        student = current_user.student
        records = AttendanceRecord.query.filter_by(student_id=student.id).all()
        return render_template("student/attendance.html", records=records)
    except Exception as e:
        return f"<h1 style='color:red'>Error!</h1><pre>{traceback.format_exc()}</pre>", 500

@student_bp.route("/analytics")
@login_required
def analytics():
    try:
        student = current_user.student
        enrollments = Enrollment.query.filter_by(student_id=student.id).all()
        threshold = int(current_app.config.get("ATTENDANCE_THRESHOLD", 0.80) * 100)

        subject_stats = []
        for e in enrollments:
            if not e.subject: continue
            
            # Safe query: removed class_section_id to prevent NoneType crashes
            sessions = LectureSession.query.filter_by(subject_id=e.subject_id).all()
            total = len(sessions)
            attended = 0
            
            for s in sessions:
                if AttendanceRecord.query.filter_by(student_id=student.id, session_id=s.id, status="present").first():
                    attended += 1
            
            pct = int((attended / total * 100)) if total > 0 else 0
            status = "safe" if pct >= threshold else "danger"
            
            subject_stats.append({
                "name": e.subject.name,
                "code": e.subject.code,
                "total": total,
                "attended": attended,
                "percentage": pct,
                "status": status
            })

        return render_template("student/analytics.html", subject_stats=subject_stats, threshold=threshold)
    except Exception as e:
        import traceback
        return f"<h1>Analytics Error</h1><pre>{traceback.format_exc()}</pre>", 500
@student_bp.route("/profile")
@login_required
def profile():
    try:
        student = current_user.student
        user = student.user
        # Safely get class and semester info
        class_section = ClassSection.query.get(student.class_section_id) if student.class_section_id else None
        semester = Semester.query.get(student.semester_id) if student.semester_id else None

        return render_template("student/profile.html",
                               user=user, student=student,
                               class_section=class_section, semester=semester)
    except Exception as e:
        return f"<h1>Profile Error</h1><pre>{traceback.format_exc()}</pre>", 500

@student_bp.route("/analytics")
@login_required
def analytics():
    try:
        student = current_user.student
        enrollments = Enrollment.query.filter_by(student_id=student.id).all()
        threshold = int(current_app.config.get("ATTENDANCE_THRESHOLD", 0.80) * 100)

        subject_stats = []
        for e in enrollments:
            if not e.subject: continue
            # Count sessions for this specific subject and class
            sessions = LectureSession.query.filter_by(subject_id=e.subject_id, class_section_id=student.class_section_id).all()
            total = len(sessions)
            attended = 0
            for s in sessions:
                if AttendanceRecord.query.filter_by(student_id=student.id, session_id=s.id, status="present").first():
                    attended += 1
            
            pct = int((attended / total * 100)) if total > 0 else 0
            subject_stats.append({
                "name": e.subject.name,
                "code": e.subject.code,
                "total": total,
                "attended": attended,
                "percentage": pct,
                "status": "safe" if pct >= threshold else "danger"
            })

        return render_template("student/analytics.html", subject_stats=subject_stats, threshold=threshold)
    except Exception as e:
        return f"<h1>Analytics Error</h1><pre>{traceback.format_exc()}</pre>", 500