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
