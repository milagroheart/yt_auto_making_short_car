"""참고 영상에서 가져온 효과 일곱 가지 (2027-01-01). 모두 코드로 계산하며 새로 내려받는 것은 없습니다.

차 배경 반전 = 박자마다 차만 → 화면 전체 → 배경만 차례로 푸른 네거티브가 됩니다. 차는 carzoom.py의 모델로 찾습니다.
푸른 네거티브 = 박자에 한 번, 어두운 곳은 하얗게 밝은 곳은 짙은 파랑으로 번쩍입니다.
흑백 줌 점프 = 가까이 당긴 화면이 박자에 확 멀어지며 흑백이 되고, 잠시 뒤 다시 당겨지며 색이 돌아옵니다.
빛 폭발 전환 = 장면이 옆으로 번지며 꺼지고, 다음 장면이 하얀 빛에서 터져 나옵니다.
바퀴 차 배경 점등 = 바퀴가 하얗게 켜지고, 차가 반전되고, 배경이 반전됩니다. 바퀴는 차량 부품 모델(wheels.boxed)로 찾습니다.
흐림 겹침 전환 = 두 장면이 번지며 잠깐 겹치고, 다음 장면이 커지며 또렷해집니다.
등장 반복 = 컷 바로 앞에서 다음 장면이 빛 속에서 나타나는 순간을 세 번 되풀이합니다.
눈에 해롭지 않게 한 곳이 1초에 세 번 넘게 번쩍이지 않습니다 (often).
"""
import math
from functools import lru_cache
import cv2 as cv
import numpy as np
import surge   # 세기 100%를 넘긴 값 다루기

SWAP,BLUE,MONO,BURST='차 배경 반전','푸른 네거티브','흑백 줌 점프','빛 폭발 전환'
ORDER,MELT,REPLAY='바퀴 차 배경 점등','흐림 겹침 전환','등장 반복'
CAR,ALL,BACK,WHEEL='차','전체','배경','바퀴'
STAGES={SWAP:(CAR,ALL,BACK),ORDER:(WHEEL,CAR,BACK)}   # 한 박자 안에서 차례로 바뀌는 곳
STEP=.1               # 한 단계의 시간(초)
LOOP=.9               # 박자 없이 계속 켤 때 세 단계를 되풀이하는 시간(초)
OUT,INN=.2,.32        # 빛 폭발 전환이 컷 앞과 뒤에서 쓰는 시간(초)
MELT_OUT,MELT_INN=.13,.17   # 흐림 겹침 전환이 컷 앞과 뒤에서 쓰는 시간(초)
TIMES=3               # 등장 반복의 횟수. 1초에 세 번까지만 번쩍이게 더 늘리지 않습니다
LEAST=1/3             # 번쩍임 사이의 가장 짧은 시간(초)

def often(beat,interval,period):
    """이 박자에 번쩍여도 되는지. 빠른 음악에서는 한 번씩 건너뜁니다."""
    gap=max(.05,period*interval);skip=math.ceil(LEAST/gap-1e-6)
    return beat//interval%max(1,skip)==0

def strength(p):
    """네거티브를 섞는 정도. 반쯤 섞으면 회색이 되므로 기본 세기(60)에서 이미 끝까지 바뀝니다."""
    return min(1.,p/.6)

@lru_cache(1)
def table():
    """밝기 → 네거티브 색(BGR). 검은색은 흰색, 중간은 하늘색, 흰색은 짙은 파랑."""
    x=np.linspace(0,1,256);at=[0,.14,.34,.6,1]
    color=[(255,252,248),(255,244,226),(250,186,104),(214,82,18),(112,24,2)]
    return np.stack([np.interp(x,at,[c[k] for c in color]) for k in range(3)],1).round().astype(np.uint8)[:,None]

def tone(img,dark=1.):
    """푸른 네거티브 그림. dark를 1보다 작게 하면 밝은 차도 하얗게 빛납니다."""
    gray=cv.convertScaleAbs(cv.cvtColor(img,cv.COLOR_BGR2GRAY),alpha=dark)
    return cv.LUT(cv.merge([gray]*3),table())

