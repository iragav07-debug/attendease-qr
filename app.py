import os

from flask import Flask, app,render_template, redirect, url_for
from flask_login import current_user, LoginManager
from flask_wtf.csrf import CSRFProtect
from config import Config
from models import db
from models.user import User
from models.academic import Department, AcademicYear, Semester, ClassSection
from datetime import date

login_manager = LoginManager()
csrf = CSRFProtect()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(uid):
        return User.query.get(int(uid))

    from routes import register_blueprints
    from routes.errors import register_error_handlers
    register_blueprints(app)
    register_error_handlers(app)

    @app.context_processor
    def inject_globals():
        return {
            "current_user": current_user,
                "threshold_pct": int(app.config["ATTENDANCE_THRESHOLD"]*100),
                "app_name": "AttendEase"
                }
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        return response
    
    @app.route("/")
    def index():
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        role = current_user.role
        if role == "admin": return redirect(url_for("admin.dashboard"))
        if role == "teacher": return redirect(url_for("teacher.dashboard"))
        if role == "student": return redirect(url_for("student.dashboard"))
        return redirect(url_for("auth.login"))

    # ---- AUTO-SEED ON BOOT (fixes empty dropdowns) ----
    from models.user import Student, Teacher
    from models.academic import (Department, AcademicYear, Semester,
                                 ClassSection, Subject, Enrollment, TimetableSlot)
    from datetime import date, time, timedelta
    import random
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            a = User(email="admin@college.edu", username="admin",
                     full_name="System Admin", role="admin", is_active_user=True)
            a.set_password("admin12345678"); db.session.add(a)
            dept = Department(code="CSE", name="Computer Science & Engineering")
            db.session.add(dept); db.session.flush()
            ay = AcademicYear(label="2026-27", start_date=date(2026,8,1),
                              end_date=date(2027,5,31), is_current=True)
            db.session.add(ay); db.session.flush()
            sem = Semester(academic_year_id=ay.id, number=5,
                           start_date=date(2026,8,1), end_date=date(2027,1,31), is_current=True)
            db.session.add(sem); db.session.flush()
            cs = ClassSection(code="CSE-5A", name="CSE 5th Sem A",
                              department_id=dept.id, semester_id=sem.id)
            db.session.add(cs); db.session.flush()
            t1u = User(email="sharma@college.edu", username="sharma",
                       full_name="Prof. Sharma", role="teacher")
            t1u.set_password("teacher12345"); db.session.add(t1u); db.session.flush()
            t1 = Teacher(user_id=t1u.id, employee_id="EMP001", department_id=dept.id)
            db.session.add(t1)
            t2u = User(email="gupta@college.edu", username="gupta",
                       full_name="Prof. Gupta", role="teacher")
            t2u.set_password("teacher12345"); db.session.add(t2u); db.session.flush()
            t2 = Teacher(user_id=t2u.id, employee_id="EMP002", department_id=dept.id)
            db.session.add(t2); db.session.flush()
            s1 = Subject(code="CS301", name="Data Structures", credits=4,
                         semester_id=sem.id, teacher_id=t1.id)
            s2 = Subject(code="CS302", name="Operating Systems", credits=4,
                         semester_id=sem.id, teacher_id=t1.id)
            s3 = Subject(code="CS303", name="Database Systems", credits=3,
                         semester_id=sem.id, teacher_id=t2.id)
            db.session.add_all([s1, s2, s3]); db.session.flush()
            for nm, un, roll in [("Aarav","aarav","2024CSE001"),("Priya","priya","2024CSE002"),
                                 ("Rohan","rohan","2024CSE003"),("Sneha","sneha","2024CSE004"),
                                 ("Vikram","vikram","2024CSE005")]:
                u = User(email=f"{un}@college.edu", username=un, full_name=nm, role="student")
                u.set_password("student12345"); db.session.add(u); db.session.flush()
                st = Student(user_id=u.id, roll_number=roll, class_section_id=cs.id,
                             semester_id=sem.id, admission_year=2024)
                db.session.add(st); db.session.flush()
                for sb in [s1, s2, s3]:
                    db.session.add(Enrollment(student_id=st.id, subject_id=sb.id, semester_id=sem.id))
            db.session.commit()
            print("✅ AUTO-SEED DONE: dropdowns now populated")
    # ---------------------------------------------------

    return app



