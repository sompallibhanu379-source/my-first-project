from pathlib import Path
import os, csv, time, uuid, shutil
import threading
import re
import asyncio
from .upload_safety import UploadSafety, prune_outputs
from typing import Optional
import cv2
import numpy as np
from fastapi import FastAPI, File, UploadFile, HTTPException, Request, Query
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from .reports import router as reports_router
from .admin import router as admin_router
from .cloud_reports import cloud_enabled, CloudError
from . import pilot, report_proof

BASE = Path(__file__).resolve().parent.parent
UPLOADS = BASE / "uploads"
OUTPUTS = BASE / "outputs"
MODELS = BASE / "models"
for folder in (UPLOADS, OUTPUTS, MODELS):
    folder.mkdir(exist_ok=True)

CUSTOM_MODEL = Path(os.getenv("MODEL_PATH", str(BASE.parent / "best.pt")))
DEVICE = os.getenv("DETECTION_DEVICE", "cpu")
_model_lock = threading.RLock()
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "yolov8n.pt")
CONF = float(os.getenv("CONFIDENCE", "0.25"))
IOU = float(os.getenv("IOU", "0.50"))
IMGSZ = int(os.getenv("IMAGE_SIZE", "640"))
MAX_MB = int(os.getenv("MAX_UPLOAD_MB", "40"))

pilot.validate_settings()
app = FastAPI(title="Intelligent Pothole Detection", version="2.0.0", docs_url=None if pilot.enabled() else '/docs', redoc_url=None if pilot.enabled() else '/redoc', openapi_url=None if pilot.enabled() else '/openapi.json')
app.add_middleware(UploadSafety, max_bytes=(MAX_MB+1)*1024*1024)
app.add_middleware(pilot.PilotAccess)
app.include_router(reports_router)
app.include_router(admin_router)
app.mount("/static", StaticFiles(directory=str(BASE / "frontend")), name="static")
_model = None
_model_path = None
_is_custom = False

def get_model():
    with _model_lock:
        return _get_model()

def _get_model():
    global _model, _model_path, _is_custom
    if not CUSTOM_MODEL.is_file():
        raise RuntimeError("Trained pothole checkpoint not found. Set MODEL_PATH to best.pt.")
    chosen = CUSTOM_MODEL
    chosen_s = str(chosen)
    if _model is None or _model_path != chosen_s:
        try:
            if chosen.suffix == '.onnx':
                from .onnx_inference import Detector
                _model = Detector(chosen_s)
            else:
                from ultralytics import YOLO
                _model = YOLO(chosen_s)
            _model_path = chosen_s
            _is_custom = CUSTOM_MODEL.exists()
        except Exception as exc:
            raise RuntimeError(f"Could not load model {chosen_s}: {exc}") from exc
    return _model

def is_custom_model():
    return bool(_is_custom)

def run_detection(image: np.ndarray, conf: Optional[float] = None):
    if image is None or image.size == 0:
        raise ValueError("The uploaded image could not be decoded.")
    model = get_model()
    if CUSTOM_MODEL.suffix == '.onnx':
        with _model_lock:
            return model.predict(image, CONF if conf is None else conf, IOU)
    t0 = time.perf_counter()
    with _model_lock:
        result = model.predict(source=image, imgsz=IMGSZ, conf=CONF if conf is None else conf, iou=IOU, device=DEVICE, verbose=False)[0]
    elapsed = (time.perf_counter() - t0) * 1000
    annotated = result.plot()
    h, w = image.shape[:2]
    detections = []
    if result.boxes is not None:
        for box in result.boxes:
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
            score = float(box.conf[0])
            cls_id = int(box.cls[0])
            name = result.names.get(cls_id, str(cls_id))
            area_pct = max(0.0, (x2-x1)*(y2-y1)/(w*h)*100)
            detections.append({
                "class": name, "confidence": round(score, 4),
                "box": [round(x1,1), round(y1,1), round(x2,1), round(y2,1)],
                "visual_area_percent": round(area_pct, 3)
            })
    return annotated, detections, elapsed

