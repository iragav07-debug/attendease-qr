from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user

from models import db
from models.user import Student, User
from models.academic import Enrollment, Subject, ClassSection
from models.attendance import LectureSession, AttendanceRecord
from services.qr_service import verify_challenge

student_bp = Blueprint("student", __name__, template_folder="../templates/student")

@student_bp.route("/")
@login_required
def dashboard():
    if current_user.role != "student":
        return redirect(url_for("auth.login"))
    
    student = current_user.student
    # Get enrollments to show subjects
    enrollments = Enrollment.query.filter_by(student_id=student.id).all()
    subjects = [e.subject for e in enrollments if e.subject]
    
    # Calculate overall attendance
    total_sessions = 0
    attended_sessions = 0
    for e in enrollments:
        sessions = LectureSession.query.filter_by(subject_id=e.subject_id, class_section_id=e.student.class_section_id, status="ended").all()
        total_sessions += len(sessions)
        for s in sessions:
            if AttendanceRecord.query.filter_by(student_id=student.id, session_id=s.id, status="present").first():
                attended_sessions += 1
                
    percentage = int((attended_sessions / total_sessions * 100)) if total_sessions > 0 else 0
    
    return render_template("student/dashboard.html", subjects=subjects, percentage=percentage, attended=attended_sessions, total=total_sessions)

@student_bp.route("/scan", methods=["GET", "POST"])
@login_required
def scan_qr():
    if current_user.role != "student":
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        # Try to get the token from form data, JSON, or URL params
        token = request.form.get("token") 
        if not token and request.is_json:
            token = request.json.get("token")
        if not token:
            token = request.args.get("token")

        if not token:
            flash("No QR code data detected. Please scan again.", "error")
            return render_template("student/scan.html")

        # Verify the QR token
        success, reason, challenge = verify_challenge(token)

        if not success:
            flash(f"❌ Scan failed: {reason}", "error")
            return render_template("student/scan.html")

        # Get the session and student objects
        session = LectureSession.query.get(challenge.session_id)
        student = current_user.student

        if not session or not student:
            flash("Invalid session or student profile.", "error")
            return render_template("student/scan.html")

        # Check if student is enrolled in this specific subject/class
        is_enrolled = Enrollment.query.filter_by(
            student_id=student.id,
            subject_id=session.subject_id,
            semester_id=session.class_section.semester_id
        ).first()

        if not is_enrolled:
            flash("⚠️ You are not enrolled in this class section.", "error")
            return render_template("student/scan.html")

        # Check if already marked present
        existing = AttendanceRecord.query.filter_by(
            student_id=student.id, session_id=session.id
        ).first()

        if existing:
            flash(f"✅ You are already marked present for {session.subject.name}.", "success")
        else:
            # Mark attendance!
            record = AttendanceRecord(
                student_id=student.id,
                session_id=session.id,
                status="present",
                source="qr_scan",
                scanned_at=datetime.utcnow()
            )
            db.session.add(record)
            db.session.commit()
            flash(f"🎉 SUCCESS! Attendance marked present for {session.subject.name}!", "success")

        return redirect(url_for("student.dashboard"))

    # GET request: just show the scanner page
    return render_template("student/scan.html")

@student_bp.route("/attendance")
@login_required
def attendance_history():
    if current_user.role != "student":
        return redirect(url_for("auth.login"))
    
    student = current_user.student
    records = AttendanceRecord.query.filter_by(student_id=student.id).join(LectureSession).order_by(LectureSession.lecture_date.desc()).all()
    return render_template("student/attendance.html", records=records)