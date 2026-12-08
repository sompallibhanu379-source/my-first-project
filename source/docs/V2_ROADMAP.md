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

Initial manual image report save confirmed by HTTP 201 in project owner's screenshot. Use non-sensitive test evidence and fictional or public road coordinates. A private database and authenticated admin interface, duplicate review, retention and export remain upcoming.

## Phase 4: local dashboard and automatic reporting

Dashboard lists the latest 100 SQLite reports matching a clickable status counter, aggregate status counts, evidence on demand, explicit OpenStreetMap links, manual review/repair status and confirmed deletion. Existing database schema is preserved. Local-only and opt-in; not a production authentication system. Automatic live reports are off by default, require explicit consent, three consecutive positive samples with max confidence >= 0.50, fresh device position within 200 m accuracy, a 30-second attempt cooldown, and three clear frames before another episode. Stops on camera stop or page hide; already-submitted requests may finish. No uploaded-video geolocation or unique pothole tracking. Light monochrome default with dark toggle. Test using non-sensitive evidence. Owner confirmed dashboard, map links and theme change; automatic live reporting still requires a permission-granted test. Clickable filters require runtime testing.

## Upcoming phases
4. Cloud database and authenticated admin, interactive map, retention, abuse controls and privacy review.
5. HTTPS staging deployment and real mobile tests, followed by release review.

No production deployment or cloud database changes are made by this branch.

## Phase 5: optional cloud staging adapter

See [cloud staging setup](CLOUD_STAGING.md). The SQLite default is unchanged. Cloud schema and integration are prepared but not provisioned or runtime verified. Public hosting and authenticated multi-user access remain separate work.

## Phase 6: local administrator access and private location plot

Password-protected dashboard API (list, evidence, review, delete). One-hour in-memory session, HTTP-only Strict SameSite cookie, local origin checks, bounded login attempts. Report submission remains available to local users. Set ROADSIGHT_ADMIN_PASSWORD to a private password of at least 12 characters in the same terminal before startup; do not commit it. The map is a north-up coordinate plot of up to 100 matching records, with selectable markers and explicit external street-map links; it does not load street tiles or share coordinates automatically. This is a localhost staging implementation, not public multi-user authentication. Restart clears sessions; production deployment needs HTTPS, hardened access control, rate limits, output privacy and retention review. Cloud reads were confirmed by owner; cloud report writes and automatic live reporting remain unverified.

## Phase 7: simpler report location and automatic camera reporting

The report form now has a single Use my current location button: explicit browser location request, automatic coordinate/accuracy/time fill, no copying. Manual coordinates remain available for previously recorded media; users must confirm the device position matches the observation. Auto live reporting requests location permission on opt-in and obtains a fresh fix for qualifying detections, with the camera capture timestamp, annotated JPEG, and existing confidence/accuracy/cooldown safeguards. Location failures can retry after the cooldown; a submitted episode is not repeated until three clear samples. No location is invented when permission fails. Local-only submission is available without an admin session; dashboard APIs remain admin-protected. Browser and cloud write tests pending.

### Report GPS and navigation correction

Manual report location autofill accepts valid older browser fixes with an explicit timestamp/accuracy warning and user confirmation; unreliable timestamps are not fabricated and are treated as manually confirmed coordinates. Automatic live saves still require a fresh valid location (30 seconds) and the existing 200 m accuracy limit. Invalid coordinates are rejected. Report creation scrolls to the report section immediately and after evidence loads, including repeated clicks with the same URL hash. Added Node validation tests. Safari and live-cloud runtime tests remain pending.

## Phase 8: street map correction and basic report analytics

Report drafts offer an explicit street map opt-in (Leaflet 1.9.4 pinned with SRI, OpenStreetMap tiles, attribution). Users may pan/zoom and click or drag a marker; correction clears measured GPS accuracy and capture timestamp and requires renewed confirmation. No existing saved coordinates are changed. The admin map is optional, supports pan/zoom and status markers, and clears on logout; the private coordinate plot remains. No external tiles are requested until the user opts in. External requests reveal viewed geographic area and IP. Street tiles are for light staging use under the OSM tile policy, not guaranteed unlimited free service; choose a suitable tile provider before high traffic. Map support is limited to Web Mercator latitudes; manual inputs still support all valid coordinates. Basic analytics show overall status counts and source counts, mean available per-report maximum confidence and seven-day UTC counts from the latest filtered results (up to 100), not unique potholes or model accuracy. No schema changes or extra paid services. Browser runtime testing pending.

## Phase 9: deployment preparation

See [public deployment readiness](PUBLIC_DEPLOYMENT.md). Local-only staging retained; no public hosting yet. Existing paid Render blueprint disabled. Added upload, dimension and concurrency safeguards, expiring temporary media and CPU container preparation. Build, runtime and mobile tests pending. Public authentication, per-user output authorization and resource benchmarking remain release blockers.

## Phase 10: invite-only hosted pilot candidate

Added opt-in Render HTTPS pilot with separate invitation and admin credentials, browser-session-owned outputs, quotas, and an ONNX CPU runtime candidate. The existing local mode and main branch are unchanged. Free-only blueprint prepared; no service created. Build, model parity, memory, security and real mobile tests are release gates.

## Phase 11: hosted pilot documentation handover

December 8, 2026: Render Free Singapore pilot is live at https://roadsight-v2-pilot.onrender.com. Startup ONNX smoke test, admin login and cloud reads verified; denied unauthenticated dashboard access observed. Owner reports mobile features working. Root README and operations guide updated on V2 branch only. Invite-only access retained. Original main branch and faculty URL unchanged. Full security, load and parity testing remain future production work.
