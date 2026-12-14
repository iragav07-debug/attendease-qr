import os
import logging
from datetime import date, time, timedelta
import random

from flask import Flask, render_template, redirect, url_for
from flask_login import current_user, LoginManager
from flask_wtf.csrf import CSRFProtect

from config import Config
from models import db
from models.user import User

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
    def load_user(user_id):
        return User.query.get(int(user_id))

    from routes import register_blueprints
    from routes.errors import register_error_handlers
    register_blueprints(app)
    register_error_handlers(app)

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    @app.context_processor
    def inject_globals():
        return {
            "current_user": current_user,
            "threshold_pct": int(app.config["ATTENDANCE_THRESHOLD"] * 100),
            "app_name": "AttendEase",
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
        if role == "admin":
            return redirect(url_for("admin.dashboard"))
        if role == "teacher":
            return redirect(url_for("teacher.dashboard"))
        if role == "student":
            return redirect(url_for("student.dashboard"))
        return redirect(url_for("auth.login"))

    # ---- AUTO-SEED ON BOOT (Fixes empty dropdowns) ----
    from models.user import Student, Teacher
    from models.academic import (Department, AcademicYear, Semester,
                                 ClassSection, Subject, Enrollment, TimetableSlot)
    
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            print("🌱 Database empty. Seeding default data...")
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

# Create the app instance for Gunicorn
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), 
            debug=os.getenv("FLASK_DEBUG", "0") == "1")