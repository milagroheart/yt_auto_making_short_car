"""Vocal chop styles for the free composer: a sung syllable repeats as the hook over a car-edit beat.

No recording is used. The voice is computed from vocal cord harmonics shaped by mouth resonances (formants),
so the result needs no credit. It sounds like a processed, chopped voice, not like a real singer with lyrics.
The track loops without a gap, like the other styles.
"""
from functools import lru_cache
import numpy as np
import tune as tuning
from cyber import RATE,Track,band,drums,echo,env,hz,room,tone

# Hook: place:semitones above the key:length:syllable, in sixteenths. "|" starts a new bar. Two bars repeat.
# who: f = female, m = male, d = both take turns. key: bass note of the key. chords: steps from the key, one per bar.
SONGS={
 '슬랩 하우스 (여성)':dict(who='f',beat='slap',key=41,chords=(0,-4,3,-2),hook='0:7:2:na 2:7:2:na 4:7:2:na 6:10:3:hey 10:7:2:na 12:5:2:na 14:3:2:na | 0:7:2:na 2:7:2:na 4:7:2:na 6:3:4:oh 12:0:4:oh'),
 '슬랩 하우스 (남성)':dict(who='m',beat='slap',key=43,chords=(0,0,-4,-2),hook='0:0:3:oh 3:0:3:oh 6:3:4:woh 12:0:2:oh 14:-2:2:oh | 0:0:3:oh 3:0:3:oh 6:5:4:woh 12:3:4:hey'),
 '보컬 하우스 (여성)':dict(who='f',beat='house',key=45,chords=(0,-4,3,-2),hook='0:12:3:ah 3:12:3:ah 6:10:2:ah 8:7:4:oh 14:10:2:ah | 0:12:3:ah 3:12:3:ah 6:7:2:ah 8:3:6:oh'),
 '보컬 하우스 (남성)':dict(who='m',beat='house',key=40,chords=(0,3,-2,-4),hook='0:7:2:da 2:7:2:da 6:7:2:da 8:10:4:yeah 14:7:2:da | 0:7:2:da 2:7:2:da 6:5:2:da 8:3:6:yeah'),
 '보컬 퐁크 (여성)':dict(who='f',beat='phonk',key=42,chords=(0,0,-2,-4),hook='0:0:2:ah 3:0:2:ah 6:3:2:ah 8:0:2:ah 11:0:2:ah 14:-2:2:ah | 0:0:2:ah 3:0:2:ah 6:7:2:eh 8:5:3:eh 12:3:4:ah'),
 '보컬 퐁크 (남성)':dict(who='m',beat='phonk',key=41,chords=(0,0,-4,-5),hook='0:0:2:hey 4:0:2:hey 6:0:2:oh 8:3:2:hey 12:0:2:oh 14:-2:2:oh | 0:0:2:hey 4:0:2:hey 6:0:2:oh 8:5:3:hey 12:3:3:oh'),
 '퓨처 베이스 (여성)':dict(who='f',beat='future',key=41,chords=(-4,-2,0,3),hook='0:7:3:ooh 3:10:3:yah 6:12:4:ah 10:10:2:yah 12:7:4:ooh | 0:7:3:ooh 3:10:3:yah 6:15:4:ah 10:12:2:yah 12:10:4:ah'),
 '딥 하우스 (남성)':dict(who='m',beat='deep',key=45,chords=(0,5,-4,-2),hook='0:3:4:ooh 6:3:4:ooh 12:0:4:oh | 0:3:4:ooh 6:5:4:ooh 12:7:4:oh'),
 '트랩 보컬 (여성)':dict(who='f',beat='trap',key=43,chords=(0,-4,0,-2),hook='0:7:4:eh 4:7:2:eh 6:3:4:oh 12:0:2:na 14:3:2:na | 0:7:4:eh 4:7:2:eh 6:10:4:ah 12:7:4:oh'),
 '트랩 보컬 (남성)':dict(who='m',beat='trap',key=38,chords=(0,0,-4,-2),hook='0:0:4:oh 6:0:2:oh 8:7:6:woh 14:5:2:oh | 0:0:4:oh 6:0:2:oh 8:3:6:woh'),
 '하이퍼 테크노 (여성)':dict(who='f',beat='techno',key=45,chords=(0,0,-4,-2),hook='0:0:2:da 2:0:2:da 4:3:2:da 6:0:2:da 8:7:2:da 10:0:2:da 12:5:2:da 14:3:2:da | 0:0:2:da 2:0:2:da 4:3:2:da 6:0:2:da 8:10:4:hey 12:7:4:hey'),
 '남녀 주고받기 하우스':dict(who='d',beat='house',key=43,chords=(0,-4,3,-2),hook='0:7:2:hey 4:7:2:hey 6:10:2:oh 8:7:6:oh | 0:0:2:hey 4:0:2:hey 6:3:2:oh 8:0:6:oh'),
 # Phonk remix styles. chop: every syllable is cut into slices this long and retriggered. bell: cowbell melody, place:semitones.
 '브라질리언 퐁크 (여성)':dict(who='f',beat='baile',key=41,chords=(0,0,0,-2),chop=1,bell='',hook='0:0:3:ah 3:0:3:ah 6:3:4:eh 10:0:2:ah 12:0:4:hey | 0:0:3:ah 3:0:3:ah 6:7:4:eh 10:5:2:ah 12:3:4:hey'),
 '브라질리언 퐁크 (남성)':dict(who='m',beat='baile',key=43,chords=(0,0,-2,0),chop=1,bell='',hook='0:0:3:da 3:0:3:da 6:0:4:hey 10:3:2:da 12:0:4:oh | 0:0:3:da 3:0:3:da 6:5:4:hey 10:3:2:da 12:-2:4:oh'),
 '브라질리언 퐁크 (남녀)':dict(who='d',beat='baile',key=40,chords=(0,0,-4,-2),chop=1,bell='0:0 3:0 6:3 10:0 12:-2',hook='0:7:3:na 3:7:3:na 6:10:4:oh 10:7:6:hey | 0:0:3:hey 3:0:3:hey 6:3:4:oh 10:0:6:oh'),
 '드리프트 퐁크 (여성)':dict(who='f',beat='drift',key=42,chords=(0,0,-4,-2),chop=2,bell='0:0 2:0 3:3 6:0 8:7 10:5 11:3 14:-2',hook='0:7:4:ah 4:7:4:ah 8:10:4:ooh 12:7:4:ah | 0:7:4:ah 4:7:4:ah 8:5:4:ooh 12:3:4:ah'),
 '드리프트 퐁크 (남성)':dict(who='m',beat='drift',key=41,chords=(0,0,-2,-4),chop=2,bell='0:0 3:0 4:3 6:5 8:3 11:0 12:-2 14:0',hook='0:0:4:woh 4:0:4:oh 8:3:4:woh 12:0:4:oh | 0:0:4:woh 4:0:4:oh 8:5:4:woh 12:3:4:hey'),
 '드리프트 퐁크 (남녀)':dict(who='d',beat='drift',key=43,chords=(0,-4,0,-2),chop=2,bell='0:7 2:7 3:5 6:3 8:0 10:3 12:5 14:3',hook='0:7:4:eh 4:7:4:eh 8:10:4:ah 12:7:4:ah | 0:0:4:hey 4:0:4:hey 8:3:4:oh 12:0:4:oh')}
