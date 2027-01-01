"""Editable cut list. Clip lengths are counted in beat slots, so every edit stays on the beat.

marks  : frame numbers where a cut is allowed, from 0 to the last frame
shots  : clips in playing order. slots = how many mark intervals the clip fills
effects: None follows the per-video setting, a dict replaces it for this clip only
ranges : optional. Effects for some frames of the clip, see effects.clean_ranges
speed  : optional. Average playing speed in percent, 10 to 1000
layers, base : optional. Added music and changes to the first music, see layers.py
spot   : optional. Place of the tail light or wheel drawn by hand, see partcut.py
sounds : optional. Sound effects, see sfx.py
gauge  : optional. Place and size of the rpm gauge, see drive.py
plate  : optional. Text on licence plates, see plate.py
plate_at : 선택. 직접 놓은 번호판 자리 (plate.py). 클립의 plate_off는 그 클립에서만 번호판 문구를 끕니다
titles : optional. Animated text, see titles.py
films  : optional. Extra scenes made with HyperFrames, see hyper.py
"""
import copy,wave
from bisect import bisect_right
import numpy as np
import drive,effects,hyper,layers,partcut,plate,sfx,titles
from music import SHORTEST,LONGEST,begin,wait

KEYS=('names','power','powers','interval','mute','zoom','shake','curve','points','color')

def beat_grid(beats,fps,n):
    grid=np.unique(np.clip(np.rint(np.asarray(beats,float)*fps).astype(int),0,n-1))
    return np.r_[0,grid] if grid[0]>.20*fps else grid

def pulses(tl,fps,n):
    """줌과 박자 효과가 뛰는 프레임. 노래 속도가 절반으로 잡혔으면(double) 박자 사이에도 하나씩 넣습니다. 원래 박자는 항상 짝수 번째입니다."""
    g=beat_grid(tl['beats'],fps,n)
    if not tl.get('double') or len(g)<2:return g
    out=np.empty(2*len(g),int);out[::2]=g;out[1:-1:2]=(g[:-1]+g[1:])//2;out[-1]=min(n-1,g[-1]+(g[-1]-g[-2])//2);return np.unique(out)

def beat_marks(grid,fps,n):
    return [0]+[int(k) for k in grid if .15*fps<k<n-.15*fps]+[n]

def span_of(info,length,fps,speed=100):
    """Source frames needed to fill a clip of this many output frames."""
    rate,count=info
    if speed!=100:rate=rate*speed/100
    return min(count,max(1,round(length*rate/fps)))

def create(o,beats,cuts,plan):
    fps=o['fps'];n=fps*o['duration']
    marks=beat_marks(beat_grid(beats,fps,n),fps,n)
    shots=[]
    for q,a,b in zip(plan,cuts,cuts[1:]):
        shots.append(dict(file=str(o['files'][q['index']]),index=q['index'],start=q['start'],frames=q['frames'],
                          slots=marks.index(b)-marks.index(a),effects=None))
    return dict(version=1,fps=fps,duration=o['duration'],loop=bool(o['loop']),closed=o.get('closing') is not None,
                mode=o['mode'],begin=begin(o),wait=wait(o),beats=[float(b) for b in beats],marks=marks,audio='',shots=shots)   # begin, wait = 배치할 때 쓴 음악의 시작 위치와 노래 지연

def clean(d):
    """Return a safe copy of saved data, or None when it cannot be used."""
    try:
        if d['version']!=1:return None
        fps=int(d['fps']);duration=int(d['duration'])
        marks=[int(k) for k in d['marks']];beats=[float(b) for b in d['beats']]
        if fps not in (24,30,60) or not SHORTEST<=duration<=LONGEST or not beats or not np.isfinite(beats).all():return None
        if marks[0]!=0 or marks[-1]!=fps*duration or any(a>=b for a,b in zip(marks,marks[1:])):return None
        shots=[]
        for s in d['shots']:
            slots=int(s['slots'])
            if slots<1 or not isinstance(s['file'],str):return None
            shots.append(dict(file=s['file'],index=int(s['index']),start=max(0,int(s['start'])),frames=max(1,int(s['frames'])),
                              slots=slots,effects=override(s['effects']) if isinstance(s.get('effects'),dict) else None))
            ranges=effects.clean_ranges(s.get('ranges'))
            if ranges:shots[-1]['ranges']=ranges
            spot=partcut.clean(s.get('spot'))
            if spot:shots[-1]['spot']=spot
            if s.get('plate_off') is True:shots[-1]['plate_off']=True   # 이 클립에서 번호판 끄기
            if type(s.get('speed'))==int and 10<=s['speed']<=1000 and s['speed']!=100:shots[-1]['speed']=s['speed']
        if sum(s['slots'] for s in shots)!=len(marks)-1:return None
        text=titles.clean(d.get('titles'),marks[-1])
        return dict(version=1,fps=fps,duration=duration,loop=bool(d['loop']),closed=bool(d['closed']),mode=str(d['mode']),begin=max(0.,float(d.get('begin') or 0)),wait=max(0.,float(d.get('wait') or 0)),double=d.get('double') is True,
                    beats=beats,marks=marks,audio=str(d['audio']),shots=shots,**layers.clean(d,marks[-1]),**{k:v for k,v in (('titles',text),('films',hyper.clean(d.get('films'),marks[-1])),('sounds',sfx.clean(d.get('sounds'),marks[-1])),('gauge',drive.clean(d.get('gauge'))),('plate',plate.clean(d.get('plate'))),('plate_at',plate.clean_hand(d.get('plate_at')))) if v})
    except (KeyError,TypeError,ValueError,IndexError,AttributeError):return None

