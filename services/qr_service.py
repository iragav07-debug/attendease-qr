import hashlib
import hmac
import secrets
import base64
from io import BytesIO
from datetime import datetime, timedelta

import qrcode
from flask import current_app
from models import db
from models.attendance import QRChallenge, LectureSession

def _sign(payload):
    secret = current_app.config["QR_SIGNING_SECRET"].encode()
    return hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()

def generate_challenge(session):
    now = datetime.utcnow()
    expires = now + timedelta(seconds=current_app.config["QR_ROTATION_SECONDS"])
    
    QRChallenge.query.filter_by(session_id=session.id, is_revoked=False).update({"is_revoked": True})
    
    nonce = secrets.token_urlsafe(16)
    payload = f"{session.id}:{int(expires.timestamp())}:{nonce}"
    sig = _sign(payload)
    token = f"{payload}:{sig}"
    
    c = QRChallenge(
        session_id=session.id, 
        token=token, 
        signature=sig,
        issued_at=now, 
        expires_at=expires
    )
    db.session.add(c)
    db.session.commit()
    return c

def verify_challenge(token):
    if not token or not isinstance(token, str):
        return False, "empty_token", None
        
    parts = token.split(":")
    if len(parts) != 4:
        return False, "malformed_token", None
        
    try:
        sid, ets, nonce, sig = int(parts[0]), int(parts[1]), parts[2], parts[3]
    except Exception:
        return False, "malformed_token", None
        
    if not hmac.compare_digest(sig, _sign(f"{sid}:{ets}:{nonce}")):
        return False, "invalid_signature", None
        
    c = QRChallenge.query.filter_by(token=token).first()
    if not c: 
        return False, "unknown_challenge", None
    if c.is_revoked: 
        return False, "revoked_challenge", None
        
    if datetime.utcnow() > c.expires_at + timedelta(seconds=current_app.config["QR_CLOCK_TOLERANCE_SECONDS"]):
        return False, "expired_challenge", c
        
    s = LectureSession.query.get(sid)
    if not s or s.status != "active":
        return False, "session_inactive", c
        
    return True, "ok", c

def render_qr_svg(token):
    qr = qrcode.QRCode(
        version=None, 
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=12, 
        border=2
    )
    qr.add_data(token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0A1F44", back_color="#FFFFFF")
    
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
    
    return f'<img src="data:image/png;base64,{img_str}" style="width:100%;height:100%;" />'