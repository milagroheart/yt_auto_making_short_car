"""'다크엔젤 전환': 차가 소용돌이 워프 속으로 말려 들어가 날개 달린 다크엔젤로 변하고, 천사가 다시 워프로 말려 다음 장면의 차로 돌아옵니다.

천사는 Blender로 만든 3D 모델을 투명 배경으로 미리 그려 둔 그림(dark_angel.zip)입니다. 그래서 이 PC에 Blender가 없어도 됩니다.
다른 전환처럼 컷 앞의 클립에 저장합니다. 차는 carzoom.py의 차량 모델로 찾고, 찾지 못하면 화면 가운데가 변합니다.
"""
import math,sys,threading,zipfile
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
import surge

WOMAN,MAN='다크엔젤 전환 (여성)','다크엔젤 전환 (남성)'
NAMES=(WOMAN,MAN)
OUT,INN=.95,.8     # 컷 앞과 뒤에서 쓰는 시간(초). 짧은 클립에서는 engine이 줄입니다
CUT=.53            # 전체 진행 가운데 장면이 바뀌는 순간
FILE=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'dark_angel.zip'
# 천사마다 폴더 이름과 빛의 색(BGR): 여성은 붉은빛, 남성은 금빛
LOOK={WOMAN:('f',np.float32([48,28,235]),np.float32([120,105,255])),MAN:('m',np.float32([60,165,255]),np.float32([190,225,255]))}
_lock=threading.Lock();_zip=None;_pics=OrderedDict()

def ready():
    """천사 그림 파일이 있는지."""
    return FILE.is_file()

def picture(who,n):
    """천사의 n번째 그림. 색에 투명도를 미리 곱해 둔 0~255 값입니다."""
    global _zip
    with _lock:
        if (who,n) in _pics:_pics.move_to_end((who,n));return _pics[who,n]
        if _zip is None:_zip=zipfile.ZipFile(FILE)
        data=_zip.read(f'{who}/{n:03}.webp')
    img=cv.imdecode(np.frombuffer(data,np.uint8),cv.IMREAD_UNCHANGED);a=img[...,3:].astype(np.float32)/255;img=np.dstack([img[...,:3]*a,img[...,3:]]).round().astype(np.uint8)
    with _lock:
        _pics[who,n]=img
        while len(_pics)>10:_pics.popitem(last=False)
    return img

@lru_cache(2)
def count(who):
    with zipfile.ZipFile(FILE) as z:return sum(n.startswith(who+'/') and n.endswith('.webp') for n in z.namelist())

def ease(x):
    x=min(1.,max(0.,x));return x*x*(3-2*x)

