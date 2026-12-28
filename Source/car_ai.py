"""Local YOLO11 car-part masks. Input is the original, uncropped frame."""
import sys,threading
from pathlib import Path
import numpy as np,cv2 as cv,shared
MODEL=shared.find('models/BeatCut-CarParts-v1/model.onnx')   # 프로그램 폴더를 먼저 찾습니다 (shared.py)
LIB=str(shared.find('python/ort-1.23.2-py312'))
GROUPS={'바퀴':(22,), '앞뒤 유리':(2,10),'범퍼':(0,8),'헤드라이트':(12,13,15),'후미등':(4,5,7),'보닛':(16,),'거울':(17,19),'문':(1,3,6,9,11,14)}
MODES=['순차 점등','동시 점등','좌우 교대','윤곽선','부분 반전']
_session=None
lock=threading.Lock()
def session():
    global _session
    with lock:
        if _session is None:
            if not MODEL.exists():raise ValueError('차량 인식 모델을 찾을 수 없습니다. '+str(MODEL))
            if LIB not in sys.path:sys.path.append(LIB)
            import onnxruntime as ort
            opt=ort.SessionOptions();opt.intra_op_num_threads=4
            _session=ort.InferenceSession(str(MODEL),opt,providers=['CPUExecutionProvider'])
    return _session

def detect(f,groups):
    h,w=f.shape[:2];r=640/max(w,h);a,b=round(w*r),round(h*r)
    x,y=(640-a)//2,(640-b)//2
    img=np.full((640,640,3),114,'uint8');img[y:y+b,x:x+a]=cv.resize(f,(a,b))
    pred,proto=session().run(None,{'images':cv.dnn.blobFromImage(img,1/255,swapRB=True)})
    rows=pred[0].T
    ids=rows[:,4:27].argmax(axis=1);conf=rows[:,4:27].max(axis=1)
    out=[]
    for group in GROUPS:
        if group not in groups:continue
        ix=np.where(np.isin(ids,GROUPS[group]) & (conf>.32))[0]
        if not len(ix):continue
        boxes=rows[ix,:4].copy();boxes[:,:2]-=boxes[:,2:]/2
        for j in cv.dnn.NMSBoxes(boxes.tolist(),conf[ix].tolist(),.32,.45):
            row=rows[ix[j]];cx,cy,bw,bh=row[:4]
            mask=(row[27:]@proto[0].reshape(32,-1)).reshape(160,160)
            u,v=np.maximum(0,np.floor(boxes[j,:2]/4).astype(int))
            U,V=np.minimum(160,np.ceil((boxes[j,:2]+boxes[j,2:])/4).astype(int))
            if U<=u or V<=v:continue
            roi=cv.resize(mask[v:V,u:U],None,fx=4,fy=4)
            contours,_=cv.findContours((roi>0).astype('uint8'),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
            if not contours:continue
            c=max(contours,key=cv.contourArea)
            if cv.contourArea(c)<70:continue
            pts=cv.approxPolyDP(c,1.7,True).reshape(-1,2)
            if len(pts)<3:continue
            pts=np.clip((pts+[4*u-x,4*v-y])/[a,b],0,1)
            if cv.contourArea(pts.astype('f'))<.0003:continue
            out.append((group,float(cx),pts[:160]))
    return sorted(out,key=lambda t:(list(GROUPS).index(t[0]),t[1]))

def regions(found,mode):
    return [dict(pts=p.tolist(),track=True,edge=mode=='윤곽선',kind='부분 반전' if mode=='부분 반전' else '백색 발광',seq=mode=='순차 점등',alt=mode=='좌우 교대' and i>=len(found)//2) for i,(_,_,p) in enumerate(sorted(found,key=lambda t:t[1]) if mode=='좌우 교대' else found)]

class Auto:
    def __init__(self,path,cfg):
        session()
        self.cfg=cfg;cap=cv.VideoCapture(str(path))
        self.gap=max(1,round(cap.get(5)/6));cap.release()
        self.last=-10000;self.key=-10000;self.prev=None;self.zones=[];self.total=0
    def update(self,img,k):
        from parts import follow
        if k==self.last:return self.zones
        h,w=img.shape[:2];scale=np.maximum(4,np.rint(np.array([w,h])*464/max(w,h))).astype('i')
        gray=cv.cvtColor(cv.resize(img,tuple(scale)),cv.COLOR_BGR2GRAY)
        refresh=k<=self.last or k-self.key>=self.gap or self.prev is None or cv.absdiff(gray,self.prev).mean()>29
        if not refresh:
            for z in self.zones:
                p=follow(self.prev,gray,(np.array(z['pts'])*scale).astype('f'))
                if p is None:refresh=True;break
                z['pts']=np.clip(p/scale,0,1).tolist()
        if refresh:
            self.zones=regions(detect(img,self.cfg['car']),self.cfg['pattern'])
            self.key=k;self.total+=len(self.zones)
        self.prev=gray;self.last=k
        return self.zones
