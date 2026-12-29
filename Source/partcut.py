"""'후미등 전환' and '휠 전환': the next scene flies in and the current scene stays visible only through its tail light or wheel arch.

The part is found in the first picture of the next clip by the car-part model that also drives the car lights (car_ai.py).
A place drawn by hand (shot['spot']) is used first. Without either, a soft shape in the middle of the picture is used.
"""
import math
from collections import OrderedDict
import cv2 as cv
import numpy as np
import car_ai,parts,quality,wheels
from carzoom import settle,smear

TAIL,WHEEL='후미등 전환','휠 전환'
KINDS={TAIL:'후미등',WHEEL:'바퀴'}   # effect name -> part name in car_ai
NAMES=tuple(KINDS)
SPOTS={**KINDS,**{k:'바퀴' for k in wheels.NAMES}}   # 위치를 직접 그릴 수 있는 효과. 바퀴 효과는 전환이 아니라 이 클립의 바퀴입니다
OUT=.34   # seconds before the cut
INN=.1    # seconds the new scene stays a little blurred after the cut
_found=OrderedDict()   # finished searches: (file, picture, part) -> outline or None

def clean(x):
    """Checked places drawn by hand: {effect name: dict(start = picture they were drawn on, pts = outline 0 to 1)}."""
    out={}
    for k in SPOTS:
        r=x.get(k) if isinstance(x,dict) else None
        if isinstance(r,dict) and type(r.get('start'))==int and r['start']>=0:
            z=parts.clean([dict(pts=r.get('pts'))])
            if z:out[k]=dict(start=r['start'],pts=z[0]['pts'])
    return out

def picture(path,k):
    """Picture k of a video, uncut."""
    cap=cv.VideoCapture(str(path))
    try:
        cap.set(cv.CAP_PROP_POS_FRAMES,k);ok,f=cap.read()
    finally:cap.release()
    if not ok:raise ValueError('프레임을 읽을 수 없습니다.')
    return f

def search(path,start,name,f=None):
    """Outline (points 0 to 1) of the largest matching part in the picture, or None. Raises ValueError without the model."""
    key=str(path),start,name
    if key not in _found:
        f=picture(path,start) if f is None else f
        best=max((p for _,_,p in car_ai.detect(f,[SPOTS[name]])),key=lambda p:cv.contourArea(p.astype('f')),default=None)
        if best is not None:
            h,w=f.shape[:2];hull=cv.convexHull((best*[w,h]).astype('f')).reshape(-1,2)
            inside=(best>.01).all() and (best<.99).all()
            if SPOTS[name]=='바퀴' and inside and len(hull)>=5:
                # A complete wheel becomes a clean oval. One cut off by the picture edge keeps its outline.
                (x,y),(a,b),turn=cv.fitEllipse(hull);hull=cv.ellipse2Poly((round(x),round(y)),(round(a/2),round(b/2)),round(turn),0,360,6).astype('f')
            best=(hull/[w,h]).clip(0,1)
        _found[key]=best
        while len(_found)>200:_found.popitem(last=False)
    return _found[key]

def moved(path,spot,start):
    """A place drawn by hand follows the car when the clip now begins at another picture."""
    pts=np.array(spot['pts'],'f')
    if spot['start']==start:return pts
    try:a,b=[cv.cvtColor(f,cv.COLOR_BGR2GRAY) for f in (picture(path,spot['start']),picture(path,start))]
    except ValueError:return pts
    r=464/max(a.shape);size=[round(a.shape[1]*r),round(a.shape[0]*r)];a,b=(cv.resize(v,size,interpolation=cv.INTER_AREA) for v in (a,b))
    new=parts.follow(a,b,pts*np.array(size,'f'))
    return pts if new is None else (new/size).clip(0,1)

def outline(shot,name,f=None):
    """Outline in the first picture of a clip and how it was found: '직접', '자동' or '' for the middle of the picture."""
    spot=(shot.get('spot') or {}).get(name)
    if spot:return moved(shot['file'],spot,shot['start']),'직접'
    try:p=wheels.shown(shot,name,picture(shot['file'],shot['start']) if f is None else f) if name in wheels.NAMES else search(shot['file'],shot['start'],name,f)
    except (ValueError,ImportError,OSError):p=None   # no model on this PC
    return (p,'자동') if p is not None else (None,'')