def override(cfg):
    full=effects.clean(cfg)
    return {k:full[k] for k in KEYS}

def cuts(tl):
    pos=0;out=[0]
    for s in tl['shots']:pos+=s['slots'];out.append(tl['marks'][pos])
    return out

def at(tl,frame):
    return max(0,min(len(tl['shots'])-1,bisect_right(cuts(tl),frame)-1))

def row_of(files,shot):
    """Current row of the clip's video in the main list. None if it was removed there."""
    i=shot['index']
    if 0<=i<len(files) and str(files[i])==shot['file']:return i
    return next((n for n,f in enumerate(files) if str(f)==shot['file']),None)

def config(o,shot):
    """Effect settings in use. Car lights always come from the video, not the clip."""
    i=row_of(o['files'],shot);rows=o.get('fx_rows',[])
    base=effects.clean((rows[i] if i is not None and i<len(rows) else None) or o.get('fx'))
    cfg=effects.clean({**base,**(shot['effects'] or {})})
    if shot.get('ranges'):cfg['ranges']=shot['ranges']
    return cfg

def zones(o,shot):
    i=row_of(o['files'],shot);rows=o.get('zones',[])
    return rows[i] if i is not None and i<len(rows) else []

def refit(tl,info):
    """Recompute source spans after lengths change. The middle of each used part stays put."""
    c=cuts(tl)
    for s,a,b in zip(tl['shots'],c,c[1:]):
        size=span_of(info(s['file']),b-a,tl['fps'],s.get('speed',100))
        if size!=s['frames']:s['start']+=(s['frames']-size)//2;s['frames']=size
        s['start']=max(0,min(info(s['file'])[1]-size,s['start']))
        fit_ranges(s,b-a)

def fit_ranges(s,size):
    """Keep every range inside a clip that became shorter. Ranges up to the clip end follow it."""
    for r in s.get('ranges',[]):
        if r['b'] is not None and r['b']>=size:
            r['a']=min(r['a'],max(0,size-(r['b']-r['a'])));r['b']=None
        r['a']=min(r['a'],size-1)

def stretch_ranges(rows,old,new):
    """Ranges for a clip of another length, at the same relative places."""
    out=[]
    for r in rows:
        a=min(new-1,round(r['a']*new/old));b=None if r['b'] is None else max(a+1,round(r['b']*new/old))
        out.append(dict(r,a=a,b=None if b is None or b>=new else b))
    return out

def split_ranges(rows,cut,size):
    """Divide ranges at a frame. Strengths continue across the cut."""
    left=[];right=[]
    for r in rows:
        e=effects.end(r,size)
        if e<=cut:left.append(dict(r,b=None if e==cut else e))
        elif r['a']>=cut:right.append(dict(r,a=r['a']-cut,b=None if r['b'] is None else e-cut))
        else:
            left.append(dict(r,b=None,q=effects.level_at(r,cut-1,size)))
            right.append(dict(r,a=0,b=None if r['b'] is None else e-cut,p=effects.level_at(r,cut,size)))
    return left,right

def set_speed(tl,shots,speed,info):
    """Faster clips use a longer source part, slower ones a shorter part. The clip length stays."""
    for s in shots:
        if speed==100:s.pop('speed',None)
        else:s['speed']=speed
    refit(tl,info)

