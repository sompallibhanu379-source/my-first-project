# Build from repository ROOT: docker build -f source/Dockerfile .
FROM python:3.11-slim
WORKDIR /app/source
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY source/requirements.txt .
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements.txt
COPY source/backend ./backend
COPY source/frontend ./frontend
COPY best.pt /app/best.pt
RUN useradd -m roadsight && mkdir -p models uploads outputs reports_private && chown -R roadsight:roadsight /app
USER roadsight
ENV PORT=8000 MODEL_PATH=/app/best.pt DETECTION_DEVICE=cpu MAX_UPLOAD_MB=20 PYTHONUNBUFFERED=1
# Local staging container only. Do not expose publicly before authentication and output isolation are finished.
CMD ["sh","-c","uvicorn backend.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
