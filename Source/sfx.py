"""Sound effects for the timeline: engines, tyres and hits. Several can play at once, each at its own moment.

The built-in sounds are computed here, so they contain no recording of anybody and need no credit.
The sounds in TAPES are real recordings (CC0, no credit needed) in BeatCut-Sounds/녹음. Their sources are listed in 출처.txt there.
Row: sound ('*' + name of a built-in sound, or a file), at (first frame), size (length in frames, None = whole sound), gain (0 to 200 %).
"""
import math
from functools import lru_cache
from pathlib import Path
import numpy as np
import cyber,tune
from music import RATE
from tracks import BASE

MOST=200
FOLDER=BASE/'BeatCut-Sounds'   # own sound files placed here appear in the list
TAPE=FOLDER/'녹음'   # 프로그램과 함께 쓰는 실제 자동차 녹음
KINDS=('.wav','.mp3','.flac','.ogg','.m4a','.aac')
LONGEST=90
FREE='BeatCut이 계산으로 만든 소리이거나, 저작권을 포기한(CC0) 실제 녹음입니다. 수익 영상에도 출처 표시 없이 쓸 수 있습니다.'

# ---- building blocks
def times(s):return np.arange(int(s*RATE))/RATE
def noise(n,low,high,seed):return cyber.band(np.random.default_rng(seed).normal(size=n).astype(np.float32),low,high)
def curve(n,*points):
    """Smooth line through (seconds, value) points."""
    x,v=zip(*points);t=np.arange(n)/RATE;k=np.clip(np.searchsorted(x,t,side='right')-1,0,len(x)-2);x=np.array(x,float);v=np.array(v,float)
    u=((t-x[k])/(x[k+1]-x[k])).clip(0,1);u=u*u*(3-2*u);return v[k]+(v[k+1]-v[k])*u
def finish(x,peak=.85,fade=.02):
    """Even level, soft ends and two channels."""
    x=np.asarray(x,np.float32);x=np.stack([x,x],1) if x.ndim==1 else x
    x=x-x.mean(axis=0);x=x*(peak/max(1e-6,float(np.abs(x).max())));a=int(.003*RATE);b=max(1,int(fade*RATE))
    x[:a]*=np.linspace(0,1,a)[:,None];x[-b:]*=np.linspace(1,0,b)[:,None];return x

def convolve(x,ir):
    n=len(x)+len(ir);m=1<<(n-1).bit_length();return np.fft.irfft(np.fft.rfft(x,m)*np.fft.rfft(ir,m),m)[:len(x)].astype(np.float32)

def pipe(tones,decay,seed,hiss):
    """Echo of one exhaust pipe: a few ringing tones and a short burst of air."""
    t=times(.09);x=sum(g*np.sin(2*np.pi*f*t+k)*np.exp(-t*decay*(1+k*.35)) for k,(f,g) in enumerate(tones))
    return (x+hiss*noise(len(t),300,5200,seed)*np.exp(-t*170)).astype(np.float32)

# Firing order as places in the two turns of the crankshaft, and which exhaust side each cylinder uses.
ENGINES=dict(
 v8=dict(fire=[k/8 for k in range(8)],side=(0,1,1,0,1,0,0,1),tones=((68,1),(121,.8),(233,.5),(415,.3),(790,.16)),decay=38,hiss=.34,rough=.16),
 six=dict(fire=[k/6 for k in range(6)],side=(0,0,0,0,0,0),tones=((112,1),(224,.85),(410,.6),(880,.4),(1640,.22)),decay=55,hiss=.35,rough=.06),
 v10=dict(fire=[k/10 for k in range(10)],side=(0,1)*5,tones=((160,.8),(340,1),(720,.8),(1450,.55),(2600,.3)),decay=80,hiss=.3,rough=.05))

