"""Famous melodies whose composers died long ago, played as beat music by the free local composer.

The compositions are in the public domain and every sound is computed here, so no recording of an orchestra is used.
The track loops without a gap, like the other styles.
"""
import re
from functools import lru_cache
import numpy as np
import tune as tuning
from cyber import RATE,Track,band,drums,echo,env,hz,layout,room,tone

# line: notes as name:length in sixteenths, r = rest, | = bar line. chords: one per bar, or two joined with a comma.
# beat: drum pattern. voice: sound of the melody. up: octaves added to the written notes.
SONGS={
 '운명 (베토벤)':dict(beat='trap',voice='brass',up=0,chords='Cm G Cm Cm G G Cm G',line='''
  r:2 G4:2 G4:2 G4:2 Eb4:8 | r:2 F4:2 F4:2 F4:2 D4:8 | r:2 G4:2 G4:2 G4:2 Eb4:2 Ab4:2 Ab4:2 Ab4:2 | G4:2 Eb5:2 Eb5:2 Eb5:2 C5:8 |
  r:2 G4:2 G4:2 G4:2 D4:2 Ab4:2 Ab4:2 Ab4:2 | G4:2 F5:2 F5:2 F5:2 D5:8 | r:2 G5:2 G5:2 F5:2 Eb5:8 | r:2 G5:2 G5:2 F5:2 D5:8'''),
 '산왕의 궁전 (그리그)':dict(beat='phonk',voice='pluck',up=0,chords='Bm F# Bm D F# F#,D F# D,F#',line='''
  B3:2 C#4:2 D4:2 E4:2 F#4:2 D4:2 F#4:4 | F4:2 C#4:2 F4:4 E4:2 C4:2 E4:4 | B3:2 C#4:2 D4:2 E4:2 F#4:2 D4:2 F#4:2 B4:2 | A4:2 F#4:2 D4:2 F#4:2 A4:8 |
  F#4:2 G#4:2 A#4:2 B4:2 C#5:2 A#4:2 C#5:4 | D5:2 A#4:2 D5:4 C#5:2 A#4:2 C#5:4 | F#4:2 G#4:2 A#4:2 B4:2 C#5:2 A#4:2 C#5:4 | D5:2 A#4:2 D5:4 C#5:8'''),
 '토카타와 푸가 (바흐)':dict(beat='trance',voice='organ',up=0,chords='Dm A,Dm Dm Dm Dm A,Dm Dm Dm',line='''
  A5:1 G5:1 A5:10 r:4 | G5:1 F5:1 E5:1 D5:1 C#5:3 D5:9 | A4:1 G4:1 A4:1 F4:1 A4:1 E4:1 A4:1 D4:1 A4:1 C#4:1 A4:1 D4:1 A4:1 E4:1 A4:1 F4:1 | A4:1 G4:1 A4:1 F4:1 A4:1 E4:1 A4:1 D4:1 A4:1 C#4:1 A4:1 E4:1 D4:4 |
  A4:1 G4:1 A4:10 r:4 | E4:2 F4:2 C#4:3 D4:9 | A5:1 G5:1 A5:1 F5:1 A5:1 E5:1 A5:1 D5:1 A5:1 C#5:1 A5:1 D5:1 A5:1 E5:1 A5:1 F5:1 | A5:1 G5:1 A5:1 F5:1 A5:1 E5:1 A5:1 D5:1 A5:1 C#5:1 A5:1 E5:1 D5:4'''),
 '사계 · 봄 (비발디)':dict(beat='house',voice='strings',up=0,chords='E E E,B E',line='''
  G#5:2 G#5:2 G#5:2 F#5:1 E5:1 B5:6 B5:1 A5:1 | G#5:2 G#5:2 G#5:2 F#5:1 E5:1 B5:6 B5:1 A5:1 | G#5:2 A5:1 B5:1 A5:2 G#5:2 F#5:2 D#5:2 B4:2 E5:2 | G#5:2 A5:1 B5:1 A5:2 G#5:2 F#5:4 E5:4'''),
 '투우사의 노래 (비제)':dict(beat='house',voice='brass',up=0,chords='F F C,F Dm,C',line='''
  C5:4 D5:3 C5:1 A4:4 A4:4 | A4:3 G4:1 A4:3 Bb4:1 A4:8 | Bb4:4 G4:3 C5:1 A4:8 | F4:4 D4:3 G4:1 C4:8'''),
 '윌리엄 텔 (로시니)':dict(beat='techno',voice='brass',up=0,shift=-2,chords='E E,B E E,B',line='''
  B4:1 B4:1 B4:2 B4:1 B4:1 B4:2 B4:1 B4:1 E5:2 F#5:2 G#5:2 | B4:1 B4:1 B4:2 B4:1 B4:1 E5:2 G#5:1 G#5:1 F#5:2 D#5:2 B4:2 |
  B4:1 B4:1 B4:2 B4:1 B4:1 B4:2 B4:1 B4:1 E5:2 F#5:2 G#5:2 | E5:1 G#5:1 B5:5 A5:1 G#5:1 F#5:1 E5:2 G#5:2 E5:2'''),
 '캐논 (파헬벨)':dict(beat='four',voice='strings',up=0,chords='D,A Bm,F#m G,D G,A D,A Bm,F#m G,D G,A',line='''
  F#5:8 E5:8 | D5:8 C#5:8 | B4:8 A4:8 | B4:8 C#5:8 |
  A5:2 F#5:1 G5:1 A5:2 F#5:1 G5:1 A5:1 A4:1 B4:1 C#5:1 D5:1 E5:1 F#5:1 G5:1 | F#5:2 D5:1 E5:1 F#5:2 F#4:1 G4:1 A4:1 B4:1 A4:1 G4:1 A4:1 F#4:1 G4:1 A4:1 |
  G4:2 B4:1 A4:1 G4:2 F#4:1 E4:1 F#4:1 E4:1 D4:1 E4:1 F#4:1 G4:1 A4:1 B4:1 | G4:2 B4:1 A4:1 B4:2 C#5:1 D5:1 A4:1 B4:1 C#5:1 D5:1 E5:1 F#5:1 G5:1 A5:1'''),
 '엘리제를 위하여 (베토벤)':dict(beat='trap',voice='piano',up=0,chords='Am Am E,Am Am Am E,Am C G,E',line='''
  E5:2 D#5:2 E5:2 D#5:2 E5:2 B4:2 D5:2 C5:2 | A4:4 C4:2 E4:2 A4:2 B4:6 | E4:2 G#4:2 B4:2 C5:6 E4:4 | E5:2 D#5:2 E5:2 D#5:2 E5:2 B4:2 D5:2 C5:2 |
  A4:4 C4:2 E4:2 A4:2 B4:6 | E4:2 C5:2 B4:2 A4:10 | B4:2 C5:2 D5:2 E5:4 G4:2 F5:2 E5:2 | D5:4 F4:2 E5:2 D5:2 C5:2 B4:4'''),
 '백조의 호수 (차이콥스키)':dict(beat='mid',voice='strings',up=0,chords='Bm Bm Bm,G Bm',line='''
  F#5:8 B4:2 C#5:2 D5:2 E5:2 | F#5:6 D5:2 F#5:6 D5:2 | F#5:6 B4:2 D5:2 B4:2 G4:2 D5:2 | B4:12 r:4'''),
 '터키 행진곡 (모차르트)':dict(beat='phonk',voice='pluck',up=0,shift=-4,chords='Am Am Em Em',line='''
  B4:1 A4:1 G#4:1 A4:1 C5:4 D5:1 C5:1 B4:1 C5:1 E5:4 | F5:1 E5:1 D#5:1 E5:1 B5:1 A5:1 G#5:1 A5:1 B5:1 A5:1 G#5:1 A5:1 C6:4 |
  A5:2 C6:2 B5:2 A5:2 G5:2 A5:2 B5:2 A5:2 | G5:2 A5:2 B5:2 A5:2 G5:2 F#5:2 E5:4''')}
