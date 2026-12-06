# Intelligent Pothole Detection — YOLOv8n

A student project starter matching the submitted AIC304A report and presentation:
- Single class: `pothole` (RDD2022 label `D40`)
- YOLOv8n transfer learning from `yolov8n.pt`
- FastAPI backend + responsive browser UI
- Image, video and browser-webcam inference
- Confidence scores, bounding boxes, visual-area proxy, CSV detection log
- Dataset preparation, training and evaluation scripts
- Local run and Docker deployment configuration

## Important status distinction
The included `yolov8n.pt` is the generic COCO-pretrained model. It is **not** a pothole-trained checkpoint. The app labels this clearly until you train the custom model. Training/evaluation metrics must come from your actual run; do not report demo output as project accuracy.

## 1. Requirements
- macOS with Apple Silicon, Python 3.11 recommended
- 8–10 GB free disk space for the India RDD2022 archive plus extracted data and training outputs (allow more if you use the full six-country archive)
- Cursor or another editor

## 2. Setup on Mac
Open Terminal in this project folder:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

First launch downloads the official `yolov8n.pt` weights automatically (internet required).

## 3. Run locally
```bash
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000

The first model load can take time. Try a road/pothole photo. A generic COCO model may not identify potholes reliably; the trained custom model replaces it after training.

## 4. Download RDD2022
Official dataset source:
https://github.com/sekilab/RoadDamageDetector

For a manageable first experiment, download the **India country subset** (~502.3 MB compressed according to the official repository), rather than the full archive or Norway subset (~9.9 GB). The official data includes JPG images and Pascal VOC XML annotations for the train set; the test folders are images only.

Official India archive:
https://bigdatacup.s3.ap-northeast-1.amazonaws.com/2022/CRDDC2022/RDD2022/Country_Specific_Data_CRDDC2022/RDD2022_India.zip

Unzip the downloaded archive into:
`data/raw/RDD2022_India/`

The exact folder nesting can vary. The converter recursively searches for image/XML pairs.

## 5. Prepare YOLO data
With the virtual environment active:

```bash
python scripts/prepare_rdd2022.py --source data/raw/RDD2022_India --output data/processed/rdd2022_pothole --seed 42
```

It keeps D40 boxes, converts VOC boxes to normalized YOLO format, retains images with no D40 box as background images, and makes a reproducible 70/15/15 image split. It checks for exact duplicate image hashes. This starter split is image-level; if you have reliable capture-session metadata, upgrade to a session/group-aware split before final reporting. The official unlabeled test folders are not used for metric calculations.

## 6. Train YOLOv8n
Start with a short smoke test to verify the pipeline:

```bash
python scripts/train.py --data data/processed/rdd2022_pothole/data.yaml --epochs 2 --batch 4
```

Then run the planned experiment:

```bash
python scripts/train.py --data data/processed/rdd2022_pothole/data.yaml --epochs 50 --batch 4
```

Apple Silicon uses PyTorch MPS when available; the script automatically selects `mps`, otherwise CPU. If MPS reports an unsupported operation or memory issue, use `--device cpu` or reduce `--batch` to 2. Training on CPU may be slow. `best.pt` is saved under `runs/pothole/train/weights/best.pt`.

## 7. Evaluate
```bash
python scripts/evaluate.py --data data/processed/rdd2022_pothole/data.yaml --weights runs/pothole/train/weights/best.pt
```
Record precision, recall, mAP50, mAP50-95 from the generated Ultralytics results. The validation split is for tuning. For a final report, preserve an untouched test split and evaluate it once after model selection. This starter script evaluates the configured validation split unless you create a separate test dataset YAML.

## 8. Use the trained model in the web app
Copy the trained checkpoint:
```bash
mkdir -p models
cp runs/pothole/train/weights/best.pt models/pothole_best.pt
```
Restart the server. The backend automatically prefers `models/pothole_best.pt`; otherwise it uses `yolov8n.pt` and shows a warning.

## 9. Deploy online
The included Dockerfile and `render.yaml` provide a starting point for Render or another Docker host. Deploying a trained model requires uploading/providing `models/pothole_best.pt` and ensuring the host has enough RAM/CPU. Free web hosts may sleep, have upload/time limits, or lack GPU acceleration. Browser webcam works only over localhost or HTTPS. For public production use, add authentication, upload limits, rate limiting, and persistent storage.

## 10. Project scope and cautions
- Detection is 2-D image localization only; it does not estimate pothole depth, volume or engineering severity.
- Bounding-box area percentage is a visual-size proxy affected by camera distance and angle.
- Human inspection is required. The system must not declare a road safe/unsafe or make repair decisions.
- Faces and number plates in locally collected images should be avoided or blurred.
- Check RDD2022 terms and cite Arya et al. / the official dataset repository in your report.

## 11. Useful commands
```bash
python -m compileall backend scripts
pytest -q
```

