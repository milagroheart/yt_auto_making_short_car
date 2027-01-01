"""Effects at the beginning of a clip: '색 전후' (grey turns into rich colour) and '설계도 스캔' (a light turns a neon drawing into the real car)."""
from functools import lru_cache
import cv2 as cv
import numpy as np
import surge   # 세기 100%를 넘긴 값 다루기

COLOR,SCAN='색 전후','설계도 스캔'
NAMES=(COLOR,SCAN)
SECONDS={COLOR:1.15,SCAN:.95}

def progress(name,age,length):
    """0 to 1. Short clips run faster, so the result can still be seen before the cut."""
    return min(1,max(0,age/min(SECONDS[name],max(.05,length*.7))))

def smooth(v):v=min(1,max(0,v));return v*v*(3-2*v)

def apply(img,cfg,power,ctx):
    if 'age' not in ctx:return img
    for name,fn in ((COLOR,color),(SCAN,scan)):
        if name in cfg['names']:img=fn(img,progress(name,ctx['age'],ctx['length']),power(cfg,name)*.01)
    return img

def color(img,p,a):
    """Pale grey at first, then contrast and colour rise above the original and stay there."""
    e=smooth((p-.15)/.85);x=np.linspace(0,255,256)
    pale=x+surge.ease(a,2)*((40+x*.56)-x);rich=((x/255-.5)*(1+.2*a)+.5)*255
    img=cv.LUT(img,np.rint(pale+(rich-pale)*e).clip(0,255).astype(np.uint8))
    low=max(0,1-.85*a);k=low+(1+.5*a-low)*e;gray=np.float32([.114,.587,.299])*(1-k)
    return cv.transform(img,np.tile(gray,(3,1))+np.eye(3,dtype=np.float32)*k)

@lru_cache(4)
def paper(w,h):
    """Dark blue drawing paper with a fine grid."""
    m=np.full((h,w,3),(58,26,8),np.uint8);s=max(8,round(min(w,h)/18));t=max(1,round(min(w,h)/900))
    for n,k in enumerate(range(0,max(w,h),s)):
        c=(104,58,24) if n%4==0 else (76,38,14)
        cv.line(m,(k,0),(k,h),c,t);cv.line(m,(0,k),(w,k),c,t)
    return m

def drawing(img):
    """The picture as glowing light blue lines."""
    h,w=img.shape[:2];r=min(1,540/min(h,w));small=cv.resize(img,(max(2,round(w*r)),max(2,round(h*r))),interpolation=cv.INTER_AREA)
    # Raise dark areas first, so a black car still shows its lines.
    g=cv.createCLAHE(3,(6,6)).apply(cv.cvtColor(small,cv.COLOR_BGR2GRAY));g=cv.GaussianBlur(g,(0,0),1.3)
    e=cv.magnitude(cv.Sobel(g,cv.CV_32F,1,0),cv.Sobel(g,cv.CV_32F,0,1))
    line=np.clip((e-38)*2.1,0,255).astype(np.uint8);glow=cv.GaussianBlur(line,(0,0),5)
    full=[cv.resize(v,(w,h),interpolation=cv.INTER_LINEAR) for v in (line,glow)]
    tint=cv.merge([cv.addWeighted(full[0],b,full[1],c,0) for b,c in ((1,.75),(.88,.42),(.5,.06))])
    return cv.add(paper(w,h),tint)

def scan(img,p,a):
    """A bright bar moves from top to bottom. Below it is the drawing, above it the real picture."""
    if p>=1:return img
    h,w=img.shape[:2];y=(-.06+1.12*smooth(p))*h;edge=max(1.5,h*.004)
    v=np.arange(h,dtype=np.float32)-y;below=np.clip(v/edge+.5,0,1)[:,None]*min(1,a)
    m=np.repeat(below,w,1);m=cv.merge([m]*3);out=img*(1-m)+drawing(img)*m if p>0 or a else img.astype(np.float32)
    # The bar lights up the car just above it.
    wide=h*.05*(1+2*surge.over(a));a=surge.ease(a,2.4);light=np.where(v<0,np.exp(v/wide),np.exp(-v/(wide*.3)))*.55+np.exp(-(v/(h*.0035))**2)
    return np.clip(out+(light*a)[:,None,None]*np.float32([255,226,140]),0,255).astype(np.uint8)