STYLES=tuple(SONGS)
STEPS=dict(C=0,D=2,E=4,F=5,G=7,A=9,B=11)
# Sixteenths of kick, clap, hats and bass notes. half = half-time feel.
BEATS=dict(house=((0,4,8,12),(4,12),(2,6,10,14),(2,3,6,7,10,11,14)),four=((0,4,8,12),(4,12),(2,6,10,14),(0,2,6,8,10,14)),
 trance=((0,4,8,12),(4,12),(2,6,10,14),(1,2,3,5,6,7,9,10,11,13,14,15)),techno=((0,4,8,12),(4,12),(2,6,10,14),(2,6,10,14)),
 trap=((0,6,10),(8,),(0,2,4,6,7,8,10,12,13,14,15),(0,6,10)),phonk=((0,3,8,11),(4,12),range(0,16,2),(0,3,6,8,11,14)),mid=((0,8,10),(4,12),(0,2,4,6,8,10,12,14),(0,3,8,10)))
OTHERS=('house','trap','phonk','techno','four')   # beats for song numbers above 1

def pitch(name):
    m=re.fullmatch('([A-G])([#b]?)(-?\\d)',name);return 12*(int(m[3])+1)+STEPS[m[1]]+{'#':1,'b':-1,'':0}[m[2]]