@lru_cache(4)
def polar(w,h,r):
    """작은 화면의 각 점까지의 거리(화면 높이의 절반이 1)와 각도. 소용돌이를 그릴 때 씁니다."""
    y,x=np.mgrid[0:h//r+1,0:w//r+1].astype(np.float32)*r;return x,y

@lru_cache(1)
def threads():
    """각도(가로)와 거리(세로)로 펼친 빛줄기 무늬. 가로로 이어집니다."""
    rng=np.random.default_rng(5);n=np.zeros((256,1024),np.float32)
    for sx,sy,a in ((2.2,26,1.),(5,40,.8),(1.1,14,.5)):
        q=cv.GaussianBlur(np.tile(rng.normal(size=(256,1024)).astype(np.float32),(3,3)),(0,0),sigmaX=sx,sigmaY=sy)[256:512,1024:2048];n+=a*q/q.std()
    n=np.clip(n/n.std()*.55-.25,0,2.2)**2;return np.tile(n,(1,2))

def vortex(w,h,c,t,v,tint,hot):
    """중심으로 빨려 드는 나선 빛줄기와 가운데의 빛. v는 세기 0~1."""
    r=3;x,y=polar(w,h,r);dx,dy=x-c[0],(y-c[1]);d=np.sqrt(dx*dx+dy*dy)/(h*.5)+1e-3;a=np.arctan2(dy,dx)/(2*np.pi)
    u=((a+.34*np.log(d)+t*.55)%1)*1024;s=(np.log(d)*62+t*330)%255
    line=cv.remap(threads(),u.astype(np.float32),s.astype(np.float32),cv.INTER_LINEAR)*np.clip(d*2.6,0,1)*np.exp(-d*.75)
    core=np.exp(-(d/.085)**2)*1.5+np.exp(-d/.16)*.55
    out=(line*v)[...,None]*(tint*.62+hot*.10)+(core*v*v)[...,None]*(tint*.55+hot*.45);return cv.resize(out,(w,h) if (w%r,h%r)==(0,0) else (w,h),interpolation=cv.INTER_LINEAR)

def twist(src,c,to,scale,turn,far,flags=cv.INTER_LINEAR):
    """src를 점 c를 중심으로 scale만큼 줄이고, 바깥일수록 늦게 도는 소용돌이로 비틀어 to에 놓습니다. far = 비틀림이 퍼지는 거리(픽셀)."""
    h,w=src.shape[:2];H,W=twist.size;r=4;x,y=polar(W,H,r);k=1/max(scale,1e-3);dx,dy=(x-to[0])*k,(y-to[1])*k
    a=turn*np.exp(-np.sqrt(dx*dx+dy*dy)/far);co,si=np.cos(a),np.sin(a);mx=c[0]+dx*co-dy*si;my=c[1]+dx*si+dy*co
    m=np.float32([[1/r,0,0],[0,1/r,0]]);mx,my=(cv.warpAffine(q.astype(np.float32),m,(W,H),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE) for q in (mx,my))
    if k>2.2:   # 많이 줄일 때는 먼저 작게 만들어 자글거리지 않게 합니다
        f=min(8,int(k/1.1));src=cv.resize(src,(max(1,w//f),max(1,h//f)),interpolation=cv.INTER_AREA);mx=mx*(src.shape[1]/w);my=my*(src.shape[0]/h)
    return cv.remap(src,mx,my,flags,borderMode=cv.BORDER_CONSTANT)

def backdrop(img,mask,c,v,tint):
    """천사 뒤의 배경: 차를 지우고, 가운데로 빨려 드는 듯 번지게 하고, 어둡게 합니다."""
    h,w=img.shape[:2];r=6;small=cv.resize(img,(w//r,h//r),interpolation=cv.INTER_AREA)
    if mask is not None:
        m=(cv.resize(mask,(w//r,h//r),interpolation=cv.INTER_AREA)>.12).astype(np.uint8);small=cv.inpaint(small,cv.dilate(m,np.ones((7,7),np.uint8)),5,cv.INPAINT_TELEA)
    p=(c[0]/r,c[1]/r);H,W=small.shape[:2]
    for k in range(5):small=cv.addWeighted(small,.5,cv.warpAffine(small,cv.getRotationMatrix2D(p,16*v/2**k,1+.55*v/2**k),(W,H),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101),.5,0)
    out=cv.resize(small,(w,h),interpolation=cv.INTER_CUBIC).astype(np.float32);gray=cv.cvtColor(out,cv.COLOR_BGR2GRAY)[...,None]
    return (out*.50+gray*.14+gray*tint/255*.26)*(1-.62*v)   # 검은 날개가 묻히지 않을 만큼만 남깁니다

def sparks(out,c,t,v,tint,hot):
    """소용돌이를 따라 도는 불티."""
    h,w=out.shape[:2];rng=np.random.default_rng(3);n=150;a=rng.random(n)*6.283+t*(1.2+2.2*rng.random(n));d=((rng.random(n)-t*(.25+.5*rng.random(n)))%1)**.8*h*.62;s=(rng.random(n)**3*3.+1)*h/1900;l=v*(.35+.65*rng.random(n))*np.clip(d/(h*.1),0,1)
    layer=np.zeros((h//2,w//2,3),np.uint8)
    for x,y,a,s,l in zip(c[0]+np.cos(a)*d*.8,c[1]+np.sin(a)*d,a,s,l):
        q=(hot*.6+tint*.4)*l;e=s*5.;cv.line(layer,(int(x*8),int(y*8)),(int((x+math.sin(a)*e)*8),int((y-math.cos(a)*e)*8)),tuple(map(float,q)),max(1,round(s*.45)),cv.LINE_AA,4)
    return out+cv.resize(cv.addWeighted(layer,1,cv.GaussianBlur(layer,(0,0),h/420),1.3,0),(w,h),interpolation=cv.INTER_LINEAR)

def middle(mask,w,h):
    """변신의 중심: 차의 가운데. 차가 없으면 화면 가운데."""
    if mask is None:return w/2,h*.52
    x,y,a,b=cv.boundingRect((mask>.5).astype(np.uint8));return x+a/2,y+b/2

def draw(img,mask,p,name,power,new=None):
    """p는 전체 진행 0~1이고 CUT에서 장면이 바뀝니다. mask는 지금 장면의 차(없으면 None), new는 컷 바로 앞에서 겹칠 다음 장면의 첫 화면."""
    h,w=img.shape[:2];twist.size=h,w   # 비틀 때 쓰는 화면 크기
    who,tint,hot=LOOK[name];leaving=p<CUT;car=middle(mask,w,h);mid=(w/2,h*.5)
    # gone: 차가 사라진 정도, back: 배경이 워프로 바뀐 정도, here: 천사가 나타난 정도
    q=p/CUT if leaving else (1-p)/(1-CUT);gone=ease((q-.05)/.38) if leaving else ease(q/.42);back=ease(q/.34);here=ease((q-.26)/.30) if leaving else ease((q-.24)/.34)
    t=p*1.7;c=tuple(a+(b-a)*ease(q/.6) for a,b in zip(car,mid));k=surge.ease(power,2.4)
    out=img.astype(np.float32)
    if back>0:
        far=backdrop(img,mask,c,back,tint)
        if new is not None:far=far+(backdrop(new,None,c,back,tint)-far)*ease((p-CUT+.11)/.11)
        out+= (far-out)*min(1,back*1.35)
    out+=vortex(w,h,c,t,back*(.55+.45*min(k,1.6)/1.6)*(1+.35*max(0,k-1.6)),tint,hot)*(1-.35*here)
    if gone<1 and back>0:   # 차: 빛으로 달아오르며 비틀려 한 점으로
        size=(1-gone)**1.3;turn=(2.5+2.2*k)*gone**1.5*(1 if leaving else -1);m=mask if mask is not None else oval(w,h)
        layer=np.dstack([img.astype(np.float32)*m[...,None],m*255]).astype(np.float32);at=tuple(a+(b-a)*ease(gone*1.1) for a,b in zip(car,c));layer=twist(layer,car,at,size,turn,h*.20);a=layer[...,3:]/255;heat=gone**1.2
        out=out*(1-a)+layer[...,:3]*(1+.5*heat)+a*(hot*.55+tint*.45)*heat*.95
        rim=cv.GaussianBlur(cv.resize(a[...,0],(w//4,h//4)),(0,0),h/240);out+=cv.resize(rim,(w,h))[...,None]*tint*.9*heat*(1-gone*.6)
    if here>0:   # 천사: 점에서 소용돌이로 풀려나와 날개를 폅니다
        first,last=.26*CUT,1-.24*(1-CUT);n=count(who);f=min(1,max(0,(p-first)/(last-first)))*(n-1);pic=picture(who,min(n-1,int(round(f))))
        tall=min(h*(.97 if who=='f' else 1.14),w*(1.74 if who=='f' else 1.34));grow=(.04+.96*here)*(1+.05*(p-.3));s=tall/pic.shape[0]*grow;turn=(3.2+1.6*k)*(1-here)**1.4*(-1 if leaving else 1);to=(c[0],c[1]-h*.005*math.sin(t*4));P=pic.shape[0]
        flash=(1-here)**.8;glow=back*here
        # 뒤에서 비치는 빛
        x,y=polar(w,h,4);d=np.sqrt(((x-to[0])/(w*.50))**2+((y-to[1]+h*.13)/(h*.30))**2);beam=1+.30*np.sin(np.arctan2(y-to[1]+h*.13,x-to[0])*14+t*2)*np.clip(d*1.5,0,1);out+=cv.resize((np.exp(-d*d*1.5)*beam*glow*.52*(.7+.3*min(k,2)))[...,None]*(tint*.72+hot*.20),(w,h),interpolation=cv.INTER_LINEAR)
        layer=twist(pic,(P/2,P/2),to,s,turn,P*.30,cv.INTER_LINEAR if s<1.02 else cv.INTER_CUBIC).astype(np.float32);a=layer[...,3:]/255;body=layer[...,:3]
        body=body+(.28 if who=='f' else .08)*body*(1-body/255)   # 어두운 곳만 조금 밝힙니다. 남성은 검정을 그대로 살립니다
        out=out*(1-a)+body*(1-flash*.75)+a*(hot*.55+tint*.45)*flash
        light=cv.resize(np.maximum(body-205*a,0),(w//4,h//4),interpolation=cv.INTER_AREA);out+=cv.resize(cv.GaussianBlur(light,(0,0),h/300),(w,h))*.9   # 후광과 눈의 빛 번짐
    out=sparks(out,c,t,back,tint,hot)
    # 변하는 순간과 날개를 치는 순간(컷)의 번쩍임. 화면 전체가 하얗게 되지는 않게 중심에서만 강합니다.
    pop=math.exp(-((q-.34)/.055)**2)*.9+(math.exp(-((p-CUT)/.022)**2)*.28)
    if pop>.02:x,y=polar(w,h,4);d=np.sqrt((x-c[0])**2+(y-c[1])**2)/h;out+=cv.resize((np.exp(-d/.16)*pop)[...,None]*(hot*.75+tint*.25),(w,h),interpolation=cv.INTER_LINEAR)*min(1.3,.6+.3*k)
    return out.clip(0,255).astype(np.uint8)

@lru_cache(2)
def oval(w,h):
    """차를 찾지 못했을 때 대신 쓰는 부드러운 타원."""
    m=np.zeros((h//4+1,w//4+1),np.float32);cv.ellipse(m,(w//8,int(h*.13)),(int(w*.10),int(h*.07)),0,0,360,1,-1);return cv.resize(cv.GaussianBlur(m,(0,0),h*.008),(w,h))
