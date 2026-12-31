"""'차 점프 전환': 다음 장면의 차가 지금 차 뒤에서 솟아올라 공중에 떴다가 제자리로 떨어지고, 착지하는 순간 장면이 바뀝니다 (v1.2.6).

차는 carzoom.py의 차량 모델로 찾아 오려 냅니다. 착지한 뒤에는 화면이 짧게 흔들리고 바퀴 둘레에 먼지가 퍼집니다.
다른 전환처럼 컷 앞의 클립에 저장합니다. 뜨는 높이와 충격은 세기를 따릅니다.
"""
import math
from collections import OrderedDict
import cv2 as cv
import numpy as np
import carzoom

NAME='차 점프 전환'
OUT=.62   # 컷 앞에서 뛰어오르고 떨어지는 시간 (초)
INN=.55   # 컷 뒤에서 흔들림과 먼지가 남는 시간 (초)
PEAK=.52  # 나는 시간 가운데 가장 높은 순간
_cars=OrderedDict()   # 오려 낸 차. 같은 장면을 다시 찾지 않습니다

def cut(img,key,check=lambda:None):
    """오려 낸 차의 부드러운 마스크(0~1). 차를 찾지 못했으면 None. 윤곽은 큰 그림에서 다시 다듬습니다."""
    if key in _cars:return _cars[key]
    model=carzoom.session(check);h,w=img.shape[:2];m=carzoom.find(img,model) if model else None
    if model is None and not carzoom._failed:return None   # 모델을 곧 받을 수 있으므로 기억하지 않습니다
    out=None
    if m is not None and m.mean()<.8:
        r=min(1,900/max(h,w));W,H=round(w*r),round(h*r);small=cv.resize(img,(W,H),interpolation=cv.INTER_AREA)
        m=(cv.GaussianBlur(cv.resize(m.astype(np.float32),(W,H),interpolation=cv.INTER_LINEAR),(0,0),3)>.5).astype(np.uint8)
        x,y,bw,bh=cv.boundingRect(m);k=max(5,min(17,int(math.hypot(bw,bh)*.02)|1));n=cv.getStructuringElement(cv.MORPH_ELLIPSE,(k,k))   # 다듬는 폭은 차 크기에 맞춤. 넓으면 뒤의 표지판까지 묻어옵니다
        p=30;a,b,A,B=max(0,x-p),max(0,y-p),min(W,x+bw+p),min(H,y+bh+p);s,part=m[b:B,a:A],small[b:B,a:A];inside=cv.erode(s,n,borderValue=1);near=cv.dilate(s,n)
        g=np.where(inside>0,cv.GC_FGD,np.where(s>0,cv.GC_PR_FGD,np.where(near>0,cv.GC_PR_BGD,cv.GC_BGD))).astype(np.uint8)
        if inside.any() and (near==0).any():
            try:
                cv.setRNGSeed(1);cv.grabCut(part.copy(),g,None,np.zeros((1,65)),np.zeros((1,65)),2,cv.GC_INIT_WITH_MASK);t=((g==cv.GC_FGD)|(g==cv.GC_PR_FGD)).astype(np.uint8)
                if .85<t.sum()/max(1,s.sum())<1.18:s=t
            except cv.error:pass
        c,_=cv.findContours(s,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
        if c:
            f=np.zeros((H,W),np.uint8);cv.drawContours(f,[max(c,key=cv.contourArea)],-1,255,-1,offset=(a,b));f=cv.morphologyEx(f,cv.MORPH_OPEN,cv.getStructuringElement(cv.MORPH_ELLIPSE,(7,7)))
            # 배경이 테두리에 묻어나지 않게 조금 안쪽을 자릅니다.
            f=cv.GaussianBlur(cv.erode(f,np.ones((3,3),np.uint8),borderValue=255),(0,0),1.3).astype(np.float32)/255
            # 좌우가 다 잘렸거나 밑이 잘린 차는 띄우면 잘린 면이 드러나므로 쓰지 않습니다.
            sides=[(f[:,e]>.5).mean()>.04 for e in (0,-1)];under=(f[-1]>.5).mean()>.06
            if (f>.5).any() and not all(sides) and not under:out=cv.resize(f,(w,h),interpolation=cv.INTER_LINEAR)
    _cars[key]=out
    while len(_cars)>40:_cars.popitem(last=False)
    return out

def box(m):
    """차의 왼쪽, 위, 오른쪽, 아래."""
    x,y,w,h=cv.boundingRect((m>.5).astype(np.uint8));return x,y,x+w,y+h

def path(p,new,old,h,power):
    """나는 도중(p: 0~1)의 차 가운데 위치, 크기, 기울기. new는 착지할 자리, old는 지금 차의 자리(없으면 None)."""
    x1,y1=(new[0]+new[2])/2,(new[1]+new[3])/2;tall=new[3]-new[1];x0,y0=((old[0]+old[2])/2,old[1]+(old[3]-old[1])*.35) if old else (x1,y1)
    top=max(tall*.36,min(y1-tall*.4,h*(.5-.5*power)*.9));u=min(1,p/PEAK);v=max(0,(p-PEAK)/(1-PEAK));fall=v**2.1
    rise=1-(1-u)**2.6;y=y0+(top-y0)*rise if p<=PEAK else top+(y1-top)*fall
    x=x0+(x1-x0)*(p*p*(3-2*p));size=.42+.2*rise+.38*(.35*v+.65*fall)
    return x,y,size,-5*math.sin(math.pi*u)+4*math.sin(math.pi*v)

def fly(img,new,mask,p,step,power,front=None,old=None):
    """지금 장면 위에 나는 차를 그립니다. step = 한 프레임 동안 p가 변하는 양, front = 지금 차의 마스크(솟아오를 때 그 뒤에 가려짐)."""
    h,w=img.shape[:2];b=box(mask);cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
    left,right=((mask[:,e]>.5).mean()>.04 for e in (0,-1))
    def place(q):
        x,y,s,t=path(max(0,min(1,q)),b,old,h,power)
        # 화면 끝에서 잘린 차는 그 끝에 붙인 채로 띄워 잘린 면이 보이지 않게 합니다.
        if left:x=cx*s;t=0
        if right:x=w-(w-cx)*s;t=0
        m=cv.getRotationMatrix2D((cx,cy),t,s);m[:,2]+=[x-cx,y-cy];return m
    # 빠를수록 여러 자리를 겹쳐 번지게 합니다. 떨어지는 마지막 순간은 제자리에 또렷이 맞춥니다.
    go=np.abs(place(p)[:,2]-place(p-step)[:,2]).max();n=int(max(1,min(9,go*.6/max(2,h/240))));car=np.zeros((h,w,3),np.float32);a=np.zeros((h,w),np.float32);cover=cv.merge([mask]*3);src=new.astype(np.float32)*cover
    for k in range(n):
        m=place(p-step*.6*k/n);car+=cv.warpAffine(src,m,(w,h),flags=cv.INTER_LINEAR);a+=cv.warpAffine(mask,m,(w,h),flags=cv.INTER_LINEAR)
    car/=n;a/=n
    if front is not None and p<PEAK:hide=1-front*(1-max(0,p/PEAK-.8)/.2);a=a*hide;car=car*hide[...,None]
    if p<.08:car*=p/.08;a=a*(p/.08)
    return np.rint(img*(1-a[...,None])+car).clip(0,255).astype(np.uint8)

def land(img,mask,t,power,seed):
    """착지하고 t초 뒤의 화면: 위아래로 흔들리고, 차 밑에서 먼지가 퍼집니다."""
    h,w=img.shape[:2];out=img
    if mask is not None:out=dust(out,box(mask),t,power,seed)
    a=power*math.exp(-9*t);dy=h*.026*a*math.cos(t*40);z=1+.045*a+2*abs(dy)/h
    if a>.02:
        out=cv.warpAffine(out,np.float32([[z,0,w/2*(1-z)],[0,z,h/2*(1-z)+dy]]),(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
        k=int(h*.03*power*max(0,1-t/.12))
        if k>1:out=cv.blur(out,(max(1,k//3),k),borderType=cv.BORDER_REFLECT_101)
    return out

def dust(img,b,t,power,seed):
    """차 밑 양쪽으로 밀려 나가는 먼지. 바닥의 밝기를 따라가므로 어두운 장면에서도 튀지 않습니다."""
    u=t/INN
    if u>=1:return img
    h,w=img.shape[:2];r=4;H,W=h//r+1,w//r+1;wide,tall=b[2]-b[0],b[3]-b[1];rng=np.random.default_rng(seed);n=110;m=np.zeros((H,W),np.float32)
    side=rng.uniform(-1,1,n);speed=rng.uniform(.25,1,n);size=rng.uniform(.05,.15,n)*tall;lift=rng.uniform(0,1,n)**2;fade=rng.uniform(.6,1,n);go=1-(1-u)**3
    xs=(b[0]+b[2])/2+side*wide*.5+np.sign(side)*speed*wide*.22*go*np.abs(side);ys=b[3]-tall*.04-lift*tall*(.05+.3*go)
    for x,y,s,f in zip(xs,ys,size*(.7+1.5*go),fade):cv.ellipse(m,(int(x/r),int(y/r)),(max(1,int(s*1.5/r)),max(1,int(s*.8/r))),0,0,360,float(f),-1)
    m=cv.GaussianBlur(m,(0,0),max(1,tall*.045/r));rough=cv.resize(rng.random((max(2,round(H/(tall*.05/r))),max(2,round(W/(tall*.07/r))))).astype(np.float32),(W,H),interpolation=cv.INTER_CUBIC)
    m=np.clip(m*(.6+.65*rough),0,1)*(1-u)**1.4*min(1,u/.05+.35)*(.35+.6*power);m=np.minimum(m,1)
    y0,y1=min(h-2,int(b[3]-tall*.03)),min(h,int(b[3]+tall*.25)+2);ground=np.median(img[y0:y1,max(0,b[0]):b[2]].reshape(-1,3)[::17],0);tone=np.clip(ground*1.25+48,0,235)
    a=cv.resize(m,(W*r,H*r),interpolation=cv.INTER_LINEAR)[:h,:w,None];return np.rint(img*(1-a)+tone.astype(np.float32)*a).clip(0,255).astype(np.uint8)
