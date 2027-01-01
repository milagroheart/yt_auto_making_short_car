"""Warps: effects that bend the picture itself on the beat, and '워프 전환', a jump at the speed of light into the next clip."""
import math
from functools import lru_cache
import cv2 as cv
import numpy as np
import surge   # 세기 100%를 넘긴 값 다루기

SWIRL,HOLE,STRETCH,JELLY,TUNNEL,JUMP='소용돌이','블랙홀','늘이기','젤리','거울 터널','워프 전환'
RIPPLE='물결 들썩임'   # 박자마다 화면 전체가 물결치며 들썩임
SLAM='화면 강타'   # 큰 비트에 화면이 위아래로 내리꽂히며 세로로 번짐
BLINK='암전 깜빡임'   # 화면이 짧게 두 번 꺼짐. 크게 터지기 직전에 씁니다
BEAT=(SWIRL,HOLE,STRETCH,JELLY,TUNNEL,RIPPLE,SLAM,BLINK)
OUT,INN=.3,.2   # seconds of the jump before and after the cut
FALL='블랙홀 전환'   # 장면이 점으로 빨려 들어가고, 그 점이 커지며 다음 장면이 나옴 (v1.2.13)
FALL_OUT,FALL_INN=.6,.5   # 블랙홀 전환이 컷 앞과 뒤에서 쓰는 시간(초)

