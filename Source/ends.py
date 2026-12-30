"""Make a finished timeline longer at the front or the back with another video, or cut time off it.
The whole video always lasts a whole number of seconds, SHORTEST to LONGEST of music.py. Cuts stay on the beat."""
import copy,uuid
from pathlib import Path
import numpy as np
import layers,timeline
from music import SHORTEST,LONGEST,RATE,decode,writeaudio

KEYS=('marks','beats','duration','audio')   # what changes here besides the clips, for undo

def track(tl,x):
    """Save changed music as a new file next to the old one, so that undo can go back."""
    path=Path(tl['audio']).parent/('track_'+uuid.uuid4().hex[:10]+'.wav');writeaudio(path,x);return str(path)

def join(a,b,k=round(.04*RATE)):
    """b follows a with a short crossfade. a must be k samples longer than its share."""
    f=np.linspace(0,1,k)[:,None];return np.concatenate([a[:-k],a[-k:]*(1-f)+b[:k]*f,b[k:]]).astype(np.float32)

def longer_song(x,source,n):
    """The original file when it is the same song and goes on after x, else None."""
    source,at,late=source if isinstance(source,tuple) else (source,0,0)   # (파일, 시작 위치 초, 노래 지연 초)
    if not source or not Path(source).is_file():return None
    try:y=decode(source,n//RATE+1,at);y=np.concatenate([np.zeros((round(late*RATE),2),y.dtype),y])
    except Exception:return None
    m=len(x)-RATE//2
    if len(y)<n or m<RATE:return None
    a,b=(v[RATE//10:m,0]-v[RATE//10:m,0].mean() for v in (x,y))
    return y[:n] if float((a*b).sum())>.95*float(np.sqrt((a*a).sum()*(b*b).sum())+1e-9) else None

def more_music(x,beats,add,front,source=None):
    """x with add seconds more of the same song, in time with its beat."""
    n=len(x);want=add*RATE;k=round(.04*RATE);beats=np.asarray(beats,float)
    if front:
        # The part before a later bar leads into the start, as if the song had been running already.
        ends=[(b-beats[0])*RATE for b in beats[::4] if (b-beats[0])*RATE>=want]
        e=int(ends[0]) if ends and ends[0]+k<=n else None
        part=x[e-want:e+k] if e is not None else np.resize(x[:n-n//50],(want+k,2))
        out=join(part,x);out[:240]*=np.linspace(0,1,240)[:,None];return out
    y=longer_song(x,source,n+want)
    if y is None:
        # Otherwise the last bars are played once more. The old ending fades, so the change comes just before it.
        cut=n-RATE//8;last=len(beats)-1;need=want+RATE//8
        starts=[int(cut-(beats[last]-beats[j])*RATE) for j in range(last-4,-1,-4)]
        s=next((s for s in starts if s-k>=0 and s+need<=n),None)
        tail=x[s-k:s+need] if s is not None else np.resize(x[:n-n//50],(need+k,2))
        y=join(x[:cut],tail)
    y=np.array(y[:n+want],np.float32);y[-4800:]*=np.linspace(1,0,min(4800,len(y)))[:,None];return y

def shift(tl,k,total):
    """Everything on the timeline besides the clips moves k frames later."""
    for r in tl.get('titles',()):r['a']+=k;r['b']+=k
    for r in tl.get('films',()):r['a']+=k
    for r in tl.get('sounds',()):r['at']+=k
    for r in tl.get('layers',()):r['on']=[[a+k,b+k] for a,b in ([[0,total]] if r['on'] is None else r['on'])]
    # The song moves too. One that starts over at every part keeps the place it starts from.
    for r in tl.get('layers',()):
        if r.get('start',0)>0 or not r['again']:r['start']=r.get('start',0)+k
    base=tl.get('base')
    if base and base['on'] is not None:base['on']=[[0,k]]+[[a+k,b+k] for a,b in base['on']]

def attach(tl,file,index,secs,front,info,play=True,source=None):
    """Put a video before the first or after the last clip. play=False leaves the new part without music."""
    fps=tl['fps'];old=tl['duration'];total=tl['marks'][-1];k=secs*fps
    if secs<1 or old+secs>LONGEST:raise ValueError(f'전체 길이는 {LONGEST}초까지입니다. 지금 {old}초입니다.')
    x=layers.load(tl['audio'],old,{});x=np.pad(x[:old*RATE],((0,max(0,old*RATE-len(x))),(0,0)))
    if front and not x[RATE//20:RATE//4].any():play=False   # 노래가 늦게 들어오는 영상은 앞에 붙인 부분도 조용하게 둡니다
    if play:x=more_music(x,tl['beats'],secs,front,source)
    else:
        quiet=np.zeros((secs*RATE,2),np.float32);x=np.concatenate([quiet,x] if front else [x,quiet])
    # Beats of the new part keep the pace of the song.
    gap=float(np.median(np.diff(tl['beats']))) if len(tl['beats'])>1 else .5;tol=.15*fps
    if front:
        new=[tl['beats'][0]+secs-gap*n for n in range(1,int((tl['beats'][0]+secs)/gap)+1)][::-1];beats=[b+secs for b in tl['beats']]
        inner=[m for m in (round(b*fps) for b in new) if tol<m<k-tol];marks=[0,*inner,k,*[m+k for m in tl['marks'][1:]]];beats=(new if play else [])+beats
    else:
        new=[b for b in (tl['beats'][-1]+gap*n for n in range(1,int((old+secs-tl['beats'][-1])/gap)+1)) if b<old+secs]
        inner=[m for m in (round(b*fps) for b in new) if total+tol<m<total+k-tol];marks=[*tl['marks'],*inner,total+k];beats=tl['beats']+([b for b in new if b>=old-gap/2] if play else [])
    size=timeline.span_of(info(file),k,fps)
    shot=dict(file=str(file),index=index,start=0,frames=size,slots=len(inner)+1,effects=None)
    audio=track(tl,x);tl.update(marks=marks,beats=beats,duration=old+secs,audio=audio)
    if front:shift(tl,k,total)
    tl['shots'].insert(0 if front else len(tl['shots']),shot)

def trim(tl,secs,front,info):
    """Cut seconds off the front or the back."""
    fps=tl['fps'];old=tl['duration'];new=old-secs
    if secs<1 or new<SHORTEST:raise ValueError(f'자른 뒤 {SHORTEST}초 이상 남아야 합니다. 지금 {old}초입니다.')
    lo=secs*fps if front else 0;hi=lo+new*fps;n=hi-lo;tol=.15*fps;x=layers.load(tl['audio'],old,{});x=np.pad(x[:old*RATE],((0,max(0,old*RATE-len(x))),(0,0)))
    x=x[lo*RATE//fps:hi*RATE//fps].copy();x[:240]*=np.linspace(0,1,240)[:,None];x[-4800:]*=np.linspace(1,0,4800)[:,None]
    keep=[m for m in tl['marks'] if lo+tol<m<hi-tol];marks=[0]+[m-lo for m in keep]+[n];edges=[lo,*keep,hi];shots=[];c=timeline.cuts(tl)
    for s,p,q in zip(tl['shots'],c,c[1:]):
        a=lo if p<=lo+tol else p;b=hi if q>=hi-tol else q
        if a>=b or q<=lo+tol or p>=hi-tol:continue
        s=copy.deepcopy(s);size=q-p;rows=s.get('ranges')
        # Effects on some frames stay on the same pictures.
        if rows and b<q:rows=timeline.split_ranges(rows,b-p,size)[0];size=b-p
        if rows and a>p:rows=timeline.split_ranges(rows,a-p,size)[1]
        if rows:s['ranges']=rows
        else:s.pop('ranges',None)
        s['start']+=round(s['frames']*max(0,a-p)/(q-p));s['frames']=max(1,round(s['frames']*(b-a)/(q-p)));s['slots']=edges.index(b)-edges.index(a);shots.append(s)
    beats=[b-lo/fps for b in tl['beats'] if lo/fps<=b<hi/fps] or [0.]
    def rows(key,fn):
        got=[r for r in map(fn,tl.get(key,())) if r]
        if got:tl[key]=got
        else:tl.pop(key,None)
    rows('titles',lambda r:dict(r,a=max(0,r['a']-lo),b=min(n,r['b']-lo)) if r['a']<hi and r['b']>lo else None)
    # A made scene cannot begin in its middle, so one that is cut at its front goes.
    rows('films',lambda r:dict(r,a=r['a']-lo) if lo<=r['a']<hi-fps//2 else None)
    rows('sounds',lambda r:dict(r,at=r['at']-lo) if lo<=r['at']<hi else None)
    for r in (*tl.get('layers',()),*([tl['base']] if tl.get('base') else [])):
        if r['on'] is not None:r['on']=layers.runs(layers.mask(r['on'],old*fps)[lo:hi])
    for r in tl.get('layers',()):
        at=r.get('start',0)
        if at>0 or not r['again']:r['start']=min(n-1,at-lo)
    audio=track(tl,x);tl.update(shots=shots,marks=marks,beats=beats,duration=new,audio=audio);timeline.refit(tl,info)
