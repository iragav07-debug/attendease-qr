from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from models.user import Student
from services import attendance_service, qr_service

api_bp = Blueprint("api", __name__)

@api_bp.route("/attendance/submit", methods=["POST"])
@login_required
def submit():
    if current_user.role != "student":
        return jsonify({"ok":False,"error":"forbidden"}), 403
    st = Student.query.filter_by(user_id=current_user.id).first()
    if not st: return jsonify({"ok":False,"error":"no_profile"}), 400
    data = request.get_json(silent=True) or {}
    token = (data.get("token") or "").strip()
    ok, reason, rec = attendance_service.record_attendance_from_qr(st, token)
    if not ok: return jsonify({"ok":False,"error":reason}), 400
    return jsonify({"ok":True,"record_id":rec.id,
                    "subject_name":rec.session.subject.name,
                    "class":rec.session.class_section.code,
                    "date":rec.session.lecture_date.isoformat(),
                    "time":rec.recorded_at.strftime("%H:%M"),"status":rec.status})
