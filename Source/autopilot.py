"""'AI 자동 완성': from the videos alone to a finished timeline.

Looks at the videos (movement, light, cars, colour), chooses the free music, the length of every clip, effects, transitions,
sounds and texts, and has extra scenes made with HyperFrames (hyper.py). Everything runs on this PC and costs nothing.
Every choice ends up on the normal timeline, where it can be changed.
"""
import colorsys,copy,random
from pathlib import Path
import cv2 as cv
import numpy as np
import aefx,carzoom,designs,drive,effects,director,frames,hyper,impact,introcar,negative,night,orbit,partcut,plate,relation,scenes,soundplan,spin,timeline,warps
import tune as tuning
from engine import Composer,dims,fit,music_dir,new_label,plan,read_info
from mix_voice import soundtrack
from music import MODES,PRESETS,RATE
from recommend import recommend

OWN='지금 음악 설정 그대로';AI='무료 자동 작곡';PAID='새 노래 (ElevenLabs · 유료)'
SING={'질주':'강렬한 보컬','네온':'팝','시네마':'부드러운 보컬'}   # way of singing that fits a mood
# Music that fits as well as the recommended one, so that another run gives another result.
FAMILY=(('다크 퐁크','드리프트 퐁크 (남녀)','드리프트 퐁크 (여성)','브라질리언 퐁크 (남녀)','보컬 퐁크 (남성)','트랩'),
 ('네온 하우스','슬랩 하우스 (여성)','슬랩 하우스 (남성)','보컬 하우스 (여성)','남녀 주고받기 하우스'),
 ('EDM','퓨처 베이스 (여성)','사이버 트랜스'),('하드 테크노','하이퍼 테크노 (여성)'),('드럼앤베이스','하드 테크노'),('힙합','트랩 보컬 (남성)'),
 ('시네마틱','사이버 드림','딥 하우스 (남성)'),('로파이','사이버 칠','사이버 선셋'),('록','드럼앤베이스'),('사이버펑크','사이버 트랜스'))
# How a mood looks. beat: on strong beats, cut: between clips, tone: on every clip. The first list of titles is for bright videos, the second for dark ones.
LOOKS={
 '질주':dict(soft=False,accent='#ff3b1f',beat=('카메라 흔들림','충격파',drive.RUSH,'RGB 분리','글리치','줌 블러','반전 플래시',negative.MONO),calm=('빛 훑기',),cut=(carzoom.NAME,'휩 팬',warps.JUMP,aefx.SLICE,negative.BURST,negative.MELT),tone=('비네팅',),color=dict(contrast=18,rich=12,sharp=15),
  titles=(('FULL THROTTLE','NO LIMITS','BORN TO DRIVE'),('NIGHT RUN','NO LIMITS','FULL THROTTLE')),small='FEEL THE POWER',words=('POWER','SPEED','CONTROL'),end='SEE YOU ON THE ROAD'),
 '네온':dict(soft=False,accent='#21d4fd',beat=('RGB 분리','거울 타일','방사형 블러','빛 번짐','어안 렌즈','좌우 스윙',negative.MONO),calm=('빛 훑기','잔상'),cut=(warps.JUMP,'휩 팬',carzoom.NAME,aefx.SLICE,negative.BURST,negative.MELT),tone=('할레이션','비네팅'),color=dict(contrast=12,rich=22),
  titles=(('CITY DRIVE','PURE MOTION','FEEL THE BEAT'),('NIGHT DRIVE','AFTER DARK','CITY LIGHTS')),small='DRIVE THE VIBE',words=('LIGHT','MOTION','RHYTHM'),end='DRIVE WITH ME'),
 '시네마':dict(soft=True,accent='#f2c27b',beat=('빛 번짐','빛 훑기'),calm=('빛 훑기',),cut=('모션 블러','페이지 넘김','휩 팬',negative.MELT),tone=('비네팅','필름 그레인'),color=dict(contrast=10,warm=10),
  titles=(('THE ART OF DRIVE','TIMELESS','PURE DESIGN'),('AFTER MIDNIGHT','TIMELESS','PURE DESIGN')),small='EVERY DETAIL MATTERS',words=('LINE','LIGHT','SOUL'),end='DRIVE BEAUTIFUL')}

# 화면을 흔들거나 튀게 하는 박자 효과. 메인 화면의 흔들림을 끄면 SHAKY를, 비트 줌이 0이면 JUMPY까지 쓰지 않습니다
SHAKY=('카메라 흔들림','좌우 스윙','충격파',warps.SLAM)
JUMPY=SHAKY+('글리치','줌 블러','방사형 블러','반전 플래시','어안 렌즈','거울 타일',warps.RIPPLE,warps.BLINK,warps.STRETCH,warps.JELLY,warps.SWIRL,warps.TUNNEL,negative.MONO,negative.SWAP,negative.ORDER,negative.BLUE,negative.REPLAY)

