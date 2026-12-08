# RoadSight V2 — AI-Based Pothole Detection and Reporting

RoadSight is an academic road-condition intelligence prototype built with a trained single-class YOLOv8n pothole detector, FastAPI, a mobile-friendly browser interface and Supabase.

## Live demos

| Version | Link | Access |
| --- | --- | --- |
| RoadSight V2 hosted pilot | [Open RoadSight V2](https://roadsight-v2-pilot.onrender.com) | Public access (no visitor login) |
| Original faculty submission (V1) | [Open original Streamlit demo](https://bhanu-pothole-detection.streamlit.app) | Original access unchanged |

This branch (`v2-road-monitoring`) contains V2. The original `main` branch and its faculty submission remain unchanged.

## Features

- AI detection from uploaded images, sampled video and live camera frames.
- Annotated images, bounding boxes, confidence scores and detection counts.
- Browser GPS with reported accuracy and manually adjustable street-map pin.
- Consent-based manual and automatic live report submission.
- Centralized Supabase report storage, private admin dashboard, filters, maps, analytics, status updates and deletion.
- Light/dark themes and mobile-friendly layout.
- CPU-only ONNX inference for the hosted pilot, exported from the existing trained `best.pt`.

## Access and multiple visitors

Open the V2 link directly in a browser. Visitors do not need an account or password in public mode. Multiple visitors may use separate browser sessions. There is no individual visitor registration or permanent user account system. The administrator must also enter a separate private password to view all reports, change statuses or delete reports. Never publish or share the administrator password or Supabase secret key in GitHub. An optional private-mode invitation credential must also remain private.

Hosted visitor sessions expire after one hour or a server restart; reload the homepage to renew. Temporary media are scoped to the originating visitor session. Public access is a limited educational pilot, not a production-scale service.

## Architecture

```text
Browser (image / video / live camera + optional location)
      |
HTTPS / anonymous browser session
      |
FastAPI + ONNX Runtime + trained YOLOv8n
      |
Consent and location review / automatic live observation
      |
Supabase private report table
      |
Separate administrator authentication -> maps, analytics, review
```

The hosted pilot uses Render Free in Singapore. It is not a guaranteed always-on or unlimited-capacity service. Free usage allowances apply. The server restricts concurrent inference, uploads, camera requests and reports. Hosted uploads are limited to 10 MB; video analysis processes every fifth frame, up to 60 samples. Counts across frames are not unique pothole counts. Live automatic saving requires explicit opt-in, qualifying repeated detections and a sufficiently fresh device location with reported accuracy within 200 m. Device position is not necessarily the exact pothole position; correct the pin for manually reviewed reports.

## Deployment and verification

On December 8, 2026, Render reported the hosted deployment live, the trained ONNX model passed a synthetic-frame startup smoke test, and server logs showed successful administrator login, denied unauthenticated dashboard requests and successful report retrieval. The project owner subsequently reported that mobile testing worked. A comprehensive load test, independent model parity benchmark, production security audit and exhaustive browser compatibility testing have not been completed.

- [Hosting and operations guide](source/docs/PUBLIC_DEPLOYMENT.md)
- [Development roadmap](source/docs/V2_ROADMAP.md)
- [Backend](source/backend/) · [Frontend](source/frontend/) · [Tests](source/tests/)
- [Dockerfile for hosted pilot](source/Dockerfile.pilot) · [Render blueprint](render.yaml)

## Local development

```bash
git clone --branch v2-road-monitoring https://github.com/sompallibhanu379-source/my-first-project.git
cd my-first-project
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r source/requirements.txt
cd source
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Local reporting must be explicitly enabled with `ROADSIGHT_LOCAL_REPORTS=1` and a private administrator password of at least 12 characters configured in the server environment. Use the operations guide for cloud configuration. Never commit secrets or local report databases. Do not expose localhost staging directly to the internet.

## Dataset and evaluation

The model was trained using a one-class pothole dataset prepared from RDD2022. The following metrics are transcribed from the project's local Ultralytics evaluation logs.

| Metric | Validation split | Test split |
| --- | ---: | ---: |
| Images | 99 | 101 |
| Annotated instances | 264 | 289 |
| Precision | 79.08% | 79.26% |
| Recall | 74.45% | ~70% |
| mAP@50 | 81.91% | 78.44% |
| mAP@50–95 | 53.58% | 51.04% |

mAP measures object detection performance at specified intersection-over-union thresholds; it is not overall classification accuracy. These results describe the reported dataset splits and do not guarantee performance on all roads or weather conditions.

The evaluation results refer to the original trained checkpoint and reported dataset splits, not an independent validation of the hosted ONNX conversion.

## Responsible use

This is an educational prototype, not a driving safety system or official road-inspection service. Never operate the app while driving. Use only evidence you have permission to upload, avoid identifiable people and license plates, and verify observation locations. Reports are not sent to government authorities; repair status is manually recorded. Street maps are optional and load third-party tiles that disclose the viewed area and IP address to the map provider. The dashboard trend and source statistics summarize displayed reports, not a verified census of potholes.

## Acknowledgments and licensing

- [Ultralytics YOLO](https://github.com/ultralytics/ultralytics): object detection framework and pretrained model family. See [Ultralytics licensing](https://www.ultralytics.com/license).
- [RDD2022](https://github.com/sekilab/RoadDamageDetector): road damage dataset project.
- [Streamlit](https://streamlit.io/): web application framework and hosting.

The applicable model and dependency licenses must be respected. Before public redistribution, confirm dataset and checkpoint redistribution rights, and provide the applicable license notices and corresponding source as required. No new license for the author's original source is declared by this README.

## Public pilot safeguards

Public mode is explicitly enabled by `ROADSIGHT_PUBLIC_ACCESS=1`. The separate administrator password is retained. Reports must include a server-issued detection proof bound to the visitor session, result counts, confidence and image evidence; each proof expires in 15 minutes and cannot be reused for a different submission ID. Limits include five report attempts per session per hour, 20 globally per hour and 80 globally per rolling quota window (24 hours). Existing database capacity limits remain. These process-local controls reset at restart and reduce spam, but do not prove location or prevent all bots or denial of service. Public mode remains experimental; no paid service is authorized.
