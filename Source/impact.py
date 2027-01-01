"""AI 자동 완성의 '효과 세기'와 큰 비트 충격.

조회수가 많은 자동차 쇼츠(참고 영상)는 큰 비트 0.1~0.3초에만 강한 효과를 몰아 쓰고 바로 또렷한 화면으로 돌아옵니다.
그래서 충격은 클립 전체가 아니라 큰 비트마다 짧은 구간(ranges)으로 넣습니다. 타임라인 편집에서 하나씩 고치거나 지울 수 있습니다.
"""
import numpy as np
import aefx,effects,negative,relation,timeline,warps
from music import RATE

FORCES=('약','중','강','울트라강');USUAL='강'
HINTS={'약':'효과를 줄여 차분하게','중':'예전 AI 자동 완성과 같은 세기','강':'큰 비트마다 충격 효과 2개','울트라강':'더 많은 비트에 충격 효과 3~4개'}
RUSH=(0,0,.05,.13)            # 전환을 더 자주 넣는 정도 (relation.joins)
SHARE=(0,0,.45,.8)            # 비트 가운데 충격을 넣을 비율의 최댓값
REST=(0,0,.55,.36)            # 충격과 충격 사이의 최소 시간(초). 쉬는 순간이 있어야 다음 충격이 세게 느껴집니다
LAYERS=(0,0,2,3)              # 겹치는 효과 수. 가장 크게 터지는 곳은 하나 더
POWER=(0,0,(74,88),(90,100))  # 약한 비트와 센 비트의 세기. 80을 넘으면 effects.boost로 더 커집니다
LONG=.45                      # 충격 하나의 가장 긴 시간(초)
LOW=50.                       # 음악 전체 크기에 견준 저음 크기. 사용자 노래와 참고 영상 약 20곡은 대부분 55~95, 잔잔한 곡은 40 아래
FLASH='반전 플래시'
MILD={aefx.TILE:55}            # 너무 세면 차를 알아볼 수 없는 효과의 최대 세기
COVER=(aefx.SLICE,aefx.PAGE,negative.BURST,negative.MELT)   # 다음 장면을 미리 덮어 암전 깜빡임을 가리는 전환

# 함께 쓰면 어울리는 충격 묶음. 앞의 것이 주인공이고, 세기에 따라 앞에서부터 2~4개를 씁니다.
SETS=((warps.RIPPLE,'글리치','RGB 분리','카메라 흔들림'),(warps.SLAM,'글리치','RGB 분리','흑백 펄스'),('글리치','카메라 흔들림','줌 블러',FLASH),
 (warps.SLAM,FLASH,'충격파','RGB 분리'),(warps.RIPPLE,'충격파','흑백 펄스','글리치'),(warps.STRETCH,'RGB 분리','글리치','카메라 흔들림'),
 ('어안 렌즈',warps.SLAM,'RGB 분리','글리치'),(warps.JELLY,'글리치','빛 번짐','RGB 분리'),('방사형 블러','카메라 흔들림','RGB 분리',FLASH),
 (aefx.TILE,'글리치','RGB 분리','카메라 흔들림'),(warps.SWIRL,'충격파','RGB 분리','글리치'))
DROP=((warps.SLAM,warps.RIPPLE,'글리치',FLASH),(warps.RIPPLE,'카메라 흔들림','글리치',FLASH),(warps.SLAM,'충격파','글리치','RGB 분리'))   # 가장 크게 터지는 곳
# 참고 영상에서 가져온 번쩍이는 효과 (negative.py). 다른 번쩍임과 떨어진 비트에만 하나씩 넣습니다 (spark).
GAP=(None,5.,3.,2.)           # 세기마다 이 효과들 사이의 최소 시간(초). 약에서는 쓰지 않습니다
CALM=1.                       # 다른 번쩍임과 떨어져야 하는 시간(초)
SHOW=.45                      # 차, 전체, 배경이 차례로 바뀌는 데 걸리는 시간(초). negative.LOOP의 절반
KEEP=('RGB 분리','카메라 흔들림')   # 함께 나와도 차와 배경의 구분을 해치지 않는 효과
PLAIN=('RGB 분리','흑백 펄스','빛 번짐')   # 비트 줌이나 흔들림을 꺼서 쓸 것이 없을 때

def level(name,low,x):
    """(세기 번호, 음악이 잔잔해 낮췄으면 True). low = autopilot.thumps가 잰 저음 크기."""
    k=FORCES.index(name if name in FORCES else FORCES[1]);loud=float(np.percentile(low,90))/(float(np.sqrt(np.mean(x.mean(axis=1)**2)))+1e-9)
    return (k-1,True) if k>1 and loud<LOW else (k,False)

def zoom(force,soft,e):
    """비트 줌(%). e = 그 클립의 음악 크기 0~1. 메인 화면의 비트 줌이 최댓값입니다."""
    if force>2:return 100
    return round((20 if soft and force<2 else 35+45*e)*(.6 if force<1 else 1))

