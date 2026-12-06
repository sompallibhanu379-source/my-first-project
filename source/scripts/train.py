import argparse, torch
from pathlib import Path
from ultralytics import YOLO

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",required=True); p.add_argument("--epochs",type=int,default=50)
    p.add_argument("--batch",type=int,default=4); p.add_argument("--device",default="auto")
    p.add_argument("--imgsz",type=int,default=640)
    a=p.parse_args()
    if a.device=="auto":
        device="mps" if hasattr(torch.backends,"mps") and torch.backends.mps.is_available() else "cpu"
    else: device=a.device
    print(f"Training YOLOv8n on device={device}; torch={torch.__version__}")
    model=YOLO("yolov8n.pt")
    model.train(data=a.data,epochs=a.epochs,imgsz=a.imgsz,batch=a.batch,device=device,
                project="runs/pothole",name="train",patience=10,seed=42,workers=0,
                plots=True,save=True,exist_ok=True)
    print("Training finished. Check runs/pothole/train/weights/best.pt")

if __name__=="__main__": main()