def bloom(img,amount):
    """밝은 곳의 빛이 둘레로 번집니다."""
    h,w=img.shape[:2];small=cv.resize(img,(max(1,w//6),max(1,h//6)),interpolation=cv.INTER_AREA)
    glow=cv.GaussianBlur(cv.subtract(small,(150,150,150,0)),(0,0),max(1,min(h,w)/150))
    return cv.addWeighted(img,1,cv.resize(glow,(w,h)),amount,0)

# ---- 차 배경 반전
def stage(now,beat,dt,period,since):
    """지금 보일 (효과 이름, 단계), 또는 None. now = 이 프레임의 효과 설정, since = 켜진 뒤 지난 시간(초)."""
    steady=now.get('steady',{}).get('names',());name=next((k for k in (ORDER,SWAP) if k in now['names'] or k in steady),None)   # 둘 다 켜면 하나만
    if not name:return None
    if name in steady or not now['interval']:
        t,step=since%LOOP,LOOP/6
    elif dt>=0 and beat%now['interval']==0 and often(beat,now['interval'],period):
        t,step=dt,min(STEP,period*now['interval']/3.6)   # 빠른 음악에서도 원래 화면이 잠깐 보이게
    else:return None
    n=int(t/step+1e-6);return (name,STAGES[name][n]) if n<3 else None

def crisp(mask):
    """carzoom.cutout의 마스크를 반전용으로 다듬습니다. 화면 끝에서 흐려지는 부분을 되살리고, 회색 테가 생기지 않게 윤곽을 좁힙니다."""
    h,w=mask.shape[:2];k=max(h,w)*.04
    x,y=(np.clip((np.minimum(np.arange(n),np.arange(n)[::-1])+.5)/k,.06,1).astype(np.float32) for n in (w,h))
    return np.clip((mask/(x*y[:,None])-.5)*2.6+.5,0,1)

def swap(img,mask,which,p):
    """which 부분만 네거티브로. mask = 차의 부드러운 마스크(0~1), 차를 찾지 못했으면 None이고 화면 전체가 바뀝니다."""
    a=strength(p)
    if mask is None:out=tone(img)
    else:
        m=cv.merge([(mask*255).astype(np.uint8)]*3);rest=cv.bitwise_not(m)
        def mix(car,back):return cv.add(cv.multiply(car,m,scale=1/255),cv.multiply(back,rest,scale=1/255))
        car=img
        if which!=BACK:
            # 흰 차는 그대로 뒤집으면 어두운 파랑이 되므로, 차의 평균 밝기를 낮춰 늘 빛나게 합니다.
            mean=cv.mean(cv.cvtColor(img,cv.COLOR_BGR2GRAY),(mask>.5).astype(np.uint8))[0];car=tone(img,min(1,48/max(1,mean)))
        out=mix(car,img if which==CAR else tone(img))
    out=bloom(out,.35+.5*surge.over(p))
    return out if a>=1 else cv.addWeighted(img,1-a,out,a,0)

def lit(img,mask,p):
    """바퀴가 하얗게 켜집니다 (바퀴 차 배경 점등의 첫 단계)."""
    a=strength(p);h,w=img.shape[:2];small=cv.GaussianBlur(cv.resize(mask,(max(1,w//6),max(1,h//6)),interpolation=cv.INTER_AREA),(0,0),max(1,min(h,w)/130))
    glow=np.maximum(mask*a,cv.resize(small,(w,h))*min(1,.5*a+.4*surge.over(p)))
    return cv.convertScaleAbs(img+(np.float32([255,252,248])-img)*glow[:,:,None])

# ---- 푸른 네거티브
def blue(img,p,beat,dt,interval,period,t=None):
    """박자에 한 번 번쩍입니다. t가 있으면 박자와 관계없이 0.2초씩 켜졌다 꺼집니다."""
    if t is not None:a=1. if t%.4<.2 else 0.
    elif not often(beat,interval,period):return img
    else:
        hold=min(.1+.06*surge.over(p),period*interval*.4);a=1-min(1,max(0,dt-hold)/.05)
    a*=strength(p)
    return cv.addWeighted(img,1-a,bloom(tone(img),.3+.5*surge.over(p)),a,0) if a>.01 else img

# ---- 흑백 줌 점프
def smear(img,amount):
    """가운데에서 바깥으로 번집니다."""
    h,w=img.shape[:2]
    for k in range(5):img=cv.addWeighted(img,.5,cv.warpAffine(img,cv.getRotationMatrix2D((w/2,h/2),0,1+amount/2**(k+1)),(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101),.5,0)
    return img

def away(dt,hold):
    """0 = 당긴 색 화면, 1 = 멀어진 흑백 화면. 뒤의 값은 움직이는 빠르기(0~1)입니다."""
    def ease(x):x=min(1,max(0,x));return x*x*(3-2*x),4*x*(1-x)
    a,u=ease((dt+.016)/.08);b,v=ease((dt-hold)/.08)   # 박자의 첫 프레임부터 움직입니다
    return a*(1-b),max(u,v)

def mono(img,p,beat,dt,interval,period,t=None):
    h,w=img.shape[:2];far,fast=0,0
    if not interval:dt=(t or 0)%.8;interval=1;period=.8;beat=0
    if dt>=0 and beat%interval==0:far,fast=away(dt,min(.3+.15*surge.over(p),period*interval*.5))
    near=1+.5*min(1,p)**.7+.25*surge.over(p);scale=near+(1-near)*far
    if scale>1.0005:img=cv.warpAffine(img,cv.getRotationMatrix2D((w/2,h/2),0,scale),(w,h),flags=cv.INTER_LINEAR if scale<1.1 else cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101)
    if fast>.03:img=smear(img,.3*fast*min(1.6,.5+p))
    if far>.01:
        a=far*strength(p);gray=cv.convertScaleAbs(cv.cvtColor(img,cv.COLOR_BGR2GRAY),alpha=1.2,beta=-14)
        img=cv.addWeighted(img,1-a,cv.cvtColor(gray,cv.COLOR_GRAY2BGR),a,0)
    return img

# ---- 빛 폭발 전환
def burst(img,v,power,arriving):
    """v는 컷에서 1이 됩니다. 떠날 때는 옆으로 번지며 꺼지고, 도착할 때는 검은 화면에서 하얗게 터진 뒤 또렷해집니다."""
    h,w=img.shape[:2];e=v**2.2;wide=max(1,round(w*.3*e*min(1.3,.5+power)))
    small=cv.resize(img,(w//2,h//2),interpolation=cv.INTER_AREA)   # 번짐은 흐리므로 절반 크기로 그립니다
    for _ in range(2):small=cv.blur(small,(max(1,wide//2),1),borderType=cv.BORDER_REFLECT_101)
    soft=cv.resize(small,(w,h),interpolation=cv.INTER_LINEAR);k=min(1,v*4);out=cv.addWeighted(img,1-k,soft,k,0)
    if not arriving:return cv.convertScaleAbs(out,alpha=max(0,1-v**1.6))
    t=1-v;light=min(1,max(0,t-.02)/.12);glow=(.45+surge.ease(power,2.6))*v*v   # 어두운 장면도 터져 보이게 더하는 빛을 함께 씁니다
    return cv.convertScaleAbs(out,alpha=light*(1+2.4*glow),beta=light*95*glow*v)

# ---- 흐림 겹침 전환
def melt(old,new,u,power):
    """u = 전환이 진행된 정도 0~1. 앞 장면은 번지며 사라지고, 다음 장면은 작게 나타나 커지며 또렷해집니다."""
    def ease(x):x=min(1,max(0,x));return x*x*(3-2*x)
    h,w=new.shape[:2];p=surge.ease(power,2.4);blur=.34*math.sin(math.pi*min(1,u*1.05))*(.5+.6*p)
    scale=1-min(.42,.2+.14*p)*(1-ease(u));a=ease((u-.12)/.5)
    new=cv.warpAffine(new,cv.getRotationMatrix2D((w/2,h/2),0,scale),(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    new=smear(new,blur*.55) if blur>.01 else new   # 번짐이 크면 커지는 모습이 묻히므로 앞 장면보다 적게
    return new if a>=1 else cv.addWeighted(smear(old,blur) if blur>.01 else old,1-a,new,a,0)

# ---- 등장 반복
def rhythm(period):
    """되풀이하는 간격(초). 박자의 절반이나 한 박자에 맞추되 0.16~0.32초로 둡니다."""
    gap=period/2
    while gap>.32:gap/=2
    while gap<.16:gap*=2
    return gap

def replay(new,t,gap,n,power):
    """다음 장면이 나타나는 순간. t = 이번 차례가 시작된 뒤의 시간(초), n = 몇 번째인지. 되풀이할수록 조금씩 가까워집니다."""
    h,w=new.shape[:2];u=min(1,t/gap);z=1+(.05*n+.07*u)*min(1.5,.5+power)
    img=cv.warpAffine(new,cv.getRotationMatrix2D((w/2,h/2),0,z),(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    return burst(img,1-u**.8,power,True)