STYLES=tuple(SONGS)
# Sixteenths of kick, clap, hats and bass notes, then bass length and how far the music dips on each kick.
BEATS=dict(baile=((0,8,11),(3,6,12,14),range(0,16,2),(0,3,6,10,12),2.4,.6),drift=((0,3,8,11),(4,12),range(16),(0,3,6,8,11,14),2.3,.65),
 slap=((0,4,8,12),(4,12),(2,6,10,14),(2,3,6,7,10,11,14),1.6,.75),house=((0,4,8,12),(4,12),(2,6,10,14),(2,5,6,10,13,14),1.5,.7),
 deep=((0,4,8,12),(4,12),(2,6,10,14),(0,3,6,10,13),2.4,.5),phonk=((0,3,8,11),(4,12),range(0,16,2),(0,3,6,8,11,14),2.2,.6),
 future=((0,6,10),(8,),(0,2,4,6,8,10,12,13,14,15),(0,6,10),4,.6),trap=((0,6,10),(8,),(0,2,4,6,7,8,10,12,13,14,15),(0,6,10),4,.4),
 techno=((0,4,8,12),(4,12),(2,6,10,14),(1,2,3,5,6,7,9,10,11,13,14,15),.9,.8))
# Mouth resonances in Hz for a female and a male voice.
VOWELS=dict(a=((860,1250,2810,4100),(730,1090,2440,3400)),e=((620,2250,2950,4150),(530,1840,2480,3450)),i=((330,2700,3300,4300),(280,2250,3000,3600)),
 o=((560,900,2710,4000),(500,850,2410,3300)),u=((390,900,2670,3950),(320,850,2240,3250)),n=((280,1500,2500,3800),(250,1350,2200,3200)),d=((300,1850,2850,4100),(260,1650,2550,3400)))
