from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy()
from models.user import User, Student, Teacher
from models.academic import (Department, ClassSection, Subject, AcademicYear,
                             Semester, Enrollment, TimetableSlot)
from models.attendance import (LectureSession, QRChallenge, AttendanceRecord,
                               AttendanceCorrection, AttendancePolicy)
from models.audit import AuditLog
