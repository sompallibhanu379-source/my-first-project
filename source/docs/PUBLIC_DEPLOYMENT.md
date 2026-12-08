# Public deployment readiness

The current application remains localhost staging. Do not expose the container to the internet, and do not forward port 8000. A small free-tier pilot is the target, not an unlimited service.

## Completed preparatory changes
- CPU-only PyTorch container builds from repository root with the existing trained best.pt.
- Non-root container user; no secret files copied.
- Inference request byte limits before/during upload, limited concurrent inference, image dimension checks, bounded video dimensions and frames, output history disabled, output URLs expire after an hour (old files cleaned on subsequent uploads).
- Existing SQLite/Supabase reports and admin access are unchanged.
- Removed paid Render starter blueprint; no deployment triggered.

## Remaining release gates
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

## Invite-only Render free pilot candidate

The separate `source/Dockerfile.pilot` exports the existing trained single-class YOLOv8 weights to ONNX at build time and runs a lightweight CPU inference engine without PyTorch at runtime. This is a candidate, not a benchmarked release. A free Render blueprint is provided at repository root. It must be deployed from v2-road-monitoring only, after reviewing the Free plan and charges. No paid plan or add-on is authorized. The existing Streamlit release stays separate.

Server environment variables: ROADSIGHT_SUPABASE_URL and ROADSIGHT_SUPABASE_SECRET_KEY (private, never commit); ROADSIGHT_INVITE_PASSWORD and ROADSIGHT_ADMIN_PASSWORD (distinct strong 16–128 character secrets); ROADSIGHT_PILOT=1; ROADSIGHT_REPORT_STORAGE=supabase; ROADSIGHT_LOCAL_REPORTS=1. Exact Render hostname is read from RENDER_EXTERNAL_HOSTNAME or explicitly configured. Browser invitation login username: roadsight. Admin dashboard then has its own separate password. Only share invite password with trusted testers; this is not anonymous public registration. Do not share admin or database keys.

Pilot sessions and quotas are process-local and expire/restart; use a single worker. Temporary output access is restricted to the originating browser session, with an hour expiry. Origin checks protect writes, secure cookie flags in pilot, and global/per-browser quotas reduce abuse. Reports are still user-supplied observations, not independently verified; use non-sensitive evidence. Use an HTTPS direct link rather than an iframe. Free pilot video: 10 MB, maximum 60 processed samples (every fifth frame), not full video analysis. Existing local mode remains unchanged. Some mobile players may not decode the current mp4v output. No full production security audit, load test or model parity test has been performed. Verify actual build, model detections vs local checkpoint, peak RAM, login isolation, cloud report writes, camera/GPS and video playback before sharing. If free CPU/RAM cannot support it, stop rather than upgrade. Free services sleep and lose local files; Supabase records persist subject to its own quotas. Never turn this into an open public service without stronger multi-user authentication and abuse prevention.

### Initial hosting setup

The hosted container uses backend.hosted_start. If required credentials are absent or invalid in format, it serves only a setup page and health endpoint after a synthetic-frame ONNX inference smoke test. No upload, report, or admin API is available in this state. Add the required secrets in Render's Environment settings, and redeploy the existing build. Model smoke test does not measure detection accuracy. Render's free plan has build and bandwidth allowances; review workspace billing and disable paid overages before use.
