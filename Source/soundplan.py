"""AI 자동 완성의 효과음 고르기. 음악의 세기, 장면의 움직임, 분위기에 맞는 엔진음과 자리를 고르고 최근 영상에서 쓴 것은 피합니다.

엔진음마다 넣을 수 있는 모든 자리에 점수를 매겨 가장 어울리는 조합을 씁니다. 추가 장면에 붙는 짧은 소리도 여러 조합에서 고릅니다.
최근 사용 기록은 BeatCut-AI/sounds.json에 있습니다. 결과는 타임라인의 효과음 줄에 놓여 그대로 고칠 수 있습니다.
"""
import json,random
from functools import lru_cache
import numpy as np
import hyper,relation,sfx,timeline
from music import RATE

FILE=hyper.WORK/'sounds.json';KEEP=4   # 기억할 영상 수
PLACES=dict(open='시작',hero='첫 장면',drop='음악이 커질 때',action='움직임이 큰 장면',end='마무리')
# 소리: (엔진 종류, 하는 일). 하는 일에 따라 어울리는 자리와 장면이 달라집니다.
VOICES={'엔진 시동 (V8)':('v8','start'),'공회전 · 묵직한 V8':('v8','idle'),'공회전 · 스포츠카':('six','idle'),
 '가속 · V8 3단까지':('v8','run'),'가속 · 스포츠카 3단까지':('six','run'),'가속 · 슈퍼카 V10':('v10','run'),'급가속 · V8 한 번에':('v8','run'),
 '부웅 부웅 · V8':('v8','rev'),'부웅 부웅 · 스포츠카':('six','rev'),'빠르게 지나가는 차':('v10','pass'),
 '터보 · 푸슉':('six','turbo'),'터보 · 차오르다 푸슉':('six','turbo'),'배기 · 파바박':('v8','pops'),'기어 변속 · 철컥':('','shift'),
 '타이어 · 짧은 끼익':('','tyre'),'타이어 · 긴 드리프트':('','tyre')}
# 하는 일마다 어울리는 자리. 없는 자리에는 넣지 않습니다.
# 실제 녹음. 계산으로 만든 소리보다 먼저 고르고(REAL), 파일이 없으면 건너뜁니다.
VOICES.update({'녹음 '+k:v for k,v in {'시동 · 포르쉐':('six','start'),'시동과 부웅 · 콜벳 V8':('v8','start'),'시동과 부웅 · 머스탱 GT500':('v8','start'),'시동 · 승용차':('','start'),'공회전 · 포르쉐':('six','idle'),
 '부웅 부웅 · 포르쉐':('six','rev'),'부웅 부웅 · 페라리 360':('v10','rev'),'부웅 부웅 · 마세라티':('six','rev'),'부웅 부웅 · 람보르기니 V12':('v10','rev'),'부웅 부웅 · 빅블록 V8':('v8','rev'),'짧은 부웅 · 빅블록 V8':('v8','rev'),'으르렁 · 애스턴 마틴':('six','rev'),
 '급출발 · 머스탱 GT500':('v8','run'),'가속 · 카마로':('v8','run'),'급가속 · 벤츠 190E':('six','run'),'다가와 지나감 · 머스탱 GT500':('v8','pass'),'지나감 · F1 페라리':('v10','pass'),'지나감 · F1 혼다':('v10','pass'),'지나감 · 뉘르부르크링 경주차':('v10','pass'),
 '배기 펑 · 랠리카':('','pops'),'끼익 · 급제동':('','tyre'),'끼익 · 주차장 드리프트':('','tyre')}.items()})
REAL=.6
SUITS=dict(start=dict(open=1.,hero=.5),idle=dict(open=.8,hero=.5,end=.7),run=dict(open=.5,hero=.7,drop=1.,action=.8),rev=dict(open=.7,hero=.7,drop=.8,end=.8),
 **{'pass':dict(open=.6,hero=.6,action=1.,end=.7)},turbo=dict(open=.4,hero=.6,drop=.8,action=.6,end=.5),pops=dict(hero=.5,drop=.8,action=.6,end=.8),
 shift=dict(hero=.5,drop=.6,action=.5),tyre=dict(hero=.4,drop=.6,action=.9,end=.5))