# Syllable: (starting sound, first mouth shape, last mouth shape, seconds to move between them)
SYLLABLES=dict(ah=('','a','a',.05),oh=('','o','u',.45),eh=('','e','e',.05),ooh=('','u','u',.05),hey=('h','e','i',.22),yeah=('','i','a',.13),yah=('','i','a',.08),
 na=('n','n','a',.035),da=('d','d','a',.04),woh=('','u','o',.12))
SCALE=(-2,0,3,5,7,10,12)   # minor pentatonic: fits every chord used here
WORDS=[('na','oh'),('oh','hey'),('ah','oh'),('da','yeah'),('eh','ah'),('hey','woh'),('ooh','ah')]
ORDERS=[(0,-4,3,-2),(0,0,-4,-2),(0,3,-2,-4),(-4,-2,0,3),(0,5,-4,-2),(0,-2,-4,-2)]
PLACES=[((0,2),(2,2),(4,2),(6,4),(12,2),(14,2)),((0,3),(3,3),(6,2),(8,4),(14,2)),((0,2),(4,2),(6,2),(8,6)),((0,3),(3,3),(6,4),(12,4)),((0,2),(3,2),(6,2),(8,2),(11,2),(14,2))]

def read(text):
    """Hook text to bars of (place, semitones, length, syllable)."""
    return [[(int(a),int(b),int(c),d) for a,b,c,d in (w.split(':') for w in bar.split())] for bar in text.split('|')]

def write_song(dice):
    """New hook: one short phrase, repeated with another ending. Repetition is the point of this style."""
    first,last=WORDS[dice.integers(len(WORDS))];places=PLACES[dice.integers(len(PLACES))];home=int(dice.integers(1,5));bars=[]
    steps=[home if dice.random()<.55 else int(np.clip(home+dice.integers(-1,3),0,6)) for _ in places]
    for ending in (int(dice.integers(3,7)),int(dice.integers(1,4))):
        bars.append([(at,SCALE[steps[k] if k<len(places)-2 else ending-(k==len(places)-1)],size,first if size<4 and k<len(places)-1 else last) for k,(at,size) in enumerate(places)])
    return bars,ORDERS[dice.integers(len(ORDERS))]

