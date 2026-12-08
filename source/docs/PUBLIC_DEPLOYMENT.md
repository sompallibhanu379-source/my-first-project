# RoadSight V2 hosting and operations

**Status (December 8, 2026):** The invitation-only pilot is live on [Render](https://roadsight-v2-pilot.onrender.com). Local staging remains separate; never expose the localhost entry point directly to the internet. The original faculty site remains on main. The hosted pilot is not an anonymous production service.

## Earlier local staging preparation
- CPU-only PyTorch container builds from repository root with the existing trained best.pt.
- Non-root container user; no secret files copied.
- Inference request byte limits before/during upload, limited concurrent inference, image dimension checks, bounded video dimensions and frames, output history disabled, output URLs expire after an hour (old files cleaned on subsequent uploads).
- Existing SQLite/Supabase reports and admin access are unchanged.
- Removed paid Render starter blueprint; no deployment triggered.

## Production hardening goals (beyond the invited pilot)
- Implement and test production authentication with HTTPS secure cookies, proper host/origin and proxy validation, and separate reporter/admin privileges.
- Bind temporary detection outputs to the submitting user's session; random filenames and expiry alone are not authorization.
- Add per-user report and inference limits, quotas, media cleanup independent of requests, privacy/retention controls and abuse monitoring.
- Benchmark trained model CPU/RAM, including concurrent camera/video use, against a free service. Render free has 512 MB RAM and 0.1 CPU; PyTorch may exceed it. No guarantee it can run there.
- If memory is unsuitable, evaluate ONNX/browser inference or a higher-capacity free service. Do not enable paid compute without explicit approval.
- Test mobile HTTPS camera/GPS, upload and cloud report saves, admin permission failures and map behavior. Keep the original Streamlit URL and main branch untouched.

Local container smoke test (Docker required, not yet run):
    docker build -f source/Dockerfile -t roadsight-local .
    docker run --rm -p 127.0.0.1:8000:8000 roadsight-local

Render limits: https://render.com/docs/free and https://render.com/docs/compute-plans

## Invite-only Render free pilot

The separate `source/Dockerfile.pilot` exports the existing trained single-class YOLOv8 weights to ONNX at build time and runs a lightweight CPU inference engine without PyTorch at runtime. The hosted pilot is live; performance and model parity have not been independently benchmarked. A free Render blueprint is provided at repository root. It must be deployed from v2-road-monitoring only, after reviewing the Free plan and charges. No paid plan or add-on is authorized. The existing Streamlit release stays separate.

Server environment variables: ROADSIGHT_SUPABASE_URL and ROADSIGHT_SUPABASE_SECRET_KEY (private, never commit); ROADSIGHT_INVITE_PASSWORD and ROADSIGHT_ADMIN_PASSWORD (distinct strong 16–128 character secrets); ROADSIGHT_PILOT=1; ROADSIGHT_REPORT_STORAGE=supabase; ROADSIGHT_LOCAL_REPORTS=1. Exact Render hostname is read from RENDER_EXTERNAL_HOSTNAME or explicitly configured. Browser invitation login username: roadsight. Admin dashboard then has its own separate password. Only share invite password with trusted testers; this is not anonymous public registration. Do not share admin or database keys.

Pilot sessions and quotas are process-local and expire/restart; use a single worker. Temporary output access is restricted to the originating browser session, with an hour expiry. Origin checks protect writes, secure cookie flags in pilot, and global/per-browser quotas reduce abuse. Reports are still user-supplied observations, not independently verified; use non-sensitive evidence. Use an HTTPS direct link rather than an iframe. Free pilot video: 10 MB, maximum 60 processed samples (every fifth frame), not full video analysis. Existing local mode remains unchanged. Some mobile players may not decode the current mp4v output. No full production security audit, load test or model parity test has been performed. Verify actual build, model detections vs local checkpoint, peak RAM, login isolation, cloud report writes, camera/GPS and video playback before sharing. If free CPU/RAM cannot support it, stop rather than upgrade. Free services sleep and lose local files; Supabase records persist subject to its own quotas. Never turn this into an open public service without stronger multi-user authentication and abuse prevention.

### Initial hosting setup

The hosted container uses backend.hosted_start. If required credentials are absent or invalid in format, it serves only a setup page and health endpoint after a synthetic-frame ONNX inference smoke test. No upload, report, or admin API is available in this state. Add the required secrets in Render's Environment settings, and redeploy the existing build. Model smoke test does not measure detection accuracy. Render's free plan has build and bandwidth allowances; review workspace billing and disable paid overages before use.

## Verified deployment and operational handover (December 8, 2026)

- Render service: roadsight-v2-pilot, Free, Singapore, one instance, auto-deploy off. URL: https://roadsight-v2-pilot.onrender.com.
- Source branch: v2-road-monitoring; last verified running application commit: da74ac03fc8ac6c6bfd4f0db38395af172c258e9. Documentation-only changes do not require redeployment.
- ONNX startup smoke test passed. Render live deployment and administrator login, denied unauthorized dashboard access, and report retrieval observed in service logs. Owner reported successful mobile testing; no independent comprehensive mobile or multi-user load test was performed.
- Hosted environment includes the exact public hostname (`ROADSIGHT_PUBLIC_HOST`), the three private credentials and the other database/pilot flags documented above. Secret values are deliberately excluded.
- Visitor login: username roadsight and invitation password obtained privately from the owner. Administrator login uses a separate password. Both hosted passwords must be distinct and 16–128 characters. Local administrator password is independent.
- Each browser session lasts one hour and temporary detection files are session-scoped. At most 128 active visitor sessions are admitted by the in-memory session table, **not** a promise that 128 users can run inference concurrently. Two detection requests can be in flight, and per-browser and global request quotas apply. A busy server returns 429; retry rather than continuously resubmitting.
- Use Render Environment settings to rotate passwords; save and deploy to activate them. Do not paste secrets into GitHub, chat, screenshots or client code. Restart/redeploy clears in-memory sessions and temporary output access. Free hosting can sleep, and Supabase records are subject to separate storage quotas.
- For a public anonymous service, implement stronger abuse prevention, user identity and privacy/retention controls and verify model performance, licensing and resource capacity. Do not simply turn off the invitation gate.

## Public access extension

Set `ROADSIGHT_PUBLIC_ACCESS=1` to allow visitors without invitation credentials. Admin authentication, secure cookies, session-owned outputs, same-origin checks and bounded upload concurrency remain required. Server-issued report proofs bind source/count/confidence/evidence to the originating session for 15 minutes, with single-submission-ID replay control. Public quotas: 40 new sessions/min globally, 128 active sessions, 3 upload requests/min per session and 8 globally, 40 live-frame requests/min per session and 90 globally, 5 report attempts/hour per session and 20 globally, 80 attempts/24h globally. Limits are process-local and may reset on restart. No CAPTCHA or guarantee against coordinated abuse; monitor free quotas and suspend public mode if necessary. Set public access to 0 to restore invitation access. Keep distinct strong admin and invite passwords for rollback. Public-mode testing must confirm anonymous homepage, private admin endpoints, report proof and actual mobile submissions.
