"""Extra music on the timeline. Every music can be switched on and off for parts of the video.

Row: file, gain (0 to 200 %), on (list of [start, end] frames, None = everywhere),
fade (seconds to fade in and out at each "on" part, 0 = none),
again (start the song over at every "on" part), loop (repeat a short file),
start (frame where the song begins, below 0 = that much of its beginning is skipped).
The first music of the timeline keeps only gain, on and fade, because the cuts follow its beats.
"""
import subprocess as sp
from pathlib import Path
import numpy as np
import tune
from music import FF,HIDE,RATE,decode,fit_audio

MOST=6
FADES=(0,.5,1,2,3)
PLAIN=dict(gain=100,on=None,fade=0)

def new(path):return dict(file=str(path),gain=100,on=None,fade=0,again=True,loop=False,start=0)   # not repeated, so a short song can be put anywhere

def runs(mask):
    """True parts of a mask as [start, end] pairs, or None when all of it is on."""
    if mask.all():return None
    edge=np.flatnonzero(np.diff(np.r_[False,mask,False]));return [[int(a),int(b)] for a,b in edge.reshape(-1,2)]

def mask(on,total):
    m=np.full(total,on is None)
    for a,b in on or []:m[max(0,a):b]=True
    return m

def paint(on,a,b,value,total):
    """Switch frames a to b on or off."""
    m=mask(on,total);m[a:b]=value;return runs(m)

def clean_row(d,total):
    gain=d.get('gain');on=d.get('on')
    if on is not None:on=runs(mask([(int(a),int(b)) for a,b in on],total))
    return dict(gain=gain if type(gain)==int and 0<=gain<=200 else 100,on=on,fade=d.get('fade') if d.get('fade') in FADES else 0)

def begin(v,total):return min(v,total-1) if type(v)==int else 0

def clean(d,total):
    """Music part of saved timeline data. Untouched timelines get no extra keys."""
    out={}
    rows=[dict(file=r['file'],again=r.get('again') is not False,loop=r.get('loop') is not False,start=begin(r.get('start'),total),**clean_row(r,total))
          for r in d.get('layers') or [] if isinstance(r.get('file'),str) and r['file']][:MOST]
    if rows:out['layers']=rows
    base=clean_row(d.get('base') or {},total)
    if base!=PLAIN:out['base']=base
    return out

def carry(old,tl):
    """Keep added music when the scenes are arranged again. Parts keep their time in seconds."""
    if not old or not old.get('layers'):return
    k=tl['fps']/old['fps'];total=tl['marks'][-1]
    tl['layers']=[dict(r,start=begin(round(r.get('start',0)*k),total),on=r['on'] and runs(mask([(round(a*k),round(b*k)) for a,b in r['on']],total))) for r in old['layers']]

def signal(row,src,tl):
    """One music with its off parts silent. Short fades avoid clicks."""
    n=RATE*tl['duration'];fps=tl['fps'];total=tl['marks'][-1];first='file' not in row
    if first and len(src)<n:src=np.pad(src,((0,n-len(src)),(0,0)))
    lead=max(0,row.get('start',0))*RATE//fps   # silent until the song begins
    out=np.zeros((n,2),np.float32)
    for a,b in [[0,total]] if row['on'] is None else row['on']:
        s,e=max(lead,a*RATE//fps),b*RATE//fps;skip=0 if row.get('again') else s-lead;part=src[skip:skip+max(0,e-s)].copy()
        if not len(part):continue
        # The first music is already smooth at both ends of the video.
        if a or not first:k=min(240,len(part));part[:k]*=np.linspace(0,1,k)[:,None]
        if b<total or not first:k=min(1440,len(part));part[-k:]*=np.linspace(1,0,k)[:,None]
        k=min(int(row.get('fade',0)*RATE),len(part)//2)
        if k:part[:k]*=np.linspace(0,1,k)[:,None];part[-k:]*=np.linspace(1,0,k)[:,None]
        out[s:s+len(part)]=part
    return out

def load(path,duration,cache):
    if (path,duration) not in cache:
        if not Path(path).is_file():raise ValueError('음악 파일을 찾을 수 없습니다. '+Path(path).name)
        cache[path,duration]=decode(path,duration)
    return cache[path,duration]

def source(row,tl,cache):
    """Sound of an added song from the place where it begins, repeated when asked. It may be shorter than the video."""
    n=RATE*tl['duration'];skip=max(0,-row.get('start',0))*RATE//tl['fps'];path=row['file']
    if not skip:x=load(path,tl['duration'],cache)
    else:
        # Keep only the last few places per song, because each one takes about 20 MB a minute.
        key=(path,tl['duration'],(skip,bool(row.get('loop'))))
        if key not in cache:
            if not Path(path).is_file():raise ValueError('음악 파일을 찾을 수 없습니다. '+Path(path).name)
            x=decode(path,(skip+n)/RATE)
            if row.get('loop') and len(x)<skip+n:x=fit_audio(x,skip+n,False)
            for old in [q for q in list(cache) if q[0]==path and len(q)==3][:-2]:cache.pop(old,None)
            cache[key]=x[skip:].copy()
        return cache[key]
    return fit_audio(x,n,False) if row.get('loop') and len(x)<n else x

def overview(path):
    """Loudness of the whole song, 20 values a second. Used to show and limit its place on the timeline."""
    p=sp.run([FF,'-v','error','-nostdin','-i',str(path),'-vn','-ar','8000','-ac','1','-f','s16le','-'],capture_output=True,creationflags=HIDE)
    x=np.abs(np.frombuffer(p.stdout[:len(p.stdout)//2*2],'<i2').astype(np.float32));n=len(x)//400
    if n<10:raise ValueError('음악 길이를 읽지 못했습니다.')
    v=x[:n*400].reshape(n,400).max(1);return v/max(1,v.max())

def mix(tl,x,cache):
    """Add all music together. Without changes the first music is returned as it is."""
    base=tl.get('base');rows=tl.get('layers',[])
    if not base and not rows:return x
    if base:x=signal(base,x,tl)*(base['gain']/100)
    for r in rows:
        if r['gain']:x=x+signal(r,source(r,tl,cache),tl)*(r['gain']/100)
    # Several loud songs together would clip, so turn only the peaks down.
    return tune.limit(x,.98) if np.abs(x).max()>.98 else x
