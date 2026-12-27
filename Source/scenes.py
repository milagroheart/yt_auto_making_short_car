"""Where a car can be seen in a video. The small car model of carzoom.py looks at pictures spread over the whole video.
The results are kept on this PC, so every video is searched only once."""
import json,os,threading
import cv2 as cv
import numpy as np
import carzoom
from tracks import BASE

FILE=BASE/'.cache'/'scenes.json';KEEP=400   # videos remembered
SURE=.3   # score from which a picture counts as showing a car
_known=None;_lock=threading.RLock()

def places(info):
    """Frame numbers of the pictures that are looked at: about 1.5 per second, 16 to 40 in all."""
    rate,count=info;n=min(count,int(np.clip(round(count/rate*1.5),16,40)));return [int((k+.5)*count/n) for k in range(n)]

def key(path):
    q=os.stat(path);return f'{path}|{q.st_size}|{q.st_mtime_ns}'

def store():
    """Saved results. A damaged file only means that the videos are searched again."""
    global _known
    with _lock:
        if _known is None:
            try:_known={k:[float(q) for q in v] for k,v in json.loads(FILE.read_text('utf-8')).items()}
            except (OSError,ValueError,AttributeError,TypeError):_known={}
        return _known

def known(path,info):
    """Scores of this video from an earlier search, or None."""
    try:v=store().get(key(path))
    except OSError:return None
    return v if v and len(v)==len(places(info)) else None

def remember(path,scores):
    with _lock:
        d=store();k=key(path);d.pop(k,None);d[k]=[round(float(v),3) for v in scores]
        while len(d)>KEEP:d.pop(next(iter(d)))
        try:
            FILE.parent.mkdir(parents=True,exist_ok=True);part=FILE.with_suffix('.part');part.write_text(json.dumps(d,ensure_ascii=False),'utf-8');os.replace(part,FILE)
        except OSError:pass   # only costs a new search next time

def pictures(path,info,check=lambda:None):
    """Yield (number, picture) for every place that can be read."""
    cap=cv.VideoCapture(str(path))
    try:
        for n,k in enumerate(places(info)):
            check();cap.set(cv.CAP_PROP_POS_FRAMES,k);ok,f=cap.read()
            if ok:yield n,f
    finally:cap.release()

def search(path,info,check=lambda:None):
    """Scores 0 to 1 at places(info). None when the car model cannot be used."""
    old=known(path,info)
    if old:return old
    model=carzoom.session(check)
    if model is None:return None
    out=[0.]*len(places(info))
    for n,f in pictures(path,info,check):out[n]=round(carzoom.score(f,model),3)
    remember(path,out);return out

def starts(scores,info,span,most=60):
    """First frames of parts of this length that show the car well, in order. Empty when no car was found.
    A part counts when it is not much worse than the best one."""
    if not scores or max(scores)<SURE:return []
    room=info[1]-span;at=np.unique(np.linspace(0,max(0,room),min(most,max(1,room+1))).astype(int));x=places(info)
    # The car has to be there from beginning to end, so the weakest moment decides.
    v=np.array([np.interp(np.linspace(a,a+span-1,5),x,scores).min() for a in at]);best=v.max()
    if best<SURE*.6:return [int(at[v.argmax()])]
    return [int(a) for a,q in zip(at,v) if q>=max(SURE*.6,best*.6)]
