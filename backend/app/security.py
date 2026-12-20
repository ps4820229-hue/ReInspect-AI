import hashlib, hmac, secrets
from datetime import datetime, timezone, timedelta
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select, or_
from .db import get_db, now
from .models import User, Session, Membership
COOKIE='reinspect_session'

def hash_password(password):
    salt=secrets.token_hex(16)
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),310000).hex()
    return f'pbkdf2_sha256$310000${salt}${digest}'

def verify_password(password, encoded):
    try:
        _, rounds, salt, expected=encoded.split('$')
        return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),int(rounds)).hex(),expected)
    except (ValueError,TypeError):
        return False

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()

def find_user(db, token):
    if not token: return None
    session=db.scalar(select(Session).where(Session.token_hash==token_hash(token),Session.expires_at>now()))
    if not session:return None
    user=db.get(User,session.user_id)
    return user if user and user.active else None

def request_token(request):
    auth=request.headers.get('authorization','')
    if auth:return auth[7:] if auth.startswith('Bearer ') else None
    # Applications must supply their own role-scoped bearer token. A cookie set
    # by another tab must never silently sign an application in.
    if request.headers.get('x-reinspect-application'):return None
    cookie=request.cookies.get(COOKIE)
    if cookie and request.method not in ['GET','HEAD','OPTIONS']:
        # Cookie clients need same-origin provenance for state-changing calls.
        # Bearer clients are unaffected and cannot be authenticated by cookies.
        from urllib.parse import urlsplit
        provenance=request.headers.get('origin') or request.headers.get('referer')
        parsed=urlsplit(provenance or '')
        origin=parsed.scheme+'://'+parsed.netloc
        if not provenance or origin!=str(request.base_url).rstrip('/'):
            raise HTTPException(403,'Use a bearer token or a same-origin cookie request')
    return cookie

def current_user(request:Request,db=Depends(get_db)):
    user=find_user(db,request_token(request))
    if not user:raise HTTPException(401,'Sign in required')
    application=request.headers.get('x-reinspect-application')
    if application and application!=user.role:raise HTTPException(403,'Use a '+application+' account for this application')
    pending_paths={'/api/v1/auth/me','/api/v1/auth/logout','/api/v1/auth/preferences','/api/v1/resident/onboarding','/api/v1/resident/profile','/api/v1/resident/password','/api/v1/worker/onboarding','/api/v1/worker/profile','/api/v1/worker/password'}
    if user.role in ['resident','worker'] and not properties(db,user) and request.url.path not in pending_paths:
        raise HTTPException(403,'An active, approved property membership is required')
    return user

def manager(user=Depends(current_user)):
    if user.role!='manager':raise HTTPException(403,'Manager permission required')
    return user

def admin(user=Depends(current_user)):
    if user.role!='admin':raise HTTPException(403,'Administrator permission required')
    return user

def resident(user=Depends(current_user)):
    if user.role!='resident':raise HTTPException(403,'Resident permission required')
    return user

def worker(user=Depends(current_user)):
    if user.role!='worker':raise HTTPException(403,'Worker permission required')
    return user

def integrator(user=Depends(current_user)):
    if user.role!='integration':raise HTTPException(403,'Integration account required')
    return user

def membership_access(m,role):
    if m.state!='active' or (m.expires_at and m.expires_at<=now()):return False
    if role not in ['resident','worker']:return True
    if m.access_policy=='legacy_existing':return True
    return bool(m.contact_verified_at and m.approved_at and m.approved_by)

def membership_state(m,role):
    if m.state=='active':
        if m.expires_at and m.expires_at<=now():return 'expired'
        if role in ['resident','worker'] and m.access_policy!='legacy_existing':
            if not m.contact_verified_at:return 'pending_contact'
            if not m.approved_at or not m.approved_by:return 'pending_approval'
    return m.state

def properties(db,user):
    return [m.property_id for m in db.scalars(select(Membership).where(Membership.user_id==user.id,Membership.state=='active')) if membership_access(m,user.role)]

def scope(db,user,property_id):
    if property_id not in properties(db,user):raise HTTPException(404,'Record not found')

def record(db,model,id,user):
    obj=db.get(model,id)
    if not obj:raise HTTPException(404,'Record not found')
    scope(db,user,obj.property_id)
    return obj