def drops(tl,power,beat):
    """음악이 갑자기 커지는 컷의 클립 번호. 많아야 두 곳, 5초 넘게 떨어진 곳만."""
    cuts=timeline.cuts(tl);rise=[(power[k]-power[k-1]+(.3 if not beat[k-1] else 0),k) for k in range(1,len(power)) if beat[k]];out=[]
    for v,k in sorted(rise,reverse=True):
        if v>=.35 and len(out)<2 and all(abs(cuts[k]-cuts[q])>5*tl['fps'] for q in out):out.append(k)
    return out

def big(tl,hit,beat,force,first):
    """충격을 넣을 비트 {프레임: 0~1 세기}. hit = 저음이 갑자기 커지는 정도(1초 100번). first = 꼭 넣을 프레임들."""
    fps=tl['fps'];cuts=timeline.cuts(tl);n=cuts[-1];rows=[]
    for g in timeline.pulses(tl,fps,n):
        k=timeline.at(tl,int(g))
        if not beat[k] or n-g<.2*fps:continue
        t=int(g*100/fps);v=float(hit[max(0,t-5):t+9].max(initial=0));rows.append((v*(1.2 if g in cuts else 1),int(g)))   # 컷과 겹치면 더 잘 보입니다
    if not rows:return {}
    top=float(np.percentile([v for v,_ in rows],95))+1e-9;out={g:1. for g in first}
    for v,g in sorted(rows,reverse=True)[:max(1,round(len(rows)*SHARE[force]))]:
        if v>=.3*top and all(abs(g-q)>=REST[force]*fps for q in out):out[g]=min(1.,v/top)
    return out