SOFT=('start','idle','pass','turbo')   # 차분한 분위기에 쓰는 것
LEAD=('start','idle','run','rev','pass','turbo')   # 영상을 대표할 수 있는 소리. 나머지는 두 번째부터
FAMILY=((('퐁크','힙합','트랩','록','시네마틱'),dict(v8=.35)),(('테크노','트랜스','사이버','드럼'),dict(v10=.35,six=.15)),(('하우스','EDM','퓨처','칠'),dict(six=.35,v10=.1)))

WHIP,BOOM,RISE,DROP,BACK,SNAP='휙 · 장면 전환','쿵 · 강한 타격','점점 고조','베이스 드롭','거꾸로 심벌','카메라 셔터'
SHIFT,PUFF='기어 변속 · 철컥','터보 · 푸슉'
# 추가 장면마다 고를 수 있는 조합: (바뀌는 순간에 가장 커지는 소리, 바뀐 순간 시작하는 소리)
HITS=dict(intro=((WHIP,BOOM),(RISE,DROP),(BACK,BOOM),(WHIP,SHIFT),(BACK,DROP),(WHIP,PUFF),(RISE,BOOM)),
 trio=((WHIP,None),(None,SNAP),(BACK,None),(WHIP,SNAP),(BACK,SNAP)),scan=((None,SNAP),(WHIP,None),(WHIP,SNAP)),
 outro=((WHIP,None),(BACK,None),(None,DROP),(WHIP,BOOM),(BACK,BOOM)))
CALM=dict(intro=((WHIP,BOOM),(BACK,None),(WHIP,None),(BACK,BOOM)),trio=((WHIP,None),(None,SNAP),(BACK,None)),scan=((None,SNAP),(WHIP,None)),outro=((WHIP,None),(BACK,None),(None,BOOM)))
LEVEL={WHIP:40,BOOM:45,RISE:30,DROP:42,BACK:34,SNAP:38,SHIFT:42,PUFF:36}

def history():
    """최근 영상에서 쓴 소리. 파일이 없거나 깨졌으면 빈 목록입니다."""
    try:return [d for d in json.loads(FILE.read_text('utf-8')) if isinstance(d,dict) and isinstance(d.get('voices'),list) and isinstance(d.get('hits'),dict)][-KEEP:]
    except (OSError,ValueError,TypeError):return []
def remember(old,now):
    try:FILE.parent.mkdir(parents=True,exist_ok=True);FILE.write_text(json.dumps([*old,now][-KEEP:],ensure_ascii=False),'utf-8')
    except OSError:pass   # 기록만 잃습니다

@lru_cache(None)
def shape(name):
    """(전체 길이, 가장 큰 순간) 초. 가장 큰 순간을 음악의 강한 박자에 맞추는 데 씁니다."""
    x=np.abs(sfx.built(name)).max(axis=1);k=RATE//20;v=np.sqrt((x[:len(x)//k*k].reshape(-1,k)**2).mean(axis=1));return len(x)/RATE,(int(v.argmax())+.5)*k/RATE

def family(style,kind):return max((d.get(kind,0) for keys,d in FAMILY if any(k in style for k in keys)),default=0)

def spots(tl,power,scene):
    """자리마다 (맞출 프레임, 클립 번호, 그 자리의 점수). 음악이 거의 변하지 않으면 '음악이 커질 때'의 점수가 낮아집니다."""
    cuts=timeline.cuts(tl);n=cuts[-1];fps=tl['fps'];films=tl.get('films',());intro=max((r['a']+r['n'] for r in films if r['kind']=='intro'),default=0);last=min((r['a'] for r in films if r['kind']=='outro'),default=n)
    def clip(at):return min(len(cuts)-2,int(np.searchsorted(cuts,at,side='right'))-1)
    out=dict(open=(0,0,.2))
    hero=intro or (cuts[1] if len(cuts)>2 else 0)
    if hero:out['hero']=(hero,clip(hero),.1)
    mid=[k for k in range(1,len(cuts)-1) if hero<cuts[k]<last-fps]
    if mid:
        k=max(mid,key=lambda k:power[k]-power[k-1]);out['drop']=(cuts[k],k,.5*max(0,power[k]-power[k-1]))
        k=max(mid,key=lambda k:scene[k]['fast']+scene[k]['side']+.5*scene[k]['car']);out['action']=(cuts[k],k,.3*scene[k]['fast'])
    return out