def with_titles(fn):
    """A title that covers exactly one clip follows it when clips move, and goes when the clip is deleted."""
    def run(tl,*a):
        c=cuts(tl);held=[(r,s) for r in tl.get('titles',[]) for s,p,q in zip(tl['shots'],c,c[1:]) if (r['a'],r['b'])==(p,q)]
        out=fn(tl,*a)
        if held:
            c=cuts(tl);place={id(s):(p,q) for s,p,q in zip(tl['shots'],c,c[1:])};gone=[id(r) for r,s in held if id(s) not in place]
            for r,s in held:
                if id(s) in place:r['a'],r['b']=place[id(s)]
            tl['titles']=[r for r in tl['titles'] if id(r) not in gone]
            if not tl['titles']:tl.pop('titles')
        return out
    return run

@with_titles
def move(tl,i,j,info):
    shots=tl['shots'];shots.insert(j,shots.pop(i));refit(tl,info)

@with_titles
def boundary(tl,i,delta,info):
    """Move the cut between clip i and i+1. Returns False when a clip would vanish."""
    a,b=tl['shots'][i],tl['shots'][i+1]
    delta=max(1-a['slots'],min(b['slots']-1,delta))
    if not delta:return False
    a['slots']+=delta;b['slots']-=delta;refit(tl,info);return True

def resize(tl,i,delta,info):
    if len(tl['shots'])<2:return False
    return boundary(tl,i,delta,info) if i<len(tl['shots'])-1 else boundary(tl,i-1,-delta,info)

@with_titles
def delete(tl,i,info):
    """Remove a clip and give its time to the previous one, or to the next at the start."""
    if len(tl['shots'])<2:return False
    s=tl['shots'].pop(i);tl['shots'][max(0,i-1)]['slots']+=s['slots'];refit(tl,info);return True

def split(tl,i,info):
    s=tl['shots'][i]
    if s['slots']<2:return False
    begin,finish=cuts(tl)[i:i+2]
    b=copy.deepcopy(s);left=s['slots']//2;part=round(s['frames']*left/s['slots'])
    s['slots']=left;b['slots']-=left
    b['start']+=part;b['frames']-=part;s['frames']=max(1,part)
    tl['shots'].insert(i+1,b)
    if s.get('ranges'):
        for q,rows in zip((s,b),split_ranges(s['ranges'],cuts(tl)[i+1]-begin,finish-begin)):
            if rows:q['ranges']=rows
            else:q.pop('ranges')
    refit(tl,info);return True

