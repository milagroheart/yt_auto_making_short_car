"""'차 확대 전환': the car of the next clip is cut out, grows over the current clip and the scene changes on the beat.

The car is found by a small whole-car model (YOLO11n-seg) that runs on this PC. It is downloaded once into SharedTools/models.
Without the model, or when a scene shows no complete car, a soft oval from the middle of the next scene grows instead.
"""
import hashlib,math,sys,threading
from collections import OrderedDict
import cv2 as cv
import numpy as np
import car_ai,quality,shared

NAME='차 확대 전환'
OUT=.2    # seconds the car grows before the cut
INN=.16   # seconds the new scene stays blurred after the cut
FILE=shared.place('models/yolo11n-seg.onnx',quality.WORK/'models/yolo11n-seg.onnx')
URL='https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n-seg.onnx'
HASH='0bc32bc92e985b881141ef9bd2216e2a746f70519d0d24da9fc85decc4428cf4'
CARS=(2,5,7)   # car, bus and truck in the model's list. Large cars are sometimes called trucks.
_session=None;_failed=False
_lock=threading.Lock()
_masks=OrderedDict()   # finished cut-outs, so the preview does not search the same picture again

def session(check=lambda:None):
    """The loaded model, or None when it cannot be used. The reason is not fatal: the oval is used instead."""
    global _session,_failed
    with _lock:
        if _session is None and not _failed:
            try:
                if not FILE.is_file():
                    # Never make the window wait for a download. The finished video and playback fetch it.
                    if threading.current_thread() is threading.main_thread():return None
                    quality.fetch(URL,HASH,FILE,lambda s:None,check)
                if car_ai.LIB not in sys.path:sys.path.append(car_ai.LIB)
                import onnxruntime as ort
                opt=ort.SessionOptions();opt.intra_op_num_threads=4
                _session=ort.InferenceSession(str(FILE),opt,providers=['CPUExecutionProvider'])
            except InterruptedError:raise
            except Exception:_failed=True   # tried once per program start
    return _session

def detect(img,model):
    """Possible cars in the picture: rows of the model, how sure it is of each, its mask patterns, and the place of the picture in the 640 square."""
    h,w=img.shape[:2];r=640/max(w,h);a,b=round(w*r),round(h*r);x,y=(640-a)//2,(640-b)//2
    box=np.full((640,640,3),114,np.uint8);box[y:y+b,x:x+a]=cv.resize(img,(a,b),interpolation=cv.INTER_AREA if r<1 else cv.INTER_LINEAR)
    pred,proto=model.run(None,{'images':cv.dnn.blobFromImage(box,1/255,swapRB=True)})
    rows=pred[0].T;return rows,rows[:,[4+k for k in CARS]].max(axis=1),proto,(x,y,a,b)

def score(img,model):
    """How well a car can be seen, 0 to 1. Small cars in the distance count little."""
    rows,conf,_,(x,y,a,b)=detect(img,model);good=conf>.3
    if not good.any():return 0.
    size=np.sqrt(np.minimum(rows[good][:,2],a)*np.minimum(rows[good][:,3],b)/(a*b))
    return float(np.max(conf[good]*np.clip(size*2.2,0,1)))

def find(img,model):
    """Rough mask (0 or 1) of the main car in the picture, or None."""
    rows,conf,proto,(x,y,a,b)=detect(img,model);good=conf>.2
    if not good.any():return None
    # The main car is large and certain. Small cars in the background lose.
    rows=rows[good];size=rows[:,2]*rows[:,3];row=rows[np.argmax(conf[good]*np.sqrt(size))];cx,cy,bw,bh=row[:4]
    m=cv.resize((row[84:]@proto[0].reshape(32,-1)).reshape(160,160),(640,640),interpolation=cv.INTER_LINEAR)
    keep=np.zeros((640,640),np.uint8);u,v=max(0,int(cx-bw/2)),max(0,int(cy-bh/2));keep[v:int(cy+bh/2)+1,u:int(cx+bw/2)+1]=1
    m=((m>0)&(keep>0)).astype(np.uint8)[y:y+b,x:x+a]
    return m if m.mean()>.02 else None

