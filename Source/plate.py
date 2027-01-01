"""Own text on the licence plate of the car. The plate is found by a small model on this PC and the text follows it.

The model comes from ankandrew/open-image-models (MIT licence) and is downloaded once into SharedTools/models.
Settings: tl['plate'] = list of dict(file, text, style, least). file '' = all videos, a row with its own file goes first.
번호판이 없는 차는 사용자가 놓은 자리를 씁니다: tl['plate_at'] = list of dict(file, frame, pts, shape). frame = 원본 영상의 프레임, pts = 네 모서리(0~1), shape = 실제 가로 ÷ 세로(없으면 모양으로 어림).
shot['plate_off'] = True이면 그 클립에는 넣지 않습니다.
"""
import math,sys,threading
from collections import OrderedDict
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import car_ai,parts,quality,shared,titles

FILE=shared.place('models/plate-yolov9t-640.onnx',quality.WORK/'models/plate-yolov9t-640.onnx')
URL='https://github.com/ankandrew/open-image-models/releases/download/assets/yolo-v9-t-640-license-plates-end2end.onnx'
HASH='c3c1026ca7d0585dd88084d68182dd897113712fa734ae1557ca70174440c076'
SIZE=640
# Background and letter colours in BGR. None = the colours of the real plate.
STYLES={'원래 번호판 색':None,'흰색':((238,240,240),(28,24,22)),'노란색 (영업용)':((40,190,250),(28,24,22)),'연두색 (법인)':((120,235,190),(28,24,22)),
        '하늘색 (전기차)':((235,205,150),(28,24,22)),'초록색 (옛날)':((78,104,30),(240,240,240)),'검은색':((26,24,24),(236,238,238))}
DEFAULT=dict(file='',text='',style='원래 번호판 색',least=12)
LEAST=(4,50)       # smallest plate that gets the text, in % of the visible picture width
LONGEST=16
HAND=10            # 놓은 장면에서 이 초 안에 있는 같은 영상의 클립까지 따라갑니다
RATIO=4.7          # 직접 놓는 번호판의 가로 ÷ 세로
SHORT=2.           # 짧은 번호판(미국식)의 가로 ÷ 세로
_session=None;_failed=''
_lock=threading.Lock();_work=threading.Lock();_tracks=OrderedDict()   # finished tracks, so moving a slider does not search again

def clean(rows):
    """Safe copy of saved settings."""
    out=[];seen=set()
    for r in rows if isinstance(rows,list) else []:
        if not isinstance(r,dict) or not isinstance(r.get('file'),str) or r['file'] in seen or not isinstance(r.get('text'),str):continue
        least=r.get('least');seen.add(r['file'])
        out.append(dict(file=r['file'],text=' '.join(r['text'].split())[:LONGEST],style=r['style'] if r.get('style') in STYLES else DEFAULT['style'],
                        least=max(LEAST[0],min(LEAST[1],least)) if type(least)==int else DEFAULT['least']))
    return out

def chosen(tl,file):
    """Settings for a video. Its own row goes before the row for all videos."""
    rows=tl.get('plate') or [];return next((r for f in (str(file),'') for r in rows if r['file']==f),None)

def active(tl,s):
    """이 클립에 쓸 설정. 클립에서 껐거나 문구가 비었으면 None."""
    r=None if s.get('plate_off') else chosen(tl,s['file']);return r if r and r['text'].strip() else None

def clean_hand(rows):
    """직접 놓은 자리의 안전한 사본."""
    out=[]
    for r in rows if isinstance(rows,list) else []:
        try:
            q=np.array(r['pts'],np.float32)
            if isinstance(r['file'],str) and type(r['frame'])==int and r['frame']>=0 and q.shape==(4,2) and np.isfinite(q).all() and np.abs(q).max()<3 and cv.isContourConvex(q):
                out.append(dict(file=r['file'],frame=r['frame'],pts=q.tolist(),**({'shape':float(r['shape'])} if r.get('shape') in (RATIO,SHORT) else {})))
        except (KeyError,TypeError,ValueError):pass
    return out

def anchors(tl,s):
    """이 클립에 쓸, 직접 놓은 자리들. 클립 안에 놓은 것 모두, 없으면 같은 영상에서 가장 가까운 것 하나."""
    a,b=s['start'],s['start']+s['frames']-1;rows=[r for r in tl.get('plate_at') or [] if r['file']==s['file']]
    inside=sorted((r for r in rows if a<=r['frame']<=b),key=lambda r:r['frame'])
    return inside or sorted(rows,key=lambda r:max(a-r['frame'],r['frame']-b))[:1]

