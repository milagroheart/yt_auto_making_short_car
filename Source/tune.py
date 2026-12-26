"""Simple controls for the free composer. 50 is the genre's own sound, and song 1 is its original tune."""
import numpy as np

LABELS=[('mood','분위기','어둡게','밝게'),('power','세기','부드럽게','강하게'),('melody','멜로디','적게','많이'),
        ('low','저음','가볍게','묵직하게'),('space','울림','가깝게','넓게')]
DEFAULT=dict({k:50 for k,*_ in LABELS},song=1)
RATE=48000

def clean(d):
    d=d if isinstance(d,dict) else {}
    out={k:d[k] if type(d.get(k))==int and 5<=d[k]<=100 else 50 for k,*_ in LABELS}
    out['song']=d['song'] if type(d.get('song'))==int and 1<=d['song']<=999 else 1
    return out

def clean_all(d,styles):
    """Settings of each genre. Untouched genres are left out."""
    rows={k:clean(d[k]) for k in styles if isinstance(d,dict) and k in d}
    return {k:v for k,v in rows.items() if v!=DEFAULT}

def dice(tune,salt):
    """Random choices for this song number, or None for the original tune."""
    return np.random.default_rng([tune['song'],salt]) if tune['song']>1 else None

def limit(x,top=.9):
    """Turn loud moments down smoothly instead of cutting their peaks, which would sound harsh."""
    size=96;n=len(x);count=-(-n//size);level=np.zeros(count*size,np.float32);level[:n]=np.abs(x).max(axis=1)
    peak=level.reshape(count,size).max(axis=1);near=np.max([np.roll(peak,k) for k in range(-7,8)],axis=0)
    gain=np.minimum(1,top/np.maximum(near,1e-6));w=np.hanning(15)[1:-1];w/=w.sum()
    pad=np.r_[gain[-6:],gain,gain[:6]];gain=np.convolve(pad,w,'valid')
    at=(np.arange(count)+.5)*size;return (x*np.interp(np.arange(n),at,gain,period=count*size)[:,None]).clip(-top,top).astype(np.float32)

def colour(x,tune):
    """More or less bass below 150 Hz and brightness above 2.5 kHz."""
    low=(tune['low']-50)*.16;high=(tune['mood']-50)*.18
    f=np.maximum(1,np.fft.rfftfreq(len(x),1/RATE))
    gain=1+(10**(low/20)-1)/(1+(f/150)**2)+(10**(high/20)-1)/(1+(2500/f)**2)
    return np.fft.irfft(np.fft.rfft(x,axis=0)*gain[:,None],len(x),axis=0)

def finish(x,tune):
    """Last step for the simple genres. The defaults leave the sound exactly as it was."""
    if all(tune[k]==50 for k in ('low','mood','space')):return x
    before=float(np.sqrt((x**2).mean()));s=(tune['space']-50)/50
    if s<0:
        mid=x.mean(axis=1,keepdims=True);x=mid+(x-mid)*(1+s)
    elif s>0:
        import cyber
        x=x+cyber.room(x,1.6,np.random.default_rng(5))*.55*s
    x=colour(x,tune);x*=before/max(1e-6,float(np.sqrt((x**2).mean())))
    return limit(x,.91)
