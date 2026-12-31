"""구간별 박자와 소리. 노래 만들기 창 06에서 정한 구간을 검사하고, AI에게 부탁할 말과 박자 변화를 만듭니다 (화면은 segment_ui.py).

AI는 한 곡을 한 가지 BPM으로만 안정적으로 만듭니다. 그래서 가운데쯤의 BPM으로 만들게 한 뒤, 음 높이는 그대로 두고 늦추거나 당겨 구간마다 정한 BPM에 맞춥니다.
이때 계산한 박자 위치를 노래의 .song.json에 남기고, 영상 컷은 그 박자를 따라갑니다 (music.known_beats).

구간 하나: at 시작(초), bpm, glide(이 구간 동안 앞 구간의 BPM에서 점점 바뀜), sounds(동시에 넣을 소리, 최대 3개)
"""
import math
import numpy as np
import sounds
from music import RATE,analyze

MOST,TOGETHER=8,3   # 구간 수, 한 구간에 동시에 넣는 소리 수
BASE,NONE='02 설정대로','없음'   # BASE = 창의 02에서 고른 소리를 그대로 씁니다
PICKS=[NONE,*sounds.VOICES,*sounds.ANIMALS,*sounds.MACHINES,*sounds.OTHERS,sounds.NEW]
WIDE=1.7   # 가장 빠른 BPM이 가장 느린 BPM의 이 배수를 넘으면 소리가 어색해질 수 있다고 알려 줍니다

def row(at,bpm,glide=False,names=(BASE,)):return dict(at=float(at),bpm=int(bpm),glide=bool(glide),sounds=(list(names)+[NONE]*TOGETHER)[:TOGETHER])
def clean(d):
    """저장된 값을 검사합니다. 잘못된 구간은 버리고 시작 시각 순서로 놓습니다."""
    out=[]
    for r in d.get('rows',[]) if isinstance(d,dict) and isinstance(d.get('rows'),list) else []:
        try:q=row(r['at'],r['bpm'],r['glide'] is True,[n if n in PICKS or n==BASE else NONE for n in r['sounds']])
        except (KeyError,TypeError,ValueError,OverflowError):continue
        if 0<=q['at']<=600 and 70<=q['bpm']<=200:out.append(q)
    return dict(on=isinstance(d,dict) and d.get('on') is True,rows=sorted(out,key=lambda r:r['at'])[:MOST])
def example(bpm,duration):
    """예시: 느리게 시작해 점점 빨라지고, 구간마다 소리가 바뀝니다."""
    slow=max(70,min(125,round(bpm*.75)));fast=min(200,round(slow*1.5));a,b=round(duration*.4),round(duration*.6)
    return [row(0,slow,False,['고양이']),row(a,fast,True,['로봇','엔진']),row(b,fast,False,['여성','늑대'])]
def problem(rows,duration):
    """만들 수 없는 까닭. 괜찮으면 빈 글자."""
    if not rows:return '구간을 하나 이상 넣으세요.'
    at=[r['at'] for r in rows]
    if any(b-a<2 for a,b in zip(at,at[1:]+[duration])):return f'구간은 2초 이상이어야 하고, 시작이 노래 길이({duration}초)보다 앞이어야 합니다.'
    return ''
def active(s,duration):
    """쓸 구간. 꺼져 있으면 빈 목록입니다. 첫 구간은 항상 0초부터입니다."""
    d=s.get('parts') or {};rows=[dict(r) for r in d.get('rows',[]) if r['at']<duration] if d.get('on') else []
    if rows:rows[0].update(at=0.,glide=False)
    return rows
def text(rows):
    """구간을 짧게 적은 글. 예: 구간 3개 · 90 → 140 BPM"""
    b=[r['bpm'] for r in rows];path=[x for k,x in enumerate(b) if not k or x!=b[k-1]];return f'구간 {len(rows)}개 · '+' → '.join(map(str,path))+' BPM'

# ---- 박자
def source_bpm(rows):
    """AI에게 부탁할 BPM. 가장 느린 구간과 빠른 구간의 가운데라서 늦추고 당기는 정도가 가장 작습니다."""
    b=[r['bpm'] for r in rows];return round(math.sqrt(min(b)*max(b)))