@lru_cache(None)
def score(style):
    """Melody bars as lists of (place, note, length) and two chords for every bar as (bass, notes)."""
    s=SONGS[style];bars=[];at=0
    for text in s['line'].split('|'):
        used=0
        for word in text.split():
            name,size=word.split(':');size=int(size)
            if name!='r':bars.append((at+used+s.get('shift',0),pitch(name)+12*s['up'],size))
            used+=size
        assert used==16,(style,text);at+=16
    chords=[]
    for text in s['chords'].split():
        pair=text.split(',');out=[]
        for name in (pair*2)[:2] if len(pair)==1 else pair:
            m=re.fullmatch('([A-G][#b]?)(m?)',name);root=pitch(m[1]+'2');root=root-12 if root>45 else root
            # Keep the notes of every chord in the same octave, so the changes are smooth.
            out.append((root,tuple(sorted(60+(root+v-60)%12 for v in (0,3 if m[2] else 4,7)))))
        chords.append(out)
    assert at==16*len(chords),style;return bars,chords,at

def lead(kind,note,size,bright):
    t=np.arange(size)/RATE;f=hz(note)
    if kind=='organ':
        x=sum(g*np.sin(2*np.pi*f*m*t) for m,g in ((.5,.45),(1,1),(2,.7),(3,.35),(4,.35),(6,.16),(8,.14*bright)) if f*m<16000);return (x[:,None]*env(size,.006,.05)*.5).astype(np.float32)
    if kind=='piano':
        x=sum(np.sin(2*np.pi*f*m*(1+.0004*m*m)*t)*np.exp(-t*(1.6+1.1*m))*g for m,g in ((1,1),(2,.55),(3,.32),(4,.2*bright),(5,.13*bright),(7,.07*bright)) if f*m<16000);return (x[:,None]*env(size,.002,.08)*.95).astype(np.float32)
    if kind=='pluck':return tone(note,size,500,5200*bright,11,(-5.,5.),30,'square')*env(size,.002,.05)*1.15
    if kind=='strings':return tone(note,size,1500,3600*bright,3,(-11.,-4.,4.,11.),26)*env(size,.025,.07)*.85
    return tone(note,size,900,4600*bright,6,(-6.,0.,6.),30)*env(size,.012,.05)   # brass