def refine(img,m):
    """Pull the rough edge onto the real outline of the car. Works on a small copy."""
    r=320/max(m.shape);w,h=max(1,round(m.shape[1]*r)),max(1,round(m.shape[0]*r))
    s=cv.resize(m,(w,h),interpolation=cv.INTER_NEAREST);small=cv.resize(img,(w,h),interpolation=cv.INTER_AREA)
    ring=cv.getStructuringElement(cv.MORPH_ELLIPSE,(9,9));inside,near=cv.erode(s,ring,borderValue=1),cv.dilate(s,ring)
    g=np.where(inside>0,cv.GC_FGD,np.where(s>0,cv.GC_PR_FGD,np.where(near>0,cv.GC_PR_BGD,cv.GC_BGD))).astype(np.uint8)
    if inside.any() and (near==0).any():
        try:
            cv.setRNGSeed(1);cv.grabCut(small,g,None,np.zeros((1,65)),np.zeros((1,65)),3,cv.GC_INIT_WITH_MASK)
            t=((g==cv.GC_FGD)|(g==cv.GC_PR_FGD)).astype(np.uint8)
            if .8<t.sum()/s.sum()<1.25:s=t
        except cv.error:pass
    # Keep the largest piece and fill its holes.
    c,_=cv.findContours(s,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE);out=np.zeros_like(s)
    cv.drawContours(out,[max(c,key=cv.contourArea)],-1,1,-1);return out

def cutout(img,check=lambda:None):
    """Soft mask (0 to 1) of the car, and whether a car was found."""
    key=hashlib.md5(img.tobytes()).digest()
    if (old:=_masks.get(key)) is not None:return old   # 한 번에 꺼냄: 다른 일꾼이 그사이 지울 수 있음
    h,w=img.shape[:2];model=session(check);m=find(img,model) if model else None
    if m is not None:m=refine(img,m).astype(np.float32)
    # A car that fills nearly everything has no visible outline, so the oval looks better there.
    found=m is not None and m.mean()<.8
    if not found:
        m=np.zeros((320,max(1,round(320*w/h))) if h>=w else (max(1,round(320*h/w)),320),np.float32)
        cv.ellipse(m,(m.shape[1]//2,m.shape[0]//2),(round(m.shape[1]*.4),round(m.shape[0]*.3)),0,0,360,1,-1)
    m=cv.GaussianBlur(m,(0,0),max(m.shape)*(.006 if found else .03));k=max(m.shape)*.04
    # A car cut off by the picture edge would show a hard straight side while it is small, so fade it there.
    x,y=(np.minimum(1,(np.minimum(np.arange(n),np.arange(n)[::-1])+.5)/k) for n in m.shape[::-1])
    out=cv.resize((m*x*y[:,None]).astype(np.float32),(w,h),interpolation=cv.INTER_LINEAR),found
    if model is None and not _failed:return out   # the model may still arrive, so look again next time
    _masks[key]=out
    while len(_masks)>24:_masks.popitem(last=False)
    return out

def smear(img,amount,cx,cy):
    """Zoom blur around a point: the picture mixed with slightly larger copies of itself."""
    h,w=img.shape[:2]
    for k in range(4 if amount<=.36 else 6):   # 세기 100%를 넘으면 사본을 늘려 매끈하게 번집니다
        img=cv.addWeighted(img,.5,cv.warpAffine(img,cv.getRotationMatrix2D((cx,cy),0,1+amount/2**(k+1)),(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101),.5,0)
    return img

def grow(img,new,mask,p,power):
    """Draw the car of the new scene over img. p runs from 0 to 1 and ends at the car's real place and size."""
    h,w=img.shape[:2];x,y,bw,bh=cv.boundingRect((mask>.5).astype(np.uint8));cx,cy=x+bw/2,y+bh/2
    scale=.12+.88*p**1.8
    # The car starts in the middle of the picture and moves to where the next scene shows it.
    m=np.float32([[scale,0,w/2+(cx-w/2)*p-cx*scale],[0,scale,h/2+(cy-h/2)*p-cy*scale]])
    car=cv.warpAffine(new,m,(w,h),flags=cv.INTER_AREA if scale<.5 else cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    a=cv.warpAffine(mask,m,(w,h),flags=cv.INTER_LINEAR)
    k=power*.0016*p   # faster growth smears more
    if k>.005:
        at=(m[0,0]*cx+m[0,2],m[1,1]*cy+m[1,2]);car=smear(car,k,*at);a=smear(a,k,*at)
    a=cv.merge([a]*3);return np.rint(img*(1-a)+car*a).astype(np.uint8)

def settle(img,v,power):
    """Just after the cut: v falls from 1 to 0 while the scene overshoots a little and turns sharp."""
    h,w=img.shape[:2];z=1+power*.0012*math.sin(math.pi*v)
    if z>1.001:img=cv.warpAffine(img,cv.getRotationMatrix2D((w/2,h/2),0,z),(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    k=power*.002*v
    return smear(img,k,w/2,h/2) if k>.005 else img