@lru_cache(256)
def sing(who,note,size,syllable,seed=0):
    """One sung syllable. who: 0 = female, 1 = male."""
    start,first,last,move=SYLLABLES[syllable];rng=np.random.default_rng([seed,note,who]);t=np.arange(size)/RATE
    # Pitch slides in from below, drifts a little and gets a vibrato on long notes.
    cents=-130*np.exp(-t*32)+24*np.clip((t-.22)/.3,0,1)*np.sin(2*np.pi*5.4*t)+np.interp(t,np.arange(0,t[-1]+.2,.09),rng.normal(0,7,len(np.arange(0,t[-1]+.2,.09))))
    f=hz(note)*2**(cents/1200);phase=np.cumsum(f)/RATE
    # Mouth shape at 200 points a second.
    c=np.arange(0,size+240,240);ct=c/RATE;hold=.045 if start=='n' else 0
    mix=np.clip((ct-hold)/move,0,1);mix=mix*mix*(3-2*mix)
    res=np.array(VOWELS[first][who])[:,None]*(1-mix)+np.array(VOWELS[last][who])[:,None]*mix
    base=np.interp(c,np.arange(size),f);res[0]=np.maximum(res[0],base*1.03)   # singers raise the first resonance to the note
    wide=np.array((85,105,150,230))[:,None]
    def mouth(freq):
        gain=np.ones_like(freq)
        for r,w in zip(res,wide):gain=gain*r*r/np.sqrt((r*r-freq*freq)**2+(freq*w)**2)
        return gain*(1+(freq/3200)**2)**.9   # makes up for the higher resonances that are left out
    x=np.zeros(size)
    for k in range(1,min(90,int(10500/hz(note)))+1):
        x+=np.interp(np.arange(size),c,mouth(k*base)/k**1.15)*np.sin(2*np.pi*k*phase)
    # Breath, louder at the start of "h".
    noise=rng.normal(size=size);spec=np.fft.rfft(noise);nf=np.fft.rfftfreq(size,1/RATE);shape=np.ones(len(nf))
    for r,w in zip(res.mean(axis=1),(180,220,300,400)):shape=shape+3*np.exp(-((nf-r)/w)**2)
    noise=np.fft.irfft(spec*shape/(1+(500/np.maximum(nf,1))**4)/(1+(nf/8500)**6),size);noise/=max(1e-9,noise.std())
    x/=max(1e-9,np.sqrt((x**2).mean()));loud=np.minimum(1,t/.012);air=.045*loud
    if start=='h':loud=np.clip((t-.035)/.04,0,1);air=.05+.4*np.exp(-((t-.03)/.022)**2)
    if start=='n':loud=np.minimum(1,t/.012)*(.4+.6*np.clip((t-.04)/.02,0,1))
    if start=='d':loud=np.clip((t-.012)/.01,0,1);air=air+.6*np.exp(-t*190)*np.minimum(1,t*3000)
    x=(x*loud+noise*air)*env(size,.003,min(.07,size/RATE*.3))[:,0];return x.astype(np.float32)

def voice(who,note,size,syllable):
    """The same syllable three times, slightly apart in time and tone, for a wide produced sound."""
    x=np.repeat(sing(who,note,size,syllable)[:,None],2,axis=1);d=int(.013*RATE)
    for side,seed in ((0,1),(1,2)):
        y=sing(who,note,size,syllable,seed);x[d*(1+side):,side]+=.45*y[:size-d*(1+side)]
    return np.tanh(x*.42)

@lru_cache(64)
def cowbell(note,size):
    """Tuned cowbell of phonk: two hard square tones that die away quickly."""
    q=np.arange(size)/RATE;x=sum(np.tanh(3*np.sin(2*np.pi*hz(note)*r*q))*g for r,g in ((1,.6),(1.504,.4)))
    return (x*np.exp(-q*11))[:,None].astype(np.float32)*env(size,.002,.03)

