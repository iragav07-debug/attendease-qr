from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from models.user import User
from routes import limiter
from services.audit_service import log_audit

auth_bp = Blueprint("auth", __name__, template_folder="../templates/auth")

@auth_bp.route("/login", methods=["GET","POST"])
@limiter.limit("10/minute")
def login():
    if current_user.is_authenticated: return redirect(url_for("index"))
    if request.method == "POST":
        ident = (request.form.get("identity") or "").strip()
        pw = request.form.get("password") or ""
        u = User.query.filter((User.email==ident)|(User.username==ident)).first()
        if u and u.is_active and u.check_password(pw):
            login_user(u); log_audit(user_id=u.id, action="login")
            return redirect(url_for("index"))
        flash("Invalid credentials.", "error")
    return render_template("auth/login.html")

@auth_bp.route("/logout")
@login_required
def logout():
    log_audit(user_id=current_user.id, action="logout")
    logout_user(); return redirect(url_for("auth.login"))
