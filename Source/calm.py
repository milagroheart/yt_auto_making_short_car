"""Calm cyber styles for the free composer: soft chords, slow drums and no hard drops. The track loops without a gap."""
import numpy as np
import tune as tuning
from cyber import RATE,Track,band,echo,env,hz,room,tone

# drums: soft = lazy beat, pulse = only a low heartbeat, four = gentle four on the floor. swing in beats.
# keys: sound of the chords and broken chords. rain: level of the rain in the background.
SOUND={
 '사이버 칠':dict(drums='soft',keys='piano',swing=.06,rain=0,order=(0,2,3,4,3,2,1,2),
   prog=[(41,(57,60,64,67,72)),(40,(55,59,62,67,71)),(38,(57,60,64,65,72)),(36,(55,59,62,64,71))]),
 '사이버 앰비언트':dict(drums='pulse',keys='bell',swing=0,rain=0,order=(0,2,4,3,1,3,2,4),
   prog=[(36,(55,59,62,64,71)),(45,(55,60,64,67,71)),(41,(57,60,64,67,72)),(43,(57,60,62,67,74))]),
 '사이버 드림':dict(drums='four',keys='bell',swing=0,rain=0,order=(0,1,2,3,4,3,2,1),
   prog=[(38,(57,61,64,66,73)),(47,(57,61,62,66,69)),(43,(57,59,62,66,74)),(45,(57,59,62,64,69))]),
 '사이버 레인':dict(drums='soft',keys='piano',swing=.09,rain=1,order=(4,2,3,1,2,0,1,2),
   prog=[(45,(55,60,64,67,71)),(38,(57,60,64,65,72)),(43,(57,59,62,64,71)),(36,(55,59,62,64,67))]),
 '사이버 선셋':dict(drums='four',keys='synth',swing=0,rain=0,order=(0,2,1,3,2,4,3,2),
   prog=[(41,(57,60,64,67,69)),(43,(55,59,62,64,67)),(45,(55,60,64,67,71)),(36,(55,59,62,64,67))])}
STYLES=tuple(SOUND)
# Other friendly chord orders for songs after the first: steps of the major scale.
ORDERS=[(0,5,3,4),(3,4,5,0),(0,2,3,3),(3,0,4,5),(5,3,0,4),(1,4,0,5),(3,2,1,0),(0,3,5,3)]
BREAKS=[(0,2,3,4,3,2,1,2),(0,1,2,3,4,3,2,1),(4,2,3,1,2,0,1,2),(0,2,4,3,1,3,2,4),(0,3,1,4,2,3,1,2)]
RHYTHMS=[[(0,6),(6,6)],[(2,4),(8,8)],[(0,3),(4,4),(10,6)],[(4,8)],[(0,10),(12,4)]]
SCALE=(0,2,4,5,7,9,11)

