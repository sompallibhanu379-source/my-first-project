"""Local-only, opt-in report persistence. Never expose this prototype publicly."""
import base64
import binascii
import io
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError
from PIL import Image, UnidentifiedImageError
from . import cloud_reports
from .admin import require_admin
from . import pilot, report_proof

router = APIRouter()
DB_PATH = Path(__file__).resolve().parent.parent / "reports_private" / "reports.sqlite3"

class Report(BaseModel):
    submission_id: uuid.UUID
    report_token: str | None = Field(default=None, max_length=2048)
    source: Literal["image", "video", "live"]
    detection_count: int = Field(ge=1, le=1000000)
    max_confidence: float | None = Field(default=None, ge=0, le=1)
    detected_at: datetime
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    location_source: Literal["device", "manual"]
    accuracy_m: float | None = Field(default=None, ge=0, le=50000000)
    location_captured_at: datetime | None = None
    notes: str = Field(default="", max_length=500)
    consent: Literal[True]
    evidence_jpeg: str | None = Field(default=None, max_length=1400000)

def clean_evidence(report: Report) -> bytes | None:
    if report.source == "video":
        if report.evidence_jpeg is not None:
            raise ValueError("Video reports contain summary only.")
        return None
    if not report.evidence_jpeg:
        raise ValueError("Image evidence is required.")
    try:
        raw = base64.b64decode(report.evidence_jpeg, validate=True)
        if len(raw) > 1024 * 1024:
            raise ValueError("Image evidence exceeds 1 MB.")
        with Image.open(io.BytesIO(raw)) as image:
            if image.format != "JPEG" or max(image.size) > 640 or min(image.size) < 1:
                raise ValueError("Evidence must be a JPEG at most 640 pixels on its longest side.")
            output = io.BytesIO()
            image.convert("RGB").save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (binascii.Error, OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid JPEG evidence.") from exc

def validate_report(report: Report):
    if report.detected_at.tzinfo is None:
        raise ValueError("Detection timestamp must include timezone.")
    if report.location_source == "device":
        if report.accuracy_m is None or report.location_captured_at is None or report.location_captured_at.tzinfo is None:
            raise ValueError("Device location requires accuracy and timestamp.")
    elif report.accuracy_m is not None or report.location_captured_at is not None:
        raise ValueError("Manual location must not claim device accuracy.")
    return clean_evidence(report)

def store_report(report: Report, db_path: Path = DB_PATH) -> str:
    evidence = validate_report(report)
    db_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    report_id = str(report.submission_id)
    created_at = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path, timeout=10) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY, created_at TEXT NOT NULL, detected_at TEXT NOT NULL,
            source TEXT NOT NULL, detection_count INTEGER NOT NULL, max_confidence REAL,
            latitude REAL NOT NULL, longitude REAL NOT NULL, location_source TEXT NOT NULL,
            accuracy_m REAL, location_captured_at TEXT, notes TEXT NOT NULL,
            status TEXT NOT NULL, evidence_jpeg BLOB
        )""")
        db.execute("""INSERT OR IGNORE INTO reports VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (report_id, created_at, report.detected_at.isoformat(), report.source,
             report.detection_count, report.max_confidence, report.latitude, report.longitude,
             report.location_source, report.accuracy_m,
             report.location_captured_at.isoformat() if report.location_captured_at else None,
             report.notes, "pending", evidence))
    os.chmod(db_path, 0o600)
    return report_id

def store_selected(report: Report):
    if cloud_reports.cloud_enabled():
        return cloud_reports.save_report(report, validate_report(report))
    return store_report(report)

@router.post("/api/reports", status_code=201)
async def create_report(request: Request):
    if os.getenv("ROADSIGHT_LOCAL_REPORTS") != "1":
        raise HTTPException(403, "Local reporting is disabled. Start the local server with ROADSIGHT_LOCAL_REPORTS=1.")
    if pilot.enabled():
        pilot.check_origin(request)
    else:
        # Reject remote connections and non-local browser origins; do not use behind a proxy.
        allowed = {"127.0.0.1:8000", "localhost:8000"}
        if not request.client or request.client.host not in {"127.0.0.1", "::1"} or request.headers.get("host") not in allowed:
            raise HTTPException(403, "Local requests only.")
        if request.headers.get("origin") not in {"http://"+host for host in allowed}:
            raise HTTPException(403, "Open the local application to save reports.")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "JSON required.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 1500000:
            raise HTTPException(413, "Report too large.")
        body.extend(chunk)
    try:
        report = Report.model_validate_json(bytes(body))
    except ValidationError:
        raise HTTPException(422, "Invalid report fields or missing consent.")
    from starlette.concurrency import run_in_threadpool
    token = report_proof.reserve(request,report)
    try:
        report_id = await run_in_threadpool(store_selected, report)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except cloud_reports.CloudError as exc:
        raise HTTPException(503, str(exc))
    except (sqlite3.Error, OSError):
        raise HTTPException(500, "Could not write the local report database.")
    finally:
        report_proof.finish(token)
    return {"id": report_id, "status": "pending"}


# Local dashboard API. Requires a local administrator session.
from fastapi.responses import Response