@app.get("/", response_class=HTMLResponse)
def home():
    page = (BASE / "frontend" / "index.html").read_text(encoding="utf-8")
    try:
        if cloud_enabled():
            page = page.replace('data-theme="light"', 'data-theme="light" data-storage="supabase"')
    except CloudError as exc:
        raise HTTPException(503, str(exc))
    if pilot.enabled():
        page=page.replace('data-theme="light"','data-theme="light" data-pilot="1"')
        page=page.replace('Max 40 MB','Max 10 MB').replace('Up to 1,800 frames','Up to 60 sampled frames').replace('Local inference server','Hosted pilot').replace('LOCAL PROTOTYPE','PUBLIC PILOT' if pilot.public_access() else 'INVITED PILOT').replace('LOCAL REPORT HISTORY','PRIVATE REPORT HISTORY').replace('configured when starting the local server','configured by the website owner')
    return page

@app.get('/healthz')
def healthz():
    return {'ok': True}

@app.get("/api/status")
def status():
    try:
        get_model()
        return {
            "ok": True,
            "model": "trained pothole model" if pilot.enabled() else _model_path,
            "model_type": "custom pothole-trained YOLOv8n" if _is_custom else "generic COCO-pretrained YOLOv8n (demo only)",
            "custom_trained": _is_custom,
            "message": "Custom pothole model loaded." if _is_custom else "Train on RDD2022 D40 and place best.pt at models/pothole_best.pt."
        }
    except Exception as exc:
        return JSONResponse({"ok": False, "error": "Model unavailable." if pilot.enabled() else str(exc)}, status_code=503)

async def read_upload(file: UploadFile, allowed: set[str]):
    await run_in_threadpool(prune_outputs, OUTPUTS)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(400, f"Unsupported file type: {suffix}")
    content = await file.read(MAX_MB * 1024 * 1024 + 1)
    if len(content) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {MAX_MB} MB limit.")
    return content, suffix

