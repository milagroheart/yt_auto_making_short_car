import cv2 as cv
import numpy as np
import math, time, aefx, angel, car_ai, negative, night, reveal, surge, warps, wheels
from functools import lru_cache

GROUPS_UI={
 '비트':('카메라 흔들림','글리치','RGB 분리','충격파','반전 플래시','푸른 네거티브','차 배경 반전','바퀴 차 배경 점등','흑백 줌 점프','암전 깜빡임','좌우 스윙','회전','배경 질주','비트 타코미터','좌우 반전','바퀴 리듬 회전','휠 계속 회전','앞바퀴 조향','휠 클로즈업'),
 '전환':('모션 블러','줌 블러','방사형 블러','휩 팬','차 확대 전환','차 점프 전환','후미등 전환','휠 전환','속도 램프','워프 전환','블랙홀 전환','빛 폭발 전환','흐림 겹침 전환','등장 반복',*angel.NAMES,'조각 전환','페이지 넘김','회전 매치 컷','좌우 회전 전환','위아래 회전 전환','차 주위 돌기'),
 '워프':('소용돌이','블랙홀','늘이기','젤리','거울 터널','어안 렌즈','물결','물결 들썩임','화면 강타','거울 타일','만화경','잔상'),
 '색감':('밤 분위기','비네팅','필름 그레인','할레이션','듀오톤 블루·레드','듀오톤 퍼플·옐로','네온 컬러','빛 번짐','흑백 펄스','색 전후','빛 훑기'),
 '레트로 · 그림':('VHS','스톱모션','그림 느낌','실루엣','설계도 스캔')}
# 화면에만 쓰는 이름(v1.2.17). '블랙홀 전환'과 헷갈리지 않게 합니다. 저장되는 이름은 바꾸지 않습니다.
LABELS={'블랙홀':'블랙홀 휘기'}
# Saved files keep this order, and effects are drawn in it.
NAMES=('밤 분위기','차 배경 반전','바퀴 차 배경 점등','흑백 줌 점프','푸른 네거티브','바퀴 리듬 회전','휠 계속 회전','앞바퀴 조향','휠 클로즈업','색 전후','설계도 스캔','배경 질주','물결','RGB 분리','줌 블러','방사형 블러','좌우 스윙','회전','빛 번짐','빛 훑기','흑백 펄스','네온 컬러','반전 플래시','좌우 반전',
 '카메라 흔들림','글리치','충격파','어안 렌즈','모션 블러','휩 팬','차 확대 전환','차 점프 전환','후미등 전환','휠 전환','속도 램프','워프 전환','블랙홀 전환','빛 폭발 전환','흐림 겹침 전환','등장 반복',*angel.NAMES,'소용돌이','블랙홀','늘이기','젤리','거울 터널','물결 들썩임','화면 강타','암전 깜빡임','거울 타일','만화경','잔상','조각 전환','페이지 넘김','회전 매치 컷','좌우 회전 전환','위아래 회전 전환','차 주위 돌기','스톱모션',
 '할레이션','듀오톤 블루·레드','듀오톤 퍼플·옐로','비네팅','필름 그레인','VHS','그림 느낌','실루엣','비트 타코미터')
ALWAYS=(*angel.NAMES,'밤 분위기','휠 클로즈업','흑백 줌 점프','빛 폭발 전환','흐림 겹침 전환','등장 반복','차 점프 전환','휠 계속 회전','바퀴 리듬 회전','앞바퀴 조향','차 주위 돌기','좌우 회전 전환','위아래 회전 전환','회전 매치 컷','워프 전환','블랙홀 전환','조각 전환','페이지 넘김','잔상','색 전후','설계도 스캔','후미등 전환','휠 전환','비트 타코미터','비네팅','필름 그레인','할레이션','듀오톤 블루·레드','듀오톤 퍼플·옐로','VHS','스톱모션','모션 블러','휩 팬','차 확대 전환','속도 램프','그림 느낌','실루엣')
NO_POWER=('좌우 반전',)
TOP=300   # 기본 줌, 흔들림, 효과 세기의 최댓값(%) (v1.2.25)
LIMIT={'휠 클로즈업':100,'앞바퀴 조향':100,'휠 계속 회전':100,'비트 타코미터':100}   # 실제 바퀴와 계기판이라 더 키우면 부자연스러운 효과
POWERS=(20,40,60,80,100,150,200,300)   # 영상 효과 창에서 고르는 강도
def limit(name):
    """효과마다 고를 수 있는 가장 큰 세기(%)."""
    return LIMIT.get(name,TOP)