def require_dashboard(request: Request, write: bool = False):
    if pilot.enabled():
        pilot.check_origin(request)
        if request.headers.get('x-roadsight-local') != '1':
            raise HTTPException(403,'Use the dashboard.')
        require_admin(request)
        return
    allowed = {"127.0.0.1:8000", "localhost:8000"}
    if os.getenv("ROADSIGHT_LOCAL_REPORTS") != "1":
        raise HTTPException(403, "Local reporting disabled.")
    if not request.client or request.client.host not in {"127.0.0.1", "::1"} or request.headers.get("host") not in allowed:
        raise HTTPException(403, "Local requests only.")
    if request.headers.get("x-roadsight-local") != "1" or request.headers.get("sec-fetch-site") not in {None,"same-origin"}:
        raise HTTPException(403, "Use the local dashboard.")
    if write and request.headers.get("origin") not in {"http://"+host for host in allowed}:
        raise HTTPException(403, "Use the local dashboard.")
    require_admin(request)

def list_reports(db_path: Path = DB_PATH, filter_status: Literal['all','pending','reviewed','repair_reported'] = 'all'):
    empty = {"total":0,"pending":0,"reviewed":0,"repair_reported":0}
    if not db_path.is_file():
        return {"counts":empty,"reports":[]}
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reports'").fetchone():
            return {"counts":empty,"reports":[]}
        counts = dict(empty)
        for status, count in db.execute("SELECT status, COUNT(*) FROM reports GROUP BY status"):
            counts["total"] += count
            if status in ("pending","reviewed","repair_reported"):
                counts[status] = count
        query = """SELECT id,created_at,detected_at,source,detection_count,max_confidence,
            latitude,longitude,location_source,accuracy_m,location_captured_at,notes,status,
            evidence_jpeg IS NOT NULL AS has_evidence FROM reports"""
        params = ()
        if filter_status != "all":
            query += " WHERE status = ?"
            params = (filter_status,)
        rows = db.execute(query + " ORDER BY created_at DESC LIMIT 100", params).fetchall()
        return {"counts":counts,"reports":[dict(row) for row in rows]}

@router.get("/api/reports")
def dashboard(request: Request, filter: Literal['all','pending','reviewed','repair_reported'] = 'all'):
    require_dashboard(request)
    from fastapi.responses import JSONResponse
    try:
        data = cloud_reports.list_reports(filter) if cloud_reports.cloud_enabled() else list_reports(filter_status=filter)
    except cloud_reports.CloudError as exc:
        raise HTTPException(503, str(exc))
    return JSONResponse(data, headers={"Cache-Control":"no-store"})

@router.get("/api/reports/{report_id}/evidence")
def report_evidence(report_id: uuid.UUID, request: Request):
    require_dashboard(request)
    try:
        if cloud_reports.cloud_enabled():
            data = cloud_reports.evidence(report_id)
            if not data:
                raise HTTPException(404, "Evidence not found.")
            return Response(data, media_type="image/jpeg", headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
    except cloud_reports.CloudError as exc:
        raise HTTPException(503, str(exc))
    if not DB_PATH.is_file():
        raise HTTPException(404, "Evidence not found.")
    with sqlite3.connect(DB_PATH) as db:
        row=db.execute("SELECT evidence_jpeg FROM reports WHERE id=?", (str(report_id),)).fetchone()
    if not row or not row[0]:
        raise HTTPException(404, "Evidence not found.")
    return Response(row[0], media_type="image/jpeg", headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

@router.post("/api/reports/{report_id}/status/{status}")
def change_report_status(report_id: uuid.UUID, status: Literal["pending","reviewed","repair_reported"], request: Request):
    require_dashboard(request,write=True)
    try:
        if cloud_reports.cloud_enabled():
            if not cloud_reports.change_status(report_id,status):
                raise HTTPException(404, "Report not found.")
            return {"status":status}
    except cloud_reports.CloudError as exc:
        raise HTTPException(503, str(exc))
    if not DB_PATH.is_file():
        raise HTTPException(404, "Report not found.")
    with sqlite3.connect(DB_PATH) as db:
        result=db.execute("UPDATE reports SET status=? WHERE id=?", (status,str(report_id)))
        if not result.rowcount:
            raise HTTPException(404, "Report not found.")
    return {"status":status}

@router.delete("/api/reports/{report_id}")
def delete_report(report_id: uuid.UUID, request: Request):
    require_dashboard(request,write=True)
    try:
        if cloud_reports.cloud_enabled():
            if not cloud_reports.delete(report_id):
                raise HTTPException(404, "Report not found.")
            return {"deleted":True}
    except cloud_reports.CloudError as exc:
        raise HTTPException(503, str(exc))
    if not DB_PATH.is_file():
        raise HTTPException(404, "Report not found.")
    with sqlite3.connect(DB_PATH) as db:
        db.execute("PRAGMA secure_delete=ON")
        result=db.execute("DELETE FROM reports WHERE id=?", (str(report_id),))
        if not result.rowcount:
            raise HTTPException(404, "Report not found.")
    return {"deleted":True}
