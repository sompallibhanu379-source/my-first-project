# RoadSight V2 — development roadmap

This branch is independent of the production Streamlit app on main. Use the included trained checkpoint at the repository root. Do not deploy the development backend publicly before reviewing authentication, rate limits, retention, output privacy and resource usage.

## Phase 1: browser live camera

- Rear camera preferred on phones, permission and explicit consent required.
- One sampled request at a time; resized to 640 pixels maximum dimension.
- Adjustable confidence; camera stops on Stop, consent withdrawal or page hide.
- Frame endpoint returns annotated image and counts, without writing camera frames to disk.
- Custom checkpoint required, no fallback to a generic COCO detector.
- Local tests still required: Mac camera, positive and negative examples, permission denial, start/stop, confidence, and mobile HTTPS camera.
- Sampled detections are not driving alerts. Never operate the app while driving.

## Run locally

From repository root, using a compatible Python environment:

    cd source
    python -m pip install -r requirements.txt
    python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000/#live. CPU is the default. To try Apple Silicon acceleration, set DETECTION_DEVICE=mps before launching. Camera permission is required. The checkpoint is ../best.pt by default.

## Phase 2: location capture

Optional one-shot browser geolocation, coordinates, accuracy and timestamp, clear control, and explicit external OpenStreetMap link. No server upload or persistent storage. Initial laptop location capture reported successful; mobile permission tests pending. Initial laptop camera test reported successful by project owner.

## Phase 3: local report prototype

Create an explicit draft from a positive custom-model image, video or live frame result. Image/live evidence is saved as a JPEG; video reports save frame-level counts only. User enters coordinates or explicitly uses captured device location and confirms consent. SQLite stores unverified pending reports under source/reports_private (ignored by Git). No external database, government submission, public listing, admin access or automatic location inference. Reporting is opt-in and restricted to localhost port 8000. Do not run behind a proxy or expose publicly. Launch from source with:

    ROADSIGHT_LOCAL_REPORTS=1 python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

No automated/browser runtime test has yet been completed for this phase. Use non-sensitive test evidence and fictional or public road coordinates. A private database and authenticated admin interface, duplicate review, retention and export remain upcoming.

## Upcoming phases
4. Admin: authentication/authorization, map and counts, report review and repair statuses.
5. HTTPS staging deployment and real mobile tests, followed by release review.

No production deployment or cloud database changes are made by this branch.