def scenes(rows):
    """클립마다 다른 클립과 비교한 움직임(fast), 옆으로 움직임(side), 다가옴(push), 어두움(dark), 차가 보임(car). 0에서 1."""
    mid=[r[1] for r in rows];cols=dict(fast=relation.speed,side=lambda m:abs(m['flow'][0]),push=lambda m:abs(m['flow'][2]),dark=lambda m:-m['light'])
    got={k:relation.ranks([f(m) for m in mid]) for k,f in cols.items()};return [dict({k:got[k][n] for k in got},car=float(bool(m['car']))) for n,m in enumerate(mid)]

def suits(job,s,loud):
    """소리가 장면과 음악의 세기에 얼마나 맞는지."""
    if job in ('start','idle'):return .35*(1-s['fast'])+.35*(1-loud)
    if job=='pass':return .5*s['side']+.2*s['car']
    if job=='tyre':return .45*s['side']+.15*loud
    if job=='run':return .25*s['fast']+.2*s['push']+.3*loud
    if job=='turbo':return .3*s['dark']+.2*s['push']
    return .4*loud+.15*s['car']   # 부웅 부웅, 배기, 변속

QUIET,OFTEN=.35,.5   # 끝이 이보다 조용하면 소리를 넣지 않습니다. 조용하지 않아도 이 확률로만 넣습니다
def ending(tl,power,old,rng):
    """영상 끝에 넣을 소리: (종류, 프레임). 종류는 'car'(자동차 소리), 'hit'(짧은 효과음), None(없음). 하나만 넣고 두 영상 연속으로는 넣지 않습니다."""
    cuts=timeline.cuts(tl);n=cuts[-1];fps=tl['fps'];last=min((r['a'] for r in tl.get('films',()) if r['kind']=='outro'),default=None)
    loud=np.interp(np.linspace(max(0,n-3*fps),n-1,12),[(a+b)/2 for a,b in zip(cuts,cuts[1:])],power).mean()
    if old and (any(v[-1:]==['end'] for v in old[-1]['voices']) or 'outro' in old[-1]['hits']) or loud<QUIET or rng.random()>=OFTEN:return None,0
    # 엔딩이 나타나는 순간만이 아니라 마지막 부분의 여러 박자 중 하나에 놓습니다.
    first=last if last is not None else n-round(3*fps);spots=[m for m in tl['marks'] if max(first-round(1.5*fps),n//2)<=m<=n-round(1.2*fps)]
    if not spots:return None,0
    return ('hit' if last is not None and rng.random()<.5 else 'car'),rng.choice(spots)

def voices(tl,look,style,power,scene,old,rng,close=(None,0)):
    """엔진음과 자동차 소리를 고릅니다. (줄 목록, 기록)을 돌려줍니다."""
    fps=tl['fps'];n=tl['marks'][-1];secs=n/fps;places=spots(tl,power,scene);rows=[];log=[];busy=[]
    limit=n
    if close[0]=='car':places['end']=(close[1],max(0,int(np.searchsorted(timeline.cuts(tl),close[1],side='right'))-1),1.)   # 끝에 넣기로 했으면 먼저 고릅니다
    elif secs>=6:limit=min([r['a'] for r in tl.get('films',()) if r['kind']=='outro'] or [n-round(1.5*fps)])   # 다른 자리의 소리도 끝까지 이어지지 않게 합니다
    last=old[-1]['voices'] if old else [];before=[v[0] for v in last if len(v)==2];where=last[0][1] if last and len(last[0])==2 else '';opened=any(v[-1:]==['open'] for v in last)
    stale={v[0] for d in old[:-1] for v in d['voices'] if len(v)==2}
    def fitted(name,place):
        """소리를 놓을 (시작, 길이). 자리가 없으면 None."""
        at=places[place][0];whole,peak=shape(name)
        if place in ('drop','action'):at=round(at-peak*fps)
        if at<0:return None   # 가장 큰 순간을 그 자리에 맞출 수 없습니다
        room=min((n if place=='end' else limit)-at,round(min(whole,max(2.,secs*.3))*fps));later=[a for a,b in busy if a>=at]
        if later:room=min(room,min(later)-at)
        if any(a<=at<b for a,b in busy) or room<min(whole,max(1.,peak+.3))*fps:return None
        if room<whole*fps-1:   # 도중에 끝나는 소리는 박자에서 끝냅니다
            ends=[m for m in tl['marks'] if at+min(whole,peak+.3)*fps<=m<=at+room];room=max(ends)-at if ends else room
        return at,room
    for turn in range(2 if secs<14 else 3 if secs<40 else 4):
        best=None
        for strict in (True,False)[:1 if turn else 2]:   # 대표 소리에 남는 것이 없을 때만 직전 영상의 소리를 다시 허락합니다
            for name,(kind,job) in VOICES.items():
                if look['soft'] and job not in SOFT or not turn and job not in LEAD or any(VOICES[q][1]==job for q,_ in log) or strict and name in before or not sfx.ready(name):continue
                for place,base in SUITS[job].items():
                    if place not in places or any(p==place for _,p in log) or strict and (not turn and place==where or place=='open' and opened):continue   # 시작 소리는 두 영상 연속으로 쓰지 않습니다
                    spot=fitted(name,place)
                    if spot is None:continue
                    k=places[place][1];v=base+places[place][2]+suits(job,scene[k],power[k])+family(style,kind)-.35*(name in stale)+REAL*name.startswith('녹음 ')+rng.uniform(0,.4)
                    if best is None or v>best[0]:best=v,name,place,spot,k
            if best:break
        if not best:break
        _,name,place,(at,size),k=best;gain=round((30 if look['soft'] else 52)+18*power[k])-(6 if turn else 0)   # 음악이 큰 곳에서는 더 크게
        rows.append(dict(sound='*'+name,at=int(at),size=int(size),gain=gain));log.append([name,place]);busy.append((at-round(.5*fps),at+size+round(.5*fps)))
    return rows,log

def hits(tl,look,old,rng,close=(None,0)):
    """추가 장면이 나타나고 사라질 때의 짧은 소리. 장면 종류마다 직전 영상과 다른 조합을 씁니다."""
    fps=tl['fps'];n=tl['marks'][-1];rows=[];used={};table=CALM if look['soft'] else HITS;last=old[-1]['hits'] if old else {}
    for r in tl.get('films',()):
        kind=r['kind'];at=r['a']+r['n'] if kind=='intro' else r['a']
        if kind=='outro':
            if close[0]!='hit':continue   # 끝 소리는 ending이 정한 영상에만
            at=close[1]
        def early(q):return at-round(shape(q)[1]*fps)
        # 앞에 자리가 모자란 소리(고조, 심벌)는 뺍니다.
        fits=[c for c in table[kind] if c[0] is None or early(c[0])>=0] or [c for c in table[kind] if c[0] is None or c[0]==WHIP]
        a,b=rng.choice([c for c in fits if list(c)!=last.get(kind)] or fits);used[kind]=[a,b]
        def put(name,at):
            if 0<=at<n:rows.append(dict(sound='*'+name,at=int(at),size=None,gain=LEVEL[name]//2 if look['soft'] and name==BOOM else LEVEL[name]))
        if a:put(a,max(0,early(a)))
        if b==SNAP and kind=='trio':   # 사진 세 장에 맞춰 세 번
            beats=[m for m in tl['marks'] if at<=m<r['a']+r['n']];beats=beats[::max(1,len(beats)//3)][:3]
            for m in beats or [at]:put(b,m)
        elif b:put(b,at+(round(.3*fps) if kind=='scan' else 0))
    return rows,used

def plan(tl,look,style,power,moments,rng=random):
    """타임라인에 효과음을 넣고 보고서에 쓸 짧은 설명을 돌려줍니다. moments = relation.exact의 결과, power = 클립마다 음악의 세기."""
    old=history();close=ending(tl,power,old,rng);cars,log=voices(tl,look,style,power,scenes(moments),old,rng,close);extra,used=hits(tl,look,old,rng,close)
    rows=sfx.clean(sorted(cars+extra,key=lambda r:r['at']),tl['marks'][-1])
    if rows:tl['sounds']=rows
    remember(old,dict(voices=log,hits=used));return ', '.join(f'{name.replace(" · "," ")} ({PLACES[place]})' for name,place in log)
