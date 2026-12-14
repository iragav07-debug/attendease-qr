from datetime import datetime
from models import db

class AttendancePolicy(db.Model):
    __tablename__ = "attendance_policies"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    threshold = db.Column(db.Numeric(4,3), nullable=False)

class LectureSession(db.Model):
    __tablename__ = "lecture_sessions"
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False, index=True)
    class_section_id = db.Column(db.Integer, db.ForeignKey("class_sections.id"), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=False)
    lecture_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time)
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    subject = db.relationship("Subject")
    class_section = db.relationship("ClassSection")
    teacher = db.relationship("Teacher")
    qr_challenges = db.relationship("QRChallenge", backref="session", cascade="all, delete-orphan")
    attendance_records = db.relationship("AttendanceRecord", backref="session", cascade="all, delete-orphan")

class QRChallenge(db.Model):
    __tablename__ = "qr_challenges"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("lecture_sessions.id"), nullable=False, index=True)
    token = db.Column(db.String(256), nullable=False, unique=True, index=True)
    signature = db.Column(db.String(256), nullable=False)
    issued_at = db.Column(db.DateTime, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    is_revoked = db.Column(db.Boolean, default=False)

class AttendanceRecord(db.Model):
    __tablename__ = "attendance_records"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    session_id = db.Column(db.Integer, db.ForeignKey("lecture_sessions.id"), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False)
    recorded_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    source = db.Column(db.String(30), nullable=False, default="qr_scan")
    qr_challenge_id = db.Column(db.Integer, db.ForeignKey("qr_challenges.id"), nullable=True)
    __table_args__ = (db.UniqueConstraint("student_id","session_id",name="uq_att"),)

class AttendanceCorrection(db.Model):
    __tablename__ = "attendance_corrections"
    id = db.Column(db.Integer, primary_key=True)
    attendance_record_id = db.Column(db.Integer, db.ForeignKey("attendance_records.id"), nullable=False)
    corrected_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    previous_status = db.Column(db.String(20), nullable=False)
    new_status = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