def bpm_at(rows,duration,t):
    """시각 t(초의 배열)마다의 BPM."""
    out=np.empty(len(t));before=rows[0]['bpm']
    for r,end in zip(rows,[q['at'] for q in rows[1:]]+[duration]):
        k=(t>=r['at']) if end==duration else (t>=r['at'])&(t<end)
        out[k]=before+(r['bpm']-before)*(t[k]-r['at'])/max(1e-6,end-r['at']) if r['glide'] else r['bpm'];before=r['bpm']
    return out
def beat_line(rows,duration):
    """(시각, 그때까지 지나간 박자 수). 0.01초 간격."""
    t=np.linspace(0,duration,round(duration*100)+1);b=bpm_at(rows,duration,(t[1:]+t[:-1])/2)/60;return t,np.r_[0,np.cumsum(b*np.diff(t))]
def source_seconds(rows,duration):
    """AI에게 부탁할 길이(초). 바꾼 뒤에 정한 길이가 나오도록 계산하고 1초를 더합니다."""
    return math.ceil(beat_line(rows,duration)[1][-1]*60/source_bpm(rows))+1
def tempo_changes(rows):return len({r['bpm'] for r in rows})>1

def heard(x,bpm):
    """AI가 만든 노래의 실제 (BPM, 박자 위치). 부탁한 BPM과 많이 다르게 들리면 잘못 잰 것으로 보고 부탁한 값을 씁니다."""
    beats=analyze(x)
    if len(beats)<8:return bpm,np.arange(0,len(x)/RATE,60/bpm)
    n=np.arange(len(beats));step,first=np.polyfit(n,beats,1);ratio=60/step/bpm   # 박자 하나하나는 조금씩 흔들리므로 곧은 선으로 맞춥니다
    for times in (1,.5,2):   # 절반이나 두 배로 재는 일이 흔합니다
        if abs(ratio/times-1)<.08:step*=times;break
    else:step=60/bpm;first=beats[0]
    first%=step;return 60/step,np.arange(first,len(x)/RATE,step)

def stretch(x,t,where,check=lambda:None):
    """음 높이는 그대로 두고 빠르기만 바꿉니다. where = 결과의 시각 t마다 원래 소리의 어느 자리(초)가 들려야 하는지.
    짧은 조각을 겹쳐 이어 붙이며, 자리가 15ms 넘게 어긋났을 때만 파형이 가장 비슷한 곳으로 건너뜁니다. 그래서 박자가 밀리지 않습니다."""
    size,hop,near,slack=4096,2048,900,round(.015*RATE);n=round(t[-1]*RATE);w=np.hanning(size+1)[:-1].astype(np.float32)[:,None]
    pad=size+near;y=np.pad(x,((pad,pad+size),(0,0)));mono=y.mean(axis=1);out=np.zeros((n+2*size,2),np.float32);last=len(y)-size-near-1;p=None
    want=np.interp(np.arange(0,n+hop,hop)/RATE,t,where)*RATE-hop   # 조각의 한가운데가 정한 자리에 오게 합니다
    for k,s in enumerate(want):
        if k%200==0:check()
        s=min(last,round(s)+pad)
        if p is None:p=s
        else:
            go=min(last,p+hop)   # 끊김 없이 이어지는 자리
            if abs(go-s)<=slack:p=go
            else:
                a=mono[go:go+size:4];b=mono[s-near:s+near+size:4];score=np.correlate(b,a,'valid')
                power=np.convolve(b*b,np.ones(len(a)),'valid');j=int(np.argmax(score/np.sqrt(power+1e-6)))*4-near   # 먼저 4칸 간격으로 찾고
                a=mono[go:go+size];c=[mono[s+d:s+d+size]@a/math.sqrt(float(mono[s+d:s+d+size]@mono[s+d:s+d+size])+1e-6) for d in range(j-4,j+5)]
                p=s+j-4+int(np.argmax(c))   # 둘레를 한 칸씩 확인합니다
        out[k*hop:k*hop+size]+=y[p:p+size]*w
    return out[hop:hop+n]

