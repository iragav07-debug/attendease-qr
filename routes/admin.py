
from datetime import date, datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, current_app
from flask_login import login_required, current_user
from werkzeug.security import gen_salt

from models import db
from models.user import User, Student, Teacher
from models.academic import (Department, ClassSection, Subject, Semester,
                             AcademicYear, Enrollment, TimetableSlot)
from models.attendance import LectureSession, AttendanceRecord

admin_bp = Blueprint("admin", __name__, template_folder="../templates/admin")

@admin_bp.before_request
def _gate():
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if current_user.role != "admin":
        abort(403)

@admin_bp.route("/")
def dashboard():

    # REMOVED AuditLog and analytics_service to prevent dashboard crashes
    today = date.today()
    stats = {
        "students": User.query.filter_by(role="student", is_active_user=True).count(),
        "teachers": User.query.filter_by(role="teacher", is_active_user=True).count(),
        "subjects": Subject.query.count(),
        "sessions_today": LectureSession.query.filter_by(lecture_date=today).count(),
        "records_today": 0, 
        "below_threshold": 0,
    }
    # Inside dashboard()
recent = LectureSession.query.order_by(LectureSession.lecture_date.desc(), LectureSession.start_time.desc()).limit(5).all()
live = LectureSession.query.filter_by(status="active").all()
# Inside dashboard()
recent = LectureSession.query.order_by(LectureSession.lecture_date.desc(), LectureSession.start_time.desc()).limit(5).all()

# --- STUDENTS ---
@admin_bp.route("/students")
def students():
    rows = User.query.filter_by(role="student").join(Student).order_by(User.full_name).all()
    return render_template("admin/students.html", rows=rows)

@admin_bp.route("/students/new", methods=["GET", "POST"])
def students_new():
    if request.method == "POST":
        try:
            pw = request.form.get("password") or gen_salt(12)
            u = User(email=request.form["email"].strip().lower(), username=request.form["username"].strip().lower(),
                     full_name=request.form["full_name"].strip(), role="student", is_active_user=True)
            u.set_password(pw); db.session.add(u); db.session.flush()
            s = Student(user_id=u.id, roll_number=request.form["roll_number"].strip(),
                        class_section_id=int(request.form["class_section_id"]),
                        semester_id=int(request.form["semester_id"]),
                        admission_year=int(request.form["admission_year"]))
            db.session.add(s); db.session.commit()
            flash(f"Student created! Password: {pw}", "success")
            return redirect(url_for("admin.students"))
        except Exception as e:
            db.session.rollback(); flash(f"Error: {str(e)}", "error")
    return render_template("admin/students_new.html", classes=ClassSection.query.all(), semesters=Semester.query.all())

@admin_bp.route("/students/<int:uid>/edit", methods=["GET", "POST"])
def students_edit(uid):
    u = User.query.get_or_404(uid)
    if request.method == "POST":
        try:
            u.email = request.form["email"].strip().lower()
            u.full_name = request.form["full_name"].strip()
            u.student.roll_number = request.form["roll_number"].strip()
            u.student.class_section_id = int(request.form["class_section_id"])
            u.student.semester_id = int(request.form["semester_id"])
            if request.form.get("password"): u.set_password(request.form["password"])
            db.session.commit(); flash("Updated!", "success")
            return redirect(url_for("admin.students"))
        except Exception as e:
            db.session.rollback(); flash(f"Error: {str(e)}", "error")
    return render_template("admin/students_edit.html", user=u, classes=ClassSection.query.all(), semesters=Semester.query.all())

@admin_bp.route("/students/<int:uid>/delete", methods=["POST"])
def students_delete(uid):
    u = User.query.get_or_404(uid)
    db.session.delete(u); db.session.commit()
    flash("Student deleted.", "success")
    return redirect(url_for("admin.students"))

# --- TEACHERS ---
@admin_bp.route("/teachers")
def teachers():
    rows = User.query.filter_by(role="teacher").join(Teacher).order_by(User.full_name).all()
    return render_template("admin/teachers.html", rows=rows)

@admin_bp.route("/teachers/new", methods=["GET", "POST"])
def teachers_new():
    if request.method == "POST":
        try:
            pw = request.form.get("password") or gen_salt(12)
            u = User(email=request.form["email"].strip().lower(), username=request.form["username"].strip().lower(),
                     full_name=request.form["full_name"].strip(), role="teacher")
            u.set_password(pw); db.session.add(u); db.session.flush()
            t = Teacher(user_id=u.id, employee_id=request.form["employee_id"].strip(), department_id=int(request.form["department_id"]))
            db.session.add(t); db.session.commit()
            flash(f"Teacher created! Password: {pw}", "success")
            return redirect(url_for("admin.teachers"))
        except Exception as e:
            db.session.rollback(); flash(f"Error: {str(e)}", "error")
    return render_template("admin/teachers_new.html", departments=Department.query.all())

