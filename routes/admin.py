from datetime import date, datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, current_app
from flask_login import login_required, current_user
from werkzeug.security import gen_salt

from models import db
from models.user import User, Student, Teacher
from models.academic import (Department, ClassSection, Subject, Semester,
                             AcademicYear, Enrollment, TimetableSlot)
from models.attendance import LectureSession, AttendanceRecord
from models.audit import AuditLog
from services.audit_service import log_audit
from services import analytics_service

admin_bp = Blueprint("admin", __name__, template_folder="../templates/admin")

@admin_bp.before_request
def _gate():
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if current_user.role != "admin":
        abort(403)

@admin_bp.route("/")
def dashboard():
    today = date.today()
    stats = {
        "students": User.query.filter_by(role="student", is_active_user=True).count(),
        "teachers": User.query.filter_by(role="teacher", is_active_user=True).count(),
        "subjects": Subject.query.count(),
        "sessions_today": LectureSession.query.filter_by(lecture_date=today).count(),
        "records_today": AttendanceRecord.query.join(LectureSession).filter(
            LectureSession.lecture_date == today).count(),
        "below_threshold": 0,
    }
    
    try:
        thr = float(current_app.config.get("ATTENDANCE_THRESHOLD", 0.80)) * 100
        below = 0
        for s in Student.query.all():
            ov = analytics_service.overall_stats(s.id)
            if ov["conducted"] > 0 and ov["percentage"] < thr:
                below += 1
        stats["below_threshold"] = below
    except Exception as e:
        stats["below_threshold"] = 0

    live = LectureSession.query.filter_by(status="active").all()
    recent = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(15).all()
    
    # This try/except prevents the 500 error if a template variable is missing
    try:
        return render_template("admin/dashboard.html", stats=stats, live=live, recent=recent)
    except Exception as e:
        return f"<h3>Dashboard debug error: {e}</h3>", 200

@admin_bp.route("/students")
def students():
    q = request.args.get("q", "").strip()
    rows = User.query.filter_by(role="student").join(Student).order_by(User.full_name).all()
    if q:
        rows = [u for u in rows if q.lower() in u.full_name.lower()
                or q.lower() in u.student.roll_number.lower()]
    return render_template("admin/students.html", rows=rows, q=q)

@admin_bp.route("/students/new", methods=["GET", "POST"])
def students_new():
    if request.method == "POST":
        try:
            pw = request.form.get("password") or gen_salt(12)
            email = request.form.get("email", "").strip().lower()
            username = request.form.get("username", "").strip().lower()
            full_name = request.form.get("full_name", "").strip()
            roll_number = request.form.get("roll_number", "").strip()
            
            # Safe integer conversion to prevent crashes
            class_section_id = int(request.form.get("class_section_id", 0))
            semester_id = int(request.form.get("semester_id", 0))
            admission_year = int(request.form.get("admission_year", 2024))

            if not email or not username or not full_name or not roll_number:
                flash("Please fill in all required fields.", "error")
                return render_template("admin/students_new.html",
                                       classes=ClassSection.query.all(), semesters=Semester.query.all())

            # Check if username or email already exists
            if User.query.filter((User.username == username) | (User.email == email)).first():
                flash("Username or Email already exists!", "error")
                return render_template("admin/students_new.html",
                                       classes=ClassSection.query.all(), semesters=Semester.query.all())

            u = User(email=email, username=username, full_name=full_name, role="student", is_active_user=True)
            u.set_password(pw)
            db.session.add(u)
            db.session.flush()

            s = Student(user_id=u.id, roll_number=roll_number,
                        class_section_id=class_section_id,
                        semester_id=semester_id,
                        admission_year=admission_year)
            db.session.add(s)
            db.session.commit()
            
            log_audit(user_id=current_user.id, action="student_created", target_id=u.id)
            flash(f"Student created successfully! Password: {pw}", "success")
            return redirect(url_for("admin.students"))
            
        except Exception as e:
            db.session.rollback()
            # This will show the exact error on the screen instead of a 500 crash
            flash(f"Error creating student: {str(e)}", "error")
            return render_template("admin/students_new.html",
                                   classes=ClassSection.query.all(), semesters=Semester.query.all())
                                   
    return render_template("admin/students_new.html",
                           classes=ClassSection.query.all(), semesters=Semester.query.all())

@admin_bp.route("/students/<int:uid>/toggle", methods=["POST"])
def students_toggle(uid):
    u = User.query.get_or_404(uid)
    u.is_active_user = not u.is_active_user
    db.session.commit()
    flash("Status updated.", "success")
    return redirect(url_for("admin.students"))

@admin_bp.route("/teachers")
def teachers():
    rows = User.query.filter_by(role="teacher").join(Teacher).order_by(User.full_name).all()
    return render_template("admin/teachers.html", rows=rows)

