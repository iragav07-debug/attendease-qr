import os
from dotenv import load_dotenv
load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///attendease.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    SESSION_COOKIE_SAMESITE = "Lax"
    QR_SIGNING_SECRET = os.getenv("QR_SIGNING_SECRET", "dev-qr-secret")
    QR_ROTATION_SECONDS = int(os.getenv("QR_ROTATION_SECONDS", "30"))
    QR_CLOCK_TOLERANCE_SECONDS = int(os.getenv("QR_CLOCK_TOLERANCE_SECONDS", "10"))
    ATTENDANCE_THRESHOLD = float(os.getenv("ATTENDANCE_THRESHOLD", "0.80"))
    RATELIMIT_STORAGE_URI = "memory://"
    RATELIMIT_DEFAULT = "200/hour"
