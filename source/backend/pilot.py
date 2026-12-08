"""Explicit invite-only single-worker HTTPS pilot. Local mode is unchanged."""
import base64
import binascii
import hashlib
import hmac
import os
import re
import secrets
import time
import threading
from collections import defaultdict
from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

COOKIE = "__Host-roadsight-visitor"
lock = threading.RLock()
sessions = {}
owners = {}
limits = {}

def enabled():
    return os.getenv("ROADSIGHT_PILOT") == "1"

def public_access():
    return enabled() and os.getenv("ROADSIGHT_PUBLIC_ACCESS") == "1"

def host():
    return os.getenv("ROADSIGHT_PUBLIC_HOST") or os.getenv("RENDER_EXTERNAL_HOSTNAME", "")

def validate_settings():
    if not enabled():
        return
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.onrender\.com", host()):
        raise RuntimeError("Configure the exact Render HTTPS hostname.")
    invite = os.getenv("ROADSIGHT_INVITE_PASSWORD", "")
    admin = os.getenv("ROADSIGHT_ADMIN_PASSWORD", "")
    if not 16 <= len(admin) <= 128 or (not public_access() and (not 16 <= len(invite) <= 128 or invite == admin)):
        raise RuntimeError("Pilot needs distinct invite and admin passwords (16–128 characters).")
    if os.getenv("ROADSIGHT_REPORT_STORAGE") != "supabase" or not os.getenv("ROADSIGHT_SUPABASE_SECRET_KEY","").startswith("sb_secret_"):
        raise RuntimeError("Pilot requires server-side Supabase configuration.")
    if os.getenv("ROADSIGHT_LOCAL_REPORTS") != "1":
        raise RuntimeError("Reporting must be enabled explicitly.")

def equal(a,b):
    return hmac.compare_digest(hashlib.sha256(a.encode()).digest(),hashlib.sha256(b.encode()).digest())

def authenticated(request):
    try:
        scheme, raw = request.headers.get("authorization", "").split(" ",1)
        if scheme.lower() != "basic" or len(raw)>1024:
            return False
        username, password = base64.b64decode(raw,validate=True).decode().split(":",1)
        return username == "roadsight" and equal(password,os.environ["ROADSIGHT_INVITE_PASSWORD"])
    except (ValueError,UnicodeError,binascii.Error):
        return False

def check_origin(request):
    if request.headers.get("host") != host():
        raise HTTPException(403,"Incorrect pilot hostname.")
    if request.headers.get("sec-fetch-site") not in {None,"same-origin"}:
        raise HTTPException(403,"Use this website directly.")
    if request.method not in {"GET","HEAD"} and request.headers.get("origin") != "https://"+host():
        raise HTTPException(403,"Incorrect request origin.")

def allowance(key, count, seconds, now):
    bucket = limits.get(key)
    if bucket is None or bucket[1] <= now:
        limits[key]=(1,now+seconds)
        return True
    if bucket[0]>=count:
        return False
    limits[key]=(bucket[0]+1,bucket[1])
    return True

def sweep(now):
    for k in [k for k,v in sessions.items() if v<=now]:
        sessions.pop(k,None)
    for k in [k for k,v in owners.items() if v[1]<=now or v[0] not in sessions]:
        owners.pop(k,None)
    for k in [k for k,v in limits.items() if v[1]<=now]:
        limits.pop(k,None)

def register_output(request,name):
    if enabled():
        with lock:
            owners[name]=(request.state.pilot_session,time.monotonic()+3600)

def can_read_output(request,name):
    if not enabled():
        return True
    with lock:
        item=owners.get(name)
        return bool(item and item[0]==request.state.pilot_session and item[1]>time.monotonic())

class PilotAccess(BaseHTTPMiddleware):
    async def dispatch(self,request,call_next):
        if not enabled():
            return await call_next(request)
        path=request.url.path
        if path=="/healthz" and request.method=="GET":
            return await call_next(request)
        if request.headers.get("host")!=host():
            return JSONResponse({"detail":"Incorrect pilot hostname."},status_code=403)
        now=time.monotonic()
        if not public_access() and not authenticated(request):
            # The invite credential is deliberately separate from administrator access.
            return JSONResponse({"detail":"Enter the RoadSight invitation credentials."},status_code=401,
                headers={"WWW-Authenticate":'Basic realm="RoadSight pilot", charset="UTF-8"',"Cache-Control":"no-store"})
        if path.startswith("/api/"):
            try:
                check_origin(request)
            except HTTPException as exc:
                return JSONResponse({"detail":exc.detail},status_code=exc.status_code)
        cookie=request.cookies.get(COOKIE,"")
        new=False
        with lock:
            sweep(now)
            if cookie not in sessions:
                if path=="/" and request.method=="GET":
                    if public_access() and not allowance(("global","new_session"),40,60,now):
                        return JSONResponse({"detail":"Too many new visitors. Try again shortly."},status_code=429,headers={"Retry-After":"60"})
                    if len(sessions)>=128:
                        return JSONResponse({"detail":"Pilot capacity reached."},status_code=503)
                    cookie=secrets.token_urlsafe(32)
                    sessions[cookie]=now+3600
                    new=True
                elif path.startswith("/api/"):
                    return JSONResponse({"detail":"Reload the RoadSight homepage to renew your session."},status_code=401)
            if path.startswith("/api/"):
                kind,per,total,period="read",90,300,60
                if path=="/api/detect/frame":
                    kind,per,total,period="frame",60,120,60
                elif path.startswith("/api/detect/"):
                    kind,per,total,period="upload",4,12,60
                elif path=="/api/reports" and request.method=="POST":
                    kind,per,total,period="report",20,60,3600
                if public_access():
                    if kind=="report":
                        per,total=5,20
                        if not allowance(("global","report_day"),80,86400,now):
                            return JSONResponse({"detail":"Daily pilot report limit reached. Try again tomorrow."},status_code=429,headers={"Retry-After":"86400"})
                    elif kind=="upload":
                        per,total=3,8
                    elif kind=="frame":
                        per,total=40,90
                    if path.startswith("/api/admin/") or (path.startswith("/api/reports") and not (path=="/api/reports" and request.method=="POST")):
                        kind,per,total,period="dashboard",60,180,60
                if not allowance((cookie,kind),per,period,now) or not allowance(("global",kind),total,period,now):
                    return JSONResponse({"detail":"Pilot usage limit reached. Retry later."},status_code=429,
                        headers={"Retry-After":str(period)})
        request.state.pilot_session=cookie
        response=await call_next(request)
        if new:
            response.set_cookie(COOKIE,cookie,max_age=3600,secure=True,httponly=True,samesite="strict",path="/")
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="no-referrer"
        response.headers["Permissions-Policy"]="camera=(self), geolocation=(self), microphone=()"
        return response
