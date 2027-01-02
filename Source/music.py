import os,sys,math,shutil,subprocess as sp,json,sqlite3,wave,tempfile,urllib.request,urllib.error,time,uuid
from pathlib import Path
import numpy as np
import cv2 as cv
import cyber,calm,vocal,tune as tuning
cv.setNumThreads(3)
APP=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
FF=next((str(p) for p in (APP/'ffmpeg.exe',APP.parent/'ffmpeg.exe',Path('E:/SharedTools/bin/ffmpeg.exe')) if p.is_file()),shutil.which('ffmpeg') or 'ffmpeg')
DB=Path('D:/Working/Codex/yt_automation/data/studio.db')
HIDE=getattr(sp,'CREATE_NO_WINDOW',0)
RATE=48000
SHORTEST,LONGEST=5,600   # 만들 수 있는 영상 길이 (초). 화면과 검사가 모두 이 값을 씁니다
PIECE=75                # 무료 작곡은 90초가 넘으면 이 길이(초) 안팎의 반복 곡을 이어 붙입니다
# BPM, cut interval, zoom %, shake, ending flash, ElevenLabs description
PRESETS={
 '다크 퐁크':(144,2,75,True,True,'dark Brazilian phonk, hard bass and metallic cowbells'),
 '네온 하우스':(124,4,35,False,False,'bright neon house, pumping bass and synth chords'),
 '로파이':(84,8,20,False,False,'warm lo-fi beats and electric piano'),
 '하드 테크노':(152,1,100,True,True,'industrial hard techno, pounding four-on-the-floor, distorted rumble and acid stabs'),
 '시네마틱':(96,8,35,False,False,'cinematic orchestral score, sweeping strings, deep brass and epic percussion'),
 '힙합':(92,2,35,True,False,'boom bap hip hop, swung hats, punchy snare, jazzy sampled keys'),
 'EDM':(128,2,75,False,True,'festival EDM, sidechained supersaw chords, bright arpeggios and powerful drops'),
 '록':(136,2,55,True,True,'driving rock, crunchy electric guitar riffs, live drums and bass'),
 '트랩':(140,2,75,True,False,'half time trap, gliding 808 sub bass, rattling hi hat rolls and sparse bells'),
 '드럼앤베이스':(174,1,75,True,True,'drum and bass, syncopated breakbeats, rolling snares and reese bass'),
 '사이버펑크':(110,2,75,True,True,'dark cyberpunk midtempo, distorted growling synth bass, cold neon arpeggios, metallic glitch percussion, heavy mechanical drums, futuristic dystopian city mood'),
 '사이버 트랜스':(138,2,75,False,True,'futuristic cyber trance, rolling sidechained bass, bright gated supersaw chords, fast digital arpeggios, soaring high-tech energy'),
 '사이버 칠':(84,4,20,False,False,'calm cyber chill, warm electric piano, soft lazy drums, round sub bass, gentle neon night mood, relaxing and pleasant'),
 '사이버 앰비언트':(72,4,20,False,False,'peaceful cyber ambient, slow glassy bells, wide warm pads, very soft low pulse, floating above a quiet future city'),
 '사이버 드림':(96,4,20,False,False,'dreamy cyber downtempo, sparkling soft bell arpeggios, warm pads, gentle four-on-the-floor kick, hopeful and soothing'),
 '사이버 레인':(78,4,20,False,False,'relaxing cyber lo-fi, soft rain, mellow electric piano, slow swinging beat, warm bass, cozy rainy neon street'),
 '사이버 선셋':(100,4,35,False,False,'mellow synthwave, warm analog pads, soft plucks, easy steady beat, golden sunset drive, feel-good and relaxed'),
 # Repeated sung syllables, see vocal.py. Songs that repeat a female or male voice.
 '슬랩 하우스 (여성)':(124,2,75,True,True,'slap house car music, punchy plucked bass, repeated chopped female vocal hook'),
 '슬랩 하우스 (남성)':(122,2,75,True,True,'slap house car music, deep plucked bass, repeated chopped male vocal hook'),
 '보컬 하우스 (여성)':(126,4,55,False,True,'uplifting house, chopped female vocal hook repeating one syllable, bright chords'),
 '보컬 하우스 (남성)':(124,4,55,False,True,'groovy house, chopped male vocal hook repeating one syllable, warm chords'),
 '보컬 퐁크 (여성)':(130,2,75,True,True,'drift phonk, repeated chopped female vocal, distorted 808 and cowbells'),
 '보컬 퐁크 (남성)':(130,2,75,True,True,'aggressive drift phonk, repeated male vocal shouts, distorted 808 and cowbells'),
 '퓨처 베이스 (여성)':(144,2,75,False,True,'future bass, pitched female vocal chops, wide supersaw chords'),
 '딥 하우스 (남성)':(120,4,35,False,False,'smooth deep house, soft repeated male vocal, warm round bass, night drive'),
 '트랩 보컬 (여성)':(140,2,75,True,False,'dark trap, haunting repeated female vocal chops, gliding 808'),
 '트랩 보컬 (남성)':(136,2,75,True,False,'dark trap, deep repeated male vocal chant, gliding 808'),
 '하이퍼 테크노 (여성)':(150,1,100,True,True,'hypertechno, fast repeated female vocal chops, rolling bass'),
 '남녀 주고받기 하우스':(124,2,55,False,True,'house, female and male vocal chops answering each other, energetic'),
 # Chopped voice over Brazilian and drift phonk beats
 '브라질리언 퐁크 (여성)':(130,1,100,True,True,'Brazilian phonk, baile funk rhythm, finely chopped repeated female vocal, heavily distorted bass'),
 '브라질리언 퐁크 (남성)':(132,1,100,True,True,'Brazilian phonk, baile funk rhythm, finely chopped repeated male vocal, heavily distorted bass'),
 '브라질리언 퐁크 (남녀)':(128,2,75,True,True,'Brazilian phonk, baile funk rhythm, chopped female and male vocals answering each other, distorted bass'),
 '드리프트 퐁크 (여성)':(140,2,75,True,True,'drift phonk, cowbell melody, chopped repeated female vocal, distorted 808, night street racing'),
 '드리프트 퐁크 (남성)':(144,2,75,True,True,'drift phonk, cowbell melody, chopped repeated male vocal, distorted 808, night street racing'),
 '드리프트 퐁크 (남녀)':(136,2,75,True,True,'drift phonk, cowbell melody, chopped female and male vocals, distorted 808, night street racing')
}
STYLES=list(PRESETS)
MODES=['자동 작곡 · 무료','음악 파일','영상의 원래 음악','ElevenLabs · 크레딧 사용']
SIZES={'9:16':(9,16),'16:9':(16,9),'1:1':(1,1),'4:5':(4,5)}
def dims(r,s):
 a,b=SIZES[r];return tuple(round(x*s/min(a,b)/2)*2 for x in [a,b])
