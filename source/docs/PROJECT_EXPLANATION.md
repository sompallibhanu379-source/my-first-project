# How this implementation connects to the presentation

- Slides 5–7: RDD2022 source, D40 filtering, VOC-to-YOLO conversion, preprocessing and splits.
- Slides 9–10: YOLOv8n one-stage detector and transfer learning from pretrained weights.
- Slides 11–12: confidence filtering, NMS, box area proxy, image/video/webcam inference.
- Slides 14–16: evaluation protocol and honest results reporting.
- Slide 17: Edge AI and future extensions remain future work in this first implementation.

The API currently supports image, video and browser-webcam frames. The area field is the bounding-box fraction of the image only; it is not depth, physical area or severity.