LEAP=('휩 팬',warps.JUMP,aefx.SLICE,carzoom.NAME,negative.BURST)   # 크게 튀는 전환. 비트가 없는 구간 안에서는 쓰지 않습니다

def steady(look,o):
    """메인 화면의 비트 줌과 흔들림을 따르는 분위기. zoom = 클립에 넣을 수 있는 가장 큰 줌."""
    out=JUMPY if not o['amount'] else () if o['shake'] else SHAKY
    return dict(look,zoom=o['amount'],out=out,beat=tuple(k for k in look['beat'] if k not in out)+(look['calm'] if out==JUMPY else ()))   # 줄어든 자리는 조용한 효과로 채웁니다

def mood(style):
    """Look that belongs to a genre."""
    if any(k in style for k in ('로파이','시네마틱','칠','앰비언트','레인','선셋','드림','딥')):return '시네마'
    if any(k in style for k in ('하우스','사이버','퓨처','트랜스')):return '네온'
    return '질주'

def choose_music(files,rng,last=''):
    """Genre for these videos, and why. last = genre of the video before, which is left out to get some change."""
    picks,why=recommend(files,max(12,min(24,len(files)*2)),ranked=True)
    return vary(picks,rng,last),why

def vary(picks,rng,last=''):
    """추천 장르(picks, 잘 맞는 순서) 또는 비슷한 장르 중 하나를 고릅니다. 메인 화면의 자동 추천도 함께 써서 늘 같은 장르가 나오지 않게 합니다."""
    # The best fit comes most often, the next ones sometimes. Relatives of the genre bring more change.
    pick=rng.choices(picks,(5,3,2)[:len(picks)])[0];rows=[r for r in FAMILY if r[0]==pick] or [r for r in FAMILY if pick in r] or [(pick,)]
    return rng.choice([k for k in rng.choice(rows) if k in PRESETS and k!=last] or [pick])

def widen(picks,rng):
    """추천 장르마다 비슷한 장르를 하나씩 더한 목록. '영상에 맞는 장르 추천' 창에서 씁니다."""
    out=list(picks)
    for p in picks:
        near=[k for r in FAMILY if p in r for k in r if k in PRESETS and k not in out]
        if near:out.append(rng.choice(near))
    return out

def energies(x,cuts,fps):
    """Loudness of the music in every clip, 0 to 1."""
    e=[float(np.sqrt(np.mean(x[int(a*RATE/fps):max(int(a*RATE/fps)+1,int(b*RATE/fps))]**2)+1e-12)) for a,b in zip(cuts,cuts[1:])];lo,hi=min(e),max(e)
    return [(v-lo)/(hi-lo) if hi-lo>.08*hi else .5 for v in e]

def thumps(x):
    """1초에 100번 잰 낮은 소리(30~130Hz)의 크기와, 그 소리가 갑자기 커지는 정도."""
    m=x.mean(axis=1);m=m[:len(m)//48*48];y=np.pad(m.reshape(-1,48).mean(1),64)   # 1초 1000개로 줄여 가볍게 계산
    low=np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(y,128)[::10]*np.hanning(128),axis=1))[:,4:17]
    low=np.sqrt((low**2).sum(1));return low,np.maximum(0,np.diff(low,prepend=low[:1]))

def halved(tl,x,beat):
    """노래 속도가 실제의 절반으로 잡혔으면 True (150 BPM을 75로 잡은 경우). 비트 구간에서 박자와 박자 한가운데의 드럼 소리가 박자만큼 센지 봅니다."""
    b=np.asarray(tl['beats'],float);cuts=[c/tl['fps'] for c in timeline.cuts(tl)]
    if len(b)<8 or np.median(np.diff(b))<.7:return False
    m=np.pad(x.mean(axis=1),512);w=np.lib.stride_tricks.sliding_window_view(m,1024)[::480];win=np.hanning(1024);rise=np.zeros(len(w))
    for k in range(0,len(w),2000):   # 긴 노래도 메모리를 적게 쓰도록 나누어 계산
        p=max(0,k-1);f=np.log1p(np.abs(np.fft.rfft(w[p:k+2000]*win,axis=1))[:,:320]);d=np.maximum(0,np.diff(f,axis=0)).sum(1);rise[p+1:p+1+len(d)]=d
    top=lambda t:float(rise[max(0,int(t*100)-5):int(t*100)+7].max(initial=0));on=lambda t:any(q and p<=t<r for q,p,r in zip(beat,cuts,cuts[1:]))
    rows=[(top(p),top((p+q)/2)) for p,q in zip(b,b[1:]) if on(p)]
    if len(rows)<6:return False
    first,middle=np.median(rows,axis=0);return bool(middle>.6*first)