@app.post("/api/detect/image")
async def detect_image(request: Request, file: UploadFile = File(...), confidence: float = Query(default=CONF, ge=0.10, le=0.90)):
    content, suffix = await read_upload(file, {".jpg", ".jpeg", ".png", ".webp", ".bmp"})
    from .upload_safety import check_image
    check_image(content, 4_000_000 if pilot.enabled() else 16_000_000)
    arr = np.frombuffer(content, np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    try:
        annotated, detections, ms = await run_in_threadpool(run_detection, image, confidence)
    except Exception:
        raise HTTPException(500, "Image inference failed.") from None
    out_name = f"{uuid.uuid4().hex}.jpg"
    out_path = OUTPUTS / out_name
    if not cv2.imwrite(str(out_path), annotated):
        raise HTTPException(500, 'Could not save result image.')
    pilot.register_output(request,out_name)
    report_fields={}
    if pilot.public_access() and detections:
        import base64
        height,width=annotated.shape[:2]
        scale=min(1,640/max(height,width))
        small=cv2.resize(annotated,(max(1,round(width*scale)),max(1,round(height*scale))))
        ok,buf=cv2.imencode(".jpg",small,[cv2.IMWRITE_JPEG_QUALITY,80])
        if not ok: raise HTTPException(500,"Could not prepare report evidence.")
        evidence=base64.b64encode(buf).decode("ascii")
        report_fields={"report_evidence":evidence,"report_token":report_proof.issue(request,"image",len(detections),max(x["confidence"] for x in detections),evidence)}
    return {
        **report_fields,
        "image_url": f"/api/output/{out_name}",
        "detections": detections,
        "count": len(detections),
        "latency_ms": round(ms, 2),
        "fps": round(1000/ms, 2) if ms > 0 else 0,
        "model_type": "custom" if is_custom_model() else "generic_demo",
        "note": None if is_custom_model() else "This is a generic pretrained demo, not a pothole-trained model. Train the RDD2022 D40 model for valid project results."
    }

@app.post("/api/detect/frame")
async def detect_frame(request: Request, file: UploadFile = File(...), confidence: float = CONF):
    if not 0.10 <= confidence <= 0.90:
        raise HTTPException(400, "Confidence must be between 0.10 and 0.90.")
    content, _ = await read_upload(file, {".jpg", ".jpeg", ".png"})
    if len(content) > 1024 * 1024:
        raise HTTPException(413, "Camera frame exceeds 1 MB.")
    from .upload_safety import check_image
    check_image(content, 640*640)
    image = cv2.imdecode(np.frombuffer(content, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(400, "Invalid camera image.")
    if max(image.shape[:2]) > 640:
        raise HTTPException(400, "Camera frame must be at most 640 pixels on its longest side.")
    try:
        annotated, detections, ms = await run_in_threadpool(run_detection, image, confidence)
    except Exception as exc:
        raise HTTPException(500, str(exc))
    ok, buf = cv2.imencode(".jpg", annotated)
    if not ok:
        raise HTTPException(500, "Could not encode result frame.")
    import base64
    evidence=base64.b64encode(buf).decode("ascii")
    token=report_proof.issue(request,"live",len(detections),max((x["confidence"] for x in detections),default=None),evidence)
    return {
        "report_token": token,
        "image_base64": evidence,
        "detections": detections, "count": len(detections),
        "latency_ms": round(ms, 2),
        "model_type": "custom" if is_custom_model() else "generic_demo"
    }

@app.post("/api/detect/video")
async def detect_video(request: Request, file: UploadFile = File(...), confidence: float = CONF):
    content, suffix = await read_upload(file, {".mp4", ".mov", ".avi", ".m4v"})
    result=await run_in_threadpool(process_video, content, suffix, confidence)
    pilot.register_output(request,result['video_url'].rsplit('/',1)[-1])
    result['report_token']=report_proof.issue(request,'video',result['detections_total'],None)
    return result

def process_video(content, suffix, confidence):
    source = UPLOADS / f"{uuid.uuid4().hex}{suffix}"
    source.write_bytes(content)
    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        source.unlink(missing_ok=True)
        raise HTTPException(400, "Could not open this video.")
    fps_in = cap.get(cv2.CAP_PROP_FPS) or 25
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if width < 1 or height < 1 or width*height > 1920*1080 or not np.isfinite(fps_in) or fps_in <= 0 or fps_in > 120:
        cap.release()
        source.unlink(missing_ok=True)
        raise HTTPException(400, "Video must be at most 1920×1080 with a valid frame rate (up to 120 fps).")
    out_name = f"{uuid.uuid4().hex}.mp4"
    out_path = OUTPUTS / out_name
    stride=5 if pilot.enabled() else 1
    if pilot.enabled():
        scale=min(1,640/max(width,height))
        width,height=max(2,int(width*scale)//2*2),max(2,int(height*scale)//2*2)
    writer = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), fps_in/stride, (width, height))
    if not writer.isOpened():
        cap.release()
        writer.release()
        source.unlink(missing_ok=True)
        out_path.unlink(missing_ok=True)
        raise HTTPException(500, "Could not initialize output video.")
    total_frames, total_dets, total_ms = 0, 0, 0.0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if pilot.enabled():
                frame=cv2.resize(frame,(width,height))
            annotated, dets, ms = run_detection(frame, confidence)
            writer.write(annotated)
            total_frames += 1
            total_dets += len(dets)
            total_ms += ms
            if total_frames >= (60 if pilot.enabled() else 1800):
                break
            if stride>1:
                for _ in range(stride-1):
                    if not cap.grab():
                        break
    except Exception:
        writer.release()
        out_path.unlink(missing_ok=True)
        raise
    finally:
        cap.release()
        writer.release()
        source.unlink(missing_ok=True)
    if total_frames == 0:
        out_path.unlink(missing_ok=True)
        raise HTTPException(400, "No readable frames found.")
    avg_ms = total_ms / total_frames
    return {
        "video_url": f"/api/output/{out_name}", "frames_processed": total_frames,
        "detections_total": total_dets, "avg_inference_ms": round(avg_ms,2),
        "inference_fps": round(1000/avg_ms,2) if avg_ms else 0,
        "model_type": "custom" if is_custom_model() else "generic_demo",
        "note": None if is_custom_model() else "Generic pretrained demo only; train the custom D40 model for project results."
    }

@app.get("/api/output/{name}")
def output_file(name: str, request: Request):
    if not re.fullmatch(r"[a-f0-9]{32}\.(jpg|mp4)",name):
        raise HTTPException(404, "Output not found.")
    if not pilot.can_read_output(request,name):
        raise HTTPException(404,'Output not found.')
    path = OUTPUTS / name
    if not path.is_file() or time.time()-path.stat().st_mtime > 3600:
        raise HTTPException(404, "Output not found.")
    return FileResponse(path, headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

@app.get("/api/history")
def history():
    # No cross-user enumeration of generated media.
    raise HTTPException(404, "Output history is disabled.")
