# AI-Based Pothole Detection System

A computer vision project using a trained YOLOv8n model to detect potholes in road photographs and uploaded road videos. The Streamlit application provides bounding boxes, confidence scores, detection counts and downloadable results.

## [Try the live application](https://bhanu-pothole-detection.streamlit.app)

Open the link in a desktop or mobile browser. Select **Image Detection** or **Video Detection**, upload a road image or a short clip and view the results. No local Python installation is required for the hosted demo.

## Features

- Image detection with original and annotated views
- Video detection with browser-compatible MP4 output
- Adjustable confidence threshold (default 0.25)
- Downloadable detection results
- CPU-based cloud inference using the trained checkpoint

The cloud version limits videos to 30 seconds and 50 MB, resizes frames to a maximum dimension of 640 pixels, and removes audio from the annotated output. Counts across frames are detections, not unique physical potholes.

## Architecture

```text
Road image or video
        |
Streamlit upload interface
        |
YOLOv8n (best.pt) + PyTorch
        |
Bounding boxes, confidence scores
        |
Image / video visualization and download
```

OpenCV handles frame decoding and annotated video writing. FFmpeg converts the output video to H.264 for browser playback. GitHub stores the code and checkpoint; Streamlit Community Cloud runs the Python application.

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

## Repository contents

| File | Purpose |
| --- | --- |
| `streamlit_app.py` | Image/video detection application |
| `best.pt` | Trained model checkpoint |
| `requirements.txt` | Python dependencies |
| `packages.txt` | Linux dependencies including FFmpeg |
| `README.md` | Project documentation |

## Original project source

The [source/](source/) directory contains the original local FastAPI and browser frontend implementation, training and evaluation scripts, dataset converter, tests, documentation, Dockerfile and Render configuration. These are kept separate from the deployed Streamlit app so that the root requirements and live demo stay intact.

- [Dataset preparation](source/scripts/prepare_rdd2022.py), [training](source/scripts/train.py) and [evaluation](source/scripts/evaluate.py)
- [FastAPI backend](source/backend/main.py) and [browser frontend](source/frontend/)
- [Original project setup guide](source/README.md), [documentation](source/docs/) and [tests](source/tests/)

The dataset converter was updated to accept both `D40` and `POTHOLE` labels. Its two included tests passed in a local check; the second is only a minimal smoke test. The original FastAPI app is a separate prototype and has not been end-to-end tested here. It stores output images on disk and exposes an output history; do not expose it publicly without access controls and retention safeguards.

To try the original backend locally from the repository root (macOS/Linux, with a compatible Python environment):

```bash
cd source
python -m pip install -r requirements.txt
MODEL_PATH=../best.pt python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. The original Docker/Render files are starter configurations and require separate deployment setup and checkpoint placement. The hosted Streamlit demo does not use them.

Raw datasets, virtual environments, credentials, generated training outputs, and local media are not included. Obtain the dataset from its official source and follow its applicable terms. The original setup guide describes the starter workflow; the root `best.pt` is the trained model used by the current live demo.

## Run locally

Clone the repository and enter its directory:

```bash
git clone https://github.com/sompallibhanu379-source/my-first-project.git
cd my-first-project
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Install FFmpeg separately for video output (for example, `brew install ffmpeg` on macOS if Homebrew is installed). On Debian-based Linux, install the system dependencies listed in `packages.txt`. Open http://localhost:8501 in your browser. Keep the server running while using the local application.

## Limitations and responsible use

This project is an educational road-damage detection prototype, not a verified driving safety or road inspection system. Predictions may include false positives and missed detections. Upload only media you have permission to use; the hosted app processes uploads on a remote server.

## Acknowledgments and licensing

- [Ultralytics YOLO](https://github.com/ultralytics/ultralytics): object detection framework and pretrained model family. See [Ultralytics licensing](https://www.ultralytics.com/license).
- [RDD2022](https://github.com/sekilab/RoadDamageDetector): road damage dataset project.
- [Streamlit](https://streamlit.io/): web application framework and hosting.

The applicable model and dependency licenses must be respected. Before public redistribution, confirm dataset and checkpoint redistribution rights, and provide the applicable license notices and corresponding source as required. No new license for the author's original source is declared by this README.