def compose(duration,beats,style,tune=None):
    tune=tuning.clean(tune);rough=tune['power']/50;sing=tune['melody']/50;bright=2**((tune['mood']-50)/50);wide=tune['space']/50
    beat=duration/beats;n=duration*RATE;bars=beats//4;step=beat/4;six=int(step*RATE);song=SONGS[style]
    notes,chords,length=score(style);phrase=len(chords);rng=np.random.default_rng(1770);kick,snare,clap,hat,ride,metal=drums(rng)
    dice=tuning.dice(tune,21);kind=song['beat'];shift=0
    if dice is not None:
        # Another song number keeps the famous melody and changes the key and the beat.
        shift=int(dice.integers(-4,4));kind=[k for k in OTHERS if k!=kind][dice.integers(len(OTHERS)-(kind in OTHERS))]
    kicks,claps,hats,bass=BEATS[kind];low,mel,pad,perc,fx=[Track(n) for _ in range(5)];duck=np.ones(n,np.float32)
    pump=1-(.4 if kind in ('trap','mid') else .72)*np.exp(-np.arange(int(beat*RATE))/RATE*11).astype(np.float32)
    # A short quiet opening shows the melody, then the full beat enters. Short videos start with the beat.
    quiet=0 if bars<6 else 4 if bars>=16 and phrase>4 else 2
    def at(bar,i):return (bar*4+i/4)*beat
    def hit(pos):
        perc.add(pos,kick,.95);k=int(round(pos*RATE))%n;m=min(len(pump),n-k);duck[k:k+m]=np.minimum(duck[k:k+m],pump[:m])
        if m<len(pump):duck[:len(pump)-m]=np.minimum(duck[:len(pump)-m],pump[m:])
    for bar in range(bars):
        full=bar>=quiet;last=bar==quiet-1;pair=chords[bar%phrase]
        if full:
            for i in kicks:hit(at(bar,i))
            for i in claps:perc.add(at(bar,i),clap,.55);perc.add(at(bar,i),snare,.42 if kind!='house' else .15)
            for i in hats:perc.add(at(bar,i),hat,.3 if i%4==2 else .17,.25*(-1)**(i//2))
            if kind in ('techno','trance','house'):
                for i in (2,6,10,14):perc.add(at(bar,i),ride,.3)
            if kind=='phonk':
                for i in (0,3,6,10,12):perc.add(at(bar,i),metal,.22*rough,.3*(-1)**i)
        else:
            for i in (0,8):perc.add(at(bar,i),kick,.5)
            for i in range(2,16,4):perc.add(at(bar,i),hat,.16)
            if last:
                for i in (8,10,12,13,14,15):perc.add(at(bar,i),snare,.12+.028*i)
        for i in bass if full else (0,8):
            root=pair[i>=8][0]+shift;size=int(six*({'trap':3.6,'mid':2.6,'phonk':2.2}.get(kind,1.15) if full else 7));t=np.arange(size)/RATE
            if kind in ('trap','phonk') and full:
                x=np.tanh((1+1.2*rough)*np.sin(2*np.pi*(hz(root)*t+.9*(1-np.exp(-t*24)))));low.add(at(bar,i),(x[:,None]*env(size,.004,.05)).astype(np.float32),.5)
            else:low.add(at(bar,i),tone(root,size,150,(700 if full else 260)*(.6+.4*rough),16)*env(size,.003,.02),.62)
        for half in (0,1):
            size=int(8*step*RATE)
            for v in pair[half][1]:pad.add(at(bar,8*half),tone(v+shift,size,620,1000 if full else 700,1,(-10.,0.,10.),16)*env(size,.05,.09),.085)
    # The melody runs over the whole video and starts again after its last bar.
    for turn in range(-(-bars*16//length)):
        for place,note,size in notes:
            i=turn*length+place
            if i>=bars*16 or place<0 and bars*16%length and turn==0:continue
            k=max(int(.09*RATE),int(size*six*.94));x=lead(song['voice'],note+shift,k,bright);full=i%(bars*16)>=quiet*16;gain=(.36 if full else .42)*(.35+.65*sing)
            mel.add(i*step,x,gain,.06*(-1)**(place//4))
            if full and song['voice']!='organ':mel.add(i*step,tone(note+shift-12,k,500,2200*bright,8,(0.,),20)*env(k,.006,.04),gain*.4)
    if quiet:
        size=int(4*beat*RATE);u=np.linspace(0,1,size,dtype=np.float32);w=rng.normal(size=(size,2)).astype(np.float32);fx.add(at(quiet-1,0),band(w,1500,12000)*(u**2.3)[:,None]*.28)
    t=np.arange(int(1.6*RATE))/RATE;fx.add(at(quiet,0),(band(rng.normal(size=(len(t),2)),3500,14000)*np.exp(-3*t)[:,None]).astype(np.float32),.2)
    space=room(mel.x*.8+pad.x*.4+fx.x*.4,1.4,rng);music=low.x+pad.x+(mel.x*1.1+echo(mel.x,step*3,min(.4,.2*wide**.5),3)*.35)+space*.42*wide
    # The melody ducks only a little, so it stays easy to recognise.
    mix=(music-mel.x*.6)*duck[:,None]+mel.x*.6+perc.x*(.62+.3*rough)+fx.x
    mix=tuning.colour(mix-mix.mean(axis=0),tune);mix/=max(1e-6,float(np.sqrt((mix**2).mean())));return tuning.limit(mix*.25)