@lru_cache(4)
def grid(w,h):
    """Sample places about every eighth pixel. Maps are smooth, so they are computed small and enlarged."""
    y,x=np.mgrid[0:h-1:complex(max(2,h//8)),0:w-1:complex(max(2,w//8))].astype(np.float32);return x,y

def remap(img,x,y,how=cv.INTER_LINEAR):
    h,w=img.shape[:2];m=np.float32([[(x.shape[1]-1)/(w-1),0,0],[0,(x.shape[0]-1)/(h-1),0]])
    big=[cv.warpAffine(v.astype(np.float32),m,(w,h),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE) for v in (x,y)]
    return cv.remap(img,*big,how,borderMode=cv.BORDER_REFLECT_101)

def apply(img,names,level,beat,dt,t=None):
    """level(name) gives the strength 0 to 1. Without t the effect fades after the beat, with t it keeps moving."""
    for name in BEAT:
        if name not in names:continue
        # Strength now. Springy effects swing past their rest position while they settle.
        a=level(name)*(math.exp(-DECAY[name]*dt) if t is None else .55+.45*math.sin(t*2.4))
        if a>.015:img=FUNCTIONS[name](img,a,beat,dt if t is None else t,t is not None)
    return img

def swirl(img,a,beat,dt,steady):
    """The middle turns further than the edge."""
    h,w=img.shape[:2];x,y=grid(w,h);u,v=x-w/2,y-h/2;q=(u*u+v*v)/(w*w+h*h)*4
    a=surge.ease(a,3.4);t=a*2.5*np.exp(-q*3.2)*(1 if steady or beat%2==0 else -1);c,s=np.cos(t),np.sin(t)
    return remap(img,w/2+u*c-v*s,h/2+u*s+v*c)

def hole(img,a,beat,dt,steady):
    """Everything is pulled into a dark middle with a bright rim."""
    h,w=img.shape[:2];x,y=grid(w,h);u,v=x-w/2,y-h/2;r=np.sqrt(u*u+v*v)+1e-3;size=min(w,h)*.5
    a=surge.ease(a,2.8);k=1+a*1.9*np.exp(-(r/size)**2*1.6);t=a*1.5*np.exp(-r/size*2.2);c,s=np.cos(t),np.sin(t)
    img=remap(img,w/2+(u*c-v*s)*k,h/2+(u*s+v*c)*k)
    core=size*.34*a**.7;dark=np.clip((core-r)/(size*.05)+.5,0,1)*min(1,a*5);rim=np.exp(-((r-core*1.12)/(size*.045))**2)*a
    dark,rim=(cv.resize(q.astype(np.float32),(w,h),interpolation=cv.INTER_LINEAR) for q in (dark,rim))
    out=img*(1-cv.merge([dark]*3))+cv.merge([rim*150,rim*190,rim*255]);return out.clip(0,255).astype(np.uint8)

def stretch(img,a,beat,dt,steady):
    """The middle is pulled long like rubber, sideways on one beat and upwards on the next."""
    h,w=img.shape[:2];x,y=grid(w,h);a=surge.ease(a,2.8);swing=a if steady else a*math.cos(15*dt);k=2**(swing*1.1)
    def pull(p,size,k):q=(p-size/2)/(size/2);return size/2+np.sign(q)*np.abs(q)**k*size/2
    # While one direction gets longer the other gets a little shorter, which looks like rubber.
    wide=steady or beat%2==0;return remap(img,pull(x,w,k if wide else k**-.35),pull(y,h,k**-.35 if wide else k))

def jelly(img,a,beat,dt,steady):
    """The picture wobbles like jelly."""
    h,w=img.shape[:2];x,y=grid(w,h);s=min(w,h)*.13*surge.ease(a,3.4);p=dt*(8 if steady else 27)
    return remap(img,x+s*np.sin(y/h*7.5+p)*np.cos(x/w*3+.4*p),y+s*.8*np.sin(x/w*6.5-p*.9)*np.cos(y/h*3))

def tunnel(img,a,beat,dt,steady):
    """The picture contains itself again and again, falling towards the middle."""
    h,w=img.shape[:2];q=min(.8,.12+.72*a) if not steady else min(.98,.5+.3*a);turn=a*16*(1 if beat%2==0 else -1);out=img;k=1.
    inner=img
    for n in range(1,7):
        k*=q
        if k*min(w,h)<14:break
        # Reduce from a smaller copy, so distant pictures do not flicker.
        while inner.shape[1]*.5>w*k:inner=cv.resize(inner,(inner.shape[1]//2,inner.shape[0]//2),interpolation=cv.INTER_AREA)
        ih,iw=inner.shape[:2];m=cv.getRotationMatrix2D((iw/2,ih/2),turn*n,k*w/iw);m[:,2]+=[w/2-iw/2,h/2-ih/2]
        pic=cv.warpAffine(inner,m,(w,h),flags=cv.INTER_LINEAR);mask=cv.warpAffine(np.full((ih,iw),255,np.uint8),m,(w,h),flags=cv.INTER_LINEAR)
        mask=cv.merge([mask]*3);out=cv.add(cv.multiply(out,cv.bitwise_not(mask),scale=1/255),cv.multiply(pic,mask,scale=1/255))
    return out

def ripple(img,a,beat,dt,steady):
    """화면 전체가 가로줄마다 다르게 물결치고 위아래로 들썩입니다. 박자 순간에 가장 크고 살짝 번쩍입니다 (물결 들썩임)."""
    h,w=img.shape[:2];s=min(w,h);y=np.arange(h,dtype=np.float32);q=y/s;p=dt*(5 if steady else 14)+beat*2.4
    # 굵기가 다른 물결 셋을 겹쳐 불규칙하게 만들고, 높이에 따라 세기를 바꿉니다.
    a=surge.ease(a,3.8);row=(np.sin(q*25+p)+.75*np.sin(q*57-p*1.7+1)+.5*np.sin(q*113+p*2.3+2))*(.65+.35*np.sin(q*7-p*.6+beat))
    # 위아래 들썩임. 살짝 확대해 가장자리가 덜 보이게 합니다.
    heave=a*(math.sin(dt*6) if steady else math.cos(dt*24)*(1 if beat%2==0 else -1));k=1/(1+.09*a)
    mx=(np.arange(w,dtype=np.float32)-w/2)*k+w/2+(s*.055*a*row)[:,None]
    my=np.repeat(((y-h/2)*k+h/2+s*.035*heave+s*.012*a*np.sin(q*19+p))[:,None],w,1)
    out=cv.remap(img,mx.astype(np.float32),my.astype(np.float32),cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    if steady:return out   # 계속 켜 둘 때는 번쩍이지 않습니다
    glow=a*math.exp(-18*dt)
    if glow<.03:return out
    # 처음 몇 프레임만 옆으로 번지며 밝아집니다.
    hot=min(glow,1.6)   # 밝기는 100%까지만 올려 하얗게 날아가지 않게 하고, 번짐만 더 길어집니다
    return cv.addWeighted(out,1+.35*hot,cv.blur(out,(max(1,round(s*.09*glow)),1)),.45*hot,0)

def slam(img,a,beat,dt,steady):
    """화면이 위나 아래로 내리꽂힌 뒤 튕기며 멈춥니다. 처음 몇 프레임은 세로로 길게 번지고 밝아집니다 (화면 강타)."""
    h,w=img.shape[:2];s=min(w,h);way=1 if beat%2==0 else -1
    a=surge.ease(a,4.2);move=a*s*.10*way*(math.sin(dt*9) if steady else math.cos(dt*34));k=1+.10*min(1.3,a)+.25*surge.over(a)
    m=np.float32([[k,0,w/2*(1-k)],[0,k,h/2*(1-k)+move]]);out=cv.warpAffine(img,m,(w,h),borderMode=cv.BORDER_REFLECT_101)
    hot=0 if steady else a*math.exp(-13*dt);size=round(s*.2*hot)
    if size>3:
        # 번짐은 어차피 흐리므로 절반 크기로 빠르게 그립니다.
        half=cv.blur(cv.resize(out,(w//2,h//2),interpolation=cv.INTER_AREA),(1,max(1,size//2)),borderType=cv.BORDER_REFLECT_101)
        mix=min(1,hot*1.6);out=cv.addWeighted(out,1-mix,cv.resize(half,(w,h),interpolation=cv.INTER_LINEAR),mix*(1+.25*min(hot,1.6)),0)
    return out

def blink(img,a,beat,dt,steady):
    """화면이 0.05초쯤 꺼졌다 켜지기를 두 번 합니다 (암전 깜빡임). 구간에 계속 켜 두면 초당 여섯 번입니다."""
    # 100%면 이미 완전히 꺼지므로, 그 위는 더 오래 꺼져 있습니다. 더 자주 깜빡이면 눈에 해로워 횟수는 늘리지 않습니다.
    long=1+surge.over(a);dark=(dt*6)%1<.5+.2*(long-1) if steady else dt<.2*long and int(dt*20/long)%2==0
    return cv.convertScaleAbs(img,alpha=1-min(1,a if not steady else 1)) if dark else img

FUNCTIONS={SLAM:slam,BLINK:blink,SWIRL:swirl,HOLE:hole,STRETCH:stretch,JELLY:jelly,TUNNEL:tunnel,RIPPLE:ripple}
DECAY={SLAM:6.,BLINK:0.,SWIRL:5.,HOLE:5.5,STRETCH:4.5,JELLY:4.5,TUNNEL:6.5,RIPPLE:9.}

@lru_cache(4)
def stars(w,h):
    """가운데에서 가장자리로 뻗는 빛줄기. 실제 크기로 부드럽게 그려 점선처럼 깨지지 않습니다. 0~1 값."""
    rng=np.random.default_rng(9);far=math.hypot(w/2,h/2);unit=min(w,h)/1080;pic=np.zeros((h,w),np.uint8)
    for turn in (np.arange(110)+rng.random(110)*.9)*2*np.pi/110:
        begin,light,wide=.2+.5*rng.random(),.3+.7*rng.random()**1.5,(1.2+3*rng.random()**2)*unit;c,s=math.cos(turn),math.sin(turn)
        # 안쪽은 가늘고 바깥쪽은 굵은 긴 삼각형. 좌표를 1/16 픽셀까지 써서 선이 매끈합니다.
        a,b=begin*far,far*1.05;tip=(w/2+c*a,h/2+s*a);end=(w/2+c*b,h/2+s*b)
        shape=np.float32([tip,(end[0]-s*wide,end[1]+c*wide),(end[0]+s*wide,end[1]-c*wide)])
        cv.fillConvexPoly(pic,np.round(shape*16).astype(np.int32),int(255*light),cv.LINE_AA,4)
    y,x=np.mgrid[0:h,0:w].astype(np.float32);r=np.sqrt((x-w/2)**2+(y-h/2)**2)/far
    line=pic.astype(np.float32)/255*np.clip((r-.18)*2.2,0,1)
    # 선 둘레에만 옅은 빛 번짐을 더합니다.
    return np.minimum(1,line+.35*cv.GaussianBlur(line,(0,0),max(.6,5*unit)))

@lru_cache(4)
def edge(w,h):
    """질주하는 번짐을 섞는 정도. 가운데는 0이라 장면이 또렷하게 남고 가장자리로 갈수록 1에 가까워집니다."""
    y,x=np.mgrid[0:h,0:w].astype(np.float32);r=np.sqrt((x-w/2)**2+(y-h/2)**2)/math.hypot(w/2,h/2);r=np.clip((r-.12)/.6,0,1)
    return cv.merge([r*r*(3-2*r)]*3)

def jump(img,v,power,arriving):
    """v는 컷에서 1이 됩니다. 떠날 때는 장면이 빛줄기로 빨려 들어가고, 도착할 때는 빛줄기에서 나옵니다.
    화질을 지키려고 줄이지 않고 실제 크기로 그리며, 번짐은 가장자리에만 넣습니다."""
    h,w=img.shape[:2];x,y=grid(w,h);u,q=x-w/2,y-h/2;r=np.sqrt(u*u+q*q)/math.hypot(w/2,h/2);e=v*v*power;near=min(e,1)
    # 가운데를 너무 크게 늘리면 흐려지므로 확대는 최대 1.7배 정도로 둡니다.
    k=1+near*(-.42 if not arriving else .45)*np.exp(-r*1.1);img=remap(img,w/2+u*k,h/2+q*k,cv.INTER_CUBIC)
    blur=img
    for n in range(6 if e<=1.6 else 8):blur=cv.addWeighted(blur,.5,cv.warpAffine(blur,cv.getRotationMatrix2D((w/2,h/2),0,1+.5*e/2**(n+1)),(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101),.5,0)
    out=img+(blur.astype(np.float32)-img)*(edge(w,h)*min(1,v*3))
    # 흰색을 덮으면 화면이 뿌옇게 되므로 밝기를 곱해서 번쩍입니다. 검은색은 검게 남습니다.
    power=surge.ease(power,2.6);out*=1+max(0,v-.6)/.4*.45*power   # 번쩍임은 누그러뜨리고 번짐은 그대로 길어집니다
    light=stars(w,h)*(v**1.4*(.45+.55*power))
    return (out+cv.merge([light*255,light*235,light*205])).clip(0,255).astype(np.uint8)

def shrunk(img):
    """작게 줄인 사본 네 장. 멀리 빨려 들어가 작아진 부분이 자글거리지 않게 골라 씁니다."""
    out=[img]
    for n in range(3):out.append(cv.resize(out[-1],(max(1,out[-1].shape[1]//2),max(1,out[-1].shape[0]//2)),interpolation=cv.INTER_AREA))
    return out

def pick(img,x,y,ratio):
    """img의 (x,y) 자리를 읽습니다. ratio는 줄어드는 배율이고, 그림 밖은 검은색입니다."""
    h,w=img.shape[:2];levels=shrunk(img);lod=np.clip(np.log2(np.maximum(ratio,1))-.5,0,3);out=None;top=float(lod.max())
    for n,small in enumerate(levels):
        if n and top<=n-1:break
        sh,sw=small.shape[:2];kx,ky=sw/w,sh/h
        got=cv.remap(small,(x+.5)*kx-.5,(y+.5)*ky-.5,cv.INTER_CUBIC if n==0 else cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT).astype(np.float32)
        out=got if out is None else out+(got-out)*np.clip(lod-(n-1),0,1)[...,None]
    return out

def collapse(img,v,power,arriving):
    """블랙홀 전환 (v1.2.13). v는 컷에서 1이 됩니다. 떠날 때는 장면 전체가 돌면서 가운데 점으로 빨려 들어가고,
    도착할 때는 그 점이 둥글게 커지며 다음 장면이 열립니다. 실제 크기로 그려서 선명합니다."""
    h,w=img.shape[:2];far=math.hypot(w/2,h/2);y,x=np.mgrid[0:h,0:w].astype(np.float32);u,q=x-(w-1)/2,y-(h-1)/2
    r=np.maximum(cv.magnitude(u,q)/far,.5/far);unit=min(w,h)/2/far
    if not arriving:
        # 장면 전체가 작아지면서 가운데부터 점점 빠르게 떨어집니다. 차가 너무 일찍 사라지지 않게 떨어지는 힘은 늦게 커집니다.
        # fall이 1이면 화면 모서리까지 모두 점 안에 있습니다. 가운데에 가까울수록 더 많이 돌아 나선이 됩니다.
        fall=v**4;small=1-.8*v**2.4;z=r/small;s=cv.pow(z*np.sqrt(z)+fall,2/3)
        turn=v*v*(1+3*power)*np.exp(-z*2.2)+(s-z)*(1+1.5*power);k=s/r
        c,d=np.cos(turn)*k,np.sin(turn)*k;out=pick(img,(w-1)/2+u*c-q*d,(h-1)/2+u*d+q*c,k)
        left=small*(1-fall)**(2/3)                                # 아직 남은 장면의 반지름
        core=.17*unit*v**1.6*min(1,left*2.2)            # 검은 구멍
        ring=min(1,v*1.6)**1.5*min(1,left*3)
        out*=(1-np.clip((core*1.6-r)/(core*.6+1e-4),0,1)*min(1,v*4))[...,None]
    else:
        # 점이 원으로 커집니다. 원 안은 항상 다음 장면으로 가득 차고, 화면 폭만큼 커지면 원래 크기가 됩니다.
        p=1-v;size=(p*p*(3-2*p)*.5+p*.5)**1.4*1.12;z=min(1,size/unit);k=max(1e-3,z*(2-z))
        turn=np.maximum(0,1-r/max(size,1e-4))*(1-z)**1.5*(1.5+3*power);c,d=np.cos(turn)/k,np.sin(turn)/k
        out=pick(img,(w-1)/2+u*c-q*d,(h-1)/2+u*d+q*c,np.full_like(r,1/k))
        soft=1.5/far+.012*size;out*=np.clip((size-r)/soft,0,1)[...,None]*min(1,p*5);core=size;ring=(1-p)**.7*min(1,p*6)
    # 구멍 또는 원의 빛나는 테두리와, 컷 앞뒤를 이어 주는 가운데의 빛나는 점.
    wide=.008*unit*2+.05*core;shine=(np.exp(-((r-core)/wide)**2)+.3*np.exp(-np.abs(r-core)/(wide*4)))*ring*(.35+.65*surge.ease(power,2.4))
    dot=max(0,v-.72)/.28;dot=dot*dot
    if dot:shine=shine+(1.6*np.exp(-(r/(.035*unit))**2)+.5*np.exp(-r/(.09*unit)))*dot
    return (out+cv.merge([shine*165,shine*205,shine*255])).clip(0,255).astype(np.uint8)