def compose(duration,beats,style,tune=None):
    tune=tuning.clean(tune);rough=tune['power']/50;much=tune['melody']/50;bright=2**((tune['mood']-50)/50);wide=tune['space']/50
    beat=duration/beats;n=round(duration*RATE);bars=beats//4;step=beat/4;six=int(step*RATE);s=SONGS[style];number=STYLES.index(style)
    hook,order,key=read(s['hook']),s['chords'],s['key'];dice=tuning.dice(tune,80+number)
    if dice is not None:hook,order=write_song(dice);key+=int(dice.integers(-2,3))
    bells=[tuple(map(int,w.split(':'))) for w in s.get('bell','').split()];chop=s.get('chop',0)
    if dice is not None and bells:bells=[(i,SCALE[dice.integers(0,6)]) for i,_ in bells]
    rng=np.random.default_rng([3131,number]);kick,snare,clap,hat,ride,metal=drums(rng);kind=s['beat'];kicks,claps,hats,bass,length,dip=BEATS[kind]
    low,vox,pad,stab,perc,fx=[Track(n) for _ in range(6)];duck=np.ones(n,np.float32);m0=int(beat*RATE);pump=1-dip*np.exp(-np.arange(m0)/RATE*10).astype(np.float32)
    # The voice starts almost alone, then the full beat drops in. Short videos get a shorter opening.
    quiet=0 if bars<4 else 1 if bars<8 else 2 if bars<16 else 4
    def at(bar,i):return (bar*4+i/4)*beat
    def hit(pos):
        perc.add(pos,kick,.95);k=int(round(pos*RATE))%n;m=min(m0,n-k);duck[k:k+m]=np.minimum(duck[k:k+m],pump[:m])
        if m<m0:duck[:m0-m]=np.minimum(duck[:m0-m],pump[m:])
    for bar in range(bars):
        full=bar>=quiet;last=bar==quiet-1;move=order[bar%4];root=key+move;third=4 if move in (-4,-2,3) else 3
        chord=sorted(60+(root+v-60)%12 for v in (0,third,7))
        if full:
            for i in kicks:hit(at(bar,i))
            for i in claps:perc.add(at(bar,i),clap,.55);perc.add(at(bar,i),snare,.4 if kind in ('phonk','baile','drift','trap','future') else .14)
            for i in hats:perc.add(at(bar,i),hat,.3 if i%4==2 else .17,.25*(-1)**(i//2))
            if kind in ('slap','house','techno'):
                for i in (2,6,10,14):perc.add(at(bar,i),ride,.28)
            for i,up in bells:perc.add(at(bar,i),cowbell(key+36+up,int(six*1.8)),.2*(.5+.5*rough),.12*(-1)**i)
            if kind=='phonk':
                for i in (0,3,6,10,12):perc.add(at(bar,i),metal,.24*rough,.3*(-1)**i)
        else:
            for i in range(2,16,4):perc.add(at(bar,i),hat,.14)
            if last:
                for i in (8,10,12,13,14,15):perc.add(at(bar,i),snare,.1+.026*i)
        for i in bass if full else (0,):
            size=int(six*(length if full else 14));q=np.arange(size)/RATE;f=hz(root if root>=36 else root+12)
            if kind in ('baile','drift') and full:
                # Overdriven 808 of phonk. Strength adds more dirt.
                x=np.tanh((2+2.5*rough)*np.sin(2*np.pi*(f*q+.9*(1-np.exp(-q*26))))+.3*rough*np.sin(2*np.pi*3*f*q))*.85
            elif kind in ('trap','phonk','future') or not full:
                x=np.tanh((1+1.1*rough)*np.sin(2*np.pi*(f*q+.8*(1-np.exp(-q*24)))))*(1 if full else .5)
            elif kind=='slap':
                # Slap house bass: a hard plucked front with a deep tail.
                x=np.tanh((1.1+.9*rough)*(np.sin(2*np.pi*f*q+(2.6*np.exp(-q*26)+.5)*np.sin(2*np.pi*2*f*q))+.35*np.sin(2*np.pi*3*f*q)*np.exp(-q*18)))
            else:x=tone(root,size,150,(800 if kind!='deep' else 420)*(.6+.4*rough),18)[:,0]*.8+.5*np.sin(2*np.pi*f*q)
            low.add(at(bar,i),(x[:,None]*env(size,.004,.03)).astype(np.float32),.55)
        size=int(4*beat*RATE)
        for v in chord:pad.add(at(bar,0),tone(v,size,560,950*bright if full else 650,1,(-10.,0.,10.),14)*env(size,.05,.1),.075)
        if full and kind in ('future','house','deep'):
            for i in ((0,6,10) if kind=='future' else (2,7,10)):
                size=int(six*(3.6 if kind=='future' else 1.4))
                for v in chord:stab.add(at(bar,i),tone(v,size,700,(4200 if kind=='future' else 2300)*bright,6,(-12.,-4.,4.,12.),24)*env(size,.006,.05),.1)
        # Hook. In a duet the voices change every bar.
        who={'f':0,'m':1}.get(s['who'],bar%2);line=hook[bar%len(hook)];ground=key+12+(12 if who==0 else 0)
        if who==0 and ground<65:ground+=12 if ground<60 else 0
        end=bar%4==3
        for j,(i,up,long,word) in enumerate(line):
            note=ground+up;size=max(int(.1*RATE),int(long*six*.92));x=voice(who,note,size,word);gain=.62*(.3+.7*much)
            if end and full and j==len(line)-1 and long>=4:
                # The last syllable of every fourth bar stutters, faster and faster.
                piece=voice(who,note,max(int(.08*RATE),six),word)
                for k,p in enumerate((0,1,2,2.5,3,3.5)):cut=piece[:int(six*(.9 if p<2 else .45))];vox.add(at(bar,i+p),cut*env(len(cut),.002,.008),gain*(1-.05*k),.25*(-1)**k)
                continue
            if chop and full:
                # Cut the start of the syllable into short slices. The last slice of the bar splits once more.
                for k in range(0,long,chop):
                    parts=2 if j==len(line)-1 and k+chop>=long else 1
                    for p in range(parts):
                        width=chop/parts;cut=x[:max(int(.05*RATE),int(width*six*.88))]
                        vox.add(at(bar,i+k+p*width),cut*env(len(cut),.002,.01),gain*(1 if k==0 else .85),.18*(-1)**(k//chop+p) if k else 0)
            else:vox.add(at(bar,i),x,gain)
            if full and (bar-quiet)%8>=4:vox.add(at(bar,i),voice(who,note+(12 if who else -12),size,word),gain*.3,.3*(-1)**j)   # octave layer later on
    if quiet:
        size=int(4*beat*RATE);u=np.linspace(0,1,size,dtype=np.float32);w=rng.normal(size=(size,2)).astype(np.float32);fx.add(at(quiet-1,0),band(w,1500,12000)*(u**2.3)[:,None]*.25)
    t=np.arange(int(1.6*RATE))/RATE;fx.add(at(quiet,0),(band(rng.normal(size=(len(t),2)),3500,14000)*np.exp(-3*t)[:,None]).astype(np.float32),.18)
    # Lift the voice above 1.2 kHz, so its syllables stay clear on phone speakers.
    f=np.fft.rfftfreq(n,1/RATE);lift=1+2.2/(1+(1200/np.maximum(f,1))**3)
    v=np.fft.irfft(np.fft.rfft(band(vox.x,110,12000),axis=0)*lift[:,None],n,axis=0).astype(np.float32);space=room(v*.8+pad.x*.3+stab.x*.5+fx.x*.4,1.3,rng);back=low.x+pad.x+stab.x+space*.4*wide+(echo(v,step*3,min(.4,.24*wide**.5),3)-v)*.5
    # The voice dips only a little on each kick, so it stays in front.
    mix=back*duck[:,None]+v*(.75+.25*duck[:,None])+perc.x*(.55+.3*rough)+fx.x
    mix=tuning.colour(mix-mix.mean(axis=0),tune);mix/=max(1e-6,float(np.sqrt((mix**2).mean())));return tuning.limit(mix*.25)
