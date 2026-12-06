import streamlit as st
from ultralytics import YOLO
from PIL import Image
import cv2
import numpy as np
import tempfile
from pathlib import Path

st.set_page_config(
    page_title="AI Pothole Detection",
    page_icon="🚧",
    layout="wide"
)

MODEL_PATH = "best.pt"

@st.cache_resource
def load_model():
    return YOLO(MODEL_PATH)

st.title("🚧 AI-Based Pothole Detection System")
st.write("Detect potholes in road images and videos using YOLOv8.")

if not Path(MODEL_PATH).exists():
    st.error(f"Model not found: {MODEL_PATH}")
    st.stop()

model = load_model()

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

        with st.spinner("Detecting potholes..."):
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
                     use_container_width=True)

        with col2:
            st.image(annotated, caption="Detection Result",
                     use_container_width=True)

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

        if st.button("Start Video Detection"):
            with tempfile.NamedTemporaryFile(
                suffix=".mp4", delete=False
            ) as input_file:
                input_file.write(uploaded_video.read())
                input_path = input_file.name

            output_path = tempfile.mktemp(suffix=".mp4")

            cap = cv2.VideoCapture(input_path)

            fps = cap.get(cv2.CAP_PROP_FPS)
            if not fps or fps <= 0:
                fps = 25

            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

            writer = cv2.VideoWriter(
                output_path,
                cv2.VideoWriter_fourcc(*"mp4v"),
                fps,
                (width, height)
            )

            frame_count = 0
            pothole_detections = 0

            progress = st.progress(0)

            try:
                with st.spinner("Processing video..."):
                    while True:
                        success, frame = cap.read()

                        if not success:
                            break

                        result = model.predict(
                            frame,
                            device=device,
                            imgsz=640,
                            conf=conf,
                            verbose=False
                        )[0]

                        pothole_detections += len(result.boxes)

                        writer.write(result.plot())
                        frame_count += 1

                        if total > 0:
                            progress.progress(
                                min(frame_count / total, 1.0)
                            )
            finally:
                cap.release()
                writer.release()

            if frame_count > 0:
                st.success("Video detection completed!")

                st.metric(
                    "Total pothole detections across frames",
                    pothole_detections
                )

                st.video(output_path)

                with open(output_path, "rb") as f:
                    st.download_button(
                        "Download Processed Video",
                        data=f.read(),
                        file_name="pothole_detection.mp4",
                        mime="video/mp4"
                    )
            else:
                st.error("Could not process the uploaded video.")

st.divider()
st.caption("AI-Based Pothole Detection System | YOLOv8")