def even(size,step):
    """Clip lengths of step beats that fill size beats. What is left over becomes a shorter last clip."""
    return [step]*(size//step)+([size%step] if size%step else [])

def faster(size):
    """Clip lengths that go from 4 beats to 2 and then 1."""
    part=max(4,round(size/3/4)*4);out=[]
    for step in (4,2):
        k=min(part,size-sum(out)-(size-sum(out))//4)//step*step;out+=even(k,step) if k>0 else []
    return out+[1]*(size-sum(out))

def by_music(tl,a,b):
    """Clip lengths for beats a to b: quiet bars 4 beats, normal ones 2, strong ones 1. None when the music hardly changes."""
    with wave.open(tl['audio'],'rb') as f:rate=f.getframerate();x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,f.getnchannels())[:,0].astype('f')/32768
    at=[round(tl['marks'][k]*rate/tl['fps']) for k in [*range(a,b,4),b]]
    loud,sharp=(np.array([np.sqrt(np.mean(q[p:max(p+1,r)]**2)) if p<len(q) else 0 for p,r in zip(at,at[1:])]) for q in (x,np.diff(x)))
    v=loud/max(1e-6,loud.max())+.6*sharp/max(1e-6,sharp.max());low,high=v.min(),v.max()
    if high-low<.18*high:return None
    out=[]
    for k,q in zip(range(a,b,4),(v-low)/(high-low)):out+=even(min(4,b-k),1 if q>.6 else 2 if q>.22 else 4)
    return out

def fresh(used,near,files,pool,info,length,fps,good=lambda file,span:[],speed=100):
    """Video, row and source part for a new clip: the video used least that is not next to it, and the part farthest from those shown."""
    row=min(pool,key=lambda r:(near.count(str(files[r])),sum(q['file']==str(files[r]) for q in used),r));file=str(files[row])
    size=span_of(info(file),length,fps,speed);room=info(file)[1]-size;taken=[q['start'] for q in used if q['file']==file]
    start=int(max(good(file,size) or np.linspace(0,room,9),key=lambda p:min((abs(p-q) for q in taken),default=0)))
    return dict(file=file,index=row,start=start,frames=size)

def split_other(tl,i,files,pool,info,good=lambda file,span:[]):
    """Split a clip and show another video in its second half. Effects stay as they were. With an empty pool it is a normal split."""
    if not split(tl,i,info):return False
    b=tl['shots'][i+1]
    if pool:
        b.pop('spot',None);c=cuts(tl);b.update(fresh([q for q in tl['shots'] if q is not b],[q['file'] for q in tl['shots'][i+2:i+3]],files,pool,info,c[i+2]-c[i+1],tl['fps'],good,b.get('speed',100)))
    return True

@with_titles
def recut(tl,i,j,sizes,files,pool,info,last=False,good=lambda file,span:[],other=True):
    """Divide the time of clips i to j again into clips of these beat counts.
    Clips stay where they were when there is room. New ones come from the videos (rows of files) that were used least.
    other=False keeps the video that was playing there, so it goes on across the new cuts.
    last keeps the final clip at the end. good gives the first frames of parts that show a car, if they are known."""
    old=tl['shots'][i:j+1];size=sum(s['slots'] for s in old)
    if sum(sizes)!=size or min(sizes)<1:raise ValueError('클립 간격이 구간 길이와 맞지 않습니다.')
    was={id(s):b-a for s,a,b in zip(old,cuts(tl)[i:],cuts(tl)[i+1:])}
    spans=[(s['start'],s['frames'],s['slots']) for s in old]
    keep=[None]*len(sizes);start=np.r_[0,np.cumsum(sizes)][:-1];ends=np.cumsum([s['slots'] for s in old])
    if len(sizes)>=len(old):
        for n,p in enumerate(start):
            k=int(np.searchsorted(ends,p,side='right'))
            if not any(old[k] is q for q in keep):keep[n]=old[k]
    else:keep=old[:len(sizes)]
    if last:
        keep=[None if s is old[-1] else s for s in keep];keep[-1]=old[-1]
    before,after=tl['shots'][:i],tl['shots'][j+1:]
    # Leaving clips out can bring two clips of one video together, which would not look like a cut. Another clip takes that place.
    for n,s in enumerate(keep):
        if s is None or last and n==len(keep)-1:continue
        side=[q['file'] for q in (keep[n-1] if n else (before or [None])[-1],keep[n+1] if n+1<len(keep) else (after or [None])[0]) if q]
        if s['file'] in side and len(sizes)<len(old):keep[n]=next((q for q in old if q['file'] not in side and not any(q is k for k in keep)),None)
    used=before+[s for s in keep if s]+after;new=[]
    for n,(s,slots) in enumerate(zip(keep,sizes)):
        if s is None:
            near=[q['file'] for q in ((new or before)[-1:]+[q for q in keep[n+1:n+2] or after[:1] if q])]
            # The new clip gets the effects of the clip that was playing here.
            k=int(np.searchsorted(ends,start[n],side='right'));here=old[k]
            if not other:
                p,size,slot=spans[k];s=copy.deepcopy(here);s.pop('ranges',None);at=start[n]-ends[k]+slot
                s.update(start=p+round(size*at/slot),frames=max(1,round(size*slots/slot)),slots=slots);used.append(s);new.append(s);continue
            length=tl['marks'][sum(q['slots'] for q in before+new)+slots]-tl['marks'][sum(q['slots'] for q in before+new)]
            s=dict(fresh(used,near,files,pool,info,length,tl['fps'],good),effects=copy.deepcopy(here['effects']));used.append(s)
        elif not other and slots<s['slots']:s['frames']=max(1,round(s['frames']*slots/s['slots']))   # the rest follows in the next clip
        s['slots']=slots;new.append(s)
    tl['shots']=before+new+after;c=cuts(tl)
    for s,a,b in zip(tl['shots'],c,c[1:]):
        if s.get('ranges') and was.get(id(s),b-a)!=b-a:s['ranges']=stretch_ranges(s['ranges'],was[id(s)],b-a)
    refit(tl,info);return len(new)

def replace(tl,i,path,index,info):
    s=tl['shots'][i];rate,count=info(path);c=cuts(tl);s.pop('spot',None)
    size=span_of((rate,count),c[i+1]-c[i],tl['fps'],s.get('speed',100))
    s.update(file=str(path),index=index,frames=size,start=(count-size)//2)

def slide(tl,i,start,info):
    s=tl['shots'][i];s['start']=max(0,min(info(s['file'])[1]-s['frames'],int(start)))