@admin_bp.route("/teachers/<int:uid>/edit", methods=["GET", "POST"])
def teachers_edit(uid):
    u = User.query.get_or_404(uid)
    if request.method == "POST":
        try:
            u.email = request.form["email"].strip().lower()
            u.full_name = request.form["full_name"].strip()
            u.teacher.employee_id = request.form["employee_id"].strip()
            u.teacher.department_id = int(request.form["department_id"])
            if request.form.get("password"): u.set_password(request.form["password"])
            db.session.commit(); flash("Updated!", "success")
            return redirect(url_for("admin.teachers"))
        except Exception as e:
            db.session.rollback(); flash(f"Error: {str(e)}", "error")
    return render_template("admin/teachers_edit.html", user=u, departments=Department.query.all())

@admin_bp.route("/teachers/<int:uid>/delete", methods=["POST"])
def teachers_delete(uid):
    u = User.query.get_or_404(uid)
    db.session.delete(u); db.session.commit()
    flash("Teacher deleted.", "success")
    return redirect(url_for("admin.teachers"))

# --- CLASSES & SUBJECTS ---
@admin_bp.route("/classes")
def classes(): return render_template("admin/classes.html", rows=ClassSection.query.all())

@admin_bp.route("/classes/new", methods=["GET", "POST"])
def classes_new():
    if request.method == "POST":
        cs = ClassSection(code=request.form["code"].strip(), name=request.form["name"].strip(),
                          department_id=int(request.form["department_id"]), semester_id=int(request.form["semester_id"]))
        db.session.add(cs); db.session.commit(); flash("Class created.", "success")
        return redirect(url_for("admin.classes"))
    return render_template("admin/classes_new.html", departments=Department.query.all(), semesters=Semester.query.all())

@admin_bp.route("/classes/<int:cid>/delete", methods=["POST"])
def classes_delete(cid):
    cs = ClassSection.query.get_or_404(cid)
    db.session.delete(cs); db.session.commit(); flash("Deleted.", "success")
    return redirect(url_for("admin.classes"))

@admin_bp.route("/subjects")
def subjects(): return render_template("admin/subjects.html", rows=Subject.query.all())

@admin_bp.route("/subjects/new", methods=["GET", "POST"])
def subjects_new():
    if request.method == "POST":
        s = Subject(code=request.form["code"].strip(), name=request.form["name"].strip(), credits=int(request.form["credits"]),
                    semester_id=int(request.form["semester_id"]), teacher_id=int(request.form.get("teacher_id") or 0) or None)
        db.session.add(s); db.session.commit(); flash("Subject created.", "success")
        return redirect(url_for("admin.subjects"))
    return render_template("admin/subjects_new.html", semesters=Semester.query.all(), teachers=Teacher.query.join(User).order_by(User.full_name).all())

@admin_bp.route("/subjects/<int:sid>/delete", methods=["POST"])
def subjects_delete(sid):
    s = Subject.query.get_or_404(sid)
    db.session.delete(s); db.session.commit(); flash("Deleted.", "success")
    return redirect(url_for("admin.subjects"))

# --- DEPARTMENTS & SEMESTERS ---
@admin_bp.route("/departments")
def departments(): return render_template("admin/departments.html", rows=Department.query.all())

@admin_bp.route("/departments/new", methods=["GET", "POST"])
def departments_new():
    if request.method == "POST":
        d = Department(code=request.form["code"].strip(), name=request.form["name"].strip())
        db.session.add(d); db.session.commit(); flash("Department added.", "success")
        return redirect(url_for("admin.departments"))
    return render_template("admin/departments_new.html")

@admin_bp.route("/departments/<int:did>/delete", methods=["POST"])
def departments_delete(did):
    d = Department.query.get_or_404(did)
    db.session.delete(d); db.session.commit(); flash("Deleted.", "success")
    return redirect(url_for("admin.departments"))

@admin_bp.route("/semesters")
def semesters(): return render_template("admin/semesters.html", rows=Semester.query.all())

@admin_bp.route("/semesters/new", methods=["GET", "POST"])
def semesters_new():
    if request.method == "POST":
        ay = AcademicYear.query.first()
        if not ay:
            ay = AcademicYear(label="2026-27", start_date=date(2026,8,1), end_date=date(2027,5,31), is_current=True)
            db.session.add(ay); db.session.flush()
        s = Semester(academic_year_id=ay.id, number=int(request.form["number"]),
                     start_date=date(2026,8,1), end_date=date(2027,1,31), is_current=True)
        db.session.add(s); db.session.commit(); flash("Semester added.", "success")
        return redirect(url_for("admin.semesters"))
    return render_template("admin/semesters_new.html")

@admin_bp.route("/semesters/<int:sid>/delete", methods=["POST"])
def semesters_delete(sid):
    s = Semester.query.get_or_404(sid)
    db.session.delete(s); db.session.commit(); flash("Deleted.", "success")
    return redirect(url_for("admin.semesters"))