def engine(kind,rpm,load,seed=1):
    """Sound of an engine. rpm and load (0 = foot off, 1 = full throttle) are given for every sample."""
    e=ENGINES[kind];n=len(rpm);rng=np.random.default_rng(seed)
    # An idling engine never turns quite evenly.
    turn=np.cumsum(rpm*(1+.012*noise(n,1,9,seed+5)/1.0*(1-load)))/60/2/RATE
    hits=[np.zeros(n+1,np.float32) for _ in range(2)];cycles=int(turn[-1])+1
    for place,side in zip(e['fire'],e['side']):
        at=np.interp(np.arange(cycles)+place,turn,np.arange(n),right=n+9);at=at[at<n-1];strong=1+rng.normal(size=len(at))*e['rough']
        i=at.astype(int);f=(at-i).astype(np.float32);v=(strong*(.32+.68*load[i])).astype(np.float32)
        np.add.at(hits[side],i,v*(1-f));np.add.at(hits[side],i+1,v*f)
    sides=[]
    for k,h in enumerate(hits):
        if not h.any():continue
        tones=[(f*(1+.045*k),g) for f,g in e['tones']];x=convolve(h[:n],pipe(tones,e['decay'],seed+k,e['hiss']));sides.append(x/max(1e-6,float(np.sqrt((x**2).mean()))))
    # Full throttle overdrives the sound and lets the high part through.
    def tone(x):return np.tanh(x*(.5+1.5*load))/(.7+.6*load)
    x=[tone(s) for s in sides];mono=sum(x)/len(x);speed=rpm/rpm.max()
    dark=cyber.band(mono,28,900).astype(np.float32);air=noise(n,500,6000,seed+9)*np.abs(cyber.band(mono,28,260))*.45
    body=dark+(mono-dark)*(.25+.75*load)+air*load*speed*.8
    wide=.18*(x[0]-x[-1]) if len(x)>1 else .1*np.roll(body,int(.007*RATE))
    out=np.stack([body+wide,body-wide],1)*(.5+.5*load*speed**.5)[:,None]
    r=times(.35);tail=np.random.default_rng(seed+20).normal(size=(len(r),2))*np.exp(-r*17)[:,None]*.012
    return out+np.stack([convolve(out[:,k].astype(np.float32),tail[:,k].astype(np.float32)) for k in range(2)],1)

def pops(n,start,count,seed,gain=1.):
    """Unburnt fuel cracking in the exhaust."""
    rng=np.random.default_rng(seed);x=np.zeros(n,np.float32);t=times(.12);at=start
    for _ in range(count):
        s=np.sin(2*np.pi*rng.uniform(90,170)*t)*np.exp(-t*45)+noise(len(t),250,6500,int(rng.integers(1e6)))*np.exp(-t*85)*1.5
        i=int(at*RATE);m=min(len(t),n-i)
        if m<=0:break
        x[i:i+m]+=(np.tanh(s*2)*rng.uniform(.4,1)*gain)[:m];at+=rng.uniform(.045,.17)
    return x

# ---- the sounds
def start_v8():
    n=int(4.6*RATE);t=np.arange(n)/RATE;crank=(t<.85)
    motor=(np.sin(2*np.pi*np.cumsum(330+70*np.sin(2*np.pi*7.5*t))/RATE)+.6*noise(n,700,3800,3))*(.55+.45*np.sin(2*np.pi*7.5*t))*np.minimum(1,t*40)*crank
    rpm=curve(n,(0,200),(.8,260),(1.15,2700),(1.9,1250),(2.8,820),(4.6,760));load=curve(n,(0,0),(.8,.05),(1.0,1),(1.5,.25),(2.3,.08),(4.6,.06))
    e=engine('v8',rpm,load,11)*np.clip((t-.78)*14,0,1)[:,None];return finish(e+np.repeat(motor[:,None]*.16,2,1),fade=.7)
def idle(kind,rpm,seed):
    def make():
        n=6*RATE;t=np.arange(n)/RATE;return finish(engine(kind,rpm*(1+.012*np.sin(2*np.pi*.7*t)),np.full(n,.12),seed),.7,.4)
    return make