def put(tl,s,keys,shape=None):
    """이 클립에 놓은 자리를 keys(프레임 번호 -> 네 모서리)로 바꿉니다. 비어 있으면 이 클립이 쓰던 자리를 지웁니다."""
    gone=anchors(tl,s);a,b=s['start'],s['start']+s['frames']-1
    rows=[r for r in tl.get('plate_at') or [] if not (r['file']==s['file'] and a<=r['frame']<=b) and not (not keys and any(r is q for q in gone))]
    rows+=[dict(file=s['file'],frame=int(k),pts=np.asarray(q,np.float32).tolist(),**({'shape':shape} if shape else {})) for k,q in sorted(keys.items())]
    if rows:tl['plate_at']=rows
    else:tl.pop('plate_at',None)

def session(check=lambda:None):
    """The loaded model. Raises ValueError with the reason when it cannot be used."""
    global _session,_failed
    with _lock:
        if _failed:raise ValueError(_failed)   # tried once per program start
        if _session is None:
            try:
                if not FILE.is_file():quality.fetch(URL,HASH,FILE,lambda *a:None,check)
                if car_ai.LIB not in sys.path:sys.path.append(car_ai.LIB)
                import onnxruntime as ort
                opt=ort.SessionOptions();opt.intra_op_num_threads=4
                _session=ort.InferenceSession(str(FILE),opt,providers=['CPUExecutionProvider'])
            except InterruptedError:raise
            except Exception as ex:
                _failed='번호판 인식 모델을 쓸 수 없습니다. '+str(ex)[:90];raise ValueError(_failed) from ex
    return _session

# ---- finding the plate in one picture
def detect(img,model,sure=.35):
    """Boxes of all plates: left, top, right, bottom in pixels."""
    h,w=img.shape[:2];r=SIZE/max(w,h);a,b=round(w*r),round(h*r);x,y=(SIZE-a)//2,(SIZE-b)//2
    box=np.full((SIZE,SIZE,3),114,np.uint8);box[y:y+b,x:x+a]=cv.resize(img,(a,b),interpolation=cv.INTER_AREA if r<1 else cv.INTER_LINEAR)
    rows=model.run(None,{model.get_inputs()[0].name:cv.dnn.blobFromImage(box,1/255,swapRB=True)})[0]
    out=(rows[rows[:,6]>sure][:,1:5]-[x,y,x,y])/r
    return [q for q in np.clip(out,0,[w,h,w,h]) if q[2]-q[0]>7 and q[3]-q[1]>3]

def ordered(q):
    """Corners in the order top left, top right, bottom right, bottom left."""
    q=np.asarray(q,np.float32).reshape(4,2);c=q.mean(0);q=q[np.argsort(np.arctan2(*(q-c).T[::-1]))]
    return np.roll(q,-int(np.argmin(q.sum(1))),0)

def overlap(a,b):
    """Shared part of two boxes, 0 to 1."""
    w=min(a[2],b[2])-max(a[0],b[0]);h=min(a[3],b[3])-max(a[1],b[1])
    if w<=0 or h<=0:return 0.
    s=w*h;return s/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-s)

def bounds(q):return [*q.min(0),*q.max(0)]

def corners(img,box):
    """Four corners of a plate inside its box, and how far to trust them (0 to 1)."""
    H,W=img.shape[:2];w,h=box[2]-box[0],box[3]-box[1];pad=max(3,h*.22)
    u,v=max(0,int(box[0]-pad)),max(0,int(box[1]-pad));U,V=min(W,int(box[2]+pad)+1),min(H,int(box[3]+pad)+1)
    r=max(.2,min(6,120/h));crop=cv.resize(img[v:V,u:U],None,fx=r,fy=r,interpolation=cv.INTER_AREA if r<1 else cv.INTER_CUBIC)
    want=(np.array(box)-[u,v,u,v])*r;gray=cv.GaussianBlur(cv.cvtColor(crop,cv.COLOR_BGR2GRAY),(5,5),0);sat=cv.cvtColor(crop,cv.COLOR_BGR2HSV)[:,:,1]
    x0,y0,x1,y1=want.astype(int);inner=gray[max(0,y0):y1,max(0,x0):x1]
    if inner.size<40:return ordered([[box[0],box[1]],[box[2],box[1]],[box[2],box[3]],[box[0],box[3]]]),.1
    level=cv.threshold(inner,0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)[0];best=None;glue=cv.getStructuringElement(cv.MORPH_RECT,(5,5))
    masks=[gray>level,gray>level*.8+51,gray>level*1.25,gray<=level]
    if np.median(sat[max(0,y0):y1,max(0,x0):x1])>70:masks.append(sat>60)
    for m in masks:
        for n in (0,1):
            q=m.astype(np.uint8)*255
            if n:q=cv.morphologyEx(q,cv.MORPH_OPEN,glue)   # cut thin bridges to a bright bumper
            for c in cv.findContours(q,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]:
                hull=cv.convexHull(c);area=cv.contourArea(hull)
                if area<.45*(want[2]-want[0])*(want[3]-want[1]):continue
                for e in (.02,.035,.05):
                    p=cv.approxPolyDP(hull,e*cv.arcLength(hull,True),True)
                    if len(p)==4:break
                p=ordered(p if len(p)==4 else cv.boxPoints(cv.minAreaRect(hull)));fill=area/max(1,cv.contourArea(p));s=overlap(bounds(p),want)*min(fill,1/max(fill,.01))
                if best is None or s>best[0]:best=s,p
    if best and best[0]>.8:return (best[1]/r+[u,v]).astype(np.float32),min(1.,best[0]**2)
    # No clear edge, for example a white plate on a white car: follow the line of the letters.
    tops=[];ends=[]
    dark=cv.adaptiveThreshold(gray,255,cv.ADAPTIVE_THRESH_MEAN_C,cv.THRESH_BINARY_INV,51,9)
    n,_,stat,_=cv.connectedComponentsWithStats(dark)
    for x,y,a,b,s in stat[1:]:
        if .3*(y1-y0)<b<.95*(y1-y0) and a<b*1.3 and x>=x0-3 and x+a<=x1+3:tops.append((x+a/2,y));ends.append((x+a/2,y+b))
    slope=0
    if len(tops)>=4 and np.ptp([t[0] for t in tops])>.35*(x1-x0):slope=float(np.median([np.polyfit(*np.array(k).T,1)[0] for k in (tops,ends)]))
    slope=slope if abs(slope)<.6 else 0;w,h=want[2]-want[0],want[3]-want[1];drop=slope*w;t=max(h*.45,h-abs(drop));up=max(0,-drop);p=np.float32([[0,up],[w,up+drop],[w,up+drop+t],[0,up+t]])
    p[:,1]*=h/max(1,np.ptp(p[:,1]));p,sure=snap(gray,p+want[:2]);return (p/r+[u,v]).astype(np.float32),.25+.45*sure