def write_song(dice):
    """New key, chords, note order and melody. Sevenths and ninths keep every chord soft."""
    key=int(dice.integers(-4,4));prog=[]
    for step in ORDERS[dice.integers(len(ORDERS))]:
        note=lambda k:60+key+SCALE[(step+k)%7]+12*((step+k)//7)
        bass=36+key+SCALE[step];chord=[]
        for k in (2,4,6,8,9 if step in (1,3,4) else 11):
            v=note(k)-12
            while v>75:v-=12
            while v<54:v+=12
            chord.append(v)
        # The seventh of the fifth step pulls hard, and the ninth of the third step clashes. Use calmer notes.
        if step==4:chord[2]=chord[2]-1 if (chord[2]-key)%12==5 else chord[2]
        if step==2:chord[3]=note(7)-12 if note(7)-12>=54 else note(7)
        prog.append((bass if bass<=47 else bass-12,tuple(sorted(set(chord)))))
    return prog,BREAKS[dice.integers(len(BREAKS))]

def melody(prog,dice):
    """One slow phrase over four bars. It uses chord notes and moves in small steps."""
    out=[];last=72
    for bar,(_,chord) in enumerate(prog):
        line=[]
        for at,size in RHYTHMS[dice.integers(len(RHYTHMS))] if bar!=3 else [(0,12)]:
            near=sorted({v+o for v in chord for o in (0,12) if 65<=v+o<=82},key=lambda v:abs(v-last))
            last=int(near[dice.integers(1,min(4,len(near)))]) if len(near)>1 else near[0];line.append((at,last,size))
        out.append(line)
    return out

def piano(note,size,bright):
    """Soft electric piano."""
    t=np.arange(size)/RATE;f=hz(note);edge=np.exp(-t*4.5)*.9*bright*min(1,(60/note)**2)
    x=np.sin(2*np.pi*f*t+edge*np.sin(2*np.pi*f*t))+.12*bright*np.sin(2*np.pi*4*f*t)*np.exp(-t*12)
    pan=1+.14*np.sin(2*np.pi*3.1*t);x=x*np.exp(-t*1.5);return (np.stack([x*pan,x*(2-pan)],1)*env(size,.006,.12)).astype(np.float32)

def bell(note,size,bright):
    """Round glass sound. Its overtones are in tune, so chords stay clean."""
    t=np.arange(size)/RATE;f=hz(note)
    x=np.sin(2*np.pi*f*t)*np.exp(-t*2.2)+.3*bright*np.sin(2*np.pi*2*f*t)*np.exp(-t*4)+.12*bright*np.sin(2*np.pi*3*f*t)*np.exp(-t*7)
    return (x[:,None]*env(size,.009,.15)).astype(np.float32)

def synth(note,size,bright):
    return tone(note,size,420,1500*bright,6,(-7.,7.),16)*env(size,.012,.12)*.9

def flute(note,size,bright):
    """Mellow lead with a little vibrato that comes in late."""
    t=np.arange(size)/RATE;f=hz(note);sway=.0035*np.minimum(1,t/.5)*np.sin(2*np.pi*4.6*t);p=2*np.pi*np.cumsum(f*(1+sway))/RATE
    x=np.sin(p)+.16*bright*np.sin(2*p)+.05*bright*np.sin(3*p);return (x[:,None]*env(size,.07,.22)).astype(np.float32)

def drums(rng):
    t=np.arange(int(.4*RATE))/RATE;noise=rng.normal(size=len(t)).astype(np.float32);start=np.minimum(1,t*700);tail=(.38-t).clip(0,.05)*20
    kick=np.sin(2*np.pi*(46*t+2.1*(1-np.exp(-30*t))))*np.exp(-t*9)
    snare=band(noise,700,5200)*np.exp(-t*22)*.55+.35*np.sin(2*np.pi*176*t)*np.exp(-t*26)
    hat=band(noise,6500,12500)*np.exp(-t*62);shaker=band(noise,4500,9500)*np.exp(-t*34)*np.minimum(1,t*60)
    return [(v*start*tail).astype(np.float32) for v in (kick,snare,hat,shaker)]

def compose(duration,beats,style,tune=None):
    tune=tuning.clean(tune);firm=tune['power']/50;sing=tune['melody']/50;bright=2**((tune['mood']-50)/60);wide=tune['space']/50
    s=SOUND[style];prog,order=s['prog'],s['order'];number=STYLES.index(style);dice=tuning.dice(tune,40+number)
    if dice is not None:prog,order=write_song(dice)
    line=melody(prog,dice if dice is not None else np.random.default_rng([61,number]))
    beat=duration/beats;n=round(duration*RATE);bars=beats//4;step=beat/4;rng=np.random.default_rng([2084,number]);voice=dict(piano=piano,bell=bell,synth=synth)[s['keys']]
    kick,snare,hat,shaker=drums(rng);low,pad,arp,lead,perc=[Track(n) for _ in range(5)];duck=np.ones(n,np.float32)
    # The drums breathe with the music: chords dip only a little on each kick.
    m=int(beat*RATE);dip=1-(.3 if s['drums']=='four' else .16)*np.exp(-np.arange(m)/RATE*7)*np.minimum(1,np.arange(m)/RATE*120)
    calm=max(1,round(bars*.2)) if bars>=5 else 0   # opening bars without drums
    enter=max(calm,round(bars*.35)) if bars>=5 else 0   # first bar with the melody
    for bar in range(bars):
        def at(i):return bar*4*beat+i*step+(s['swing']*beat if i%4==2 else s['swing']*.6*beat if i%2 else 0)
        root,chord=prog[bar%4];full=int(4*beat*RATE)
        # Chords swell slowly and overlap the next bar, so nothing starts suddenly.
        size=min(n,int(full*1.22));swell=env(size,beat*1.1,beat*1.3)
        for k,note in enumerate(chord):pad.add(at(0),tone(note,size,800*bright,1200*bright,.5,(-9.,0.,9.),12)*swell,.085,.3*(k/2-1)*.6)
        for i,length in ((0,7),(8,5),(14,2)) if s['drums']!='pulse' and bar>=calm else ((0,15),):
            k=int(length*step*RATE);t=np.arange(k)/RATE;f=hz(root)
            low.add(at(i),((np.sin(2*np.pi*f*t)+.22*np.sin(4*np.pi*f*t))[:,None]*env(k,.03,.14)).astype(np.float32),.19)
        if s['keys']=='piano':
            for i in (0,10) if bar%2 else (0,6):
                for k,note in enumerate(chord):arp.add(at(i)+k*.011,voice(note,min(n,int(1.9*beat*RATE)),bright),.085)
        # Broken chord. Some notes are left out, so there is room to breathe.
        for j,i in enumerate(range(0,16,2) if s['drums']!='four' else range(16)):
            if s['drums']=='four' and i%8 in (3,7) or s['drums']!='four' and (j+bar)%5==4 or s['drums']=='pulse' and j%2 and bar%2:continue
            note=chord[order[j%8]%len(chord)]+12;size=min(n,int(beat*(2.4 if s['drums']=='pulse' else 1.3)*RATE))
            arp.add(at(i),voice(note,size,bright),(.12 if s['keys']!='synth' else .10)*(.45+.55*sing)*(1 if i%4==0 else .72),.42*(-1)**j)
        if bar>=enter:
            for i,note,length in line[bar%4]:lead.add(at(i),flute(note,int(length*step*RATE*1.05),bright),.13*sing,.08*(-1)**bar)
        if bar<calm:continue
        beats_on=(0,) if s['drums']=='pulse' else (0,4,8,12) if s['drums']=='four' else (0,7,10) if bar%2 else (0,10)
        for i in beats_on:
            perc.add(at(i),kick,.26 if s['drums']=='pulse' else .4 if i%8==0 else .32);p=int(round(at(i)*RATE))%n;q=min(m,n-p)
            duck[p:p+q]=np.minimum(duck[p:p+q],dip[:q])
            if q<m:duck[:m-q]=np.minimum(duck[:m-q],dip[q:])
        if s['drums']!='pulse':
            for i in (4,12):perc.add(at(i),snare,.26 if s['drums']=='four' else .34)
            for i in range(0,16,2):perc.add(at(i),hat if i%4==2 else shaker,.2 if i%4==2 else .11,.22*(-1)**(i//2))
    air=np.zeros((n,2),np.float32)
    if s['rain']:
        # Steady rain with single drops. Made on a circle like the notes, so the loop has no click.
        soft=band(rng.normal(size=(n,2)).astype(np.float32),900,6500);air+=soft*.05;drops=Track(n);t=np.arange(int(.05*RATE))/RATE
        for _ in range(round(duration*9)):f=rng.uniform(1500,4200);drops.add(rng.uniform(0,duration),(np.sin(2*np.pi*f*t)*np.exp(-t*130)*np.minimum(1,t*2500)).astype(np.float32),rng.uniform(.008,.03),rng.uniform(-.8,.8))
        air+=drops.x
    air+=band(rng.normal(size=(n,2)).astype(np.float32),250,1800)*.006   # quiet city air
    notes=echo(arp.x,step*3,min(.5,.34*wide**.5))+echo(lead.x,step*3,min(.45,.3*wide**.5),3)
    space=room(arp.x*.8+lead.x+pad.x*.6+perc.x*.12,2.6,rng)
    mix=(pad.x+notes+low.x+space*.55*wide)*duck[:,None]+perc.x*(.35+.65*firm)+air
    # A little air on top, so it stays clear on phone speakers.
    f=np.fft.rfftfreq(n,1/RATE);mix=np.fft.irfft(np.fft.rfft(mix,axis=0)*((1+1.1/(1+(1800/np.maximum(f,1))**2))/(1+(34/np.maximum(f,1))**6)/(1+(f/12500)**4))[:,None],n,axis=0)
    mix=tuning.colour(mix-mix.mean(axis=0),tune);mix/=max(1e-6,float(np.sqrt((mix**2).mean())))
    return tuning.limit(mix*.17)