def shape(x,rows,duration,check=lambda:None):
    """AI가 만든 노래 x를 구간의 BPM에 맞춥니다. (소리, 박자 위치)를 돌려줍니다. 노래가 짧으면 결과도 그만큼 짧습니다."""
    bpm,beats=heard(x,source_bpm(rows));t,line=beat_line(rows,duration);where=line*60/bpm;keep=where<=len(x)/RATE
    t,where=t[keep],where[keep]
    y=stretch(x,t,where,check);k=min(len(y),RATE//2)
    if where[-1]<len(x)/RATE-.2:y[-k:]*=np.linspace(1,0,k,dtype=np.float32)[:,None]   # 남은 부분을 자른 끝은 부드럽게 줄입니다
    beats=np.interp(beats[beats<=where[-1]],where,t);return y,[round(float(b),4) for b in beats]

# ---- AI에게 부탁할 말
def spoken(name,recipe):
    """소리 하나의 영어 설명."""
    return ('human beatbox' if name=='비트박스' else sounds.VOICES[name][0]+' wordless vocals') if name in sounds.VOICES else ' '.join(sounds.english(name,recipe))
def stages(rows,duration,base):
    """AI가 만들 노래에서의 구간 [(길이 ms, 소리 이름들, 점점 바뀌는 구간인지, 시작 초)]. base = 02에서 고른 소리(없으면 빈 글자).
    모든 구간이 02의 소리뿐이면 빈 목록이고, 그때는 구간이 없는 노래와 똑같이 부탁합니다."""
    t,line=beat_line(rows,duration);rate=60/source_bpm(rows);out=[]
    if all(r['sounds']==row(0,100)['sounds'] for r in rows):return []
    edges=[float(np.interp(r['at'],t,line))*rate for r in rows]+[source_seconds(rows,duration)]
    for r,a,b in zip(rows,edges,edges[1:]):
        names=[base if n==BASE else n for n in r['sounds']];out.append((round(1000*(b-a)),list(dict.fromkeys(n for n in names if n and n!=NONE)),r['glide'],a))
    return out
def caption(steps,recipe,short):
    """어떤 소리가 언제 나오는지 적은 영어 설명."""
    out=[];every=[n for _,names,_,_ in steps for n in names]
    for k,(_,names,_,at) in enumerate(steps):
        what=' together with '.join(spoken(n,recipe) for n in names) or 'instruments only'
        out.append((f'from the start: ' if not k else f'after {at:.0f} seconds: ')+what)
    text=('the lead sound changes from section to section, ' if len(steps)>1 else '')+'; '.join(out)
    if every:text+=', '+('each lead sound sampled and tuned as an instrument, short sliced hook repeated on the beat' if short else 'each lead sound plays a long flowing melody')
    if any(len(names)>1 for _,names,_,_ in steps):text+=', the layered sounds are clearly heard at the same time'
    return text+('' if any(n in sounds.VOICES for n in every) else ', no human singing')
def lyrics(steps,recipe,bpm,syllables):
    """구간 이름과 음절. syllables(목소리) = 그 목소리가 부를 네 줄. 긴 구간은 16초 안팎으로 나누어 같은 소리를 이어 가게 합니다."""
    out=[];used=0
    for n,(size,names,glide,_) in enumerate(steps):
        what=' and '.join('strange creature sound' if m==sounds.NEW else spoken(m,recipe) for m in names) or 'instrumental'
        tag='Build' if glide else 'Intro' if not n and len(steps)>1 else 'Drop';count=max(1,round(size/16000));voices=[(m,syllables(m)) for m in names if m in sounds.VOICES]
        for _ in range(count):
            lines=max(1,min(4,round(size/count/1000/(480/bpm))));text=[f'[{tag} - {what}]']
            for k in range(lines if voices else 0):text.append(voices[k%len(voices)][1][(used+k)%4])   # 목소리가 둘이면 번갈아 부릅니다
            used+=lines;out.append('\n'.join(text))
    return '\n\n'.join(out)