CUT_ONLY=(*angel.NAMES,'휠 클로즈업','차 점프 전환','빛 폭발 전환','흐림 겹침 전환','등장 반복','차 주위 돌기','좌우 회전 전환','위아래 회전 전환','회전 매치 컷','휩 팬','워프 전환','블랙홀 전환','조각 전환','페이지 넘김','차 확대 전환','후미등 전환','휠 전환','속도 램프','색 전후','설계도 스캔')
# Drawn only on the timeline, because they need the clips around them or the whole picture.
TIMELINE=CUT_ONLY+('차 배경 반전','바퀴 차 배경 점등','바퀴 리듬 회전','휠 계속 회전','앞바퀴 조향','잔상','배경 질주','비트 타코미터')
RANGED=tuple(k for k in NAMES if k not in CUT_ONLY)   # effects that can cover part of a clip
MOST=24   # ranges in one clip
COLORS=('light','contrast','rich','warm','sharp')   # colour sliders, -100 to 100
# Playing speed along the clip as (position, speed). The average is evened out, so the clip keeps its source part.
CURVES={'일정':None,
 '몽타주 (빠름·느림 반복)':((0,3),(.2,3),(.3,.4),(.45,.4),(.55,3),(.7,3),(.8,.4),(1,.4)),
 '히어로 (가운데 느리게)':((0,3),(.28,3),(.4,.35),(.65,.35),(.77,3),(1,3)),
 '총알 (급히 느려짐)':((0,5),(.38,5),(.42,.25),(.72,.25),(.76,5),(1,5)),
 '점프 컷 (가운데 빠르게)':((0,.6),(.4,.6),(.47,5),(.55,5),(.62,.6),(1,.6)),
 '플래시 인 (빠르게 시작)':((0,5),(.25,5),(.45,.6),(1,.6)),
 '플래시 아웃 (빠르게 끝)':((0,.6),(.55,.6),(.75,5),(1,5))}
CUSTOM='사용자 지정';POINTS=12   # own speed curve: rows of [position 0 to 1, speed in percent]
WHIP=.16   # seconds on each side of a cut
def clean_points(rows):
    """Checked points of an own speed curve, or None when they cannot be used."""
    try:
        out=[[round(float(x),3),int(v)] for x,v in rows]
        ok=2<=len(out)<=POINTS and out[0][0]==0 and out[-1][0]==1 and all(a[0]<b[0] for a,b in zip(out,out[1:])) and all(10<=v<=1000 for _,v in out)
        return out if ok else None
    except (TypeError,ValueError,OverflowError):return None

def clean(x):
    if not isinstance(x,dict):x={}
    points=clean_points(x.get('points')) if x.get('curve')==CUSTOM else None
    names=x.get('names',[])
    groups=x.get('car',[])
    powers=x.get('powers') if isinstance(x.get('powers'),dict) else {}
    return dict(car=[k for k in car_ai.GROUPS if isinstance(groups,list) and k in groups],
                pattern=x.get('pattern') if x.get('pattern') in car_ai.MODES else car_ai.MODES[0],names=[k for k in NAMES if isinstance(names,list) and k in names],
                power=x.get('power') if x.get('power') in POWERS else 60,
                powers={k:min(v,limit(k)) for k,v in powers.items() if k in NAMES and type(v)==int and 5<=v<=TOP},
                light=x['light'] if type(x.get('light'))==int and 5<=x['light']<=TOP else None,
                interval=x.get('interval') if x.get('interval') in (0,1,2,4) else 1,
                # Size of the basic zoom and shake, 0 to 300 %. None follows the main window.
                **{k:x[k] if type(x.get(k))==int and 0<=x[k]<=TOP else None for k in ('zoom','shake')},
                curve=CUSTOM if points else x['curve'] if x.get('curve') in CURVES else '일정',points=points,
                color={k:v for k in COLORS if isinstance(x.get('color'),dict) and type(v:=x['color'].get(k))==int and v and -100<=v<=100},
                mute=x.get('mute') is True)

def clean_ranges(rows):
    """Effects for part of a clip: frames a to b (None = clip end), strength from p to q, only on beats or steady."""
    out=[]
    for r in rows if isinstance(rows,list) else []:
        if not isinstance(r,dict) or r.get('name') not in RANGED:continue
        a,b,p,q=(r.get(k) for k in 'abpq')
        if any(type(v)!=int for v in (a,p,q)) or a<0 or not (0<=p<=TOP and 0<=q<=TOP):continue
        if b is not None and (type(b)!=int or b<=a):continue
        p,q=(min(v,limit(r['name'])) for v in (p,q))
        out.append(dict(name=r['name'],a=a,b=b,p=p,q=q,beat=r.get('beat') is True))
    return out[:MOST]

def end(r,size):
    return size if r['b'] is None else min(r['b'],size)

def level_at(r,j,size):
    """Strength of a range at frame j of the clip. It changes evenly from p to q."""
    return round(r['p']+(r['q']-r['p'])*(j-r['a'])/max(1,end(r,size)-1-r['a']))

