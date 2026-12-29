"""Cyber styles for the free local composer. Everything wraps around, so the track loops without a gap."""
import numpy as np
import tune as tuning
from functools import lru_cache

RATE=48000
STYLES=('사이버펑크','사이버 트랜스')

def hz(note):return 440*2**((note-69)/12)

@lru_cache(400)
def tone(note,size,low,high,close,detune=(0.,),harmonics=48,shape='saw'):
    """Sawtooth or square note. Its filter opens at high and falls towards low (Hz)."""
    t=np.arange(size,dtype=np.float32)/RATE;f=hz(note)
    cut=low+(high-low)*np.exp(-t*close);out=np.zeros((size,2),np.float32)
    for j,cents in enumerate(detune):
        g=f*2**(cents/1200);side=0 if len(detune)<2 else (j/(len(detune)-1)*2-1)*.75;s=np.zeros(size,np.float32)
        for k in range(1,harmonics+1,2 if shape=='square' else 1):
            if k*g>15000:break
            s+=np.sin(2*np.pi*((k*g*t+j*k*.37)%1)).astype(np.float32)/k/(1+(k*g/cut)**4)
        out+=s[:,None]*np.float32([1-side,1+side])
    return out/len(detune)**.6

def env(size,attack,release):
    a=max(1,int(attack*RATE));r=max(1,int(release*RATE));i=np.arange(size)
    return np.minimum(1,np.minimum(i/a,(size-1-i)/r)).clip(0,1).astype(np.float32)[:,None]

def band(x,low,high):
    """Keep one frequency range."""
    f=np.fft.rfftfreq(len(x),1/RATE);gain=1/(1+(low/np.maximum(f,1))**6)/(1+(f/high)**6)
    return np.fft.irfft(np.fft.rfft(x,axis=0)*gain.reshape((-1,)+(1,)*(x.ndim-1)),len(x),axis=0).astype(np.float32)

class Track:
    def __init__(self,n):self.x=np.zeros((n,2),np.float32)
    def add(self,at,sound,gain=1.,pan=0.):
        if sound.ndim==1:sound=np.stack([sound,sound],1)
        n=len(self.x);pos=int(round(at*RATE))%n;s=sound[:n]*np.float32([gain*(1-pan),gain*(1+pan)]);k=min(len(s),n-pos)
        self.x[pos:pos+k]+=s[:k]
        if k<len(s):self.x[:len(s)-k]+=s[k:]

def echo(x,delay,feedback,times=4):
    """Repeats that jump between left and right."""
    d=int(delay*RATE);out=x.copy();y=x
    for _ in range(times):y=np.roll(y[:,::-1],d,axis=0)*feedback;out+=y
    return out

def room(x,seconds,rng):
    n=len(x);m=min(n,int(seconds*2*RATE));t=np.arange(m)/RATE
    ir=np.zeros((n,2),np.float32);ir[:m]=rng.normal(size=(m,2))*np.exp(-t*4.5/seconds)[:,None]
    wet=band(np.fft.irfft(np.fft.rfft(x,axis=0)*np.fft.rfft(ir,axis=0),n,axis=0),220,6500)
    return wet/max(1e-6,float(np.sqrt((ir**2).sum()/2)))

def drums(rng):
    t=np.arange(int(.5*RATE))/RATE;noise=rng.normal(size=len(t)).astype(np.float32)
    def d(rate):return np.exp(-t*rate)
    kick=np.tanh(2.4*np.sin(2*np.pi*(47*t+5.2*(1-np.exp(-38*t))))*d(8.5))*np.minimum(1,(.42-t).clip(0)*30)+.25*band(noise,2500,9000)*d(240)
    snare=.75*band(noise,900,9000)*d(17)+.5*np.sin(2*np.pi*(185*t+1.1*(1-np.exp(-40*t))))*d(24)
    clap=band(noise,900,5200)*sum(np.where(t>=a,np.exp(-(t-a)*r),0) for a,r in ((0,190),(.011,190),(.023,24)))
    hat=band(noise,7500,16000)*d(70);ride=band(noise,6500,15000)*d(13)
    metal=sum(np.sin(2*np.pi*f*t) for f in (523,811,1246,1873,2711))*d(32)*.2
    start=np.minimum(1,t*1500)
    return [(v*start).astype(np.float32) for v in (kick,snare,clap,hat,ride,metal)]