def drums(x,cuts,fps):
    """클립마다 드럼과 저음 비트가 있으면 True. 목소리나 잔잔한 소리만 있는 곳은 False.
    30~130Hz 소리의 크기와 순간적으로 커지는 정도를, 그 노래에서 가장 센 부분과 비교합니다."""
    low,hit=thumps(x);at=[int(c*100/fps) for c in cuts]
    rows=np.array([[v[a:max(a+1,b)].mean() if a<len(v) else 0 for v in (low,hit)] for a,b in zip(at,at[1:])]);top=np.percentile(rows,90,axis=0)
    if top[1]<.6*float(np.sqrt(np.mean(x.mean(axis=1)**2)))+1e-6:return [False]*len(rows)   # 노래 전체에 비트가 거의 없음
    v=(rows/(top+1e-9)).mean(1);on=[bool(q>=.48) for q in v]
    # 비트가 이어지는 중에 한 클립만 조금 약해진 곳은 비트가 있는 것으로 봅니다
    return [q or 0<k<len(on)-1 and on[k-1] and on[k+1] and v[k]>.3 for k,q in enumerate(on)]

def pace(tl,files,info,soft,last):
    """Short clips where the music is strong and long ones where it is quiet."""
    size=len(tl['marks'])-1;beat=float(np.median(np.diff(tl['marks'])))/tl['fps'];found=timeline.by_music(tl,0,size) or [2]*size;k=0
    lead=1 if tl.get('wait') and size>1 else 0;sizes=[1]*lead   # 노래가 늦게 들어오면 그 전까지를 첫 클립으로 둡니다
    # Clips much longer than their source would play in slow motion.
    most=max(1,int(float(np.median([n/r for r,n in map(info,files)]))*1.25/beat))
    for at in range(lead,size,4):
        while k<len(found)-1 and sum(found[:k+1])<=at:k+=1
        sizes+=timeline.even(min(4,size-at),max(1,min(most,4,max(2 if soft else 1,min(found[k],2 if soft else 4)*(2 if beat<.4 else 1)))))
    def good(file,span):return scenes.starts(scenes.known(file,info(file)),info(file),span)
    timeline.recut(tl,0,len(tl['shots'])-1,sizes,files,list(range(len(files))),info,last,good)

def seen(shot,info):
    """How well a car can be seen in the middle of a clip."""
    q=scenes.known(shot['file'],info(shot['file']));return float(np.interp(shot['start']+shot['frames']/2,scenes.places(info(shot['file'])),q)) if q else 0.

def decorate(tl,x,look,info,rows,turning=None,walks=(),force=1,rng=random):
    """Effects of every clip, chosen by relation.py from what the clips show and how they belong together. The music decides how strong they are.
    rows = moments of every clip. walks = cuts inside a walk around the car. force = 효과 세기 0~3 (impact.FORCES). 강부터는 큰 비트에 충격 효과를 겹칩니다.
    Returns the names of the transitions and the number of big beats with impacts."""
    look=dict(look,rush=impact.RUSH[force]);dusk=look.get('night')   # 밤처럼: 모든 클립에 밤 분위기를 넣습니다
    cuts=timeline.cuts(tl);power=energies(x,cuts,tl['fps']);cars=[seen(s,info) for s in tl['shots']];beat=drums(x,cuts,tl['fps']);tl['double']=halved(tl,x,beat);full=[p for p,q in zip(power,beat) if q]
    # 비트가 있는 클립 가운데 센 곳에 튀는 효과를 넣습니다. 조용한 곳이 많을수록 비트 구간에 더 많이 들어갑니다
    strong=float(np.quantile(full,.6*len(full)/len(power))) if full else 2.
    links=[(orbit.NAME,r) if k in walks else (q,r) for k,(q,r) in enumerate(relation.joins(rows,power,look,turning))]
    # 목소리만 나오는 조용한 구간 안에서는 장면도 튀지 않게 바꿉니다. 장면 연결을 직접 고른 때는 그대로 둡니다
    if not turning:links=[(None if q in LEAP and not (beat[k] or beat[k+1]) else q,r) for k,(q,r) in enumerate(links)]
    beats=relation.accents(rows,[p if q else -1. for p,q in zip(power,beat)],strong,look,links,cars)
    # 흑백 줌 점프는 멀어졌다 돌아올 시간이 있는 클립에만 씁니다. 세기가 약이면 쓰지 않습니다
    beats=['RGB 분리' if q==negative.MONO and (force<1 or cuts[n+1]-cuts[n]<.7*tl['fps']) else q for n,q in enumerate(beats)]
    for n,s in enumerate(tl['shots']):
        e=power[n];long=(cuts[n+1]-cuts[n])/tl['fps'];names=list(look['tone']);powers={k:35 for k in names}
        if dusk:names.append(night.NAME);powers[night.NAME]=60
        level=int((45+35*e)*(.65 if force<1 else 1))
        if beats[n]:names.append(beats[n]);powers[beats[n]]=level
        turn=links[n][0] if n<len(links) else None
        if turn:names.append(turn);powers[turn]=min(100,level+15)
        cfg=dict(names=names,powers=powers,interval=1 if beat[n] and (e>=strong or s['slots']<2 and not tl['double']) else 2,zoom=min(look['zoom'],impact.zoom(force,look['soft'],e)) if beat[n] else 0,color=look['color'])
        if not beat[n]:cfg['shake']=0   # 비트가 없는 곳은 줌도 흔들림도 없습니다
        if long>1.5 and s['frames']/info(s['file'])[0]>1 and cars[n]>.3:cfg['curve']='히어로 (가운데 느리게)' if not look['soft'] else '플래시 인 (빠르게 시작)'
        s['effects']=timeline.override(cfg)
    struck=impact.strike(tl,thumps(x)[1],power,beat,beats,look['out'],force,rng)
    struck+=impact.spark(tl,beat,[c>.45 and relation.whole(r[1])>.3 for c,r in zip(cars,rows)],look['out'],force,rng)   # 번쩍이는 효과는 서로 1초 넘게 떨어뜨립니다
    return [k for (k,_),s in zip(links,tl['shots']) if k in s['effects']['names']],struck