# Create app instance for Gunicorn
app = create_app()
import os
from datetime import date, time, timedelta
import random

app = create_app()

def auto_seed():
    from models import db
    from models.user import User, Student, Teacher
    from models.academic import (Department, AcademicYear, Semester,
                                 ClassSection, Subject, Enrollment, TimetableSlot)
    from models.attendance import LectureSession, AttendanceRecord
    with app.app_context():
        db.create_all()
        if User.query.filter_by(username='admin').first():
            return  # already seeded
        admin = User(email="admin@college.edu", username="admin",
                     full_name="System Admin", role="admin", is_active_user=True)
        admin.set_password("admin12345678"); db.session.add(admin)

        dept = Department(code="CSE", name="Computer Science & Engineering")
        db.session.add(dept); db.session.flush()
        ay = AcademicYear(label="2026-27", start_date=date(2026,8,1),
                          end_date=date(2027,5,31), is_current=True)
        db.session.add(ay); db.session.flush()
        sem = Semester(academic_year_id=ay.id, number=5,
                       start_date=date(2026,8,1), end_date=date(2027,1,31), is_current=True)
        db.session.add(sem); db.session.flush()
        cs = ClassSection(code="CSE-5A", name="CSE 5th Sem A",
                          department_id=dept.id, semester_id=sem.id)
        db.session.add(cs); db.session.flush()

        t1u = User(email="sharma@college.edu", username="sharma",
                   full_name="Prof. Sharma", role="teacher")
        t1u.set_password("teacher12345"); db.session.add(t1u); db.session.flush()
        t1 = Teacher(user_id=t1u.id, employee_id="EMP001", department_id=dept.id)
        db.session.add(t1)
        t2u = User(email="gupta@college.edu", username="gupta",
                   full_name="Prof. Gupta", role="teacher")
        t2u.set_password("teacher12345"); db.session.add(t2u); db.session.flush()
        t2 = Teacher(user_id=t2u.id, employee_id="EMP002", department_id=dept.id)
        db.session.add(t2); db.session.flush()

        s1 = Subject(code="CS301", name="Data Structures", credits=4, semester_id=sem.id, teacher_id=t1.id)
        s2 = Subject(code="CS302", name="Operating Systems", credits=4, semester_id=sem.id, teacher_id=t1.id)
        s3 = Subject(code="CS303", name="Database Systems", credits=3, semester_id=sem.id, teacher_id=t2.id)
        db.session.add_all([s1, s2, s3]); db.session.flush()

        students = [("Aarav","aarav","2024CSE001",85),("Priya","priya","2024CSE002",72),
                    ("Rohan","rohan","2024CSE003",95),("Sneha","sneha","2024CSE004",60),
                    ("Vikram","vikram","2024CSE005",80)]
        sobjs = []
        for name,un,roll,pct in students:
            u = User(email=f"{un}@college.edu", username=un, full_name=name, role="student")
            u.set_password("student12345"); db.session.add(u); db.session.flush()
            st = Student(user_id=u.id, roll_number=roll, class_section_id=cs.id,
                         semester_id=sem.id, admission_year=2024)
            db.session.add(st); db.session.flush()
            for subj in [s1,s2,s3]:
                db.session.add(Enrollment(student_id=st.id, subject_id=subj.id, semester_id=sem.id))
            sobjs.append((st,pct))

        for args in [(cs.id,s1.id,t1.id,1,time(9,0),time(10,0),"Room 101"),
                     (cs.id,s2.id,t1.id,1,time(10,15),time(11,15),"Room 101"),
                     (cs.id,s3.id,t2.id,2,time(9,0),time(10,0),"Room 102"),
                     (cs.id,s1.id,t1.id,3,time(9,0),time(10,0),"Room 101"),
                     (cs.id,s2.id,t1.id,4,time(11,0),time(12,0),"Room 101"),
                     (cs.id,s3.id,t2.id,5,time(9,0),time(10,0),"Room 102")]:
            db.session.add(TimetableSlot(class_section_id=args[0],subject_id=args[1],teacher_id=args[2],
                                         weekday=args[3],start_time=args[4],end_time=args[5],room=args[6]))

        today = date.today()
        for da in range(20,0,-1):
            d = today - timedelta(days=da)
            if d.weekday() >= 5: continue
            subj = [s1,s2,s3][da % 3]
            teacher = t1 if subj.teacher_id==t1.id else t2
            sess = LectureSession(subject_id=subj.id, class_section_id=cs.id, teacher_id=teacher.id,
                                  lecture_date=d, start_time=time(9,0), status="ended")
            db.session.add(sess); db.session.flush()
            for st,pct in sobjs:
                random.seed(st.id*1000+da)
                if random.random()*100 < pct:
                    db.session.add(AttendanceRecord(student_id=st.id, session_id=sess.id,
                                                    status="present", source="qr_scan"))
        db.session.commit()