def layout(bars):
    """One entry per bar: (part, last bar before the drop). Part 0 builds up and part 1 is the drop."""
    count=max(1,round(bars/9));edges=np.rint(np.linspace(0,bars,count+1)).astype(int);out=[]
    for a,b in zip(edges,edges[1:]):
        size=b-a;first=max(1,round(size*.38)) if size>=4 else 0
        out+=[(int(k>=first),k==first-1 and size>=4) for k in range(size)]
    return out

# Minor-key chords as (bass note, notes above). Song numbers above 1 choose from these.
CHORDS=dict(i=(41,(65,68,72)),VI=(37,(65,68,73)),VII=(39,(63,67,70)),III=(44,(63,68,72)),iv=(46,(65,70,73)),V=(40,(64,67,72)))
SEQUENCES=['i i VI V','i VI III VII','i VII VI VII','i iv VI V','i III VII iv','i VI iv V']
RIFFS=[[(0,0,3),(3,0,2),(6,12,1),(7,0,2),(10,3,2),(12,0,1),(13,-2,1),(14,1,2)],[(0,0,4),(4,0,2),(6,3,2),(8,0,3),(11,0,1),(12,-2,2),(14,0,2)],
       [(0,0,2),(3,0,3),(6,0,2),(8,12,1),(10,0,2),(12,3,2),(14,1,2)],[(0,0,6),(6,0,2),(8,0,3),(11,3,3),(14,-2,2)]]
RHYTHMS=[[(0,6),(6,2),(8,6),(14,2)],[(0,3),(3,3),(6,6),(12,4)],[(0,4),(4,4),(8,8)],[(2,4),(6,4),(10,6)],[(0,8),(8,4),(12,4)]]
ORDERS=[(0,1,2,1,0,2,1,2),(0,2,1,2,0,1,2,1),(0,1,2,0,1,2,0,2),(2,1,0,1,2,0,1,0)]

def write_song(dice,fast,bars):
    """Chords, bass rhythm, arpeggio order and one melody phrase that repeats with small changes."""
    names=SEQUENCES[dice.integers(len(SEQUENCES))].split();shift=int(dice.integers(-3,4))
    prog=[(CHORDS[k][0]+shift,tuple(v+shift for v in CHORDS[k][1])+((CHORDS[k][1][0]+12+shift,) if fast else ())) for k in names]
    beats=[RHYTHMS[k] for k in dice.integers(len(RHYTHMS),size=2)];tune=[];last=72+shift
    for bar in range(4):
        line=[]
        for at,size in beats[bar%2]:
            near=sorted((v+o for v in prog[bar][1][:3] for o in (0,12)),key=lambda v:abs(v-last))
            last=int(near[min(len(near)-1,int(dice.integers(0,4)))]);line.append((at,last,size))
        tune.append(line)
    return prog,RIFFS[dice.integers(len(RIFFS))],ORDERS[dice.integers(len(ORDERS))],tune

