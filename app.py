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

    return app


# Create app instance for Gunicorn
app = create_app()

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