def strike(tl,hit,power,beat,usual,out,force,rng):
    """큰 비트마다 충격 효과를 겹쳐 넣고 그 수를 돌려줍니다. usual = 클립마다 고른 박자 효과. out = 쓰지 않을 효과 (비트 줌, 흔들림 설정)."""
    if force<2:return 0
    fps=tl['fps'];cuts=timeline.cuts(tl);peak=drops(tl,power,beat);tops=[cuts[k] for k in peak];hits=big(tl,hit,beat,force,tops);grid=[int(g) for g in timeline.pulses(tl,fps,cuts[-1])]
    last=None;flash=-9*fps;weak,strong=POWER[force]
    for k,(s,a,b) in enumerate(zip(tl['shots'],cuts,cuts[1:])):
        mine=[(j,g) for j,g in enumerate(grid) if a<=g<b];rows=[]
        if usual[k]==negative.MONO and not any(g in tops for _,g in mine):mine=[]   # 흑백 줌 점프를 쓰는 클립에는 다른 충격을 겹치지 않습니다
        for j,g in mine:
            end=min(b,g+round(LONG*fps),grid[j+1] if j+1<len(grid) else b)
            if end<=g:continue
            def put(name,v):rows.append(dict(name=name,a=g-a,b=None if end==b else end-a,p=v,q=v,beat=True))
            if g not in hits:
                # 큰 비트 사이에는 원래 고른 효과가 예전 간격대로 나옵니다
                if usual[k] and any(q in hits for _,q in mine) and j%s['effects']['interval']==0:put(usual[k],s['effects']['powers'].get(usual[k],60))
                continue
            pool=DROP if g in tops else SETS;pick=rng.choice([r for r in pool if r!=last] or pool);last=pick
            # 반전 플래시가 1초 안에 다시 나오면 눈이 아프므로 뺍니다
            names=[q for q in pick if q not in out and (q!=FLASH or g-flash>=fps)] or [q for q in PLAIN if q not in out]
            for q in names[:LAYERS[force]+(g in tops)]:
                if q==FLASH:flash=g
                put(q,min(MILD.get(q,100),round(weak+(strong-weak)*hits[g])))
        if any(g in hits for _,g in mine):
            cfg=s['effects'];cfg['interval']=1;cfg['names']=[q for q in cfg['names'] if q!=usual[k]]   # 원래 효과는 위에서 구간으로 옮겼습니다
        turn=any(q in s['effects']['names'] for q in relation.TURNS)   # 사용자가 고른 회전은 그대로 둡니다
        if k+1 in peak and negative.REPLAY not in out and not turn and b-a>=.9*fps and rng.random()<.5:
            # 가장 크게 터지기 직전에 다음 장면이 나타나는 순간을 세 번 되풀이합니다. 그동안 다른 충격은 뺍니다
            cfg=s['effects'];cfg['names']=[q for q in cfg['names'] if q not in effects.CUT_ONLY]+[negative.REPLAY];cfg['powers'][negative.REPLAY]=80
            rows=[r for r in rows if r['name']!=FLASH and r['a']<b-a-fps]
        elif k+1 in peak and warps.BLINK not in out:
            size=min(round(.25*fps),(b-a)//2)   # 터지기 직전에 화면을 잠깐 껐다 켭니다
            s['effects']['names']=[q for q in s['effects']['names'] if q not in COVER]
            if size:rows.append(dict(name=warps.BLINK,a=b-a-size,b=None,p=100,q=100,beat=False))
        rows=effects.clean_ranges(rows)
        if rows:s['ranges']=rows
    return len(hits)

def flashes(tl):
    """화면이 번쩍이는 순간들(프레임). 눈에 해롭지 않게 너무 잦아지지 않도록 세는 데 씁니다."""
    fps=tl['fps'];cuts=timeline.cuts(tl);grid=[int(g) for g in timeline.pulses(tl,fps,cuts[-1])];out=[]
    for k,(s,a,b) in enumerate(zip(tl['shots'],cuts,cuts[1:])):
        cfg=s['effects'];last=k+1==len(tl['shots'])
        for r in s.get('ranges',()):
            if r['name'] in (FLASH,*negative.STAGES,negative.BLUE):out.append(a+r['a'])
            elif r['name']==warps.BLINK:out+=[a+r['a'],a+r['a']+round(.1*fps)]
        if FLASH in cfg['names']:out+=[g for j,g in enumerate(grid) if a<=g<b and cfg['interval'] and j%cfg['interval']==0]
        if negative.BURST in cfg['names'] and not last:out.append(b)
        if negative.REPLAY in cfg['names'] and not last:
            j=next((j for j,g in enumerate(grid) if g>=b),len(grid)-1);gap=negative.rhythm((grid[j]-grid[j-1])/fps)*fps
            out+=[round(b-gap*(n+1)) for n in range(min(negative.TIMES,int((b-a)*.8/gap)))]
    return sorted(out)

def settle(tl):
    """빛 폭발 전환과 등장 반복 둘레 1초 안에 다른 번쩍임이 있으면 뺍니다. 등장 반복, 빛 폭발 전환, 반전 플래시 순서로 남깁니다."""
    fps=tl['fps'];cuts=timeline.cuts(tl);shots=tl['shots'];near=CALM*fps
    def drop(k,name):shots[k]['effects']['names']=[q for q in shots[k]['effects']['names'] if q!=name]
    grid=timeline.pulses(tl,fps,cuts[-1]);period=float(np.median(np.diff(grid)))/fps if len(grid)>1 else .5
    for s in shots:   # 아주 빠른 음악에서는 반전 플래시가 한 박자씩 쉬게 합니다
        if FLASH in s['effects']['names'] and period*s['effects']['interval']<negative.LEAST:s['effects']['interval']=2
    for name in (negative.REPLAY,negative.BURST):
        for k,s in enumerate(shots[:-1]):
            if name not in s['effects']['names']:continue
            a,b=(cuts[k+1]-.96*fps if name==negative.REPLAY else cuts[k+1]),cuts[k+1]   # 되풀이가 시작되는 가장 이른 때부터 컷까지
            for n,q in enumerate(shots):
                if cuts[n+1]<a-near or cuts[n]>b+near:continue
                if q.get('ranges'):q['ranges']=[r for r in q['ranges'] if r['name'] not in (FLASH,warps.BLINK) or not a-near<cuts[n]+r['a']<b+near]
                if q.get('ranges')==[]:q.pop('ranges')
                drop(n,FLASH)
                if n!=k and a-near<cuts[n+1]<b+near:drop(n,negative.BURST)

def spark(tl,beat,whole,out,force,rng):
    """참고 영상의 번쩍이는 효과를 조용한 자리의 비트에 드문드문 넣고 그 수를 돌려줍니다.
    whole = 클립마다 차가 온전히 보이는지. 안 보이면 차를 나누지 않는 푸른 네거티브만 씁니다."""
    settle(tl)
    if GAP[force] is None or negative.BLUE in out:return 0
    fps=tl['fps'];cuts=timeline.cuts(tl);n=cuts[-1];busy=flashes(tl)+[n];mine=[];last=None
    grid=[int(g) for g in timeline.pulses(tl,fps,n)];room=[]
    for g in grid:
        k=timeline.at(tl,g);s=tl['shots'][k];b=cuts[k+1]
        if beat[k] and b-g>=.2*fps and negative.MONO not in s['effects']['names'] and FLASH not in s['effects']['names']:room.append((whole[k] and b-g>=SHOW*fps,g in cuts,rng.random(),g,k))
    for car,_,_,g,k in sorted(room,reverse=True):   # 차가 온전히 보이는 클립과 컷 바로 뒤를 먼저 씁니다
        if any(abs(g-q)<CALM*fps for q in busy) or any(abs(g-q)<GAP[force]*fps for q in mine):continue
        s=tl['shots'][k];a,b=cuts[k:k+2];pool=(negative.SWAP,negative.ORDER,negative.BLUE) if car else (negative.BLUE,)
        name=rng.choice([q for q in pool if q!=last] or pool);last=name;size=round((SHOW if name!=negative.BLUE else .16)*fps);end=min(b-a,g-a+size)
        old=[r for r in s.get('ranges',[]) if r['name'] in KEEP or r['a']>=end or (b-a if r['b'] is None else r['b'])<=g-a]
        s['ranges']=effects.clean_ranges(old+[dict(name=name,a=g-a,b=end if end<b-a else None,p=85,q=85,beat=False)]);mine.append(g)
    return len(mine)
