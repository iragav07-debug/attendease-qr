from datetime import date, time, timedelta, datetime
import random
from app import create_app
from models import db
from models.user import User, Student, Teacher
from models.academic import (Department, AcademicYear, Semester, ClassSection,
                             Subject, Enrollment, TimetableSlot)
from models.attendance import LectureSession, AttendanceRecord

def seed():
    app = create_app()
    with app.app_context():
        db.create_all()
        if User.query.filter_by(role="admin").count() > 0:
            print("⚠️  Admin already exists — skipping.")
            return

        admin = User(email="admin@college.edu", username="admin",
                     full_name="System Admin", role="admin")
        admin.set_password("admin12345678")
        db.session.add(admin)

        dept = Department(code="CSE", name="Computer Science & Engineering")
        db.session.add(dept)
        db.session.flush()

        ay = AcademicYear(label="2026-27", start_date=date(2026,8,1),
                          end_date=date(2027,5,31), is_current=True)
        db.session.add(ay)
        db.session.flush()
        
        sem = Semester(academic_year_id=ay.id, number=5,
                       start_date=date(2026,8,1), end_date=date(2027,1,31), is_current=True)
        db.session.add(sem)
        db.session.flush()

        cs = ClassSection(code="CSE-5A", name="CSE 5th Sem A",
                          department_id=dept.id, semester_id=sem.id)
        db.session.add(cs)
        db.session.flush()

        t1u = User(email="sharma@college.edu", username="sharma",
                   full_name="Prof. Sharma", role="teacher")
        t1u.set_password("teacher12345")
        db.session.add(t1u)
        db.session.flush()
        
        t1 = Teacher(user_id=t1u.id, employee_id="EMP001", department_id=dept.id)
        db.session.add(t1)

        t2u = User(email="gupta@college.edu", username="gupta",
                   full_name="Prof. Gupta", role="teacher")
        t2u.set_password("teacher12345")
        db.session.add(t2u)
        db.session.flush()
        
        t2 = Teacher(user_id=t2u.id, employee_id="EMP002", department_id=dept.id)
        db.session.add(t2)
        db.session.flush()

        s1 = Subject(code="CS301", name="Data Structures", credits=4, semester_id=sem.id, teacher_id=t1.id)
        s2 = Subject(code="CS302", name="Operating Systems", credits=4, semester_id=sem.id, teacher_id=t1.id)
        s3 = Subject(code="CS303", name="Database Systems", credits=3, semester_id=sem.id, teacher_id=t2.id)
        db.session.add_all([s1,s2,s3])
        db.session.flush()

        students_data = [
            ("Aarav","aarav@college.edu","aarav","2024CSE001",85),
            ("Priya","priya@college.edu","priya","2024CSE002",72),
            ("Rohan","rohan@college.edu","rohan","2024CSE003",95),
            ("Sneha","sneha@college.edu","sneha","2024CSE004",60),
            ("Vikram","vikram@college.edu","vikram","2024CSE005",80),
        ]
        student_objs = []
        for name,email,uname,roll,pct in students_data:
            u = User(email=email, username=uname, full_name=name, role="student")
            u.set_password("student12345")
            db.session.add(u)
            db.session.flush()
            
            s = Student(user_id=u.id, roll_number=roll, class_section_id=cs.id,
                        semester_id=sem.id, admission_year=2024)
            db.session.add(s)
            db.session.flush()
            
            for subj in [s1,s2,s3]:
                db.session.add(Enrollment(student_id=s.id, subject_id=subj.id, semester_id=sem.id))
            student_objs.append((s,pct))

        slots = [
            {"class_section_id": cs.id, "subject_id": s1.id, "teacher_id": t1.id, "weekday": 1, "start_time": time(9,0), "end_time": time(10,0), "room": "Room 101"},
            {"class_section_id": cs.id, "subject_id": s2.id, "teacher_id": t1.id, "weekday": 1, "start_time": time(10,15), "end_time": time(11,15), "room": "Room 101"},
            {"class_section_id": cs.id, "subject_id": s3.id, "teacher_id": t2.id, "weekday": 2, "start_time": time(9,0), "end_time": time(10,0), "room": "Room 102"},
            {"class_section_id": cs.id, "subject_id": s1.id, "teacher_id": t1.id, "weekday": 3, "start_time": time(9,0), "end_time": time(10,0), "room": "Room 101"},
            {"class_section_id": cs.id, "subject_id": s2.id, "teacher_id": t1.id, "weekday": 4, "start_time": time(11,0), "end_time": time(12,0), "room": "Room 101"},
            {"class_section_id": cs.id, "subject_id": s3.id, "teacher_id": t2.id, "weekday": 5, "start_time": time(9,0), "end_time": time(10,0), "room": "Room 102"},
        ]
        for slot_data in slots:
            db.session.add(TimetableSlot(**slot_data))

        today = date.today()
        for days_ago in range(20,0,-1):
            d = today - timedelta(days=days_ago)
            if d.weekday() >= 5:
                continue
            subj = [s1,s2,s3][days_ago % 3]
            teacher = t1 if subj.teacher_id==t1.id else t2
            session = LectureSession(subject_id=subj.id, class_section_id=cs.id,
                                     teacher_id=teacher.id, lecture_date=d,
                                     start_time=time(9,0), status="ended")
            db.session.add(session)
            db.session.flush()
            
            for student, pct in student_objs:
                random.seed(student.id*1000 + days_ago)
                if random.random()*100 < pct:
                    db.session.add(AttendanceRecord(
                        student_id=student.id, session_id=session.id,
                        status="present", source="qr_scan"))

        db.session.commit()
        print("\n✅ Seed complete! Login credentials:")
        print("   Admin:    username=admin     password=admin12345678")
        print("   Teacher:  username=sharma    password=teacher12345")
        print("   Teacher:  username=gupta     password=teacher12345")
        print("   Student:  username=aarav     password=student12345")
        print("   Student:  username=priya     password=student12345")
        print("   Student:  username=rohan     password=student12345")
        print("   Student:  username=sneha     password=student12345")
        print("   Student:  username=vikram    password=student12345")
        print("\nOpen http://localhost:5000 in your browser.\n")

if __name__ == "__main__":
    seed()