def at_frame(cfg,j,size):
    """Settings for frame j of a clip. An active range replaces the same effect of the whole clip."""
    now={r['name']:r for r in cfg.get('ranges',()) if r['a']<=j<end(r,size)}
    if not now:return cfg
    names=[k for k in cfg['names'] if k not in now];powers=dict(cfg['powers']);steady=[]
    for k,r in now.items():
        powers[k]=100 if k in NO_POWER else level_at(r,j,size)
        if powers[k]<1:continue
        (names if k in ALWAYS or r['beat'] else steady).append(k)
    out=dict(cfg,names=names,powers=powers)
    if steady:out['steady']=dict(cfg,names=steady,powers=powers,interval=0,frames=j-now['충격파']['a'] if '충격파' in now else 0,blue=j-now[negative.BLUE]['a'] if negative.BLUE in now else 0)
    return out

@lru_cache(2)
def grid(w,h):
    return np.indices((h,w),dtype=np.float32)

def power(cfg,name):
    """Strength of one effect, 5 to 300. Without its own value it follows the shared one."""
    return min(limit(name),cfg.get('powers',{}).get(name,cfg['power']))

KNEE,EXTRA=80,60   # 세기가 80을 넘으면 더 강해지고, 100에서는 예전의 160만큼 강합니다
def boost(v):
    """화면의 세기 v를 실제로 그릴 세기로 바꿉니다. 80까지는 그대로이고 100에 가까울수록 빠르게 커집니다.
    100을 넘으면 고르게 커져서 200은 100의 2배, 300은 3배입니다 (v1.2.25)."""
    if v>100:return (100+EXTRA)*v/100
    return v+EXTRA*min(1,max(0,v-KNEE)/(100-KNEE))**2

def strong(cfg,name):
    """효과를 그릴 때 쓰는 세기, 5~480. 설정 화면에 보이는 값은 power입니다."""
    return boost(power(cfg,name))

def punch(img,p):
    """이미 끝까지 바뀐 그림(p가 1을 넘을 때)은 대비와 색을 더 진하게 합니다."""
    p=surge.ease(p,3)
    return grade(img,dict(contrast=round(70*(p-1)),rich=round(60*(p-1)))) if p>1.01 else img

def on_beat(names):
    """Effects that show only when a beat falls inside the clip."""
    return [k for k in names if k not in ALWAYS]

def apply(img,cfg,beat,dt,ctx=None):
    """ctx: i = output frame number, out / inn = progress of a whip pan leaving or entering a clip,
    t = seconds from the start. An interval of 0 keeps beat effects on all the time."""
    names=cfg['names']
    ctx=ctx or {}
    if night.NAME in names:img=night.apply(img,strong(cfg,night.NAME)*.01)   # 다른 효과의 빛이 어두워지지 않게 가장 먼저 그립니다 (night.py)
    if 'swap' in ctx:   # 단계와 차, 바퀴의 위치는 engine.Composer.swapped가 정합니다
        mask,which,name=ctx['swap'];p=strong(cfg,name)*.01;img=negative.lit(img,mask,p) if which==negative.WHEEL else negative.swap(img,mask,which,p)
    if not names and 'steady' not in cfg:return whip(img,cfg,ctx)
    period=ctx.get('period',.5)   # 박자 사이의 시간(초)
    # 비트가 없는 프레임에도 당긴 화면을 유지해야 하므로 박자 효과보다 먼저 따로 그립니다.
    if negative.MONO in names:img=negative.mono(img,strong(cfg,negative.MONO)*.01,beat,dt,cfg['interval'],period,ctx.get('t',ctx.get('i',0)/30))
    if not cfg['interval']:
        t=ctx.get('t',ctx.get('i',0)/30)
        if negative.BLUE in names:img=negative.blue(img,strong(cfg,negative.BLUE)*.01,0,0,1,period,t)
        img=hit(classic(img,cfg,0,0,t),cfg,0,0,t)
    elif dt>=0 and beat%cfg['interval']==0:
        if negative.BLUE in names:img=negative.blue(img,strong(cfg,negative.BLUE)*.01,beat,dt,cfg['interval'],period)
        img=classic(img,cfg,beat,dt)
        img=hit(img,cfg,beat,dt)
    if 'steady' in cfg:
        # Ranges run on every frame, not only on beats.
        t=ctx.get('t',ctx.get('i',0)/30);on=cfg['steady'];on['age']=on['frames']/ctx.get('fps',30)
        if negative.BLUE in on['names']:img=negative.blue(img,strong(on,negative.BLUE)*.01,0,0,1,period,on['blue']/ctx.get('fps',30))   # 구간의 시작에서 바로 번쩍입니다
        img=hit(classic(img,on,0,0,t),on,0,0,t)
    return look(whip(img,cfg,ctx),cfg,ctx.get('i',0))

