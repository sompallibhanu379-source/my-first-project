"""CPU-only inference for the exported, single-class YOLOv8 checkpoint."""
import time
import cv2
import numpy as np
import onnxruntime as ort

class Detector:
    def __init__(self,path):
        options=ort.SessionOptions()
        options.intra_op_num_threads=1
        options.inter_op_num_threads=1
        options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
        self.session=ort.InferenceSession(str(path),sess_options=options,providers=["CPUExecutionProvider"])
        self.input=self.session.get_inputs()[0].name
        shape=self.session.get_inputs()[0].shape
        if shape!=[1,3,640,640]:
            raise RuntimeError("Unexpected trained ONNX input shape.")
        cv2.setNumThreads(1)

    def predict(self,image,confidence,iou):
        start=time.perf_counter()
        h,w=image.shape[:2]
        scale=min(640/w,640/h)
        nw,nh=max(1,round(w*scale)),max(1,round(h*scale))
        left,top=(640-nw)//2,(640-nh)//2
        padded=np.full((640,640,3),114,dtype=np.uint8)
        padded[top:top+nh,left:left+nw]=cv2.resize(image,(nw,nh))
        tensor=np.ascontiguousarray(padded[:,:,::-1].transpose(2,0,1)[None],dtype=np.float32)/255.0
        output=np.asarray(self.session.run(None,{self.input:tensor})[0])
        if output.ndim!=3 or output.shape[0]!=1 or output.shape[1]!=5:
            raise RuntimeError("Expected raw single-class YOLOv8 ONNX output [1,5,N].")
        raw=output[0].T
        raw=raw[np.isfinite(raw).all(axis=1)&(raw[:,4]>=confidence)]
        # Restrict work to the highest confidence candidates.
        raw=raw[np.argsort(raw[:,4])[::-1][:1000]]
        boxes=[];scores=[]
        for x,y,bw,bh,score in raw:
            x1=float(np.clip((x-bw/2-left)/scale,0,w))
            y1=float(np.clip((y-bh/2-top)/scale,0,h))
            x2=float(np.clip((x+bw/2-left)/scale,0,w))
            y2=float(np.clip((y+bh/2-top)/scale,0,h))
            if x2>x1 and y2>y1:
                boxes.append([x1,y1,x2-x1,y2-y1]);scores.append(float(score))
        selected=cv2.dnn.NMSBoxes(boxes,scores,confidence,iou) if boxes else []
        annotated=image.copy();detections=[]
        for i in np.asarray(selected,dtype=int).reshape(-1)[:300]:
            x,y,bw,bh=boxes[i];score=scores[i]
            cv2.rectangle(annotated,(round(x),round(y)),(round(x+bw),round(y+bh)),(255,100,20),2)
            cv2.putText(annotated,f"pothole {score:.2f}",(round(x),max(16,round(y)-5)),cv2.FONT_HERSHEY_SIMPLEX,.5,(255,100,20),2,cv2.LINE_AA)
            detections.append({"class":"pothole","confidence":round(score,4),"box":[round(z,1) for z in (x,y,x+bw,y+bh)],"visual_area_percent":round(bw*bh/(w*h)*100,3)})
        return annotated,detections,(time.perf_counter()-start)*1000
