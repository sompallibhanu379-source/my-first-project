"""Short-lived, session-bound proof of a server-produced detection.
Not a CAPTCHA, location proof, identity check, or verification of road damage.
"""
import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from fastapi import HTTPException
from . import pilot

_key=secrets.token_bytes(32)
_lock=threading.Lock()
_used={}
TTL=900

def digest(evidence):
    return hashlib.sha256((evidence or "").encode("ascii")).hexdigest()

def issue(request,source,count,confidence,evidence=None):
    if not pilot.public_access() or count<1:
        return None
    payload={"id":secrets.token_hex(16),"session":request.state.pilot_session,
             "source":source,"count":count,"score":confidence,"evidence":digest(evidence),
             "expiry":time.monotonic()+TTL}
    raw=base64.urlsafe_b64encode(json.dumps(payload,separators=(",",":")).encode()).decode()
    return raw+"."+hmac.new(_key,raw.encode(),hashlib.sha256).hexdigest()

def reserve(request,report):
    if not pilot.public_access():
        return None
    try:
        raw,signature=(report.report_token or "").split(".",1)
        expected=hmac.new(_key,raw.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature,expected):
            raise ValueError()
        p=json.loads(base64.urlsafe_b64decode(raw))
        if (p["expiry"]<=time.monotonic() or p["session"]!=request.state.pilot_session or
            p["source"]!=report.source or p["count"]!=report.detection_count or
            p["score"]!=report.max_confidence or p["evidence"]!=digest(report.evidence_jpeg)):
            raise ValueError()
    except (ValueError,KeyError,TypeError,UnicodeError):
        raise HTTPException(400,"Run a new detection before submitting this report.") from None
    sid=str(report.submission_id)
    with _lock:
        now=time.monotonic()
        for k,v in list(_used.items()):
            if v[1]<=now and not v[2]:
                _used.pop(k,None)
        old=_used.get(p["id"])
        if old and (old[0]!=sid or old[2]):
            raise HTTPException(409,"This detection has already been submitted or is being saved.")
        if len(_used)>=1000 and not old:
            raise HTTPException(429,"Report capacity reached. Retry later.")
        _used[p["id"]]=(sid,p["expiry"],True)
    return p["id"]

def finish(token):
    if token:
        with _lock:
            old=_used.get(token)
            if old:
                # The same submission ID may retry safely; a new ID cannot reuse this result.
                _used[token]=(old[0],old[1],False)
