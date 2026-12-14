import math
from collections import defaultdict
from datetime import date, timedelta
from flask import current_app
from models import db
from models.academic import Enrollment, Subject, TimetableSlot
from models.attendance import AttendanceRecord, LectureSession

def subject_stats(student_id, subject_id):
    sessions = LectureSession.query.join(Enrollment, Enrollment.subject_id==LectureSession.subject_id)\
        .filter(Enrollment.student_id==student_id, LectureSession.subject_id==subject_id,
                LectureSession.status.in_(["active","ended"])).order_by(LectureSession.lecture_date).all()
    total = len(sessions)
    if not total:
        return {"subject_id":subject_id,"conducted":0,"attended":0,"missed":0,
                "percentage":0.0,"unique_days_attended":0,"monthly":{}}
    sids = [s.id for s in sessions]
    recs = AttendanceRecord.query.filter(AttendanceRecord.student_id==student_id,
                                         AttendanceRecord.session_id.in_(sids)).all()
    attended_ids = {r.session_id for r in recs if r.status=="present"}
    monthly = defaultdict(lambda:{"conducted":0,"attended":0})
    days = set()
    for s in sessions:
        k = s.lecture_date.strftime("%Y-%m")
        monthly[k]["conducted"] += 1
        if s.id in attended_ids:
            monthly[k]["attended"] += 1; days.add(s.lecture_date)
    att = len(attended_ids)
    return {"subject_id":subject_id,"conducted":total,"attended":att,"missed":total-att,
            "percentage":att/total*100.0,"unique_days_attended":len(days),"monthly":dict(monthly)}

def all_subject_stats(sid):
    return [subject_stats(sid, e.subject_id) for e in Enrollment.query.filter_by(student_id=sid).all()]

def overall_stats(sid):
    subs = all_subject_stats(sid)
    tc = sum(s["conducted"] for s in subs); ta = sum(s["attended"] for s in subs)
    return {"conducted":tc,"attended":ta,"missed":tc-ta,
            "percentage":(ta/tc*100.0) if tc else 0.0,"subjects":subs}

def recovery_needed(att, cond, T=None):
    T = T or current_app.config["ATTENDANCE_THRESHOLD"]
    if cond<=0 or att/cond>=T: return 0
    return max(0, math.ceil((T*cond - att)/(1-T) - 1e-9))

def safe_absences(att, cond, T=None):
    T = T or current_app.config["ATTENDANCE_THRESHOLD"]
    if cond<=0 or T<=0: return 0
    return max(0, math.floor(att/T - cond + 1e-9))

def upcoming_lectures(student_id, subject_id, limit=20):
    slots = TimetableSlot.query.join(Enrollment, Enrollment.subject_id==TimetableSlot.subject_id)\
        .filter(Enrollment.student_id==student_id, TimetableSlot.subject_id==subject_id,
                TimetableSlot.is_active.is_(True)).order_by(TimetableSlot.weekday, TimetableSlot.start_time).all()
    if not slots: return []
    today = date.today(); out=[]; cur=today
    while cur<=today+timedelta(days=120) and len(out)<limit:
        iso = cur.isoweekday()
        for s in slots:
            if s.weekday==iso and cur>today:
                out.append({"date":cur.isoformat(),"start":s.start_time.strftime("%H:%M"),
                            "end":s.end_time.strftime("%H:%M"),"room":s.room})
                if len(out)>=limit: break
        cur += timedelta(days=1)
    return out

def monthly_trend(student_id, months=6):
    stats = all_subject_stats(student_id)
    comb = defaultdict(lambda:{"conducted":0,"attended":0})
    for s in stats:
        for m,b in s["monthly"].items():
            comb[m]["conducted"]+=b["conducted"]; comb[m]["attended"]+=b["attended"]
    today = date.today(); keys=[]
    for i in range(months-1,-1,-1):
        y,m = today.year, today.month-i
        while m<=0: m+=12; y-=1
        keys.append(f"{y:04d}-{m:02d}")
    rows=[]
    for k in keys:
        b = comb.get(k,{"conducted":0,"attended":0})
        rows.append({"month":k,"conducted":b["conducted"],"attended":b["attended"],
                     "missed":b["conducted"]-b["attended"],
                     "percentage":round(b["attended"]/b["conducted"]*100.0,2) if b["conducted"] else 0.0})
    return rows
