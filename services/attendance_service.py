from datetime import datetime
from flask import request
from sqlalchemy.exc import IntegrityError
from models import db
from models.attendance import AttendanceRecord, LectureSession, QRChallenge, AttendanceCorrection
from models.academic import Enrollment
from services.qr_service import verify_challenge
from services.audit_service import log_audit

def record_attendance_from_qr(student, token):
    ok, reason, ch = verify_challenge(token)
    if not ok:
        log_audit(user_id=student.user_id, action="qr_rejected", details={"reason": reason})
        return False, reason, None
    session = LectureSession.query.get(ch.session_id)
    if not session: return False, "session_missing", None
    if not Enrollment.query.filter_by(student_id=student.id, subject_id=session.subject_id).first():
        log_audit(user_id=student.user_id, action="qr_unenrolled", target_id=session.id)
        return False, "unenrolled", None
    if AttendanceRecord.query.filter_by(student_id=student.id, session_id=session.id).first():
        return False, "duplicate", None
    rec = AttendanceRecord(student_id=student.id, session_id=session.id, status="present",
                           source="qr_scan", qr_challenge_id=ch.id,
                           ip_address=(request.remote_addr or "")[:64])
    db.session.add(rec)
    try: db.session.commit()
    except IntegrityError:
        db.session.rollback(); return False, "duplicate", None
    log_audit(user_id=student.user_id, action="attendance_marked", target_id=session.id)
    return True, "ok", rec

def end_session(session):
    session.status = "ended"
    session.end_time = datetime.utcnow().time()
    QRChallenge.query.filter_by(session_id=session.id, is_revoked=False).update({"is_revoked": True})
    db.session.commit()