# --- ENROLLMENTS ---
@admin_bp.route("/enrollments")
def enrollments():
    rows = Enrollment.query.all()
    return render_template("admin/enrollments.html", rows=rows)

@admin_bp.route("/enrollments/new", methods=["GET", "POST"])
def enrollments_new():
    if request.method == "POST":
        try:
            sid = int(request.form.get("student_id", 0))
            subid = int(request.form.get("subject_id", 0))
            if not sid or not subid:
                flash("Please select a student and subject.", "error")
            else:
                st = Student.query.get_or_404(sid)
                existing = Enrollment.query.filter_by(student_id=sid, subject_id=subid).first()
                if existing:
                    flash("Student is already enrolled in this subject.", "warning")
                else:
                    e = Enrollment(student_id=sid, subject_id=subid, semester_id=st.semester_id)
                    db.session.add(e); db.session.commit()
                    flash("Enrolled successfully.", "success")
        except Exception as ex:
            db.session.rollback()
            flash(f"Error: {str(ex)}", "error")
        return redirect(url_for("admin.enrollments"))
    return render_template("admin/enrollments_new.html",
                           students=Student.query.join(User).order_by(User.full_name).all(),
                           subjects=Subject.query.all())

@admin_bp.route("/enrollments/<int:eid>/delete", methods=["POST"])
def enrollments_delete(eid):
    e = Enrollment.query.get_or_404(eid)
    db.session.delete(e); db.session.commit(); flash("Enrollment removed.", "success")
    return redirect(url_for("admin.enrollments"))

# --- ATTENDANCE (SAFE VERSION) ---
@admin_bp.route("/attendance")
def attendance_records():
    try:
        sessions = LectureSession.query.order_by(LectureSession.lecture_date.desc()).limit(50).all()
        session_data = []
        for s in sessions:
            # CRASH FIX: Skip if class_section is missing
            if not s.class_section: 
                continue
                
            enrolled_students = Student.query.join(Enrollment).filter(
                Enrollment.subject_id == s.subject_id,
                Enrollment.semester_id == s.class_section.semester_id
            ).all()
            
            present = []
            absent = []
            for st in enrolled_students:
                record = AttendanceRecord.query.filter_by(student_id=st.id, session_id=s.id, status="present").first()
                name = st.user.full_name if st.user else "Unknown Student"
                if record: present.append(name)
                else: absent.append(name)
                
            session_data.append({
                "session": s, "present": present, "absent": absent,
                "present_count": len(present), "absent_count": len(absent)
            })
        return render_template("admin/attendance_records.html", session_data=session_data)
    except Exception as e:
        flash(f"Attendance page error: {str(e)}", "error")
        return render_template("admin/attendance_records.html", session_data=[])
@admin_bp.route("/audit")
def audit():
    # Safe fallback if AuditLog table is missing
    try:
        from models.audit import AuditLog
        rows = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(200).all()
        return render_template("admin/audit.html", rows=rows)
    except Exception:
        return render_template("admin/audit.html", rows=[])
    # --- TIMETABLE ---
@admin_bp.route("/timetable")
def timetable():
    try:
        rows = TimetableSlot.query.join(ClassSection).join(Subject).join(Teacher).order_by(ClassSection.code, TimetableSlot.weekday, TimetableSlot.start_time).all()
        return render_template("admin/timetable.html", rows=rows)
    except Exception:
        return render_template("admin/timetable.html", rows=[])

@admin_bp.route("/timetable/new", methods=["GET", "POST"])
def timetable_new():
    if request.method == "POST":
        try:
            t = TimetableSlot(
                class_section_id=int(request.form["class_section_id"]),
                subject_id=int(request.form["subject_id"]),
                teacher_id=int(request.form["teacher_id"]),
                weekday=int(request.form["weekday"]),
                start_time=datetime.strptime(request.form["start_time"], "%H:%M").time(),
                end_time=datetime.strptime(request.form["end_time"], "%H:%M").time(),
                room=request.form.get("room", "").strip() or None
            )
            db.session.add(t); db.session.commit()
            flash("Timetable slot created.", "success")
            return redirect(url_for("admin.timetable"))
        except Exception as e:
            db.session.rollback()
            flash(f"Error: {str(e)}", "error")
    return render_template("admin/timetable_new.html",
                           classes=ClassSection.query.all(),
                           subjects=Subject.query.all(),
                           teachers=Teacher.query.join(User).order_by(User.full_name).all())

@admin_bp.route("/timetable/<int:tid>/delete", methods=["POST"])
def timetable_delete(tid):
    t = TimetableSlot.query.get_or_404(tid)
    db.session.delete(t); db.session.commit()
    flash("Timetable slot deleted.", "success")
    return redirect(url_for("admin.timetable"))