def warp(img,amount):
    """Bulge the centre. The map is built small and enlarged, because it is smooth."""
    h,w=img.shape[:2];x,y=small_grid(w,h);cx,cy=w/2,h/2
    r=((x-cx)**2+(y-cy)**2)/(cx*cx+cy*cy)*(1-.72*surge.over(amount))   # 100%를 넘으면 부푸는 곳이 넓어집니다
    k=1-min(1.3,amount)*.62*np.exp(-r*3.2)   # 1.3을 넘으면 가운데가 한 점으로 뭉개집니다
    return remap(img,cx+(x-cx)*k,cy+(y-cy)*k)

@lru_cache(4)
def small_grid(w,h):
    y,x=np.mgrid[0:h:complex(max(2,h//8)),0:w:complex(max(2,w//8))].astype(np.float32)
    return x,y

def remap(img,x,y):
    h,w=img.shape[:2]
    # Align the first and last samples with the picture edges when enlarging.
    m=np.float32([[(x.shape[1]-1)/(w-1),0,0],[0,(x.shape[0]-1)/(h-1),0]])
    big=[cv.warpAffine(v.astype(np.float32),m,(w,h),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE) for v in (x,y)]
    return cv.remap(img,big[0],big[1],cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)

def hit(img,cfg,beat,dt,t=None):
    """Newer beat effects. Each has its own length. With t they keep going instead of fading."""
    names=cfg['names'];h,w=img.shape[:2];s=min(h,w)
    def level(name):return strong(cfg,name)*.01
    if '카메라 흔들림' in names:
        a=level('카메라 흔들림')*math.exp(-6.5*dt)
        if a>.02:
            # Without a beat this is a loose handheld sway, because constant hard shaking is unpleasant.
            if t is None:sx,sy,turn=math.cos(61*dt+beat),math.cos(47*dt+beat*2.1),math.sin(39*dt+beat)
            else:sx,sy,turn=[.6*(math.sin(u*t)+math.sin(v*t+1))/2 for u,v in ((7.3,17.9),(9.1,14.3),(5.7,11.9))]
            dx=a*s*.045*sx;dy=a*s*.055*sy
            m=cv.getRotationMatrix2D((w/2,h/2),a*2.2*turn,1+.09*a);m[:,2]+=[dx,dy]
            img=cv.warpAffine(img,m,(w,h),borderMode=cv.BORDER_REFLECT_101)
    if any(k in names for k in warps.BEAT):img=warps.apply(img,names,level,beat,dt,t)
    if any(k in names for k in aefx.BEAT):img=aefx.apply(img,names,level,beat,dt,t,cfg.get('age'))
    if '어안 렌즈' in names:
        a=level('어안 렌즈')*math.exp(-5*dt)
        if a>.02:img=warp(img,a)
    if t is not None:dt=cfg.get('age',t)%.8   # a new wave every 0.8 s, counted from the start of a range
    if '충격파' in names and dt<.5:
        x,y=small_grid(w,h);cx,cy=w/2,h/2
        r=np.sqrt((x-cx)**2+(y-cy)**2)+1e-3
        far=math.hypot(cx,cy);front=far*(dt/.5)**.8*1.1;a=level('충격파');width=s*.13*(1+surge.over(a))   # 세게 밀수록 물결도 넓혀 그림이 접히지 않게
        push=a*s*.085*(1-dt/.5)*np.exp(-((r-front)/width)**2)*np.sin((r-front)/width*2.2+1.57)
        img=remap(img,x-(x-cx)/r*push,y-(y-cy)/r*push)
    if t is not None:dt=.12
    if '글리치' in names and dt<.24:
        rng=np.random.default_rng([beat,int(dt*22)] if t is None else [int(t*12)]);a=level('글리치')*(1-dt/.3);img=img.copy()
        for _ in range(4+int(9*a)):
            y=int(rng.integers(0,h));t=int(rng.integers(max(2,h//160),max(3,h//14)))
            img[y:y+t]=np.roll(img[y:y+t],int(rng.normal()*a*w*.11),axis=1)
        k=max(1,round(w*.022*a))
        img[:,k:,2]=img[:,:-k,2].copy();img[:,:-k,0]=img[:,k:,0].copy()
        for _ in range(int(3*a)+1):
            y=int(rng.integers(0,h));t=max(1,h//320);row=img[y:y+t]
            if len(row):img[y:y+t]=cv.addWeighted(row,.45,np.repeat(rng.integers(0,256,(len(row),w,1),dtype=np.uint8),3,axis=2),.55,0)
    return img

def whip(img,cfg,ctx):
    """Slide and smear sideways around a cut. Leaving speeds up, arriving slows down."""
    out,inn=ctx.get('out',0),ctx.get('inn',0);v=max(out,inn)
    if v<=0:return img
    h,w=img.shape[:2];p=.5+.005*ctx.get('whip_power',strong(cfg,'휩 팬'))
    shift=round(w*.62*v*v)*(-1 if out>=inn else 1);k=max(1,round(w*.42*p*v))
    # Work at half size: the smear hides the detail anyway.
    small=cv.resize(img,(w//2,h//2),interpolation=cv.INTER_AREA)
    small=cv.warpAffine(small,np.float32([[1,0,shift/2],[0,1,0]]),(w//2,h//2),borderMode=cv.BORDER_REFLECT_101)
    k=max(1,k//2)
    if k>1:small=cv.blur(small,(k,1),borderType=cv.BORDER_REFLECT_101)
    smear=cv.resize(small,(w,h),interpolation=cv.INTER_LINEAR);mix=min(1,v*5)
    return smear if mix>=1 else cv.addWeighted(img,1-mix,smear,mix,0)

@lru_cache(6)
def shade(w,h,amount):
    x,y=small_grid(w,h);r=((x/w*2-1)**2+(y/h*2-1)**2)/2
    m=1-amount*.95*np.clip((r-.16)/.84,0,1)**1.15
    return cv.merge([cv.resize((m.clip(0,1)*255).astype(np.uint8),(w,h),interpolation=cv.INTER_CUBIC)]*3)

@lru_cache(4)
def noise(w,h):
    k=max(1,min(w,h)/720)
    n=np.random.default_rng(7).normal(128,42,(int((h+96)/k)+1,int((w+96)/k)+1)).clip(0,255).astype(np.uint8)
    return cv.merge([cv.resize(n,(w+96,h+96),interpolation=cv.INTER_LINEAR)]*3)

@lru_cache(4)
def palette(name):
    # Dark tone, middle, light tone in BGR.
    stops={'듀오톤 블루·레드':[(120,24,10),(92,34,215),(170,196,255)],'듀오톤 퍼플·옐로':[(88,10,48),(130,70,214),(90,232,255)]}[name]
    x=np.linspace(0,1,256);lut=np.stack([np.interp(x,[0,.5,1],[c[i] for c in stops]) for i in range(3)],axis=1)
    return lut.astype(np.uint8).reshape(256,1,3)

@lru_cache(4)
def scanlines(w,h):
    step=max(2,round(min(w,h)/270));m=np.full((h,w,3),255,np.uint8)
    for k in range(max(1,step//2)):m[k::step]=196
    return m

def add_noise(img,i,amount):
    h,w=img.shape[:2];x,y=np.random.default_rng(i).integers(0,96,2);n=noise(w,h)
    return cv.addWeighted(img,1,n[y:y+h,x:x+w],amount,-128*amount)

def paint(img,p):
    """Flat areas of colour with dark outlines, like an illustration."""
    p=1-(1-p)**2   # already clear at middle strength
    h,w=img.shape[:2];r=min(1,400/min(h,w));size=max(2,round(w*r)),max(2,round(h*r))
    small=cv.resize(img,size,interpolation=cv.INTER_AREA)
    flat=small
    for _ in range(3):flat=cv.bilateralFilter(flat,7,38,7)
    hsv=cv.cvtColor(flat,cv.COLOR_BGR2HSV);hsv[:,:,1]=cv.convertScaleAbs(hsv[:,:,1],alpha=1.35);hsv[:,:,2]=cv.LUT(hsv[:,:,2],bands())
    flat=cv.resize(cv.cvtColor(hsv,cv.COLOR_HSV2BGR),(w,h),interpolation=cv.INTER_CUBIC)
    return cv.addWeighted(img,1-p,cv.multiply(flat,outline(small,w,h),scale=1/255),p,0)

@lru_cache(1)
def bands():
    # Seven brightness steps with soft edges, so noise does not flicker between them.
    x=np.linspace(0,1,256)**.85*7;k=np.floor(x);f=np.clip((x-k-.5)*3+.5,0,1)
    return ((k+f)/7*255).clip(0,255).astype(np.uint8)

def outline(small,w,h):
    """White picture with dark lines along edges."""
    g=cv.GaussianBlur(cv.cvtColor(small,cv.COLOR_BGR2GRAY),(0,0),1.1).astype(np.float32)
    d=cv.GaussianBlur(g,(0,0),2.6)-g
    m=(255-np.clip((d-2.2)*34,0,215)).astype(np.uint8)
    return cv.cvtColor(cv.resize(m,(w,h),interpolation=cv.INTER_CUBIC),cv.COLOR_GRAY2BGR)

def silhouette(img,p):
    """Dark shapes in black against a glowing background. The split follows each picture's brightness."""
    p=1-(1-p)**2   # already clear at middle strength
    h,w=img.shape[:2];r=min(1,540/min(h,w));size=max(2,round(w*r)),max(2,round(h*r))
    small=cv.resize(img,size,interpolation=cv.INTER_AREA)
    g=cv.GaussianBlur(cv.cvtColor(small,cv.COLOR_BGR2GRAY),(0,0),1.6).astype(np.float32)
    split=.55*float(g.mean())+.45*float(np.median(g))
    m=np.clip((g-split)/max(6,float(g.std())*.3)+.5,0,1);m=(m*255).astype(np.uint8)
    back=cv.resize(sunset(),(w,h),interpolation=cv.INTER_LINEAR)
    m=cv.cvtColor(cv.resize(m,(w,h),interpolation=cv.INTER_CUBIC),cv.COLOR_GRAY2BGR)
    return cv.addWeighted(img,1-p,cv.multiply(back,m,scale=1/255),p,0)

@lru_cache(1)
def sunset():
    stops=[(120,60,96),(96,92,238),(96,176,255),(170,226,255)]
    return np.stack([np.interp(np.linspace(0,3,64),range(4),[c[i] for c in stops]) for i in range(3)],axis=1).round().astype(np.uint8)[:,None]

def look(img,cfg,i):
    """Constant colour and texture looks."""
    names=cfg['names'];h,w=img.shape[:2];s=min(h,w)
    if '그림 느낌' in names:p=strong(cfg,'그림 느낌')*.01;img=punch(paint(img,min(1,p)),p)
    if '실루엣' in names:p=strong(cfg,'실루엣')*.01;img=punch(silhouette(img,min(1,p)),p)
    if '할레이션' in names:
        p=strong(cfg,'할레이션')*.01
        small=cv.resize(img,(max(1,w//6),max(1,h//6)),interpolation=cv.INTER_AREA)
        light=cv.subtract(cv.cvtColor(small,cv.COLOR_BGR2GRAY),188)
        glow=cv.GaussianBlur(light,(0,0),max(1,s/170))
        tint=cv.merge([cv.convertScaleAbs(glow,alpha=v) for v in (.4,1.0,3.4)])
        img=cv.addWeighted(img,1,cv.resize(tint,(w,h)),surge.ease(p,3.6)*1.25,0)
    for name in ('듀오톤 블루·레드','듀오톤 퍼플·옐로'):
        if name in names:
            v=strong(cfg,name)*.01;p=min(1,v)
            tone=cv.applyColorMap(cv.cvtColor(img,cv.COLOR_BGR2GRAY),palette(name))
            img=punch(cv.addWeighted(img,1-p,tone,p,0),v)
    if 'VHS' in names:
        p=strong(cfg,'VHS')*.01;q=min(1,p)   # q는 섞는 비율이라 1을 넘지 않습니다
        ycc=cv.cvtColor(cv.resize(img,(max(2,w//3),max(2,h//2)),interpolation=cv.INTER_AREA),cv.COLOR_BGR2YCrCb)
        ycc=cv.resize(ycc,(w,h),interpolation=cv.INTER_LINEAR);k=max(1,round(w*.012*p))
        chroma=cv.blur(ycc,(4*k+1,1));y=cv.cvtColor(img,cv.COLOR_BGR2YCrCb)[:,:,0]
        soft=cv.addWeighted(y,1-.7*q,ycc[:,:,0],.7*q,4)
        img=cv.cvtColor(cv.merge([soft,np.roll(chroma[:,:,1],k,axis=1),np.roll(chroma[:,:,2],-k,axis=1)]),cv.COLOR_YCrCb2BGR)
        img=cv.addWeighted(img,1-q,cv.multiply(img,scanlines(w,h),scale=1/255),q,0)
        # A noisy tracking band drifts down the picture.
        t=max(4,h//26);top=(i*max(1,h//170))%(h+t*4)-t;a,b=max(0,top),min(h,top+t)
        if b>a:img[a:b]=add_noise(np.roll(img[a:b],round(w*.02*p),axis=1),i,.8*surge.ease(p,2.4))
        img=stamp(add_noise(img,i+5,.16*surge.ease(p,3.4)),s)
    if '비네팅' in names:img=cv.multiply(img,shade(w,h,min(1.3,strong(cfg,'비네팅')*.01)+1.2*surge.over(strong(cfg,'비네팅')*.01)),scale=1/255)
    if '필름 그레인' in names:img=add_noise(img,i,.42*surge.ease(strong(cfg,'필름 그레인')*.01,3.4))
    return img

def stamp(img,s):
    h,w=img.shape[:2];d=time.localtime();scale=s/620;thick=max(1,round(s/300))
    for n,text in enumerate(['PLAY >',f'{d.tm_year}. {d.tm_mon:02}. {d.tm_mday:02}']):
        at=(round(w*.06),round(h*.075+n*s*.062))
        cv.putText(img,text,(at[0]+thick,at[1]+thick),cv.FONT_HERSHEY_DUPLEX,scale,(30,30,30),thick,cv.LINE_AA)
        cv.putText(img,text,at,cv.FONT_HERSHEY_DUPLEX,scale,(235,240,240),thick,cv.LINE_AA)
    return img

def hold(cfg,k,fps,size=0):
    """Stop motion: number of the output frame whose picture is held at frame k."""
    r=next((r for r in reversed(cfg.get('ranges',())) if r['name']=='스톱모션' and r['a']<=k<end(r,size)),None)
    if r:
        # The rate can change inside a range, so count the pictures from its start.
        kept=r['a'];phase=0
        for j in range(r['a']+1,k+1):
            v=level_at(r,j,size);old=int(phase);phase+=hold_rate(v)/fps if v else 1
            if int(phase)>old:kept=j
        return kept
    if '스톱모션' not in cfg['names']:return k
    rate=hold_rate(power(cfg,'스톱모션'));return int(int(k*rate/fps+1e-6)*fps/rate+.999)

def hold_rate(v):
    """Pictures per second of stop motion at this strength."""
    return float(np.interp(v,[20,40,60,80,100,200,300],[15,12,10,8,4,3,2]))   # 100은 6장에서 4장으로 줄여 더 끊깁니다

def ramp(cfg,u):
    """Position in the source part at position u of the clip, both 0 to 1.
    Speed ramp: fast at the start, slow at the end, same source part in the same time."""
    if '속도 램프' in cfg['names']:
        v=strong(cfg,'속도 램프');p=.35+.006*min(100,v);u=(1-p)*u+p*(1-(1-u)**(3+min(60,max(0,v-100))*.025+max(0,v-160)*.014))   # 최대에서는 시작이 더 빠릅니다
    if cfg.get('curve','일정')!='일정':u=float(np.interp(u,np.linspace(0,1,1001),travel(tuple(map(tuple,cfg['points'])) if cfg['curve']==CUSTOM else cfg['curve'])))
    return u

def speeds(key):
    """Speed at 1001 places of a curve. key = preset name, or the points of an own curve as tuples."""
    u=np.linspace(0,1,1001)
    if isinstance(key,str):x,v=zip(*CURVES[key]);return np.interp(u,x,v)
    # Own curves run smoothly from point to point, on a scale where 0.1x and 10x are equally far from 1x.
    x,v=zip(*key);n=np.clip(np.searchsorted(x,u,side='right')-1,0,len(x)-2);x=np.array(x);v=np.log(v)
    t=(u-x[n])/(x[n+1]-x[n]);t=t*t*(3-2*t);return np.exp(v[n]+(v[n+1]-v[n])*t)

@lru_cache(64)
def travel(key):
    """Distance covered along a speed curve, 0 to 1."""
    v=speeds(key);d=np.r_[0,np.cumsum((v[1:]+v[:-1])/2)];return d/d[-1]

def warped(cfg):
    """True when the clip does not play at an even speed."""
    return '속도 램프' in cfg['names'] or cfg.get('curve','일정')!='일정'

@lru_cache(8)
def tones(light,contrast,warm):
    """Brightness curve per colour channel. Brightness bends the middle, so black and white stay."""
    x=np.linspace(0,1,256)**(2**(-light*.009));x=(x-.5)*(1+contrast*(.007 if contrast>0 else .005))+.5
    return np.stack([x*(1-warm*.0022),x,x*(1+warm*.0018)],axis=1).clip(0,1).__mul__(255).round().astype(np.uint8)[:,None]

def grade(img,color):
    """Colour correction of the plain picture, before zoom and effects."""
    v={k:color.get(k,0) for k in COLORS};h,w=img.shape[:2]
    if v['light'] or v['contrast'] or v['warm']:img=cv.LUT(img,tones(v['light'],v['contrast'],v['warm']))
    if v['rich']:
        k=1+v['rich']*.01;gray=np.float32([.114,.587,.299])*(1-k);img=cv.transform(img,np.tile(gray,(3,1))+np.eye(3,dtype=np.float32)*k)
    if v['sharp']:
        soft=cv.GaussianBlur(img,(0,0),max(.8,min(h,w)/(700 if v['sharp']>0 else 300)));a=v['sharp']*(.012 if v['sharp']>0 else .01);img=cv.addWeighted(img,1+a,soft,-a,0)
    return img

def trail(cfg):
    """Motion blur length in seconds."""
    return .025+.0007*strong(cfg,'모션 블러') if '모션 블러' in cfg['names'] else 0

def peek(cfg):
    """Seconds after a beat where a still picture shows the effect best."""
    # Half way through a change from grey or from a drawing says more than its first picture.
    if wheels.used(cfg):return .3   # 바퀴가 돌아간 모습
    return .1 if '충격파' in cfg['names'] or negative.MONO in cfg['names'] else .25 if aefx.SWEEP in cfg['names'] else .5 if any(k in cfg['names'] for k in reveal.NAMES) else 0

def spin(img,angle):
    """Smear in circles around the centre, over this many degrees. The centre stays sharp."""
    h,w=img.shape[:2]
    # Mixing the picture with a turned copy of itself doubles the number of copies each time: 32 after 5 rounds.
    for k in range(5 if angle<=18 else 7):   # 많이 번질 때는 사본을 늘려 계단이 보이지 않게
        turn=[cv.warpAffine(img,cv.getRotationMatrix2D((w/2,h/2),d*angle/2**(k+2),1),(w,h),borderMode=cv.BORDER_REFLECT_101) for d in (-1,1)]
        img=cv.addWeighted(turn[0],.5,turn[1],.5,0)
    return img

def classic(img,cfg,beat,dt,t=None):
    names=cfg['names'];step=1 if t is not None else beat//cfg['interval']
    if '좌우 반전' in names and step%2:img=cv.flip(img,1)
    # Strength now, or 0 once the effect has faded out.
    now={k:strong(cfg,k)*.01*math.exp(-10*dt) for k in names}
    now={k:v for k,v in now.items() if v>=.025}
    if not now:return img
    h,w=img.shape[:2];s=min(h,w)
    # On a beat they jump to one side and settle. With t they swing slowly from side to side.
    sign=(-1)**int(step);turn=slide=sign;wave=dt*26
    if t is not None:sign=1;turn=math.sin(t*3.9);slide=math.sin(t*5.3);wave=t*9
    border=cv.BORDER_REFLECT_101
    if '회전' in now or '좌우 스윙' in now:
        angle=turn*now.get('회전',0)*5
        shift=slide*now.get('좌우 스윙',0)*.055
        m=cv.getRotationMatrix2D((w/2,h/2),angle,1+abs(shift)*2+abs(angle)*.03)
        m[0,2]+=shift*w
        img=cv.warpAffine(img,m,(w,h),borderMode=border)
    if '물결' in now:
        a=now['물결']
        y,x=grid(w,h)
        img=cv.remap(img,x+(a*s*.025*np.sin(y[:,0:1]*(19/h)-wave)*sign).astype('f'),y,cv.INTER_LINEAR,borderMode=border)
    if '줌 블러' in now:
        a=now['줌 블러']
        src=img;count=max(4,round(2.5*a))   # 100%를 넘으면 사본을 늘려 길게 번지게 합니다
        for j in range(1,count+1):
            z=cv.getRotationMatrix2D((w/2,h/2),0,1+.092*j/count*a)
            img=cv.addWeighted(img,.8,cv.warpAffine(src,z,(w,h)),.2,0)
    if '방사형 블러' in now:img=spin(img,now['방사형 블러']*11)
    if '빛 번짐' in now:
        a=now['빛 번짐']
        small=cv.resize(img,(max(1,w//5),max(1,h//5)))
        glow=cv.GaussianBlur(cv.subtract(small,(120,120,120)),(0,0),max(1,s/180))
        img=cv.addWeighted(img,1,cv.resize(glow,(w,h)),surge.ease(a,3.4)*1.5,0)
    if '네온 컬러' in now:
        a=surge.ease(now['네온 컬러'],3)   # 더 키우면 초록이 모두 사라집니다
        img=cv.transform(img,np.array([[1+.3*a,0,.12*a],[0,1-.27*a,0],[.12*a,0,1+.16*a]],np.float32))
    if '흑백 펄스' in now:
        b=surge.over(now['흑백 펄스']);a=min(1,now['흑백 펄스'])   # 섞는 비율이라 1까지. 최대에서는 더 오래 남습니다
        img=cv.addWeighted(img,1-a,cv.cvtColor(cv.cvtColor(img,cv.COLOR_BGR2GRAY),cv.COLOR_GRAY2BGR),a,0)
        if b:img=grade(img,dict(contrast=round(100*b)))   # 100%를 넘으면 대비도 강해집니다
    if 'RGB 분리' in now:
        a=now['RGB 분리']
        k=max(1,round(s*.018*a))
        pad=cv.copyMakeBorder(img,0,0,k,k,border)
        img=cv.merge([pad[:,:w,0],img[:,:,1],pad[:,2*k:,2]])
    if '반전 플래시' in now:
        a=min(1,now['반전 플래시'])
        img=cv.addWeighted(img,1-a,cv.bitwise_not(img),a,50*a)
    return img