def straight(at,strength,reach):
    """Line position = a*t+b through the strongest edges of one side. at: positions, strength: pixels of edge per position."""
    n=len(strength);t=np.linspace(-1,1,n);best=(0,0.,0.)
    top=np.argsort(-strength,1)[:,:3];first=[(i,int(j)) for i in range(0,n//2,2) for j in top[i]];last=[(i,int(j)) for i in range(n//2,n,2) for j in top[i]]
    for i,j in first:
        for k,l in last:
            a=(at[l]-at[j])/(t[k]-t[i]);b=at[j]-a*t[i]
            if abs(a)>reach*.8 or abs(b)>reach:continue
            pos=np.rint((a*t+b-at[0])/(at[1]-at[0])).astype(int);ok=(pos>=1)&(pos<len(at)-1)
            if ok.mean()<.8:continue
            row=np.arange(n)[ok];v=np.minimum(np.maximum(np.maximum(strength[row,pos[ok]],strength[row,pos[ok]-1]),strength[row,pos[ok]+1]),60).sum()/n*(1-.25*abs(b)/reach)
            if v>best[0]:best=v,a,b
    return best

def snap(gray,q):
    """Move each side of a rough outline onto the nearest long straight edge. Returns the corners and how clear the edges are."""
    q=np.asarray(q,np.float32);high=(np.linalg.norm(q[3]-q[0])+np.linalg.norm(q[2]-q[1]))/2;reach=high*.3;lines=[];clear=[];at=np.arange(-reach,reach+1,1.)
    for i in range(4):
        a,b=q[i],q[(i+1)%4];d=b-a;long=np.linalg.norm(d);d=d/max(long,1);out=np.float32([d[1],-d[0]]);t=np.linspace(.06,.94,28)
        xy=(a+np.outer(t*long,d))[:,None]+at[None,:,None]*out;f=cv.remap(gray,xy.astype(np.float32),None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).astype(np.float32)
        g=np.abs(cv.Sobel(f,cv.CV_32F,1,0,ksize=3))/8*2;v,m,c=straight(at,g,reach);end=a+d*long*np.array([.06,.94])[:,None]
        lines.append((end[0]+out*(c-m),end[1]+out*(c+m)));clear.append(v)
    # A plate has parallel ends. When one end follows a shadow instead, it takes the direction of the clearer one.
    way=[(b-a)/max(1e-6,np.linalg.norm(b-a)) for a,b in lines]
    if abs(way[1]@way[3])<.978:
        good,bad=(1,3) if clear[1]>clear[3] else (3,1);a,b=lines[bad];mid=(a+b)/2;lines[bad]=(mid+way[good]*high/2,mid-way[good]*high/2);clear[bad]*=.5
    pts=[]
    for i in range(4):
        (a,b),(c,d)=lines[i-1],lines[i];u,v=b-a,d-c;k=u[0]*v[1]-u[1]*v[0]
        if abs(k)<1e-6:return q,0.
        pts.append(a+u*((c-a)[0]*v[1]-(c-a)[1]*v[0])/k)
    p=np.float32(pts);same=overlap(bounds(p),bounds(q));return (p,min(1.,min(clear)/18)) if same>.55 and cv.isContourConvex(p) else (q,0.)

def paint_of(img,q):
    """Background and letter colour of the real plate."""
    p=cv.warpPerspective(img,cv.getPerspectiveTransform(q.astype(np.float32),np.float32([[0,0],[96,0],[96,24],[0,24]])),(96,24),flags=cv.INTER_AREA)[3:-3,5:-5].reshape(-1,3)
    y=p@np.float32([.114,.587,.299]);lo,mid,hi=np.percentile(y,(6,50,94));bright=hi-mid<mid-lo   # letters cover less than half of a plate
    back=p[np.abs(y-mid)<=max(6,(hi-lo)*.18)].mean(0);ink=p[y<=lo].mean(0) if bright else p[y>=hi].mean(0)
    return np.concatenate([back,ink,p[y>=hi].mean(0)])

# ---- following it through a clip
class Track:
    """Place of the main plate in the source frames start to end. at(k) gives corners (0 to 1), strength and colours, or None."""
    hand=False   # True = 사용자가 직접 놓은 번호판 (Hand)
    def __init__(self,path,start,end,check=lambda:None):
        model=session(check);self.start=start;self.rows=[];cap=cv.VideoCapture(str(path))
        try:
            cap.set(cv.CAP_PROP_POS_FRAMES,start);fps=cap.get(cv.CAP_PROP_FPS) or 30;step=max(1,round(fps/8));poly=prev=None;miss=0;chain=0
            seen=[];moves=[];chains=[];sizes=[]   # measurements, movement from the frame before, and unbroken stretches
            for k in range(end-start+1):
                check();ok,f=cap.read()
                if not ok:break
                H,W=f.shape[:2];r=min(1,960/max(W,H));gray=cv.cvtColor(cv.resize(f,(round(W*r),round(H*r)),interpolation=cv.INTER_AREA) if r<1 else f,cv.COLOR_BGR2GRAY);m=None
                if poly is not None:
                    m=shift(prev,gray,poly*r)
                    if m is not None:m[:2,2]/=r;poly=cv.transform(poly[None],m[:2])[0]
                if k%step==0 or poly is not None and m is None:
                    found=detect(f,model);best=None
                    if found:
                        big=max(found,key=lambda b:(b[2]-b[0])*(b[3]-b[1]));best=big
                        if poly is not None:
                            # Stay with the same car, unless a much larger plate comes in.
                            same=max(found,key=lambda b:overlap(b,bounds(poly)));own=bounds(poly)
                            if overlap(same,own)>.15 and (big[2]-big[0])<1.8*(same[2]-same[0]):best=same
                            elif m is not None and (big[2]-big[0])<1.8*(own[2]-own[0]):best=None
                    if best is not None:
                        q,trust=corners(f,best)
                        if poly is None or m is None or overlap(best,bounds(poly))<=.15:chain+=1;m=None
                        poly=q;miss=0;seen.append((k,q,trust,paint_of(f,q)))
                    else:
                        miss+=1
                        if miss>3 or m is None:poly=None;m=None
                moves.append(m);chains.append(chain if poly is not None else -k-1);prev=gray;sizes=[W,H]
        finally:cap.release()
        self.found=bool(seen)
        if seen:self.smooth(seen,moves,chains,np.float32(sizes),step,fps)
    def smooth(self,seen,moves,chains,size,step,fps):
        """Average the measurements near each frame after moving them there. This stops the text from trembling."""
        # Letters are darker than the plate, or lighter, for the whole clip. A few dark pictures do not change that.
        gray=np.float32([.114,.587,.299]);dark=sum(t if c[:3]@gray>=c[3:6]@gray else -t for *_,t,c in seen)>=0
        seen=[(j,q,t,c if (c[:3]@gray>=c[3:6]@gray)==dark else np.concatenate([c[3:6],c[:3],c[6:]])) for j,q,t,c in seen]
        n=len(moves);whole=[np.eye(3)]
        for m in moves[1:]:whole.append((m if m is not None else np.eye(3))@whole[-1])
        reach=max(step*2,round(fps*.22));rows=[None]*n
        for k in range(n):
            near=[(j,q,t,c) for j,q,t,c in seen if abs(j-k)<=reach and chains[j]==chains[k]]
            if not near:continue
            gap=min(abs(j-k) for j,*_ in near);w=np.array([t*math.exp(-((j-k)/(reach*.6))**2) for j,_,t,_ in near]);w/=w.sum();base=whole[k]
            q=sum(a*cv.perspectiveTransform(q[None].astype(np.float64),base@np.linalg.inv(whole[j]))[0] for a,(j,q,_,_) in zip(w,near))
            rows[k]=[q/size,np.clip(1.6-gap/reach,0,1),sum(a*c for a,(*_,c) in zip(w,near))]
        self.rows=rows
        # One shape for the letters in the whole clip, else they would breathe.
        e=[(np.linalg.norm((r[0][1]-r[0][0])*size)+np.linalg.norm((r[0][2]-r[0][3])*size))/max(1,np.linalg.norm((r[0][3]-r[0][0])*size)+np.linalg.norm((r[0][2]-r[0][1])*size)) for r in rows if r]
        self.shape=float(np.clip(np.percentile(e,75),1.2,5.6));self.size=size
        self.wide=[np.ptp(r[0][:,0])*size[0]/min(size[0],size[1]*9/16) if r else 0 for r in rows]   # share of the picture width a viewer sees
    def at(self,k,least=0):
        k-=self.start
        if not self.found or not 0<=k<len(self.rows) or self.rows[k] is None:return None
        q,a,c=self.rows[k];a*=float(np.clip((self.wide[k]*100/least-.94)/.12,0,1)) if least else 1   # comes in softly when the plate becomes large enough
        near=[self.rows[j] for j in (k-1,k+1) if 0<=j<len(self.rows) and self.rows[j]]
        go=(near[-1][0].mean(0)-near[0][0].mean(0))/2 if len(near)==2 else np.zeros(2)
        return (q,a,c,go) if a>.01 else None

def shift(prev,cur,poly):
    """Movement of the picture around the plate as a 3x3 matrix, or None when it cannot be followed."""
    mask=np.zeros_like(prev);cv.fillPoly(mask,[np.rint(poly).astype(np.int32)],255);mask=cv.dilate(mask,np.ones((13,13),np.uint8))
    p=cv.goodFeaturesToTrack(prev,80,.01,3,mask=mask)
    if p is None or len(p)<5:return None
    q,ok,err=cv.calcOpticalFlowPyrLK(prev,cur,p,None,winSize=(21,21),maxLevel=4);use=(ok.ravel()>0)&(err.ravel()<34)
    if use.sum()<5:return None
    m,good=cv.estimateAffinePartial2D(p[use],q[use],ransacReprojThreshold=2.)
    if m is None or good.sum()<max(5,use.sum()*.45) or not .8<np.linalg.norm(m[0,:2])<1.25:return None
    return np.vstack([m,[0,0,1]])

_reels=OrderedDict()   # 방금 읽은 구간의 작은 흑백 장면. 직접 놓기 창에서 고칠 때마다 영상을 다시 읽지 않게 합니다
def reel(path,low,high,check=lambda:None):
    """low~high 프레임의 작은 흑백 장면, 장면의 빛, 원본 크기."""
    key=str(path),Path(path).stat().st_mtime_ns,low,high;old=_reels.get(key)
    if old:return old
    cap=cv.VideoCapture(str(path));grays=[];lights=[];W=H=0
    try:
        cap.set(cv.CAP_PROP_POS_FRAMES,low);most=960 if high-low<300 else 640
        for _ in range(low,high+1):
            check();ok,f=cap.read()
            if not ok:break
            H,W=f.shape[:2];r=min(1,most/max(W,H));f=cv.resize(f,(round(W*r),round(H*r)),interpolation=cv.INTER_AREA) if r<1 else f
            grays.append(cv.cvtColor(f,cv.COLOR_BGR2GRAY));lights.append(daylight(f))
    finally:cap.release()
    _reels[key]=out=(grays,lights,W,H)
    while len(_reels)>2:_reels.popitem(last=False)
    return out

class Hand(Track):
    """직접 놓은 자리를 따라갑니다. 번호판 모델을 쓰지 않고, 놓은 장면에서 앞뒤로 차의 무늬를 따라 움직입니다.
    여러 장면에 놓았으면(spots) 놓은 장면은 그대로 두고, 그 사이는 양쪽에서 따라온 자리를 섞어 잇습니다."""
    def __init__(self,path,start,end,spots,check=lambda:None):
        self.start=start;self.rows=[None]*(end-start+1);self.found=self.whole=False;self.hand=True;self.shape=RATIO
        cap=cv.VideoCapture(str(path));most=HAND*(cap.get(cv.CAP_PROP_FPS) or 30);cap.release()
        spots=sorted((s for s in spots if max(start-s['frame'],s['frame']-end)<=most),key=lambda s:s['frame'])
        if not spots:return
        low,high=min(start,spots[0]['frame']),max(end,spots[-1]['frame']);grays,lights,W,H=reel(path,low,high,check);spots=[s for s in spots if s['frame']-low<len(grays)]
        if not spots:return
        size=np.float32(grays[0].shape[::-1]);self.size=np.float32([W,H]);homes=[s['frame'] for s in spots];quads=[np.float32(s['pts'])*size for s in spots]
        last=low+len(grays)-1;ahead=[self.follow(grays,low,q,h,1,(homes+[max(end,h)])[n+1],check) for n,(h,q) in enumerate(zip(homes,quads))]
        back=[self.follow(grays,low,q,h,-1,homes[n-1] if n else min(start,h),check) for n,(h,q) in enumerate(zip(homes,quads))]
        places={**back[0],**ahead[-1]}
        for n,(h,g) in enumerate(zip(homes,homes[1:])):
            f,b=ahead[n],back[n+1];x,y=min(b),max(f)   # 양쪽에서 따라온 자리가 겹치는 구간 x~y에서 서서히 넘어갑니다
            for k in range(h,g+1):
                if x<=y:v=np.clip((k-x)/max(1,y-x),0,1);places[k]=f[k] if k<x else b[k] if k>y else f[k]*(1-v)+b[k]*v
                else:v=(k-y)/(x-y);places[k]=f[k] if k<=y else b[k] if k>=x else f[y]*(1-v)+b[x]*v   # 둘 다 놓친 사이는 곧게 잇습니다
            places[h],places[g]=quads[n],quads[n+1]
        # 가까운 장면끼리 평균을 내어 떨림을 줄입니다.
        for k in range(start,min(end,last)+1):
            if k not in places:continue
            reach=min(3,k-min(places),max(places)-k);near=range(k-reach,k+reach+1)   # 양쪽을 똑같이 써야 움직이는 차보다 늦지 않습니다
            w=np.array([math.exp(-((j-k)/1.6)**2) for j in near]);w/=w.sum()
            light=np.mean(lights[max(0,k-low-6):k-low+7],0);self.rows[k-start]=[sum(a*places[j] for a,j in zip(w,near))/size,1.,np.concatenate([light*.95,light*.12,light])]
        self.found=any(self.rows);self.whole=all(self.rows);quad=quads[0]
        wide=(np.linalg.norm(quad[1]-quad[0])+np.linalg.norm(quad[2]-quad[3]))/max(1,np.linalg.norm(quad[3]-quad[0])+np.linalg.norm(quad[2]-quad[1]))
        self.shape=spots[0].get('shape') or hand_shape(wide);self.wide=[np.ptp(r[0][:,0])*W/min(W,H*9/16) if r else 0 for r in self.rows]
    @staticmethod
    def follow(grays,low,quad,home,way,stop,check):
        """home 장면의 네 모서리를 way(1 또는 -1) 쪽으로 stop까지 따라간 자리들. 놓치면 거기서 멈춥니다."""
        # 바로 앞 장면에서 어림한 뒤 기준 장면과 다시 맞춰서, 오래 따라가도 조금씩 밀리지 않게 합니다.
        moves={home:np.eye(3)};places={home:np.float64(quad)};key=home;k=home+way
        while 0<=k-low<len(grays) and (k-stop)*way<=0:
            check();last=moves[k-way];step=fit(grays[k-way-low],grays[k-low],quad,last,last)
            if step is None:break
            new=step if key==k-way else fit(grays[key-low],grays[k-low],quad,moves[key],step,True)
            if new is None:key=k-way;new=step
            q=cv.perspectiveTransform(quad[None],new)[0]
            if not cv.isContourConvex(q.astype(np.float32)) or not .02<cv.contourArea(q.astype(np.float32))/cv.contourArea(quad)<50:break
            moves[k]=new;places[k]=np.float64(q)
            if not .7<math.sqrt(abs(np.linalg.det(new[:2,:2]@np.linalg.inv(moves[key][:2,:2]))))<1.4:key=k
            k+=way
        return places
    def at(self,k,least=0):return super().at(k)   # 직접 놓은 번호판은 작아도 나옵니다

def hand_shape(wide):
    """비스듬히 놓으면 글자도 함께 좁아지도록 실제 번호판 비율을 씁니다. 짧게 놓으면 미국식 비율입니다."""
    return RATIO if wide>2.3 else SHORT

def daylight(f):
    """이 장면의 빛을 받은 흰 판의 색(BGR)을 어림합니다."""
    p=f[::8,::8].reshape(-1,3).astype(np.float32);y=p@np.float32([.114,.587,.299]);v=float(np.clip(np.percentile(y,75)*1.9,45,232))
    return v*(.85+.15*np.clip(p.mean(0)/max(1,y.mean()),.7,1.3))

def fit(a,b,quad,ma,guess,strict=False):
    """장면 a의 번호판 둘레를 장면 b에서 찾습니다. ma, guess = 놓은 장면에서 a와 b로 가는 3x3 행렬. 못 찾으면 None."""
    q=cv.perspectiveTransform(quad[None],ma)[0];c=q.mean(0);u,v=q[1]-q[0]+q[2]-q[3],q[3]-q[0]+q[2]-q[1];u=u/2;v=v/2   # 가로와 세로 방향
    high=max(np.linalg.norm(v),np.linalg.norm(u)*.2,10);v=v/max(1e-6,np.linalg.norm(v))*high
    # 번호판이 화면에 크게 보이면 번호판 바로 둘레만 봅니다. 보닛에 비친 나무는 차와 다르게 움직여서 모양을 비틉니다.
    big=np.linalg.norm(u)>.33*min(a.shape);x,top,low=(.52,.5,.6) if big else (.95,2.2,1.2);area=np.float32([c-u*x-v*top,c+u*x-v*top,c+u*x+v*low,c-u*x+v*low]);mask=np.zeros_like(a);cv.fillPoly(mask,[np.rint(area).astype(np.int32)],255)   # 아래쪽은 도로라서 덜 봅니다
    p=cv.goodFeaturesToTrack(a,400 if big else 160,.002 if big else .004,4 if big else 3,mask=mask,blockSize=5)
    if p is None or len(p)<8:return None
    # b를 예상한 만큼 되돌려 놓고 남은 차이만 잽니다. 크기가 달라져도 맞출 수 있습니다.
    go=guess@np.linalg.inv(ma);h,w=a.shape;back=cv.warpPerspective(b,go,(w,h),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP)
    lk=dict(winSize=(21,21),maxLevel=3);d,ok,err=cv.calcOpticalFlowPyrLK(a,back,p,None,**lk);e,ok2,_=cv.calcOpticalFlowPyrLK(back,a,d,None,**lk)
    use=(ok.ravel()>0)&(ok2.ravel()>0)&(np.abs(e-p).reshape(-1,2).max(1)<.8)&(err.ravel()<30)
    if use.sum()<max(8,len(p)*.3*strict):return None
    p,d=p[use],d[use];full=strict and use.sum()>=25 and np.linalg.norm(u)>60
    if big and strict and use.sum()>=60:
        # 가까이 찍은 번호판은 원근까지 맞춥니다.
        m,good=cv.findHomography(p,d,cv.RANSAC,1.5)
        if m is not None and good.sum()>=max(40,use.sum()*.5) and np.abs(m[2,:2]).max()*max(a.shape)<.35 and .75<math.sqrt(abs(np.linalg.det(m[:2,:2])))<1.33:return go@m@ma
    m,good=(cv.estimateAffine2D if full else cv.estimateAffinePartial2D)(p,d,ransacReprojThreshold=1.5)
    if m is None or good.sum()<max(7,use.sum()*(.5 if strict else .4)) or not .75<math.sqrt(abs(np.linalg.det(m[:,:2])))<1.33:return None
    return go@np.vstack([m,[0,0,1]])@ma

def find(tl,s,check=lambda:None,wait=True):
    """클립의 번호판 자리. 직접 놓은 자리가 먼저이고, 거기까지 따라갈 수 없으면 모델로 찾습니다."""
    spots=anchors(tl,s)
    if spots:
        t=track(s['file'],s['start'],s['frames'],check,wait,spots)
        if t is None or t.found:return t
    return track(s['file'],s['start'],s['frames'],check,wait)

def stamp(tl,file,k,f,check=lambda:None,least=None,clip=None):
    """추가 장면(인트로, 3분할, 엔딩)에 쓸 사진 f에 번호판 문구를 넣습니다. f = 영상의 k번째 프레임(크기는 달라도 됨).
    clip = 그 장면이 든 클립. 미리보기에서 이미 따라갔으면 그 결과를 써서 빨리 끝납니다.
    그림과, 번호판이 들어갔는지를 돌려줍니다. 그 영상의 클립에서 모두 껐으면 넣지 않습니다."""
    s=dict(file=str(file),start=int(k),frames=1);cfg=active(tl,s);own=[q.get('plate_off') for q in tl['shots'] if q['file']==s['file']]
    if not cfg or own and all(own):return f,False
    try:t=clip and find(tl,clip,wait=False) or find(tl,s,check);spot=t.at(s['start'],cfg['least'] if least is None else least) if t.found else None
    except (ValueError,OSError):return f,False   # 모델이 없어도 추가 장면은 만듭니다
    return (draw(f,(*spot[:3],np.zeros(2)),cfg,t.shape,{},t.hand),True) if spot else (f,False)

def track(path,start,frames,check=lambda:None,wait=True,spot=None):
    """Track of a clip. wait=False only returns a finished one. spot = 직접 놓은 자리들."""
    p=Path(path);key=str(p),p.stat().st_mtime_ns,start,frames,repr(spot)
    if key in _tracks:_tracks.move_to_end(key);return _tracks[key]
    if not wait:return None
    # The preview and the player may want the same clip at once. One searches, the other waits.
    while not _work.acquire(timeout=.1):check()
    try:
        if key not in _tracks:
            _tracks[key]=Hand(path,start,start+frames-1,spot,check) if spot else Track(path,start,start+frames-1,check)
            while len(_tracks)>400:_tracks.popitem(last=False)
        return _tracks[key]
    finally:_work.release()

# ---- drawing
def texture(text,shape,back,ink):
    """Flat plate with the text, 160 pixels high, and its soft outline."""
    H=160;W=round(H*shape);s=2;pic=Image.new('RGB',(W*s,H*s),tuple(int(v) for v in back[::-1]));d=ImageDraw.Draw(pic);ink=tuple(int(v) for v in ink[::-1])
    d.rounded_rectangle((5*s,5*s,(W-5)*s,(H-5)*s),14*s,outline=ink,width=4*s)
    f=ImageFont.truetype(titles.font_file('맑은 고딕 굵게',text),200*s);x,y,X,Y=f.getbbox(text);q=Image.new('L',(X-x+4,Y-y+4));ImageDraw.Draw(q).text((2-x,2-y),text,font=f,fill=255)
    # The letters fill the plate. They may become narrower or a little wider, as on real plates.
    room=(W-44)*s,(H-50)*s;h=room[1];w=q.width*h/q.height;squeeze=min(1.25,room[0]/w)
    if squeeze<.6:h=h*squeeze/.6;squeeze=.6
    w=max(1,round(q.width*h/q.height*squeeze));q=q.resize((w,max(1,round(h))),Image.LANCZOS)
    pic.paste(Image.new('RGB',q.size,ink),((W*s-w)//2,(H*s-q.height)//2),q)
    a=Image.new('L',pic.size);ImageDraw.Draw(a).rounded_rectangle((0,0,W*s-1,H*s-1),18*s,fill=255)
    return [np.asarray(k.resize((W,H),Image.LANCZOS)) for k in (pic,a)]

def draw(img,place,cfg,shape,cache,hand=False):
    """Put the text on the plate in a source frame. hand = 가릴 번호판이 없으므로 놓은 크기 그대로 그리고 옅은 그림자를 더합니다."""
    if place is None:return img
    q,alpha,tone,go=place;H,W=img.shape[:2];q=(q*[W,H]).astype(np.float32);c=q.mean(0);q=q if hand else c+(q-c)*np.float32([1.05,1.12])   # hides the old edge
    back,ink,white=tone[:3],tone[3:6],tone[6:];style=STYLES[cfg['style']]
    if style:
        # A chosen colour gets the light of the scene, so it is not brighter at night.
        light=float(np.clip(white.max()/235,.12,1.05));back,ink=(np.clip(np.float32(k)*light,0,255) for k in style)
    elif np.abs(back-ink).max()<45:ink=back*.25 if back.mean()>70 else np.clip(back+110,0,255)   # keep the text readable
    key=cfg['text'],cfg['style'],tuple(np.rint(back/6)),tuple(np.rint(ink/6))
    if key not in cache:
        cache[key]=texture(cfg['text'],shape,back,ink)
        while len(cache)>40:cache.pop(next(iter(cache)))
    pic,mask=cache[key];pic=pic[:,:,::-1]
    tall=max(np.linalg.norm(q[3]-q[0]),np.linalg.norm(q[2]-q[1]));r=min(1,tall*1.5/len(pic))
    if r<1:pic,mask=(cv.resize(k,None,fx=r,fy=r,interpolation=cv.INTER_AREA) for k in (pic,mask))
    move=go*[W,H]*.4;move*=min(1,.3*float(np.ptp(q[:,0]))/max(1e-6,float(np.hypot(*move))));far=float(np.hypot(*move));pad=int(6+far+(tall*.5 if hand else 0));u,v=np.maximum(0,np.floor(q.min(0)).astype(int)-pad);U,V=np.minimum([W,H],np.ceil(q.max(0)).astype(int)+pad)
    if U-u<2 or V-v<2:return img
    h,w=mask.shape;m=cv.getPerspectiveTransform(np.float32([[0,0],[w,0],[w,h],[0,h]]),q-np.float32([u,v]));area=(int(U-u),int(V-v))
    pic=cv.warpPerspective(np.ascontiguousarray(pic),m,area,flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE);mask=cv.warpPerspective(np.ascontiguousarray(mask),m,area,flags=cv.INTER_LINEAR)
    if far>2:
        # The text gets the same motion blur as the car.
        n=int(far)|1;line=np.zeros((n,n),np.float32);d=move/far*(n//2);cv.line(line,tuple(int(round(n//2-t)) for t in d),tuple(int(round(n//2+t)) for t in d),1.);line/=line.sum()
        pic,mask=cv.filter2D(pic,-1,line,borderType=cv.BORDER_REPLICATE),cv.filter2D(mask,-1,line)
    a=(mask.astype(np.float32)*(alpha/255))[:,:,None];out=img.copy()
    if hand:
        # 차체에 붙은 것처럼 보이게 아래쪽에 옅은 그림자를 넣습니다.
        dark=cv.GaussianBlur(cv.warpAffine(a,np.float32([[1,0,0],[0,1,tall*.07]]),area),(0,0),max(.6,tall*.07));out[v:V,u:U]=np.rint(out[v:V,u:U]*(1-.5*dark[:,:,None])).astype(np.uint8)
    out[v:V,u:U]=np.rint(out[v:V,u:U]*(1-a)+pic*a).astype(np.uint8);return out
