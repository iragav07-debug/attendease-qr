from flask import request
from models import db
from models.audit import AuditLog

def log_audit(*, user_id=None, action, target_type=None, target_id=None, details=None):
    e = AuditLog(user_id=user_id, action=action, target_type=target_type,
                 target_id=target_id, details=details or {},
                 ip_address=(request.remote_addr or "")[:64] if request else None)
    db.session.add(e)
    try: db.session.commit()
    except Exception: db.session.rollback(); raise