@admin_bp.route("/teachers/new", methods=["GET", "POST"])
def teachers_new():
    if request.method == "POST":
        pw = request.form.get("password") or gen_salt(12)
        u = User(email=request.form["email"].strip().lower(),
                 username=request.form["username"].strip().lower(),
                 full_name=request.form["full_name"].strip(), role="teacher")
        u.set_password(pw); db.session.add(u); db.session.flush()
        t = Teacher(user_id=u.id, employee_id=request.form["employee_id"].strip(),
                    department_id=int(request.form["department_id"]))
        db.session.add(t); db.session.commit()
        flash(f"Teacher created. Password: {pw}", "success")
        return redirect(url_for("admin.teachers"))
    return render_template("admin/teachers_new.html", departments=Department.query.all())

@admin_bp.route("/classes")
def classes():
    return render_template("admin/classes.html", rows=ClassSection.query.all())

@admin_bp.route("/classes/new", methods=["GET", "POST"])
def classes_new():
    if request.method == "POST":
        cs = ClassSection(code=request.form["code"].strip(), name=request.form["name"].strip(),
                          department_id=int(request.form["department_id"]),
                          semester_id=int(request.form["semester_id"]))
        db.session.add(cs); db.session.commit()
        flash("Class created.", "success")
        return redirect(url_for("admin.classes"))
    return render_template("admin/classes_new.html",
                           departments=Department.query.all(), semesters=Semester.query.all())

@admin_bp.route("/subjects")
def subjects():
    return render_template("admin/subjects.html", rows=Subject.query.all())

@admin_bp.route("/subjects/new", methods=["GET", "POST"])
def subjects_new():
    if request.method == "POST":
        s = Subject(code=request.form["code"].strip(), name=request.form["name"].strip(),
                    credits=int(request.form["credits"]),
                    semester_id=int(request.form["semester_id"]),
                    teacher_id=int(request.form.get("teacher_id") or 0) or None)
        db.session.add(s); db.session.commit()
        flash("Subject created.", "success")
        return redirect(url_for("admin.subjects"))
    return render_template("admin/subjects_new.html", semesters=Semester.query.all(),
                           teachers=Teacher.query.join(User).order_by(User.full_name).all())

@admin_bp.route("/enrollments")
def enrollments():
    rows = Enrollment.query.join(Student).join(Subject).join(User, User.id == Student.user_id).all()
    return render_template("admin/enrollments.html", rows=rows)

@admin_bp.route("/enrollments/new", methods=["GET", "POST"])
def enrollments_new():
    if request.method == "POST":
        sid = int(request.form["student_id"]); st = Student.query.get_or_404(sid)
        e = Enrollment(student_id=sid, subject_id=int(request.form["subject_id"]),
                       semester_id=st.semester_id)
        db.session.add(e); db.session.commit()
        flash("Enrolled.", "success")
        return redirect(url_for("admin.enrollments"))
    return render_template("admin/enrollments_new.html",
                           students=Student.query.join(User).order_by(User.full_name).all(),
                           subjects=Subject.query.all())

@admin_bp.route("/timetable")
def timetable():
    rows = TimetableSlot.query.join(ClassSection).join(Subject).join(Teacher) \
        .order_by(ClassSection.code, TimetableSlot.weekday, TimetableSlot.start_time).all()
    return render_template("admin/timetable.html", rows=rows)

@admin_bp.route("/timetable/new", methods=["GET", "POST"])
def timetable_new():
    if request.method == "POST":
        t = TimetableSlot(class_section_id=int(request.form["class_section_id"]),
                          subject_id=int(request.form["subject_id"]),
                          teacher_id=int(request.form["teacher_id"]),
                          weekday=int(request.form["weekday"]),
                          start_time=datetime.strptime(request.form["start_time"], "%H:%M").time(),
                          end_time=datetime.strptime(request.form["end_time"], "%H:%M").time(),
                          room=request.form.get("room", "").strip() or None)
        db.session.add(t); db.session.commit()
        flash("Slot created.", "success")
        return redirect(url_for("admin.timetable"))
    return render_template("admin/timetable_new.html",
                           classes=ClassSection.query.all(), subjects=Subject.query.all(),
                           teachers=Teacher.query.join(User).order_by(User.full_name).all())

@admin_bp.route("/attendance")
def attendance_records():
    rows = AttendanceRecord.query.join(LectureSession).join(Student) \
        .join(User, User.id == Student.user_id) \
        .join(Subject, Subject.id == LectureSession.subject_id) \
        .order_by(LectureSession.lecture_date.desc()).limit(500).all()
    return render_template("admin/attendance_records.html", rows=rows,
                           subjects=Subject.query.all(), classes=ClassSection.query.all())

@admin_bp.route("/audit")
def audit():
    rows = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(200).all()
    return render_template("admin/audit.html", rows=rows)