def place(p,iw,ih,w,h,mode):
    """White shape on black in the output picture, before zoom. Follows the same crop as engine.fit."""
    r=(max if mode=='중앙 크롭' or abs(iw/ih-w/h)<.002 else min)(w/iw,h/ih)
    m=np.zeros((h,w,3),np.uint8);q=(np.asarray(p)-.5)*[iw*r,ih*r]+[w/2,h/2]
    cv.fillPoly(m,[np.rint(q*16).astype(np.int32)],(255,)*3,cv.LINE_AA,4);return m

def middle(name,w,h):
    """Shape for a scene where the part was not found."""
    m=np.zeros((h,w,3),np.uint8);s=min(w,h);size=(round(s*.24),)*2 if name==WHEEL else (round(s*.24),round(s*.09))
    cv.ellipse(m,(w//2,h//2),size,0,0,360,(255,)*3,-1,cv.LINE_AA);return m

def usable(m):
    """True when enough of the shape is inside the picture."""
    return .0008<float((m[:,:,0]>127).mean())<.7

def opening(mask):
    """Centre of the shape and the enlargement at which it covers the whole picture."""
    h,w=mask.shape;r=90/max(w,h);x,y=np.mgrid[0:1:9j,0:1:13j]
    n=cv.moments((mask>.5).astype(np.uint8),True);cx,cy=n['m10']/n['m00'],n['m01']/n['m00'];z=1.3
    edge=np.stack([(x-.5)*w,(y-.5)*h],-1).reshape(-1,2)
    while z<30:
        q=edge/z+[cx,cy];i=np.rint(q).astype(int)
        # Places outside the next picture count as covered when the shape reaches that edge.
        if (mask[i[:,1].clip(0,h-1),i[:,0].clip(0,w-1)]>.5).all():break
        z*=1.12
    return cx,cy,z

def draw(old,new,mask,name,p,power):
    """One picture of the transition. p runs from 0 to 1. At 1 the next scene stands at its real size."""
    h,w=old.shape[:2];cx,cy,far=opening(mask);z=far**((1-p)**1.7)
    # The shape starts around the middle of the picture and moves to its real place while the scene shrinks.
    t=(1/z-1/far)/(1-1/far);x,y=w/2+(cx-w/2)*t,h/2+(cy-h/2)*t
    m=np.float32([[z,0,x-z*cx],[0,z,y-z*cy]])
    big=cv.warpAffine(new,m,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    hole=cv.warpAffine(mask,m,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    speed=power*.01*(1-p)**.8;k=.22*speed
    if k>.005:big=smear(big,k,x,y);hole=smear(hole,k*.5,x,y)
    ys,xs=np.nonzero(mask>.5);top,tall=(ys.min()-cy)*z+y,(ys.max()-ys.min()+1)*z;wide=(xs.max()-xs.min()+1)*z
    if name==WHEEL:
        # The wheel rolls into the arch from the left and fills it. A wheel cut off by the right edge of the picture
        # comes from the right instead, because its straight side would show.
        side=1 if xs.max()>=w-3 and xs.min()>2 else -1
        q=min(1,p/.9);shift=np.float32([[1,0,side*wide*1.05*(1-q)**1.6],[0,1,0]])
        cover=cv.warpAffine(hole,shift,(w,h),flags=cv.INTER_LINEAR);wheel=cv.warpAffine(big,shift,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
        b=max(1,round(w*.1*speed*(1-q)**.5))
        if b>1:cover=cv.blur(cover,(b,1));wheel=cv.blur(wheel,(b,1))
        a=cv.merge([cv.subtract(hole,cover).clip(0,1)]*3);b=cv.merge([np.minimum(hole,cover)]*3)
        return np.rint(old*a+wheel*b+big*(1-a-b)).clip(0,255).astype(np.uint8)
    # The real light appears from top to bottom at the end.
    front=(p-.55)/.45*1.35;v=(np.arange(h,dtype=np.float32)-top)/tall
    hole=hole*np.clip((v-front)/.35+1,0,1)[:,None]
    a=cv.merge([hole]*3);return np.rint(old*a+big*(1-a)).clip(0,255).astype(np.uint8)
