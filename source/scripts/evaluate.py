import argparse, json
from pathlib import Path
from ultralytics import YOLO

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",required=True); p.add_argument("--weights",required=True)
    p.add_argument("--device",default="cpu"); p.add_argument("--imgsz",type=int,default=640)
    a=p.parse_args()
    model=YOLO(a.weights)
    metrics=model.val(data=a.data,imgsz=a.imgsz,device=a.device,plots=True,project="runs/pothole",name="evaluation",exist_ok=True)
    summary={
      "precision":float(metrics.box.mp),"recall":float(metrics.box.mr),
      "map50":float(metrics.box.map50),"map50_95":float(metrics.box.map)
    }
    out=Path("runs/pothole/evaluation/metrics_summary.json")
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))
    print(f"Saved metrics: {out}")

if __name__=="__main__": main()