def gears(kind,low,high,lengths,seed,bangs=0):
    """Full throttle through the gears, with a short lift at every change."""
    def make():
        total=sum(lengths)+.9;n=int(total*RATE);r=[(0,low*.55)];l=[(0,.2),(.12,1)];x=np.zeros(n,np.float32);at=0
        for k,s in enumerate(lengths):
            r.append((at+s,high));l+=[(at+s-.02,1),(at+s+.03,.1),(at+s+.11,.1 if k==len(lengths)-1 else 1)]
            if k<len(lengths)-1:r.append((at+s+.09,low+(high-low)*(.28+.12*k)))
            if bangs:x+=pops(n,at+s+.02,bangs,seed+k,.5)
            at+=s
        r.append((total,low*.6));l.append((total,.05));e=engine(kind,curve(n,*r),curve(n,*l),seed)
        return finish(e+x[:,None]*float(np.abs(e).max())*.8,fade=.5)
    return make
def revs(kind,idle_,high,seed,bangs):
    def make():
        n=int(3.6*RATE);rpm=curve(n,(0,idle_),(.15,idle_),(.5,high*.8),(1.15,idle_*1.5),(1.35,idle_*1.6),(1.85,high),(2.8,idle_*1.2),(3.6,idle_))
        load=curve(n,(0,.1),(.12,.1),(.2,1),(.48,1),(.56,.12),(1.3,.12),(1.4,1),(1.82,1),(1.9,.12),(3.6,.08));e=engine(kind,rpm,load,seed)
        return finish(e+(pops(n,.6,bangs//2,seed,.5)+pops(n,1.95,bangs,seed+1,.6))[:,None]*float(np.abs(e).max()),fade=.5)
    return make
def pass_by():
    """The car comes from the left, passes and leaves to the right. Its pitch drops as it goes by."""
    n=int(4*RATE);t=np.arange(n)/RATE;speed=52.;x=(t-1.9)*speed;far=np.sqrt(x*x+6**2);shift=1/(1+(x/far)*speed/343)
    e=engine('v10',(7600+350*np.minimum(t,3))*shift,np.ones(n),31).mean(axis=1);near=(6/far)**.9
    wind=noise(n,150,2600,8)*near**1.6*.5*float(np.abs(e).max());p=np.clip(x/28,-1,1)*.85
    y=(e*near+wind);return finish(np.stack([y*np.sqrt((1-p)/2),y*np.sqrt((1+p)/2)],1),fade=.6)
def blow_off():
    n=int(1.1*RATE);t=np.arange(n)/RATE;flutter=1-.5*np.exp(-t*3)*(.5+.5*np.sin(2*np.pi*(26-9*t)*t))
    spool=np.sin(2*np.pi*np.cumsum(5200*np.exp(-t*2.6)+900)/RATE)*np.exp(-t*7)*.18
    return finish(noise(n,900,9500,4)*np.exp(-t*5)*np.minimum(1,t*90)*flutter+spool,.7,.2)
def spool():
    n=int(2.4*RATE);t=np.arange(n)/RATE;u=t/2.2;f=1200+7200*np.clip(u,0,1)**1.7
    x=(np.sin(2*np.pi*np.cumsum(f)/RATE)*.5+noise(n,2500,11000,6)*.55)*np.clip(u,0,1)**1.5*(t<2.2);b=blow_off()[:,0];k=int(2.2*RATE);m=min(len(b),n-k);x[k:k+m]+=b[:m]
    return finish(x,.6,.1)
def backfire():n=int(1.3*RATE);return finish(pops(n,.02,11,17),.9,.1)
def shift_():
    n=int(.7*RATE);t=np.arange(n)/RATE;x=noise(n,1200,7000,2)*np.exp(-t*90)+np.sin(2*np.pi*140*t)*np.exp(-t*40)
    k=int(.11*RATE);y=np.zeros(n);y[k:]=(noise(n,700,5200,3)*np.exp(-t*60)+1.2*np.sin(2*np.pi*95*t)*np.exp(-t*30))[:n-k];return finish(x*.6+y,.8,.1)
def tyres(seconds,seed):
    """Sliding rubber: a few unsteady whistles in a stream of noise."""
    def make():
        n=int(seconds*RATE);t=np.arange(n)/RATE;x=np.zeros(n)
        for k,(f,g) in enumerate(((760,1),(1130,.8),(1590,.5),(2350,.28))):
            wander=1+.035*noise(n,.7,6,seed+k)*3+.012*noise(n,20,90,seed+40+k)*3-.10*(t/seconds)**2
            x+=g*np.sin(2*np.pi*np.cumsum(f*wander)/RATE+2.2*np.sin(2*np.pi*np.cumsum(f*wander*.5)/RATE))*(.7+.9*noise(n,3,25,seed+20+k))
        x=np.tanh(x*.9)+noise(n,900,6500,seed+9)*.45;return finish(x*np.minimum(1,t*16)*np.clip((seconds-t)/(seconds*.4),0,1)**.7,.75,.1)
    return make
def whoosh():
    n=int(.75*RATE);t=np.arange(n)/RATE;u=t/.75;e=np.sin(np.pi*u**1.4)**2.2;x=noise(n,180,1300,1)*(1-u)+noise(n,900,8000,2)*u;p=u*1.6-.8
    return finish(np.stack([x*e*np.sqrt((1-p)/2),x*e*np.sqrt((1+p)/2)],1),.75,.05)
def boom():
    n=int(2.2*RATE);t=np.arange(n)/RATE;x=np.tanh(3*np.sin(2*np.pi*(36*t+4.5*(1-np.exp(-13*t))))*np.exp(-2.4*t))+noise(n,300,7000,5)*np.exp(-t*22)*.9+noise(n,60,900,6)*np.exp(-t*4)*.35;return finish(x,.9,.4)
def riser():
    n=int(2*RATE);t=np.arange(n)/RATE;u=t/2;s=sum(np.sin(2*np.pi*np.cumsum(170*m*2**(u*2.6))/RATE) for m in (1,1.007,1.5))*.22
    return finish((noise(n,1200,12000,7)*u**2.4+s*u**1.6)*(1-.35*(np.sin(2*np.pi*np.cumsum(5+15*u)/RATE)>0)),.7,.015)
def drop():n=int(1.7*RATE);t=np.arange(n)/RATE;return finish(np.tanh(1.8*np.sin(2*np.pi*np.cumsum(32+95*np.exp(-t*3.2))/RATE))*np.exp(-t*1.7),.9,.3)
def reverse():n=int(1.6*RATE);t=np.arange(n)/RATE;return finish((noise(n,2500,14000,8)*np.exp(-t*3.4)+noise(n,600,2500,9)*np.exp(-t*6)*.5)[::-1].copy(),.65,.012)
def shutter():
    n=int(.35*RATE);t=np.arange(n)/RATE;x=np.zeros(n)
    for at,g in ((0,.8),(.012,.5),(.105,1),(.12,.6)):k=int(at*RATE);x[k:]+=g*(noise(n,1500,11000,int(at*1000)+3)*np.exp(-t*140))[:n-k]
    return finish(x,.7,.05)

BUILT={
 '엔진 시동 (V8)':('시동 · 공회전',start_v8),'공회전 · 묵직한 V8':('시동 · 공회전',idle('v8',760,21)),'공회전 · 스포츠카':('시동 · 공회전',idle('six',980,22)),
 '가속 · V8 3단까지':('가속',gears('v8',1700,6100,(1.5,1.5,1.7),23,3)),'가속 · 스포츠카 3단까지':('가속',gears('six',2600,7600,(1.2,1.3,1.5),24,2)),'가속 · 슈퍼카 V10':('가속',gears('v10',3600,8900,(1.1,1.2,1.4,1.6),25)),
 '급가속 · V8 한 번에':('가속',gears('v8',1100,6300,(2.4,),26,5)),'부웅 부웅 · V8':('가속',revs('v8',800,5600,27,7)),'부웅 부웅 · 스포츠카':('가속',revs('six',1000,7400,28,5)),'빠르게 지나가는 차':('가속',pass_by),
 '터보 · 푸슉':('배기 · 터보 · 변속',blow_off),'터보 · 차오르다 푸슉':('배기 · 터보 · 변속',spool),'배기 · 파바박':('배기 · 터보 · 변속',backfire),'기어 변속 · 철컥':('배기 · 터보 · 변속',shift_),
 '타이어 · 짧은 끼익':('타이어',tyres(1.,51)),'타이어 · 긴 드리프트':('타이어',tyres(2.8,61)),
 '휙 · 장면 전환':('영상 효과음',whoosh),'쿵 · 강한 타격':('영상 효과음',boom),'점점 고조':('영상 효과음',riser),'베이스 드롭':('영상 효과음',drop),'거꾸로 심벌':('영상 효과음',reverse),'카메라 셔터':('영상 효과음',shutter)}

# 실제 녹음(자동차, 오토바이, 전투기, 자연). 이름은 '녹음 ' + 파일 이름이고, 파일이 없는 PC에서는 목록에 나오지 않습니다.
TAPES={'시동 · 공회전':('시동 · 포르쉐','시동과 부웅 · 콜벳 V8','시동과 부웅 · 머스탱 GT500','시동 · 승용차','공회전 · 포르쉐'),
 '부웅 부웅':('부웅 부웅 · 포르쉐','부웅 부웅 · 페라리 360','부웅 부웅 · 마세라티','부웅 부웅 · 람보르기니 V12','부웅 부웅 · 빅블록 V8','짧은 부웅 · 빅블록 V8','으르렁 · 애스턴 마틴'),
 '가속 · 지나감':('급출발 · 머스탱 GT500','가속 · 카마로','급가속 · 벤츠 190E','다가와 지나감 · 머스탱 GT500','지나감 · F1 페라리','지나감 · F1 혼다','지나감 · 뉘르부르크링 경주차'),
 '배기 · 타이어':('배기 펑 · 랠리카','끼익 · 급제동','끼익 · 주차장 드리프트'),
 # 여기부터는 자동차 영상에 맞지 않을 수 있어 직접 고를 때만 씁니다. AI 자동 완성(soundplan.VOICES)에는 넣지 않았습니다.
 '오토바이':('오토바이 출발 · 하야부사','오토바이 시동 · 하야부사','오토바이 지나감 · 하야부사','오토바이 시동 · 가와사키 Z1000','오토바이 부웅 · 혼다 XL250','오토바이 부웅 반복 · 125cc','오토바이 급가속','오토바이 출발 · 두카티 몬스터','오토바이 지나감 · 경주용 1','오토바이 지나감 · 경주용 2','오토바이 경주 · 여러 대','오토바이 휙 지나감'),
 '전투기':('전투기 이륙 · F-16','전투기 이륙 · F-15','전투기 이륙 · F-35C','전투기 저공 통과','전투기 빠른 통과 · 애프터버너','전투기 통과 · 멀리서','전투기 통과 · 가까이','전투기 대기음 · F-22'),
 '자연 · 천둥 · 비':('천둥 · 가까운 벼락','천둥 · 크게 한 번','천둥 · 길게 울림','천둥 · 멀리서','이슬비','빗방울 똑똑','소나기','장대비','창가에 들이치는 비'),
 '자연 · 물 · 바람 · 불':('개울물 · 졸졸','개울물 · 잔잔한','개울물 · 힘찬','산속 강물','큰 폭포','파도 · 바다','파도 · 자갈 해변','바람 · 세게','바람 · 윙윙','바람 · 겨울바람','모닥불 타닥타닥'),
 '자연 · 동물 · 밤':('새소리 · 숲','새 떼 · 나무 위','갈매기','풀벌레 우는 밤','귀뚜라미','개구리')}
def tape(name):
    f=TAPE/(name+'.ogg')
    def make():
        if not f.is_file():raise ValueError('효과음 파일을 찾을 수 없습니다. BeatCut-Sounds/녹음/'+f.name)
        return read(f)
    return make
# 목록 순서: 자동차 녹음, 계산으로 만든 소리, 그다음 오토바이 · 전투기 · 자연 녹음. 효과음 창과 노래 만들기 창이 이 순서를 같이 씁니다.
_tapes={'녹음 '+q:('실제 녹음 · '+group,tape(q)) for group,rows in TAPES.items() for q in rows}
_later={k for k,(group,_) in _tapes.items() if group.startswith(('실제 녹음 · 오토바이','실제 녹음 · 전투기','실제 녹음 · 자연'))}
BUILT={**{k:v for k,v in _tapes.items() if k not in _later},**BUILT,**{k:v for k,v in _tapes.items() if k in _later}}
def ready(name):
    """이 PC에서 쓸 수 있는 소리인지."""
    return not name.startswith('녹음 ') or (TAPE/(name[3:]+'.ogg')).is_file()

@lru_cache(None)
def built(name):x=BUILT[name][1]().astype(np.float32);x.flags.writeable=False;return x

def label(sound):return sound[1:] if sound.startswith('*') else Path(sound).stem
def known(sound):return isinstance(sound,str) and (sound[1:] in BUILT if sound.startswith('*') else bool(sound))
def own():
    """Sound files in the sound folder."""
    try:return sorted(str(p) for p in FOLDER.iterdir() if p.suffix.lower() in KINDS)
    except OSError:return []

def load(sound,cache):
    """Samples of a sound. Files are cut after 90 seconds."""
    if sound.startswith('*'):return built(sound[1:])
    if sound not in cache:
        if not Path(sound).is_file():raise ValueError('효과음 파일을 찾을 수 없습니다. '+Path(sound).name)
        x=read(sound);cache[sound]=x
    return cache[sound]
def read(path):
    """Like music.decode, but very short sounds are fine."""
    import subprocess as sp
    from music import FF,HIDE
    p=sp.run([FF,'-v','error','-nostdin','-i',str(path),'-vn','-t',str(LONGEST),'-ar',str(RATE),'-ac','2','-f','f32le','-'],capture_output=True,creationflags=HIDE)
    a=np.frombuffer(p.stdout,'<f4').reshape(-1,2)
    if p.returncode or len(a)<200 or np.abs(a).max()<.0001:raise ValueError('소리를 읽을 수 없습니다. '+Path(path).name)
    return a

def new(sound,at,gain=100):return dict(sound=sound,at=int(at),size=None,gain=gain)
def clean(rows,total):
    out=[]
    for r in rows if isinstance(rows,list) else []:
        if not isinstance(r,dict) or not known(r.get('sound')) or type(r.get('at'))!=int or not 0<=r['at']<total:continue
        size=r.get('size');gain=r.get('gain');out.append(dict(sound=r['sound'],at=r['at'],size=size if type(size)==int and size>0 else None,gain=gain if type(gain)==int and 0<=gain<=200 else 100))
    return out[:MOST]
def carry(old,tl):
    """Keep sounds when the scenes are arranged again, at the same seconds."""
    if not old or not old.get('sounds'):return
    k=tl['fps']/old['fps'];rows=clean([dict(r,at=round(r['at']*k),size=r['size'] and max(1,round(r['size']*k))) for r in old['sounds']],tl['marks'][-1])
    if rows:tl['sounds']=rows
def frames(r,fps,cache):
    """Length on the timeline in frames."""
    whole=math.ceil(len(load(r['sound'],cache))*fps/RATE);return min(whole,r['size'] or whole)

def mix(tl,x,cache):
    """Add the sounds to the music. Without sounds the music is returned as it is."""
    rows=tl.get('sounds')
    if not rows:return x
    x=x.copy();fps=tl['fps']
    for r in rows:
        s=load(r['sound'],cache);a=r['at']*RATE//fps;n=min(len(s),len(x)-a,(r['size'] or 10**9)*RATE//fps)
        if n<1 or not r['gain']:continue
        s=s[:n]*(r['gain']/100)
        # A shortened sound ends softly.
        k=min(n//2,int((.3 if n>2*RATE else .06)*RATE))   # 긴 엔진 소리는 더 천천히 사라집니다
        if n<len(load(r['sound'],cache)) and k:s[-k:]*=np.linspace(1,0,k)[:,None]
        x[a:a+n]+=s
    return tune.limit(x,.98) if np.abs(x).max()>.98 else x
