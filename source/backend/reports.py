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

router = APIRouter()
DB_PATH = Path(__file__).resolve().parent.parent / "reports_private" / "reports.sqlite3"

class Report(BaseModel):
    submission_id: uuid.UUID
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

def store_report(report: Report, db_path: Path = DB_PATH) -> str:
    if report.detected_at.tzinfo is None:
        raise ValueError("Detection timestamp must include timezone.")
    if report.location_source == "device":
        if report.accuracy_m is None or report.location_captured_at is None or report.location_captured_at.tzinfo is None:
            raise ValueError("Device location requires accuracy and timestamp.")
    elif report.accuracy_m is not None or report.location_captured_at is not None:
        raise ValueError("Manual location must not claim device accuracy.")
    evidence = clean_evidence(report)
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

@router.post("/api/reports", status_code=201)
async def create_report(request: Request):
    if os.getenv("ROADSIGHT_LOCAL_REPORTS") != "1":
        raise HTTPException(403, "Local reporting is disabled. Start the local server with ROADSIGHT_LOCAL_REPORTS=1.")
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
    try:
        report_id = await run_in_threadpool(store_report, report)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except (sqlite3.Error, OSError):
        raise HTTPException(500, "Could not write the local report database.")
    return {"id": report_id, "status": "pending"}