try:
    auto_seed()
except Exception as e:
    print("SEED ERROR:", e)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)),
            debug=os.getenv("FLASK_DEBUG","0")=="1")

# --- SELF-HEALING STARTUP SEQUENCE ---
with app.app_context():
    # 1. Create all database tables automatically
    db.create_all()
    
    # 2. Automatically create the Admin account if it doesn't exist
    if not User.query.filter_by(username='Ragav').first():
        admin = User(
            email="admin@college.edu", 
            username="Ragav",
            full_name="System Admin", 
            role="admin"
        )
        admin.set_password("admin12345678")
        db.session.add(admin)
        db.session.commit()
        print("✅ Auto-created default admin user successfully!")

# --- BULLETPROOF MAGIC SETUP ROUTE ---
@app.route('/setup-database')
def setup_database():
    with app.app_context():
        db.create_all()
        
        # 1. Create Admin User
        if not User.query.filter_by(username='admin').first():
            admin = User(email="admin@college.edu", username="admin", full_name="System Admin", role="admin", is_active_user=True)
            admin.set_password("admin12345678")
            db.session.add(admin)
            db.session.commit()
            
        # 2. Force Create Department
        dept = Department.query.first()
        if not dept:
            dept = Department(code="CSE", name="Computer Science & Engineering")
            db.session.add(dept)
            db.session.commit()
            
        # 3. Force Create Year and Semester
        sem = Semester.query.first()
        if not sem:
            ay = AcademicYear.query.first()
            if not ay:
                ay = AcademicYear(label="2026-27", start_date=date(2026,8,1), end_date=date(2027,5,31), is_current=True)
                db.session.add(ay)
                db.session.flush()
            
            sem = Semester(academic_year_id=ay.id, number=5, start_date=date(2026,8,1), end_date=date(2027,1,31), is_current=True)
            db.session.add(sem)
            db.session.commit()

        # 4. Force Create Class Section
        if not ClassSection.query.first():
            cs = ClassSection(code="CSE-5A", name="CSE 5th Sem A", department_id=dept.id, semester_id=sem.id)
            db.session.add(cs)
            db.session.commit()

        # Show proof that it worked
        dept_count = Department.query.count()
        sem_count = Semester.query.count()
        
        return f"""
        <h1 style='color:green; text-align:center; margin-top:50px; font-family: sans-serif;'>
            ✅ SUCCESS! Database is fully loaded.<br>
            Departments: {dept_count} | Semesters: {sem_count}<br><br>
            <a href='/admin/' style='padding: 10px 20px; background: #1E6BFF; color: white; text-decoration: none; border-radius: 5px;'>Go to Admin Dashboard</a>
        </h1>
        """
# -------------------------------------