def defaults():
 return dict(files=[],music='',mode=MODES[0],style=STYLES[0],duration=20,bpm=144,ratio='9:16',resolution=1080,fps=60,step=2,amount=75,shake=True,flash=True,loop=True,fit='중앙 크롭',quality='끔',nograin=True,deepzoom=True,lightpack=True,begin='0',wait='없음',out=str(APP.parent/'Exports'))
def writeaudio(p,x):
 with wave.open(str(p),'wb') as w:
  w.setparams((2,2,RATE,0,'NONE',''));w.writeframes((np.clip(x,-.99,.99)*32767).astype('<i2').tobytes())
def compose(duration,bpm,style,tune=None):
 """무료 작곡. 90초가 넘으면 끝과 처음이 이어지는 짧은 곡을 만들어 반복합니다. 한 번에 만들면 10분에 메모리가 5GB쯤 필요합니다."""
 if duration<=90:return compose_loop(duration,bpm,style,tune)
 count=math.ceil(duration/PIECE);bars=max(1,round(duration*bpm/240/count));beats=4*bars*count
 x,_=compose_loop(duration/count,bpm,style,tune,4*bars)
 return np.resize(x,(duration*RATE,2)),np.arange(beats)*(duration/beats)
def compose_loop(duration,bpm,style,tune=None,beats=None):
 tune=tuning.clean(tune);punch=.4+tune['power']*.012;sing=tune['melody']/50;dice=tuning.dice(tune,3)
 shift=0 if dice is None else int(dice.integers(-3,4))
 # 4박 단위로 길이에 맞춰 반복 경계에서도 같은 그루브가 이어지도록 합성
 beats=beats or max(4,round(duration*bpm/240)*4);beat=duration/beats
 if style in cyber.STYLES:return cyber.compose(duration,beats,style,tune),np.arange(beats)*beat
 if style in vocal.STYLES:return vocal.compose(duration,beats,style,tune),np.arange(beats)*beat
 if style in calm.STYLES:return calm.compose(duration,beats,style,tune),np.arange(beats)*beat
 n=round(duration*RATE)
 rng=np.random.default_rng(47);out=np.zeros((n,2),'f')
 t=np.arange(int(1.4*RATE))/RATE
 def sin(p):return np.sin(np.pi*2*p)
 def add(sec,sound,pan=0):
  start=round(sec*RATE)%n
  signal=(sound*np.minimum(1,np.arange(len(t))[::-1]/240))[:,None]*np.array([1-pan,1+pan])
  l=min(len(t),n-start)
  out[start:start+l]+=signal[:l]
  if l<len(t):out[:len(t)-l]+=signal[l:]
 idx=STYLES.index(style)
 if idx>=3:
  # Sixteenth-note steps for kick, snare, hats and lead, followed by chord progression.
  patterns={
   3:([0,4,8,12],[4,12],[2,6,10,14],[2,5,6,10,13,14],[0,0,-2,-5]),
   4:([0,10],[12],[7,15],[0,4,8,12],[0,-4,3,-2]),
   5:([0,3,7,10],[4,12],[0,2,4,6,8,10,12,14],[0,6,10],[0,5,3,-2]),
   6:([0,4,8,12],[4,12],[2,6,10,14],[0,2,4,6,8,10,12,14],[0,-4,3,-2]),
   7:([0,2,6,8,10,15],[4,12],range(0,16,2),[0,2,6,8,10,14],[0,3,5,-2]),
   8:([0,7,10,14],[8],[0,2,4,5,6,7,8,10,12,13,14,15],[0,3,10],[0,-2,-5,-4]),
   9:([0,10],[4,12],[0,2,3,6,8,9,11,14,15],[0,6,10,13],[0,0,3,-2])}
  kicks,snares,hats,notes,prog=patterns[idx];order=[0,7,12,3,10,7,3,7]
  if dice is not None:
   # Another tune in the same genre: new chords, new note order and a few moved notes.
   prog=[[0,0,-2,-5],[0,-4,3,-2],[0,3,-2,-4],[0,-2,-4,-2],[0,5,3,-2],[0,0,3,-2],[0,-5,-4,-2]][dice.integers(7)]
   order=[0]+[int(v) for v in dice.choice([0,3,7,7,10,12,15],7)]
   notes=set(notes)
   for i in dice.choice(np.arange(1,16),3,replace=False):notes^={int(i)}
   notes=sorted(notes) or [0]
  def decay(rate):return np.exp(-t*rate)*np.minimum(1,t*380)
  kick=sin(48*t+4.3*(1-np.exp(-45*t)))*decay(8 if idx in (3,4) else 14)
  if idx==3:kick=np.tanh(3*kick)*.79
  for bar in range(beats//4):
   f=55*2**((prog[bar%4]+shift)/12)
   def at(i):return (4*bar+i/4+(.069 if idx==5 and i%4==2 else 0))*beat
   for i in kicks:
    add(at(i),kick*punch)
    if idx==8:add(at(i),.63*np.tanh(1.6*sin(f*t+1.7*(1-np.exp(-14*t))))*decay(4))
   for i in snares:
    a=rng.normal(size=len(t));add(at(i),punch*(.28*a+.34*sin(182*t))*decay(14 if idx==4 else 23))
   for i in hats:
    a=rng.normal(size=len(t));add(at(i),.067*np.diff(a,prepend=0)*decay(40 if i%4==2 else 95),.26*(-1)**(i//2))
   for j,i in enumerate(notes):
    g=f*4*2**(order[j%8]/12)
    if idx==3:lead=np.tanh(2.6*sin(g*t+.23*sin(2*g*t)*decay(12)))*decay(18)
    elif idx==4:lead=(sin(g*t)+sin((g+1)*t)+sin(g*1.5*t))*np.minimum(1,t*4)*np.exp(-1.9*t)
    elif idx==5:lead=(sin(4*f*t)+sin(4.7568*f*t)+sin(6*f*t)+.5*sin(7.13*f*t))*decay(6)
    elif idx==6:lead=sum(sin(m*(g+d)*t)/m for d in (-2,0,2) for m in (1,2,3,4))*.47*decay(8)
    elif idx==7:lead=np.tanh(3*(sin(2*f*t)+.72*sin(3*f*t)+.4*sin(4.02*f*t)))*decay(6)*1.45
    elif idx==8:lead=(sin(g*2*t)+.35*sin(g*5.01*t))*decay(5)
    else:lead=np.tanh(2*(sin(f*t)+sin((f+2)*t)+.45*sin(3*f*t)))*decay(6)*1.8
    add(at(i),sing*.21*lead,.12*(-1)**j)
   if idx not in (8,9):
    for i in range(4):add(at(4*i)+beat*.14,.43*np.tanh(1.5*sin(f*t))*decay(3.5/beat))
  return tuning.finish(np.tanh(out*1.4)*.91,tune),np.arange(beats)*beat
 scale=[[0,3,7,10,7,3,-2,0],[0,4,7,11,9,7,4,2],[0,3,7,10,14,10,7,5]][idx]
 roots=[[0,-2,-5,-4],[0,-5,-3,-7],[0,-5,3,-2]][idx]
 if dice is not None:
  roots=[0]+[int(v) for v in dice.permutation(roots[1:])];scale=[scale[0]]+[int(v) for v in dice.permutation(scale[1:])]
  if idx!=1 and dice.integers(2):roots[2]=3
 for b in range(beats):
  pos=b*beat; root=roots[(b//4)%4]; f=55*2**((root+shift)/12)
  kick=sin(48*t+4*(1-np.exp(-38*t)))*np.exp(-11*t)
  if idx!=2 or b%2==0:add(pos,.91*punch*kick)
  noise=rng.normal(size=len(t))
  hi=np.diff(noise,prepend=0)
  if b%2:add(pos,punch*.32*(hi*.6+sin(187*t))*np.exp(-20*t))
  if b%8==7:add(pos+.75*beat,.5*kick)
  for k in ([.25,.5,.75] if idx!=2 else [.56]):
   add(pos+beat*k,.069*hi*np.exp(-t*(34 if k==.5 else 96)),.17*(-1)**b)
  bass=np.tanh(1.45*sin(f*t)+.51*sin(2*f*t)+.18*sin(3*f*t))*np.minimum(1,35*t)*np.clip((beat*.85-t)*55,0,1)
  add(pos+beat*.14,bass*[.48,.38,.32][idx])
  for k in ([0,.5] if b%4 in (0,3) else [.25] if b%4==1 else [0]):
   g=330*2**((scale[(b+int(4*k))%8]+root+shift)/12)
   tone=[sin(g*t)+.67*sin(g*1.49*t)+.36*sin(2.004*g*t),sin(g*t)+.48*sin((g+2)*t)+.64*sin(g*1.5*t),sin(g*t)+.57*sin(1.19*g*t)+.43*sin(g*1.498*t)][idx]
   a=tone*np.exp(-t*[12,8,5][idx])*np.minimum(1,t*260)*.17*sing
   add(pos+k*beat,a,.1);add(pos+(k+.75)*beat,.24*a,-.36)
 return tuning.finish(np.tanh(out*1.35)*.91,tune), np.arange(beats)*beat
def legacy_key():
 # 사용자 PC에 등록된 키만 메모리에서 열고 인증 정보는 로그에 기록하지 않는다.
 import contextlib
 try:
  with contextlib.closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)) as db:
   cipher=json.loads(db.execute("SELECT value FROM records WHERE id='keys'").fetchone()[0])['ElevenLabs']
  command='$ErrorActionPreference="Stop"; $s=[Console]::ReadLine(); ConvertTo-SecureString $s | ForEach-Object { [Net.NetworkCredential]::new("",$_).Password }'
  key=sp.check_output([os.environ['SystemRoot']+'/System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-NonInteractive','-Command',command],input=(cipher+'\n').encode(),stderr=sp.DEVNULL,creationflags=HIDE,timeout=20,env={k:v for k,v in os.environ.items() if k.upper()!='PSMODULEPATH'}).decode().strip()
  if not key:raise ValueError()
 except Exception:raise RuntimeError('yt_automation에 등록된 ElevenLabs 키를 열 수 없습니다.') from None
 return key

def vault(name='eleven'):
 # One encrypted file for each service: eleven, openai, claude.
 return APP.parent/'BeatCut-Private'/(name+'.dpapi')
def protect(value,save):
 cmd='$ErrorActionPreference="Stop"; $s=[Console]::ReadLine(); '+('ConvertTo-SecureString $s -AsPlainText -Force | ConvertFrom-SecureString' if save else 'ConvertTo-SecureString $s | ForEach-Object { [Net.NetworkCredential]::new("",$_).Password }')
 return sp.check_output([os.environ['SystemRoot']+'/System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-NonInteractive','-Command',cmd],input=(value+chr(10)).encode(),stderr=sp.DEVNULL,creationflags=HIDE,timeout=15,env={k:v for k,v in os.environ.items() if k.upper()!='PSMODULEPATH'}).decode().strip()
def setkey(value,name='eleven'):
 if len(value)<12 or not value.isascii() or not value.isprintable() or ' ' in value:raise ValueError()
 token=protect(value,True)
 if not token or protect(token,False)!=value:raise ValueError()
 f=vault(name);f.parent.mkdir(parents=True,exist_ok=True)
 tmp=f.with_suffix('.new');tmp.write_text(token,encoding='ascii');tmp.replace(f)
def getkey(name='eleven'):
 if vault(name).exists():
  try:return protect(vault(name).read_text(encoding='ascii'),False)
  except Exception:raise RuntimeError('저장된 키를 열 수 없습니다. 설정에서 다시 등록하세요.') from None
 if name!='eleven':raise RuntimeError('API 키가 없습니다. 설정에서 등록하세요.')
 return legacy_key()
_sent={}   # uploaded songs of this run, so that a second try does not pay for the upload again
def upload(path,key,opener):
 """Store an own song at ElevenLabs and return its song_id. It costs as much as making a song."""
 path=Path(path);mark=(str(path),path.stat().st_mtime_ns)
 if mark in _sent:return _sent[mark]
 line='BeatCut'+uuid.uuid4().hex
 data=f'--{line}\r\nContent-Disposition: form-data; name="file"; filename="song.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n'.encode()+path.read_bytes()+f'\r\n--{line}--\r\n'.encode()
 req=urllib.request.Request('https://api.elevenlabs.io/v1/music/upload',data=data,headers={'xi-api-key':key,'Content-Type':'multipart/form-data; boundary='+line})
 try:
  with opener.open(req,timeout=240) as r:_sent[mark]=json.loads(r.read())['song_id']
 except urllib.error.HTTPError as e:raise RuntimeError(f"들어 본 노래를 업로드하지 못했습니다 (ElevenLabs 오류 {e.code}). 유료 플랜과 크레딧을 확인하거나, 넘길 내용을 '가사와 스타일만'으로 바꾸세요.") from None
 except (KeyError,ValueError):raise RuntimeError('업로드 응답을 확인하지 못했습니다. 다시 하기 전에 크레딧 내역을 확인하세요.') from None
 return _sent[mark]
def eleven(path,o):
 from song import payload,guided,background,backdrop
 key=getkey()
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*args):return None
 style=PRESETS[o['style']][-1]
 if background(o.get('song',{})):style=backdrop(o,style)   # genre, wordless voice and mood
 # This text is used for songs without a voice. song.payload plans songs that have one.
 prompt=f"{style}, instrumental, {o['bpm']} BPM, 4/4, clean strong kick from the first beat, seamless looping groove for a short video."
 prompt+=' '+o.get('extra','')[:400]
 body=payload(o,style,prompt)
 # A song that was made and heard on this PC goes along as the example to follow.
 if o.get('guide'):body=guided(body,upload(o['guide'],key,urllib.request.build_opener(NoRedirect)),min(o['duration'],len(decode(o['guide'],o['duration']))/RATE))
 req=urllib.request.Request('https://api.elevenlabs.io/v1/music',data=json.dumps(body).encode(),headers={'xi-api-key':key,'Content-Type':'application/json'})
 try:
  with urllib.request.build_opener(NoRedirect).open(req,timeout=180 if o['duration']<=90 else 900) as r:   # 긴 노래는 만드는 시간도 깁니다
   if not r.headers.get('Content-Type','').startswith('audio/'):raise RuntimeError('음원 응답을 확인하세요.')
   audio=r.read()
   if not audio:raise RuntimeError('음원 데이터가 비어 있습니다. 재생성 전 계정 내역을 확인하세요.')
   path.write_bytes(audio)
   if o.get('song',{}).get('enabled'):
    try:path.with_suffix('.lyrics.txt').write_text(o['song']['lyrics'],encoding='utf8')
    except OSError:pass
   from tracks import remember
   try:remember(path.parent)
   except OSError:pass
 except urllib.error.HTTPError as e:raise RuntimeError(f'ElevenLabs 오류 {e.code}. 음악 권한과 잔여 크레딧을 확인하세요.') from None
def begin(o):
 """내 음악을 몇 초부터 쓸지 (메인 화면의 시작 위치). 다른 음악 종류는 항상 처음부터입니다."""
 return max(0.,float(o.get('begin') or 0)) if o.get('mode')==MODES[1] else 0.
WAITS={'없음':0.,'0.5초':.5,'1초':1.,'1.5초':1.5,'2초':2.,'3초':3.}   # 메인 화면의 노래 지연
def wait(o):
 """영상이 먼저 나오고 노래가 몇 초 뒤에 들어오는지. 모든 음악 종류에 씁니다."""
 return WAITS.get(o.get('wait'),0.)
def later(x,beats,s):
 """노래 x를 s초 늦춥니다. 앞은 조용하고, 넘친 끝은 0.5초 동안 줄이며 끝냅니다. 박자도 같이 옮깁니다."""
 if not s:return x,beats
 k=round(s*RATE);y=np.zeros_like(x);y[k:]=x[:len(x)-k];m=min(RATE//2,len(y));y[-m:]*=np.linspace(1,0,m)[:,None].astype(y.dtype)
 y[k:k+240]*=np.linspace(0,1,240)[:,None].astype(y.dtype);b=np.asarray(beats,float)+s;return y,b[b<len(x)/RATE]
def decode(path,d,at=0):
 """음원을 at초부터 d초쯤 읽습니다. mp3는 중간부터 바로 읽으면 위치가 어긋날 수 있어, 처음부터 풀고 앞을 버립니다."""
 p=sp.run([FF,'-v','error','-nostdin','-i',str(path),'-vn','-t',str(at+d+.25),'-ar',str(RATE),'-ac','2','-f','f32le','-'],capture_output=True,creationflags=HIDE)
 a=np.frombuffer(p.stdout,'<f4').reshape(-1,2)[round(at*RATE):]
 if p.returncode or len(a)<RATE//2 or np.max(abs(a))<.0001:raise ValueError('사용할 수 있는 음원이 없습니다. '+('음악의 시작 위치를 앞으로 옮기거나 ' if at else '')+'다른 음악을 선택하세요.')
 return a
def fit_audio(a,n,loop):
 # 짧은 파일은 교차 연결하고 루프에 필요한 꼬리를 시작 부분과 혼합
 k=round(.04*RATE)
 if len(a)<n:
  seq=[a.copy()]
  total=len(a)
  while total<n:
   f=np.linspace(0,1,k)[:,None]
   seq[-1][-k:]=seq[-1][-k:]*(1-f)+a[:k]*f
   seq.append(a[k:].copy());total+=len(a)-k
  a=np.concatenate(seq)
 x=a[:n].copy()
 if loop and len(a)>=n+k:
  f=np.linspace(0,1,k)[:,None];x[:k]=a[n:n+k]*(1-f)+x[:k]*f
 else:
  l=240 if loop else 4800
  x[:240]*=np.linspace(0,1,240)[:,None];x[-l:]*=np.linspace(1,0,l)[:,None]
 return x
def known_beats(path,at,d):
 """박자가 바뀌는 노래는 만들 때 계산한 박자를 옆의 .song.json에 남겨 둡니다 (local_song.py). 소리로 재면 한 가지 빠르기만 찾으므로 그 값을 씁니다. 없으면 None."""
 try:
  s=json.loads(Path(path).with_suffix('.song.json').read_text('utf8'));beats=np.array(s['beats'],float);length=float(s['length'])-at-.04   # .04 = 짧은 노래를 이어 붙일 때 겹치는 길이 (fit_audio)
  if beats.ndim!=1 or len(beats)<2 or not np.isfinite(beats).all() or (np.diff(beats)<=0).any() or length<1:return None
 except (OSError,ValueError,KeyError,TypeError):return None
 beats=beats[beats>=at]-at;out=[beats[beats<(length if length<d else d)]+k*length for k in range(math.ceil(d/length))];out=np.concatenate(out);return out[out<d]
def find_beats(x,path,at,d):
 """가지고 있는 음악의 박자. 쓸 부분이 조용한 앞부분이라 박자가 없으면 60초까지 들어 보고 찾습니다. 그래도 없으면 빈 배열입니다."""
 beats=known_beats(path,at,d)
 if beats is not None and len(beats)>1:return beats
 beats=analyze(x)
 if len(beats)<2 and d<60:beats=analyze(decode(path,60,at));beats=beats[beats<d]
 return beats
def analyze(x,bpm=None):
 """음악의 박자 위치(초). 박자를 못 찾으면 bpm 간격으로 채우고, bpm이 없으면 빈 배열을 돌려줍니다."""
 a=x.mean(axis=1)[::3]; frames=np.lib.stride_tricks.sliding_window_view(a,800)[::160]
 # 긴 음악도 메모리를 적게 쓰도록 나누어 계산합니다.
 f=np.concatenate([np.abs(np.fft.rfft(frames[k:k+4000]*np.hanning(800))[:,:200]) for k in range(0,len(frames),4000)])
 def onset(v):
  d=np.maximum(0,np.diff(v,axis=0)).sum(1);return d/(np.std(d)+1e-8)
 s=onset(f[:,1:9])+.8*onset(np.log1p(f))
 v=s-s.mean();ac=np.array([v[:len(v)-i]@v[i:] for i in range(min(172,len(v)))])   # 아래에서 쓰는 간격만 계산 (10분 음악에서 수십 초 절약)
 # 소리가 거의 튀지 않거나(긴 화음) 튀는 간격이 제멋대로면(잡음) 박자가 없는 것으로 봅니다. 사용자 음악 66곡은 .07과 8 이상, 잡음은 .04와 4 이하였습니다.
 jump=np.std(np.maximum(0,np.diff(f,axis=0)).sum(1))/(f.sum(1).mean()+1e-9);regular=ac[30:].max(initial=0)/(ac[0]+1e-9)*math.sqrt(len(v))
 if jump<.045 or regular<5:return np.arange(0,len(x)/RATE,60/bpm) if bpm else np.array([])
 lag=max(range(30,86),key=lambda i:ac[i]+.34*ac[i*2])
 # 소수 단위의 박자 간격과 시작 위치를 탐색해 장시간 오차를 줄인다.
 def best(p):
  loc=np.arange(len(s))%p
  w=np.bincount(loc.astype(int),weights=s,minlength=math.ceil(p))
  w=w+.7*(np.roll(w,1)+np.roll(w,-1))
  return float(w.max()*p),int(w.argmax())
 # 음악이 길수록 작은 간격 오차도 크게 쌓이므로 더 촘촘하게 찾습니다.
 period=max(np.arange(lag-1.3,lag+1.31,.05*min(1,9000/len(s))),key=lambda p:best(p)[0])
 phase=best(period)[1]
 peaks=[]
 for expected in np.arange(phase,len(s),period):
  lo=max(0,round(expected)-5);hi=min(len(s),round(expected)+6)
  k=lo+int(s[lo:hi].argmax())
  peaks.append((k+2 if s[k]>np.mean(s) else expected+2)/100)
 return np.array(peaks)

