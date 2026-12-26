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
titles : optional. Animated text, see titles.py
"""
import copy
from bisect import bisect_right
import numpy as np
import drive,effects,layers,partcut,sfx,titles

KEYS=('names','power','powers','interval','mute','zoom','shake','curve','points','color')

def beat_grid(beats,fps,n):
    grid=np.unique(np.clip(np.rint(np.asarray(beats,float)*fps).astype(int),0,n-1))
    return np.r_[0,grid] if grid[0]>.20*fps else grid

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
                mode=o['mode'],beats=[float(b) for b in beats],marks=marks,audio='',shots=shots)

def clean(d):
    """Return a safe copy of saved data, or None when it cannot be used."""
    try:
        if d['version']!=1:return None
        fps=int(d['fps']);duration=int(d['duration'])
        marks=[int(k) for k in d['marks']];beats=[float(b) for b in d['beats']]
        if fps not in (24,30,60) or not 5<=duration<=90 or not beats or not np.isfinite(beats).all():return None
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
            if type(s.get('speed'))==int and 10<=s['speed']<=1000 and s['speed']!=100:shots[-1]['speed']=s['speed']
        if sum(s['slots'] for s in shots)!=len(marks)-1:return None
        text=titles.clean(d.get('titles'),marks[-1])
        return dict(version=1,fps=fps,duration=duration,loop=bool(d['loop']),closed=bool(d['closed']),mode=str(d['mode']),
                    beats=beats,marks=marks,audio=str(d['audio']),shots=shots,**layers.clean(d,marks[-1]),**{k:v for k,v in (('titles',text),('sounds',sfx.clean(d.get('sounds'),marks[-1])),('gauge',drive.clean(d.get('gauge')))) if v})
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

def replace(tl,i,path,index,info):
    s=tl['shots'][i];rate,count=info(path);c=cuts(tl);s.pop('spot',None)
    size=span_of((rate,count),c[i+1]-c[i],tl['fps'],s.get('speed',100))
    s.update(file=str(path),index=index,frames=size,start=(count-size)//2)

def slide(tl,i,start,info):
    s=tl['shots'][i];s['start']=max(0,min(info(s['file'])[1]-s['frames'],int(start)))
