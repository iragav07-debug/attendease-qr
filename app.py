import os

from flask import Flask, app,render_template, redirect, url_for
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
# -------------------------------------

# --- MAGIC SETUP ROUTE ---
@app.route('/setup-database')
def setup_database():
    with app.app_context():
        db.create_all()
        # Check if admin exists, if not, create it
        if not User.query.filter_by(username='Ragav').first():
            admin = User(
                email="admin@college.edu", 
                username="admin",
                full_name="System Admin", 
                role="admin",
                is_active_user=True
            )
            admin.set_password("admin12345678")
            db.session.add(admin)
            db.session.commit()
            return "<h1 style='color:green; text-align:center; margin-top:50px;'>✅ SUCCESS! Admin user created. <br><a href='/login'>Click here to Login</a></h1>"
        return "<h1 style='color:orange; text-align:center; margin-top:50px;'>⚠️ Admin already exists. <br><a href='/login'>Click here to Login</a></h1>"
# -------------------------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), 
            debug=os.getenv("FLASK_DEBUG", "0") == "1")