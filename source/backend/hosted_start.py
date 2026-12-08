"""Hosted pilot starts in a closed setup mode until all credentials are set."""
import os
import time
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from . import pilot
from .onnx_inference import Detector
import numpy as np

# Only this entry point is used by the hosted container. Never fall back to
# unprotected local mode, even if a deployment environment variable is wrong.
if not pilot.enabled():
    raise RuntimeError("Hosted pilot mode must be explicitly enabled.")

try:
    pilot.validate_settings()
    ready = True
except RuntimeError as exc:
    # validate_settings emits only static messages, never secret values.
    print('RoadSight setup blocked: '+str(exc),flush=True)
    ready = False

if ready:
    from .main import app, run_detection
    started = time.monotonic()
    run_detection(np.zeros((640,640,3),dtype=np.uint8),0.25)
    print("RoadSight hosted model smoke test passed (synthetic frame).",flush=True)
else:
    started = time.monotonic()
    detector = Detector(os.environ["MODEL_PATH"])
    detector.predict(np.zeros((640,640,3),dtype=np.uint8),0.25,0.50)
    del detector
    print("RoadSight setup model smoke test passed (synthetic frame).",flush=True)
    app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    @app.get("/healthz")
    def health():
        return JSONResponse({"ok":True,"mode":"setup","model_smoke_test":"passed"},headers={"Cache-Control":"no-store"})
    @app.get("/",response_class=HTMLResponse)
    def home():
        return HTMLResponse("""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>RoadSight V2</title><body style="font-family:system-ui;background:#f6f6f6;color:#171717;max-width:660px;margin:10vh auto;padding:24px"><h1>RoadSight V2</h1><p>Hosting setup is in progress. The model smoke test has passed.</p><p>Detection and reporting are disabled until the owner configures secure access.</p></body></html>""",headers={"Cache-Control":"no-store"})