def compose(duration,beats,style,tune=None):
    tune=tuning.clean(tune);rough=tune['power']/50;sing=tune['melody']/50;bright=2**((tune['mood']-50)/50);wide_=tune['space']/50
    beat=duration/beats;n=round(duration*RATE);bars=beats//4;step=beat/4;six=int(step*RATE)
    rng=np.random.default_rng(2077);parts=layout(bars);fast=style==STYLES[1]
    kick,snare,clap,hat,ride,metal=drums(rng)
    low,mid,arp,pad,lead,perc,fx=[Track(n) for _ in range(7)];duck=np.ones(n,np.float32)
    pump=1-(.82 if fast else .7)*np.exp(-np.arange(int(beat*RATE))/RATE*(9 if fast else 11)).astype(np.float32)
    # Bass note and chord for each bar.
    prog=[(41,(65,68,72,75)),(37,(65,68,73,77)),(44,(63,68,72,75)),(39,(63,67,70,75))] if fast else [(41,(65,68,72)),(41,(65,68,72)),(37,(65,68,73)),(40,(64,67,72))]
    riff=RIFFS[0];order=(0,2,1,3,2,0,3,1) if fast else ORDERS[0]
    melody=[((0,72,6),(6,77,2),(8,80,6),(14,79,2)),((0,77,3),(3,75,3),(6,72,4),(12,68,4))]
    dice=tuning.dice(tune,7)
    if dice is not None:prog,riff,order,melody=write_song(dice,fast,bars)
    def hit(pos):
        perc.add(pos,kick,.95);k=int(round(pos*RATE))%n;m=min(len(pump),n-k);duck[k:k+m]=np.minimum(duck[k:k+m],pump[:m])
        if m<len(pump):duck[:len(pump)-m]=np.minimum(duck[:len(pump)-m],pump[m:])
    for bar,(drop,build) in enumerate(parts):
        def at(i):return bar*4*beat+i*step
        root,chord=prog[bar%4];deep=root-12 if root>=40 else root;rise=sum(1 for p in parts[:bar] if not p[0]) if not drop else 9
        for i in ((0,4,8,12) if fast else (0,8) if not drop else (0,6,8)):
            if not (build and i>=8):hit(at(i))
        for i in (4,12):
            if not build:perc.add(at(i),clap if fast else snare,.62);perc.add(at(i),clap,.25)
        if build:
            for i in (0,4,8,10,12,13,14,15):perc.add(at(i),snare,.2+.022*i)
            size=int(4*beat*RATE);u=np.linspace(0,1,size,dtype=np.float32);w=rng.normal(size=(size,2)).astype(np.float32)
            sweep=np.sin(2*np.pi*np.cumsum(180*2**(u*3.4))/RATE).astype(np.float32)
            fx.add(at(0),band(w,1200,11000)*(u**2.2)[:,None]*.3+(sweep*u**2*.12)[:,None])
        for i in range(16):
            if fast:
                perc.add(at(i),hat,.22 if i%4 else .10,.25*(-1)**i)
                if i%4==2 and not build:perc.add(at(i),ride,.42)
            else:
                perc.add(at(i),hat,(.36 if i%4==2 else .2)*(1 if drop or i%2==0 else 0),.3*(-1)**i)
                if i in (3,11,14) and drop:perc.add(at(i),metal,.18*rough,.45*(-1)**i)
        # Bass
        if fast:
            for i in range(16):
                if i%4==0 or build and i>=8:continue
                g=tone(deep+12*(i%4==3),six,140,900 if drop else 420,22);low.add(at(i),g*env(six,.002,.012),.62)
        elif drop:
            for i,up,size in riff:
                k=int(size*six*.94);t=np.arange(k)/RATE;f=hz(deep+up)
                bend=1+.35*np.exp(-t*60);phase=np.cumsum(f*bend)/RATE
                # Gentle movement in the tone. Only high strength adds the rough edge.
                wob=(.5+.8*np.abs(np.sin(np.pi*t/(step*1.5)+i)))*rough
                growl=np.sin(2*np.pi*2*phase+wob*np.sin(2*np.pi*2*phase)+.12*rough*np.sin(2*np.pi*3.01*phase))
                drive=.5+.5*rough**2;growl=np.tanh(drive*growl)/np.tanh(drive)
                mid.add(at(i),growl.astype(np.float32)[:,None]*env(k,.008,.03),.30);low.add(at(i),np.sin(2*np.pi*phase).astype(np.float32)[:,None]*env(k,.004,.02),.6)
        else:
            for i in range(0,8 if build else 16,2):low.add(at(i),tone(deep,int(six*1.8),110,320+120*rise,14)*env(int(six*1.8),.003,.03),.62)
        # Arpeggio
        span=len(chord)
        for i in range(16):
            if not fast and i in (5,13):continue
            note=chord[order[i%8]%span]+(12 if i%8 in (3,6) else 0);size=int(six*1.5)
            open_=(2600+((1900 if fast else 900) if drop else 500*min(4,rise+1)))*bright
            arp.add(at(i),tone(note,size,300,open_,26,(-6.,6.),24,'saw' if fast else 'square')*env(size,.002,.03),(.2 if drop else .25)*(.5+.5*sing),.35*(-1)**(i//2))
        # Chords
        size=int(4*beat*RATE)
        for note in chord:
            pad.add(at(0),tone(note-12,size,700 if drop else 480,900,1,(-11.,0.,11.),18)*env(size,.08,.12),.11 if fast else .14)
        if fast and drop:
            for i in ((0,3,6,8,11,14) if dice is None else [v[0] for v in riff]):
                k=int(six*2.1)
                for note in chord:lead.add(at(i),tone(note,k,900,6800*bright,7,(-14.,-6.,0.,6.,14.),30)*env(k,.004,.05),.25*(.4+.6*sing))
            if dice is not None:
                for i,note,size in melody[bar%len(melody)]:
                    k=int(size*six);lead.add(at(i),tone(note+12,k,1200,4600*bright,5,(-8.,8.),20)*env(k,.006,.06),.24*sing)
        if not fast and drop:
            for i,note,size in melody[bar%len(melody)]:
                k=int(size*six);lead.add(at(i),tone(note,k,1000,3200*bright,5,(-8.,8.),24)*env(k,.012,.07),.26*sing)
        if drop and (not bar or not parts[bar-1][0]):
            t=np.arange(int(1.8*RATE))/RATE;boom=np.sin(2*np.pi*(34*t+6*(1-np.exp(-9*t))))*np.exp(-2.6*t)
            crash=band(rng.normal(size=(len(t),2)),3500,14000)*np.exp(-2.8*t)[:,None]
            fx.add(at(0),boom.astype(np.float32),.5);fx.add(at(0),crash.astype(np.float32),.2)
    # The last eighth of the third beat stutters, like a skipping data stream.
    if not fast:
        k=max(1,six//2)
        for bar,(drop,build) in enumerate(parts):
            if drop and bar%4==3:
                a=int((bar*4+3)*beat*RATE);piece=arp.x[a:a+k].copy()
                for j in range(8):
                    b=a+j*k
                    if b+k<=n:arp.x[b:b+k]=piece*env(k,.001,.002)*1.3
    wide=echo(arp.x,step*3,min(.6,.42*wide_**.5))+echo(lead.x,step*3,min(.5,.3*wide_**.5),3)
    space=room(arp.x*.6+lead.x*.8+pad.x*.5+fx.x*.4,1.5,rng)
    music=low.x*1.05+mid.x+wide+pad.x+space*.5*wide_
    mix=music*duck[:,None]+perc.x*(.7+.3*rough)+fx.x+room(perc.x*.12,.7,rng)*.5
    # A little more air on top, and a quieter build-up so the drop lands.
    f=np.fft.rfftfreq(n,1/RATE);mix=np.fft.irfft(np.fft.rfft(mix,axis=0)*((1+1.5/(1+(3200/np.maximum(f,1))**2))/(1+(28/np.maximum(f,1))**6))[:,None],n,axis=0)
    level=np.repeat([1. if p[0] else .84 for p in parts],2);size=n/len(parts)
    edge=np.ravel([(k*size,(k+1)*size-400) for k in range(len(parts))]);mix*=np.interp(np.arange(n),edge,level)[:,None]
    mix=tuning.colour(mix-mix.mean(axis=0),tune);mix/=max(1e-6,float(np.sqrt((mix**2).mean())))
    return tuning.limit(mix*.25)
