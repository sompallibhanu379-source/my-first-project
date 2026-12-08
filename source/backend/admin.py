"""Single-owner dashboard authentication for localhost staging only."""
import hashlib
import hmac
import os
import secrets
import threading
import time
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError
from . import pilot

router = APIRouter()
COOKIE = "roadsight_admin"
SESSION_SECONDS = 3600
_lock = threading.Lock()
_sessions = {}
_failures = []
_ALLOWED = {"127.0.0.1:8000", "localhost:8000"}

def require_local(request: Request, write=False):
    if pilot.enabled():
        pilot.check_origin(request)
        if request.headers.get('x-roadsight-local') != '1':
            raise HTTPException(403,'Use the dashboard.')
        return
    if not request.client or request.client.host not in {"127.0.0.1", "::1"} or request.headers.get("host") not in _ALLOWED:
        raise HTTPException(403, "Local dashboard only.")
    if request.headers.get("x-roadsight-local") != "1" or request.headers.get("sec-fetch-site") not in {None, "same-origin"}:
        raise HTTPException(403, "Use the local dashboard.")
    if write and request.headers.get("origin") not in {"http://" + host for host in _ALLOWED}:
        raise HTTPException(403, "Use the local dashboard.")

def configured():
    return len(os.getenv("ROADSIGHT_ADMIN_PASSWORD", "")) >= 12

def require_admin(request: Request):
    if not configured():
        raise HTTPException(503, "Set a local administrator password of at least 12 characters before starting RoadSight.")
    token = request.cookies.get(COOKIE, "")
    now = time.monotonic()
    with _lock:
        if not token or _sessions.get(token, 0) <= now:
            _sessions.pop(token, None)
            raise HTTPException(401, "Administrator login required.")

class Credentials(BaseModel):
    password: str = Field(min_length=1, max_length=256)

def result(body):
    return JSONResponse(body, headers={"Cache-Control":"no-store"})

@router.post("/api/admin/login")
async def login(request: Request):
    require_local(request, write=True)
    if not configured():
        raise HTTPException(503, "Administrator password is not configured.")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "JSON required.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 2048:
            raise HTTPException(413, "Login request too large.")
        body.extend(chunk)
    try:
        data = Credentials.model_validate_json(bytes(body))
    except ValidationError:
        raise HTTPException(400, "Invalid login request.")
    now = time.monotonic()
    expected = os.environ["ROADSIGHT_ADMIN_PASSWORD"]
    with _lock:
        _failures[:] = [t for t in _failures if now-t < 300]
        if len(_failures) >= 5:
            raise HTTPException(429, "Too many login attempts. Try again in five minutes.")
        if not hmac.compare_digest(hashlib.sha256(data.password.encode()).digest(), hashlib.sha256(expected.encode()).digest()):
            _failures.append(now)
            raise HTTPException(401, "Incorrect administrator password.")
        _failures.clear()
        for token in list(_sessions):
            if _sessions[token] <= now:
                del _sessions[token]
        _sessions.pop(request.cookies.get(COOKIE, ""), None)
        if len(_sessions) >= 16:
            _sessions.pop(min(_sessions, key=_sessions.get))
        token = secrets.token_urlsafe(32)
        _sessions[token] = now + SESSION_SECONDS
    response = result({"authenticated":True})
    # HTTP localhost only. HTTPS production requires Secure cookies and different access controls.
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, secure=pilot.enabled(), samesite="strict", path="/api")
    return response

@router.post("/api/admin/logout")
def logout(request: Request):
    require_local(request, write=True)
    with _lock:
        _sessions.pop(request.cookies.get(COOKIE, ""), None)
    response = result({"authenticated":False})
    response.delete_cookie(COOKIE, path="/api", httponly=True, secure=pilot.enabled(), samesite="strict")
    return response