# ---- pictures for the extra scenes
def frame(path,k,most=1400,video=None):
    """video = 이미 열어 둔 frames.Reader. 없으면 여기서 엽니다."""
    if video is None:
        with frames.Reader(path) as video:return frame(path,k,most,video)
    f=video.get(k)
    if f is None:return None
    r=most/max(f.shape[:2]);return cv.resize(f,None,fx=r,fy=r,interpolation=cv.INTER_AREA) if r<1 else f

def best_pictures(tl,info,count,check=lambda:None):
    """Sharp and well lit moments of the clips in use, from as many videos as possible."""
    rows=[];spots={}
    # 영상마다 앞에서부터 한 번에, 여러 영상을 동시에 읽습니다 (frames.py).
    for s in tl['shots']:spots.setdefault(s['file'],set()).add(s['start']+s['frames']//2)
    def work(q):
        with frames.Reader(q[0]) as video:return {(q[0],k):frame(q[0],k,video=video) for k in sorted(q[1])}
    ready={k:f for part in frames.each(work,spots.items()) for k,f in part.items()}
    for s in tl['shots']:
        f=ready[s['file'],s['start']+s['frames']//2]
        if f is None:continue
        g=cv.cvtColor(cv.resize(f,(180,round(180*f.shape[0]/f.shape[1]))),cv.COLOR_BGR2GRAY)
        rows.append((min(1,cv.Laplacian(g,cv.CV_32F).var()/900)+seen(s,info)+.6*(1-abs(float(g.mean())-115)/115),s['file'],f,s))
    def marked(s,f):return f if s.get('plate_off') else plate.stamp(tl,s['file'],s['start']+s['frames']//2,f,check,clip=s)[0]   # 번호판 문구도 사진에 넣습니다
    out=[];used={}
    while rows and len(out)<count:
        row=max(rows,key=lambda q:q[0]-1.5*used.get(q[1],0));rows=[q for q in rows if q is not row];used[row[1]]=used.get(row[1],0)+1;out.append(marked(row[3],row[2]))
    # A single short clip still gives three different pictures.
    for k in (.15,.5,.85):
        if len(out)<3:
            f=frame(tl['shots'][0]['file'],info(tl['shots'][0]['file'])[1]*k)
            if f is not None:out.append(f)
    return out

def view(path,info,most=1400):
    """영상에서 차가 가장 잘 보이는 장면. 아직 분석하지 않은 영상은 가운데 장면 (인트로 차 고르기에 씁니다)."""
    q=info(path);v=scenes.known(path,q);return frame(path,scenes.places(q)[int(np.argmax(v))] if v else q[1]//2,most)

def cut_car(files,info,check,most=2,liked=()):
    """The best view of a whole car with everything around it removed, or None. most = 한 영상에서 살펴볼 장면 수, liked = 번호판을 직접 놓은 영상(먼저 고름).
    오려 낸 차, 그 장면, 영상, 프레임 번호, 오린 자리(x, y, 너비, 높이)를 돌려줍니다."""
    spots=sorted(((v,p,k) for p in dict.fromkeys(files) for v,k in zip(scenes.known(p,info(p)) or (),scenes.places(info(p)))),key=lambda q:-q[0])
    best=None;tried={}
    for v,p,k in spots:
        if v<.35 or sum(tried.values())>=10:break
        if tried.get(p,0)>=most:continue
        check();tried[p]=tried.get(p,0)+1;f=frame(p,k)
        if f is None:continue
        mask,found=carzoom.cutout(f,check)
        if not found:continue
        m=(mask>.5).astype(np.uint8);h,w=m.shape;x,y,bw,bh=cv.boundingRect(m)
        # A car that runs out of the picture would look chopped off.
        cut=sum((x<w*.03,x+bw>w*.97,y<h*.03,y+bh>h*.97));full=m.sum()/max(1,bw*bh)
        if cut>0 or not .3<full or bw*bh<.05*w*h:continue
        # cutout은 화면 끝에 걸린 차의 가장자리를 흐리게 지우므로, 잘린 차도 조금 안쪽에서 끝납니다. 온전한 차가 하나라도 있으면 그쪽을 씁니다.
        edge=max(w,h)*.022;cut=sum((x<edge,x+bw>w-edge,y<edge,y+bh>h-edge))
        score=v+min(1,bw/900)+full-cut+.3*(p in liked)
        if best is None or score>best[0]:best=score,np.dstack([f,(mask*255).astype(np.uint8)])[y:y+bh,x:x+bw],f,p,k,(x,y,bw,bh)
    return best and best[1:]

def accent(pic,usual):
    """Strongest colour of the car or the picture, made bright enough for graphics."""
    a=pic[:,:,3]>200 if pic.shape[2]==4 else np.ones(pic.shape[:2],bool);hsv=cv.cvtColor(pic[:,:,:3],cv.COLOR_BGR2HSV)[a]
    hsv=hsv[(hsv[:,1]>95)&(hsv[:,2]>70)]
    if len(hsv)<.12*a.sum():return usual   # black, white and grey cars
    hue=int(np.argmax(cv.GaussianBlur(np.bincount(hsv[:,0],minlength=180).astype(np.float32)[None],(9,1),0)))
    return '#%02x%02x%02x'%tuple(round(255*v) for v in colorsys.hsv_to_rgb(hue/180,.82,1))

def car_boxes(o,tl,a,b,check):
    """Place of the car in the finished picture between frames a and b, for the frame that follows it. None when it is mostly missing."""
    w,h=dims(o['ratio'],o['resolution']);r=640/max(w,h);w,h=round(w*r/2)*2,round(h*r/2)*2;fps=tl['fps'];spots=list(range(a,b,max(1,round(fps*.15))));out=[];missed=0;model=carzoom.session(check)
    if model is None:return None
    plain=dict(tl,shots=[dict(s,effects=dict(s['effects'],names=[])) for s in tl['shots']]);plain.pop('titles',None)
    for k,g in zip(spots,Composer(dict(o,watermark={},quick=True),plain,w,h,a,b,check).frames(spots)):
        m=carzoom.find(g,model)
        if m is None or m.mean()>.85:missed+=1;continue
        x,y,bw,bh=cv.boundingRect(m);x0,y0,x1,y1=max(.04,x/m.shape[1]-.02),max(.1,y/m.shape[0]-.02),min(.96,(x+bw)/m.shape[1]+.02),min(.8,(y+bh)/m.shape[0]+.02)
        if x1-x0>.1 and y1-y0>.05:out.append(((k-a)/fps,x0,y0,x1-x0,y1-y0))
        else:missed+=1
    return out if len(out)>2 and missed<=len(spots)*.4 else None

def near(marks,k):return min(marks,key=lambda m:abs(m-k))

def gather(o,tl,look,info,check,log):
    """추가 장면에 쓸 사진, 차, 색을 준비합니다. look['car'] = 사용자가 고른 영상, look['back'] = 고른 배경색 (비어 있으면 AI가 정함, introcar.py).
    색을 정한 look, 그림들, 사진 이름, 인트로에만 쓰는 값, 알림 글을 돌려줍니다."""
    size=dims(o['ratio'],min(1080,o['resolution']));pics=best_pictures(tl,info,6,check);check()
    if not pics:raise ValueError('영상에서 그림을 읽지 못했습니다.')
    note='';pick=look.get('car');scene=None   # 추가 장면은 4K로 출력할 때도 1080으로 그린 뒤 키웁니다 (hyper.picture). 4K로 그리면 시간과 용량이 너무 커집니다
    log('추가 장면에 쓸 자동차 찾는 중');liked={r['file'] for r in tl.get('plate_at') or []} if tl.get('plate') else ()
    if pick:
        scenes.search(pick,info(pick),check);car=cut_car([pick],info,check,8,liked);scene=car[1] if car else view(pick,info)   # 통째로 보이는 차가 없을 때의 사진에는 번호판을 넣지 않습니다
        if not car:note='고른 영상에 차가 통째로 보이는 장면이 없어, 오려 낸 차 대신 그 영상의 사진을 인트로에 넣었습니다. '
    else:car=cut_car(o['files'],info,check,liked=liked)
    if car:
        # 오려 낸 차에도 번호판 문구를 넣어 차와 함께 들어오게 합니다.
        cut,f,p,k,(x,y,bw,bh)=car;f,on=plate.stamp(tl,p,k,f,check,0);car=np.dstack([f[y:y+bh,x:x+bw],cut[:,:,3]]),f
        if scene is not None:scene=f
        if not on and plate.active(tl,dict(file=p)):note+=f'인트로의 차({Path(p).name})에는 번호판이 없습니다. 이 영상의 클립에 번호판을 직접 놓고 인트로를 다시 만들면 들어갑니다. '
    look=dict(look,accent=look.get('back') and introcar.bright(look['back']) or accent(car[0] if car else pics[0] if scene is None else scene,look['accent']))
    if look.get('night'):   # 제목과 엔딩에 쓰는 사진도 밤으로
        pics=[night.apply(p,.6) for p in pics]
        if car and night.survey(car[1])[2]>.5:car=np.dstack([night.tone(car[0][:,:,:3]),car[0][:,:,3]]),night.apply(car[1],.6)
        if scene is not None:scene=car[1] if car else night.apply(scene,.6)
    names={f'p{k}.jpg':p for k,p in enumerate(pics)};back=cv.GaussianBlur(fit(cv.resize(car[1] if car else pics[0] if scene is None else scene,None,fx=.35,fy=.35,interpolation=cv.INTER_AREA),size[0]//3,size[1]//3,'중앙 크롭'),(0,0),6)
    keys=list(names);names['back.jpg']=introcar.paint(back,look['back']) if look.get('back') else cv.convertScaleAbs(back,alpha=.62);more=dict(back='back.jpg',pictures=keys)
    if scene is not None:names['intro.jpg']=scene;more['pictures']=['intro.jpg',*keys]   # 차를 오려 쓰지 않는 디자인에도 고른 차가 나오게 합니다
    if car:names['car.png']=car[0];more.update(car='car.png',car_size=(car[0].shape[1],car[0].shape[0]))
    return look,names,keys,more,note

def films(o,tl,x,look,texts,kinds,info,rng,log,check,progress):
    """Decide where the wanted extra scenes go, collect their pictures and have them made. Returns a note about what was left out."""
    fps=tl['fps'];n=tl['marks'][-1];marks=tl['marks'];secs=tl['duration'];size=dims(o['ratio'],min(1080,o['resolution']))
    look,names,keys,more,note=gather(o,tl,look,info,check,log);specs=[];busy=[]
    if 'intro' not in kinds:note=''
    def beats(a,b):return [round((m-a)/fps,3) for m in marks if a<m<b]
    def put(kind,a,b,**more):
        busy.append((a,b));specs.append(dict(kind=kind,a=a,n=b-a,beats=beats(a,b),seed=rng.randrange(9999),**more))
    def free(a,b):return a>=0 and b<=n and all(b<=p or a>=q for p,q in busy)
    first=near(marks,min(2.7 if look['soft'] else 2.2,secs*.25)*fps);first=max(first,round(1.2*fps));end=min(near(marks,n-min(2.6,secs*.25)*fps),n-round(1.2*fps))
    if 'intro' in kinds:put('intro',0,first,title=texts['title'],small=texts['small'],**more)
    if 'outro' in kinds:put('outro',end,n,title=texts['end'],pictures=keys)
    # The three pictures come at the strongest change of the music.
    cuts=timeline.cuts(tl);power=energies(x,cuts,fps)
    for part in ((.35,.65),(.7,.85))[:1 if secs<25 else 2]:
        if 'trio' not in kinds:break
        def until(a):return max(near(marks,a+1.6*fps),a+round(fps))
        rows=[k for k in range(1,len(cuts)-1) if part[0]*n<=cuts[k]<=part[1]*n and free(cuts[k],until(cuts[k]))]
        if rows:a=cuts[max(rows,key=lambda k:power[k]-power[k-1])];b=until(a)
        elif part[0]>.5:break   # the second one is only an extra
        else:
            # No cut fits: take the beat closest to the middle, then any place that is long enough.
            spots=[(m,until(m)) for m in marks if free(m,until(m))] or [(m,m+round(fps)) for m in marks if free(m,m+round(fps))]
            if not spots:note+='영상이 짧아 3분할 장면을 넣을 자리가 없었습니다. ';break
            a,b=min(spots,key=lambda q:abs((q[0]+q[1])/2-n/2))
        rng.shuffle(keys);put('trio',a,b,pictures=keys[:3],words=look['words'])
    # The following frame needs a stretch in which the car stays visible.
    rows=sorted(((min(seen(s,info) for s,p,q in zip(tl['shots'],cuts,cuts[1:]) if p<a+1.8*fps and q>a),a) for a in cuts[1:-1] if free(a,a+round(1.8*fps))),reverse=True) if 'scan' in kinds else []
    for v,a in rows[:3]:
        if v<.4:break
        b=a+round(1.8*fps);boxes=car_boxes(o,tl,a,b,check)
        if boxes:put('scan',a,b,boxes=boxes,small=texts['small']);break
    if 'scan' in kinds and not any(s['kind']=='scan' for s in specs):note+='차가 계속 잘 보이는 구간이 없어 조준 그래픽은 뺐습니다. '
    if not specs:return note
    if not hyper.installed():hyper.install(log,check)
    rows=hyper.make(sorted(specs,key=lambda s:s['a']),look,names,size,fps,Path(o['track_dir']),log,check,progress)
    tl['films']=rows;return note

def words(tl,look,texts,kinds):
    """Title and closing text drawn by BeatCut itself, for when the extra scenes could not be made."""
    n=tl['marks'][-1];fps=tl['fps'];k=min(n//3,round(2.4*fps));import titles
    base=dict(font='임팩트 (영문)' if all(ord(c)<0x250 for c in texts['title']+texts['end']) else '맑은 고딕 굵게',look='그림자',size=15)
    rows=titles.clean([q for q,k in ((dict(base,text=texts['title'],a=0,b=k,y=30,enter='서서히' if look['soft'] else '쾅 찍기',pulse='박자에 커지기'),'intro'),(dict(base,text=texts['end'],a=n-k,b=n,y=40,size=11,enter='글자씩 튀어오르기'),'outro')) if k in kinds],n)
    if rows:tl['titles']=rows

def run(o,wish,log=print,progress=lambda p:None,cancel=lambda:False,bought=lambda path:None,stage=lambda name:None,ask=None):
    """o = settings of the main window. wish = title, small, end (texts, may be empty), music (AI, OWN or PAID), scenes (kinds of hyper.KINDS), joint (one of relation.WAYS),
    style (genre or None = chosen here), force (impact.FORCES 중 하나, 효과 세기), night (True면 낮 장면을 밤처럼, night.py), car와 back (인트로의 차가 나올 영상과 배경색, 비우면 AI가 정함, introcar.py), for PAID also song (settings of song.py).
    plan = the answer of director.advise, when an AI outside this PC was asked. bought is told the file of a paid song at once, so that it is never lost.
    stage = 'song', 'look', 'films' 단계가 시작될 때 알립니다. 남은 시간 계산에 씁니다 (eta.py).
    ask = 내 음악에서 박자를 못 찾았을 때 BPM을 물어보는 함수 (engine.plan).
    Returns the settings that were used, the timeline and a short report."""
    def check():
        if cancel():raise InterruptedError('취소했습니다.')
    rng=random.Random();files=o['files']
    if not files:raise ValueError('영상을 추가하세요.')
    cache={}
    def info(p):
        if p not in cache:cache[p]=read_info(p)
        return cache[p]
    log('AI가 영상을 살펴보는 중');style=wish.get('style') or choose_music(files,rng,o.get('style',''))[0];check();progress(3)
    idea=wish.get('plan') or {};look=dict(steady(LOOKS[mood(style)],o),night=bool(wish.get('night')),car=wish.get('car') or '',back=wish.get('back') or '');o=dict(o,order='AI 자동',avoid=len(files)>1)
    kinds=[k for k in hyper.KINDS if k in wish['scenes']];note=''
    if idea.get('words'):look=dict(look,words=tuple(idea['words']))
    if wish['music'] in (AI,PAID):bpm,step,_,_,flash,_=PRESETS[style];o.update(style=style,bpm=bpm,step=step,flash=flash)   # 비트 줌과 흔들림은 메인 화면에서 고른 값을 지킵니다
    if kinds and not hyper.installed():
        # Before anything is paid. A failure here only costs the extra scenes.
        try:hyper.install(log,check)
        except InterruptedError:raise
        except (ValueError,OSError) as ex:note=str(ex)[:200]
    if wish['music']==PAID:
        check();stage('song');log('ElevenLabs로 새 노래 만드는 중 (1~3분)');path=soundtrack(music_dir(o,o['out'])/(new_label()+'_ElevenLabs.mp3'),dict(o,mode=MODES[3],song=wish['song'],extra=(o.get('extra','')+'. '+idea.get('music','')).strip('. ')[:400]));bought(path);o.update(mode=MODES[1],music=str(path),begin='0');stage('look')   # 새 노래는 처음부터 씁니다
    elif wish['music']==AI:o.update(mode=MODES[0],tune=dict(tuning.DEFAULT,song=rng.randint(1,999)))
    elif not o['step']:o['step']=2
    tl,x=plan(o,log,lambda p:None,cancel,ask=ask if wish['music']==OWN else None);progress(12)
    tl.update(copy.deepcopy(o.get('plates') or {}))   # 전에 넣은 번호판 문구와 자리
    log('음악에 맞춰 컷 고르는 중');pace(tl,files,info,look['soft'],o.get('closing') is not None);turning=relation.WAYS.get(wish.get('joint'))
    def good(file,span):return scenes.starts(scenes.known(file,info(file)),info(file),span)
    held=director.arrange(tl,files,idea.get('moments',()),info,good,timeline.cuts(tl));shape=dims(o['ratio'],o['resolution'])
    # Similar scenes are put side by side. An order from the AI outside this PC stays, but in turning mode only its beginning and end.
    spots=relation.survey(files,info,shape,o['fit'],log,check);weights=[float(v) for v in o.get('weights') or [1]*len(files)]
    clips=walks=();walked=short=''
    if turning==orbit.NAME:
        turning=None;clips,walks,wide=relation.circle(tl,files,spots,info,{0} if o.get('opening') is not None else (),log,check)
        if clips:walked=f' · 차 주위 약 {wide}도'
        else:short='차를 여러 방향에서 찍은 장면이 부족해 차 주위 돌기 대신 AI가 판단으로 연결했습니다. 앞, 옆, 뒤가 보이는 영상을 더 넣어 보세요.'
        held=[]   # the walk decides the order
    relation.link(tl,files,spots,info,good,energies(x,timeline.cuts(tl),tl['fps']),weights,clips or (held[:1]+held[-1:] if turning else held),turning);check();progress(14)
    log('장면 사이의 관계에 맞는 효과 고르는 중');rows=relation.exact(tl,spots,info,shape,o['fit'],check);force,weak=impact.level(wish.get('force'),thumps(x)[0],x);turns,struck=decorate(tl,x,look,info,rows,turning,walks,force,rng);check()   # 음악이 잔잔하면 세기를 한 단계 낮춥니다;progress(16)
    joined=', '.join(f'{k} {turns.count(k)}' for k in dict.fromkeys(turns))
    dark=float(np.mean([f.mean() for f in frames.each(lambda p:frame(p,info(p)[1]//2,200),files) if f is not None] or [128]))<75 or look['night']
    texts=dict(title=wish['title'].strip()[:40] or idea.get('title') or rng.choice(look['titles'][dark]),small=wish['small'].strip()[:30] or idea.get('small') or look['small'],end=wish['end'].strip()[:40] or idea.get('end') or look['end'])
    if kinds and not note:
        stage('films');look['design']=designs.choose(mood(style),rng)   # one design set for the whole video
        try:note=films(o,tl,x,look,texts,kinds,info,rng,log,check,lambda v:progress(20+v*.4))
        except InterruptedError:raise
        except (ValueError,OSError) as ex:note=str(ex)[:200]   # the video is still finished, with plain titles
    if kinds and not tl.get('films'):words(tl,look,texts,kinds);note='추가 장면을 만들지 못해 제목 글자만 넣었습니다.\n원인: '+note
    # 엔진음과 효과음은 음악, 장면, 분위기에 맞춰 고르고 직전 영상과 다르게 합니다 (soundplan.py).
    heard=soundplan.plan(tl,look,style,energies(x,timeline.cuts(tl),tl['fps']),rows,rng);progress(60)
    made=', '.join(hyper.KINDS[r['kind']] for r in tl.get('films',()))
    name={AI:style,PAID:'새 노래 '+style}.get(wish['music'],'내 음악');report=f"{name} · {mood(style)} 분위기 · {len(tl['shots'])}컷"+(f' · 전환 {joined}' if joined else '')+walked+(f" · 추가 장면 {made} ({look['design']} 디자인)" if made else ' · 추가 장면 없음')
    report+=f' · 효과 {impact.FORCES[force]}'+(' (음악이 잔잔해 한 단계 낮춤)' if weak else '')+(f' · 큰 비트 충격 {struck}곳' if struck else '')
    if look['night']:report+=' · 밤 분위기'
    if heard:report+=' · 효과음 '+heard
    if idea:report+=f" · {idea['name']} 약 {idea['cost']:.3f}달러"
    return o,tl,report,'\n'.join(q for q in (short,note) if q)
