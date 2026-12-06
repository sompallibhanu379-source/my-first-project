import streamlit as st
from ultralytics import YOLO
from PIL import Image
import cv2
import numpy as np
import tempfile
import subprocess
import threading
from pathlib import Path

st.set_page_config(
    page_title="AI Pothole Detection",
    page_icon="🚧",
    layout="wide"
)

MODEL_PATH = str(Path(__file__).resolve().parent / "best.pt")

@st.cache_resource
def load_model():
    return YOLO(MODEL_PATH), threading.Lock()

st.title("🚧 AI-Based Pothole Detection System")
st.write("Detect potholes in road images and videos using YOLOv8.")

if not Path(MODEL_PATH).exists():
    st.error(f"Model not found: {MODEL_PATH}")
    st.stop()

model, model_lock = load_model()

device = "cpu"
conf = st.sidebar.slider(
    "Detection Confidence",
    0.10, 0.90, 0.25, 0.05
)

st.sidebar.success("YOLOv8 model loaded")
st.sidebar.write("Device: CPU")

image_tab, video_tab = st.tabs(
    ["📷 Image Detection", "🎥 Video Detection"]
)

with image_tab:
    st.subheader("Upload a Road Image")

    uploaded_image = st.file_uploader(
        "Choose an image",
        type=["jpg", "jpeg", "png"]
    )

    if uploaded_image:
        image = Image.open(uploaded_image).convert("RGB")

        with st.spinner("Detecting potholes..."), model_lock:
            result = model.predict(
                image,
                device=device,
                imgsz=640,
                conf=conf,
                verbose=False
            )[0]

        annotated = cv2.cvtColor(
            result.plot(),
            cv2.COLOR_BGR2RGB
        )

        count = len(result.boxes)

        col1, col2 = st.columns(2)

        with col1:
            st.image(image, caption="Original Image",
                     width="stretch")

        with col2:
            st.image(annotated, caption="Detection Result",
                     width="stretch")

        st.success(f"Detected potholes: {count}")

        st.download_button(
            "Download Detection Image",
            data=Image.fromarray(annotated).tobytes("jpeg", quality=95)
            if False else cv2.imencode(
                ".jpg", cv2.cvtColor(
                    annotated, cv2.COLOR_RGB2BGR
                )
            )[1].tobytes(),
            file_name="pothole_detection.jpg",
            mime="image/jpeg"
        )

with video_tab:
    st.subheader("Upload a Road Video")

    uploaded_video = st.file_uploader(
        "Choose a video",
        type=["mp4", "mov", "avi"]
    )

    if uploaded_video:
        st.video(uploaded_video)
        st.caption("For the cloud demo, use a short road clip (up to 30 seconds and 50 MB).")

        video_key = (uploaded_video.name, uploaded_video.size, uploaded_video.file_id, conf)
        if st.session_state.get("video_key") != video_key:
            st.session_state.pop("video_result", None)
            st.session_state["video_key"] = video_key

        if st.button("Start Video Detection"):
            st.session_state.pop("video_result", None)
            if uploaded_video.size > 50 * 1024 * 1024:
                st.error("Please choose a video smaller than 50 MB.")
            else:
                try:
                    with tempfile.TemporaryDirectory() as tmp:
                        input_path = str(Path(tmp) / ("input" + Path(uploaded_video.name).suffix))
                        output_path = str(Path(tmp) / "annotated.mp4")
                        playable_path = str(Path(tmp) / "playable.mp4")
                        Path(input_path).write_bytes(uploaded_video.getvalue())
                        cap = cv2.VideoCapture(input_path)
                        writer = None
                        try:
                            if not cap.isOpened():
                                raise ValueError("Could not open the uploaded video.")
                            fps = cap.get(cv2.CAP_PROP_FPS)
                            if not fps or not np.isfinite(fps) or fps <= 0:
                                fps = 25
                            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                            if total > fps * 30 + 1:
                                raise ValueError("Please upload a clip of 30 seconds or less.")
                            progress = st.progress(0.0)
                            frame_count = 0
                            detections = 0
                            peak = 0
                            limit = int(fps * 30)
                            with st.spinner("Processing video on the cloud CPU..."):
                                while frame_count < limit:
                                    ok, frame = cap.read()
                                    if not ok:
                                        break
                                    h, w = frame.shape[:2]
                                    scale = min(1.0, 640 / max(h, w))
                                    w, h = max(2, int(w * scale) // 2 * 2), max(2, int(h * scale) // 2 * 2)
                                    frame = cv2.resize(frame, (w, h))
                                    if writer is None:
                                        writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
                                        if not writer.isOpened():
                                            raise RuntimeError("Video encoder could not start.")
                                    with model_lock:
                                        result = model.predict(frame, device=device, imgsz=640, conf=conf, verbose=False)[0]
                                        count = len(result.boxes)
                                        annotated_frame = result.plot()
                                    detections += count
                                    peak = max(peak, count)
                                    writer.write(annotated_frame)
                                    frame_count += 1
                                    if total > 0:
                                        progress.progress(min(frame_count / total, 1.0))
                        finally:
                            cap.release()
                            if writer is not None:
                                writer.release()
                        if frame_count == 0:
                            raise ValueError("No readable frames were found.")
                        subprocess.run(
                            ["ffmpeg", "-y", "-loglevel", "error", "-i", output_path,
                             "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                             "-movflags", "+faststart", "-an", playable_path],
                            check=True, capture_output=True, timeout=120
                        )
                        st.session_state["video_result"] = (Path(playable_path).read_bytes(), detections, peak, frame_count)
                        progress.progress(1.0)
                except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
                    st.error(f"Video processing failed: {exc}")

        if "video_result" in st.session_state:
            video_bytes, detections, peak, frame_count = st.session_state["video_result"]
            st.success("Video detection completed!")
            st.metric("Total detections across frames", detections)
            st.metric("Maximum potholes in one frame", peak)
            st.caption(f"Processed {frame_count} frames. Repeated detections of the same pothole are counted separately. Output video has no audio.")
            st.video(video_bytes)
            st.download_button("Download Processed Video", data=video_bytes,
                               file_name="pothole_detection.mp4", mime="video/mp4")

st.divider()
st.caption("AI-Based Pothole Detection System | YOLOv8")