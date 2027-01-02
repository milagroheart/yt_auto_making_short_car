import parts
import effects
from watermark import Mark
from sequence import arrange
from mix_voice import soundtrack
import timeline
import equalizer,copy,functools,frames as reading
from bisect import bisect_right
import hyper,layers,titles,quality,preview_copy,angel,carzoom,carjump,plate,partcut,reveal,drive,warps,sfx,aefx,spin,cube,orbit,relation,wheels,negative
from music import *
def read_info(path):
 v=cv.VideoCapture(str(path))
 rate=v.get(cv.CAP_PROP_FPS);count=int(v.get(cv.CAP_PROP_FRAME_COUNT))
 ok,_=v.read();v.release()
 if not ok or not 0<rate<500 or count<1:raise ValueError('영상 정보를 읽을 수 없습니다. '+Path(path).name)
 return rate,count
def fit(f,w,h,mode,large=cv.INTER_LINEAR):
 ih,iw=f.shape[:2]
 def scale(r):
  return cv.resize(f,(max(1,round(iw*r)),max(1,round(ih*r))),interpolation=cv.INTER_AREA if r<1 else large)
 def cover():
  u=scale(max(w/iw,h/ih));y=(len(u)-h)//2;x=(u.shape[1]-w)//2
  return u[y:y+h,x:x+w].copy()
 if mode=='중앙 크롭' or abs(iw/ih-w/h)<.002:return cover()
 fg=scale(min(w/iw,h/ih));bg=cv.resize(cv.GaussianBlur(cv.resize(cover(),(72,100)),(17,17),6),(w,h))//2
 y=(h-len(fg))//2;x=(w-fg.shape[1])//2;bg[y:y+len(fg),x:x+fg.shape[1]]=fg
 return bg
def corrected(f,w,h,o,ai,small=False):
 """Fit a picture into the frame with the chosen quality correction. AI copies are already clean.
 small = 미리보기용 작은 사본의 그림. 4K 원본을 줄였을 때와 같은 보정을 합니다."""
 level=quality.LEVEL.get(o.get('quality'));ih,iw=f.shape[:2];ratio=(max if o['fit']=='중앙 크롭' else min)(w/iw,h/ih)
 if small:ratio=min(1,ratio)
 if level is None or ai:
  # 4K 출력에서 원본이 작으면 화질 보정을 꺼 두어도 더 나은 방식으로 키우고 살짝 선명하게 합니다. 1080 이하는 예전 그대로입니다.
  if min(w,h)>1080 and ratio>1.05:return quality.crisp(fit(f,w,h,o['fit'],cv.INTER_CUBIC),ratio,.5)
  return fit(f,w,h,o['fit'])
 if iw*ih<2.3e6 and not small:f=quality.soften(f,level)   # large videos lose their noise when they are made smaller
 return quality.crisp(fit(f,w,h,o['fit'],cv.INTER_CUBIC),ratio,level)
GRAIN='필름 그레인'
WIDE=1.5     # '원본에서 줌'이 줌 전에 준비하는 그림의 크기(출력의 배수). 줌은 대개 1.15배를 넘지 않아 이 정도면 충분합니다
PACK=17,12   # 저장 압축(crf): 보통, '저장 압축 줄이기'. 작을수록 선명하고 파일이 큽니다
def clean(cfg,o):
 """'필름 그레인 빼기'가 켜져 있으면 그릴 때만 그레인을 뺍니다. 클립에 저장된 효과는 그대로 둡니다."""
 if not o.get('nograin'):return cfg
 cfg=dict(cfg,names=[k for k in cfg['names'] if k!=GRAIN])
 if cfg.get('ranges'):cfg['ranges']=[r for r in cfg['ranges'] if r['name']!=GRAIN]
 return cfg
def wide(f,w,h,o,ai,small=False):
 """'원본에서 줌'에 쓸 출력보다 큰 그림을 만드는 함수. 처음 필요할 때 한 번만 만들고, 원본이 크지 않으면 None을 돌려줍니다."""
 if not o.get('deepzoom') or small:return None
 ih,iw=f.shape[:2];k=min(WIDE,1/(max if o['fit']=='중앙 크롭' else min)(w/iw,h/ih))
 return functools.cache(lambda:corrected(f,round(w*k),round(h*k),o,ai)) if k>1.05 else None
def motion(g,cfg,beat,dt,o,ctx=None):
     big=(ctx or {}).get('big') if not any(k in cfg['names'] for k in reveal.NAMES) else None   # 색이 서서히 바뀌는 효과는 출력 크기로 그립니다
     if cfg.get('color'):g=effects.grade(g,cfg['color'])
     g=reveal.apply(g,cfg,effects.strong,ctx or {})
     h,w=g.shape[:2];amount=o['amount']/100;zoom,shake=cfg.get('zoom'),cfg.get('shake')
     zoom=amount if zoom is None else zoom/100
     shake=(amount if o['shake'] else 0) if shake is None else shake/100
     same=shake==zoom;zoom,shake=(effects.boost(v*100)/100 for v in (zoom,shake))   # 80%를 넘으면 더 강하게, 300%까지 (effects.boost)
     env=math.exp(-max(0,dt)*12) if dt>=0 else 0
     scale=1 if cfg['mute'] else 1+(zoom*(.10*env+.045) if same else zoom*(.10*env)+shake*.045)
     tilt=shake*env*1.6*(-1)**beat if shake else 0
     if scale>1.0001:
      m=cv.getRotationMatrix2D((w/2,h/2),tilt,scale)
      if shake:m[:,2]+=[tilt*w*.009,math.sin(56*dt)*env*shake*h*.018]
      if big:
       # 작게 줄인 그림을 다시 키우지 않고, 원본에서 만든 큰 그림(big)에서 바로 가져옵니다.
       b=big();kx,ky=w/b.shape[1],h/b.shape[0]
       if cfg.get('color'):b=effects.grade(b,cfg['color'])
       g=cv.warpAffine(b,m@np.array([[kx,0,kx/2-.5],[0,ky,ky/2-.5],[0,0,1]]),(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
      else:g=cv.warpAffine(g,m,(w,h),flags=cv.INTER_CUBIC if o.get('deepzoom') else cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)   # 원본이 크지 않으면 더 선명한 방식으로만
      if ctx and ctx.get('swap',(None,))[0] is not None:ctx['swap']=cv.warpAffine(ctx['swap'][0],m,(w,h)),*ctx['swap'][1:]   # 차의 마스크도 줌을 따라갑니다
     g=effects.apply(g,cfg,beat,dt,ctx)
     return g

def check_output(o):
 if not o['out'].strip():raise ValueError('저장 위치를 선택하세요.')
 out=Path(o['out']);out.mkdir(exist_ok=True,parents=True);big=o.get('resolution',0)>1080   # 4K 파일은 훨씬 큽니다
 if shutil.disk_usage(out).free<(3*1024**3 if big else 350*1024**2):raise ValueError('저장 공간이 부족합니다.'+(' 4K 출력은 3GB 이상 비워 두세요.' if big else ''))
 sp.run([FF,'-version'],stdout=sp.DEVNULL,stderr=sp.DEVNULL,check=True,creationflags=HIDE)
 return out
def music_dir(o,out):
 """Folder for new music. The app sets the one shared by all projects, otherwise it goes next to the video."""
 folder=Path(o.get('music_dir') or out);folder.mkdir(parents=True,exist_ok=True);return folder
def new_label():return 'BeatCut_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:4]

def plan(o,log=print,progress=lambda p:None,cancel=lambda:False,label=None,ask=None):
 """Prepare the music and choose the cuts. Returns an editable timeline and its audio.
 ask(음원 경로) = 가지고 있는 음악에서 박자를 못 찾았을 때 BPM을 물어보는 함수. 없으면 설정의 BPM을 씁니다."""
 files=o['files'];fps=o['fps'];duration=o['duration'];mode=MODES.index(o['mode'])
 if not files:raise ValueError('영상을 추가하세요.')
 if not SHORTEST<=duration<=LONGEST or not 70<=o['bpm']<=200:raise ValueError(f'길이는 {SHORTEST}~{LONGEST}초, BPM은 70~200으로 설정하세요.')
 if mode==1 and not Path(o['music']).is_file():raise ValueError('음악 파일을 선택하세요.')
 out=check_output(o);n=fps*duration
 info=[read_info(p) for p in files]
 def check():
  if cancel():raise InterruptedError('취소했습니다.')
 check()
 if mode==0:
  log('음악 작곡 중');x,beats=compose(duration,o['bpm'],o['style'],o.get('tune'))
 else:
  if mode==3:
   log('음원 준비 중');path=soundtrack(music_dir(o,out)/((label or new_label())+'_ElevenLabs.mp3'),o)
  else:path=o['music'] if mode==1 else files[0]
  log('음악 분석 중');x=fit_audio(decode(path,duration,begin(o)),RATE*duration,o['loop']);beats=find_beats(x,path,begin(o),duration)
  if len(beats)<2 and ask and mode in (1,2):check();o=dict(o,bpm=ask(path));log('입력한 BPM으로 컷 나누는 중')   # 새로 만든 노래(mode 3)는 주문한 BPM을 이미 압니다
 check()
 if mode==0 and not o['loop']:x[-12000:]*=np.linspace(1,0,12000)[:,None]
 if len(beats)<2:beats=np.arange(0,duration,60/o['bpm'])
 x,beats=later(x,beats,wait(o))   # 노래 지연: 영상이 먼저 나옵니다
 step=o['step'];grid=timeline.beat_grid(beats,fps,n);first=1 if wait(o) else step   # 늦게 들어오는 노래의 첫 박자에서 컷을 바꿉니다
 cuts=[0]+([int(k) for k in grid[first::step] if .15*fps<k<n-.15*fps] if step else [])+[n]
 progress(4)
 shots=arrange(o,info,cuts,finish_audio(dict(o,eq=None),dict(duration=duration,beats=beats),x),RATE,log,check)
 tl=timeline.create(o,beats,cuts,shots)
 if o.get('track_dir'):
  folder=Path(o['track_dir']);folder.mkdir(parents=True,exist_ok=True)
  track=folder/('track_'+uuid.uuid4().hex[:10]+'.wav');writeaudio(track,x);tl['audio']=str(track)
 return tl,x

def load_audio(tl,cache=None):
 """All music of the timeline together. cache keeps decoded files between calls."""
 cache={} if cache is None else cache
 if not Path(tl['audio']).is_file():raise ValueError('타임라인의 음원을 찾을 수 없습니다. 다시 자동 배치를 눌러 주세요.')
 x=layers.load(tl['audio'],tl['duration'],cache)[:RATE*tl['duration']].copy()
 return sfx.mix(tl,layers.mix(tl,np.pad(x,((0,RATE*tl['duration']-len(x)),(0,0))),cache),cache)

def finish_audio(o,tl,x):
 """Apply the equalizer, the current volume and the ending pause."""
 x=equalizer.apply(x,o.get('eq'))*(o.get('volume',100)/100);d=tl['duration']
 if o.get('breakend') and len(tl['beats']):
  b=next((b for b in reversed(tl['beats']) if b<d-.19),d-.4)
  x=x*np.clip(1-(np.arange(len(x))/RATE-b-.07)/.12,0,1)[:,None]
 return x

class Composer:
 """Draw output frames. The final render and the timeline preview both use this."""
 def __init__(self,o,tl,w,h,a=0,b=None,check=lambda:None,log=lambda s:None,only=None):
  """only = 그릴 클립의 번호들. 다시 그리지 않을 클립의 차량 부위까지 추적하지 않게 합니다."""
  self.o=o;self.tl=tl;self.w=w;self.h=h;self.check=check;self.log=log;self.first=None;self.next=None;self.car=None;self.plates={};self.pairs={};self.past=None;self.told=set();self.rolling={};self.landed=self.below=self.round=None
  self.fps=tl['fps'];self.n=self.fps*tl['duration'];b=self.n if b is None else b
  self.cuts=timeline.cuts(tl);self.grid=timeline.pulses(tl,self.fps,self.n)   # 줌과 박자 효과가 뛰는 자리
  used=timeline.beat_grid(tl['beats'],self.fps,self.n);used=used[used<self.n-.19*self.fps];self.lastbeat=used[-1] if len(used) else self.n-1
  self.mark=Mark(o['watermark'],w,h) if o.get('watermark',{}).get('enabled') else None
  self.configs=[clean(timeline.config(o,s),o) for s in tl['shots']]
  self.tracks={};self.names={}
  need={}
  for n,(s,c,p,q) in enumerate(zip(tl['shots'],self.configs,self.cuts,self.cuts[1:])):
   if q<=a or p>=b or only is not None and n not in only:continue
   z=timeline.zones(o,s);key=self.key(s)
   if z or c['car']:need[key]=(z,c,max(s['start']+s['frames']-1,need[key][2] if key in need else 0))
  if any(c['car'] for _,c,_ in need.values()):
   from car_ai import session
   session()
  for key,(z,c,end) in need.items():
   self.names[key]=Path(key[0]).name;log(self.names[key]+' · 포인트 추적 중')
   self.tracks[key]=parts.Track(key[0],z,end,check,c)
   if self.tracks[key].lost:log(self.names[key]+' · 추적이 끊긴 포인트는 이후 숨깁니다.')
 def key(self,shot):return shot['file'],timeline.row_of(self.o['files'],shot)
 def source(self,ci):
  """클립 ci를 읽을 파일, AI 사본인지, 미리보기용 작은 사본인지. 완성 영상은 o['draft']가 없어 항상 원본을 씁니다.
  바퀴와 차량 부위는 원본의 픽셀 위치로 찾으므로 그 효과가 있는 클립도 원본을 씁니다."""
  s=self.tl['shots'][ci];file,ai=quality.source(s['file'],self.o.get('quality'),min(self.w,self.h))
  if self.o.get('draft') and not ai and self.key(s) not in self.tracks:
   c=self.configs[ci]
   if not any(k in wheels.NAMES for k in (*c['names'],*(r['name'] for r in c.get('ranges',())))):
    small=preview_copy.ready(file,self.o['draft'])
    if small:return small,False,True
  return file,ai,False
 def with_lead_in(self,positions):
  """Motion blur and echoes need earlier frames. When drawing starts inside such a clip, draw a few first."""
  current=None
  for i in positions:
   ci=self.at(i)
   if ci!=current and (effects.trail(self.now(ci,i)) or self.echoing(ci)):
    step=max(1,round(self.fps/24))
    for k in range(max(self.cuts[ci],i-5*step),i,step):yield k,False
   current=ci;yield i,True
 def at(self,i):
  """프레임 i의 클립 번호. 컷이 수백 개인 긴 영상에서도 빠르게 찾습니다."""
  return max(0,min(len(self.cuts)-2,bisect_right(self.cuts,i)-1))
 def now(self,ci,i):
  """Settings of clip ci at output frame i, with the effect ranges active there."""
  a,b=self.cuts[ci:ci+2];return effects.at_frame(self.configs[ci],i-a,b-a)
 def echoing(self,ci):
  """True when the clip shows echoes somewhere, so its pictures must be remembered from the start."""
  c=self.configs[ci];return aefx.ECHO in c['names'] or any(r['name']==aefx.ECHO for r in c.get('ranges',()))
 def plated(self,s,f,k):
  """Source frame k of a clip with the user's text on the licence plate. o['quick'] = only when the plate was found before."""
  cfg=plate.active(self.tl,s)
  if not cfg:return f
  name=Path(s['file']).name
  try:
   if s['file'] not in self.told and not self.o.get('quick'):self.told.add(s['file']);self.log(name+' · 번호판 찾는 중')
   t=plate.find(self.tl,s,self.check,not self.o.get('quick'))   # 직접 놓은 자리가 있으면 그 자리를 씁니다
  except ValueError as ex:
   if self.o.get('strict'):raise
   if 'plate' not in self.told:self.told.add('plate');self.log(str(ex)+' 문구 없이 계속합니다.')
   return f
  return plate.draw(f,t.at(k,cfg['least']),cfg,t.shape,self.plates,t.hand) if t and t.found else f
 def wheeled(self,ci,i,f,k,now):
  """원본 프레임 k에서 바퀴를 박자에 맞춰 돌리거나 꺾은 모습 (v1.2.5, wheels.py). 바퀴를 아직 찾지 않았고 o['quick']이면 그대로 둡니다."""
  if not wheels.used(now):return f
  s=self.tl['shots'][ci];cfg=self.configs[ci];a,b=self.cuts[ci:ci+2];size=b-a;h,w=f.shape[:2];ratio=(max if self.o['fit']=='중앙 크롭' else min)(self.w/w,self.h/h)*1.1
  for name in sorted(wheels.NAMES,key=lambda q:q==wheels.CLOSE):   # 클로즈업은 바퀴를 모두 돌린 다음에 키웁니다
   if name not in now['names']:continue
   if name==wheels.CLOSE and i>=wheels.closing(a,b,self.grid,self.fps):continue   # 차가 다 보인 뒤에는 할 일이 없습니다
   t=self.rolling.get((ci,name))
   if t is None:
    try:t=wheels.track(s['file'],s['start'],s['frames'],wheels.place(s,name),self.check,not self.o.get('quick'))
    except ValueError as ex:
     if self.o.get('strict'):raise
     if name not in self.told:self.told.add(name);self.log(str(ex)+' 바퀴 효과 없이 계속합니다.')
     continue
    if t is None:continue
    self.rolling[ci,name]=t
    if not (t.steered if name==wheels.STEER else t.wheels):self.log(f'클립 {ci+1} · '+('앞바퀴' if name==wheels.STEER else '바퀴')+"를 찾지 못했습니다. 비트 상자의 '바퀴 위치'에서 직접 정할 수 있습니다.")
   if name==wheels.CLOSE:f=self.close_up(ci,i,f,k,t,effects.power(now,name),ratio);continue
   # 구간으로 넣은 효과는 구간의 시작부터 움직이고, 구간이 끝나기 전에 원래 모습으로 돌아옵니다.
   r=next((r for r in reversed(cfg.get('ranges',())) if r['name']==name and r['a']<=i-a<effects.end(r,size)),None)
   u,v=(a+r['a'],a+effects.end(r,size)) if r else (a,b);p=(effects.power if name==wheels.STEER else effects.strong)(now,name)   # 앞바퀴는 실제 차가 꺾이는 각도까지만
   def angle(j):
    if name==wheels.ROLL:return t.way*wheels.roll(effects.boost(r['p']) if r else p,p,max(0,j-u),self.fps)
    return wheels.swing(name,cfg,p,self.grid,j,u,v,self.fps)*(min(1,(v-j)/(.2*self.fps)) if v<b else 1)
   f=wheels.draw(f,t,name,k,angle(i),angle(i-1),ratio)
  return f
 def close_up(self,ci,i,f,k,t,power,ratio):
  """'휠 클로즈업' (wheels.py). 클립 첫머리에 가장 큰 휠을 화면 가득 보여 주다가 차로 빠집니다."""
  a,b=self.cuts[ci:ci+2];s=self.tl['shots'][ci];end=wheels.closing(a,b,self.grid,self.fps);h,w=f.shape[:2];key=ci,'close'
  if key not in self.rolling:
   last=s['start']+min(s['frames']-1,int(s['frames']*effects.ramp(self.configs[ci],(end-a)/(b-a))) if effects.warped(self.configs[ci]) else int(s['frames']*(end-a)/(b-a)))
   q=self.rolling[key]=wheels.chosen(t,s['start'],last)
   if q is None and t.wheels:self.log(f'클립 {ci+1} · 클로즈업할 만큼 잘 보이는 휠이 없습니다. 옆에서 찍은 장면에 쓰거나 \'바퀴 위치\'에서 직접 정하세요.')
  q=self.rolling[key]
  if q is None or k-t.start not in q.rows:return f
  u,flip,now,old=wheels.closeup(i,a,end,self.fps,power);c,A,e=q.rows[k-t.start];step=u-wheels.closeup(i+1,a,end,self.fps,power)[0];r=ratio/1.1
  f=wheels.spin(f,q,q.show(k-t.start),c,A,e,now,old)   # 크게 보이므로 원본 크기에서 돌립니다
  return wheels.close(f,c,A,e,u,step,flip,power,r,(min(w,self.w/r),min(h,self.h/r)))
 def slide_in(self,g,ci,i):
  """Slices of the next scene, or a page turned over it. Like the other transitions it belongs to the clip before the cut."""
  name=next((k for k in aefx.OUT if k in self.configs[ci]['names']),None)
  if not name or ci+1>=len(self.configs):return g
  a,b=self.cuts[ci],self.cuts[ci+1];edge=min(round(aefx.OUT[name]*self.fps),(b-a)//2)
  if edge<1 or i<b-edge:return g
  if self.next is None or self.next[0]!=(ci+1,name):self.next=(ci+1,name),self.opening(ci+1)[0]
  return (aefx.slices if name==aefx.SLICE else aefx.page)(g,self.next[1],(i-(b-edge)+1)/(edge+1),effects.strong(self.configs[ci],name)*.01)
 def whip(self,ci,i):
  """Whip pan progress. It belongs to the clip before the cut and also moves the next clip in."""
  a,b=self.cuts[ci],self.cuts[ci+1];edge=min(round(effects.WHIP*self.fps),(b-a)//2)
  if edge<1:return {}
  if ci+1<len(self.configs) and '휩 팬' in self.configs[ci]['names'] and i>=b-edge:return dict(out=(i-(b-edge)+1)/edge)
  if ci and '휩 팬' in self.configs[ci-1]['names'] and i<a+edge:return dict(inn=1-(i-a)/edge,whip_power=effects.strong(self.configs[ci-1],'휩 팬'))
  return {}
 def zoom_car(self,g,ci,i):
  """Car zoom around a cut. Like a whip pan it belongs to the clip before the cut, and also moves the next clip in."""
  name=carzoom.NAME;a,b=self.cuts[ci],self.cuts[ci+1];half=(b-a)//2
  if ci+1<len(self.configs) and name in self.configs[ci]['names']:
   edge=min(round(carzoom.OUT*self.fps),half)
   if edge and i>=b-edge:
    if self.next is None or self.next[0]!=(ci+1,name):
     new,clear=self.opening(ci+1);mask,found=carzoom.cutout(clear,self.check);self.next=(ci+1,name),new,mask
     if not found:self.log(f'클립 {ci+2} · 차를 오려 내지 못해 화면 가운데를 확대합니다.')
    return carzoom.grow(g,*self.next[1:],(i-(b-edge)+1)/(edge+1),effects.strong(self.configs[ci],name))
  if ci and name in self.configs[ci-1]['names']:
   edge=min(round(carzoom.INN*self.fps),half)
   if edge and i<a+edge:return carzoom.settle(g,1-(i-a)/edge,effects.strong(self.configs[ci-1],name))
  return g
 def jump_car(self,g,ci,i):
  """차 점프 전환 (carjump.py). 컷 앞의 클립에 저장되고, 다음 클립은 착지한 흔들림과 먼지로 시작합니다."""
  name=carjump.NAME;a,b=self.cuts[ci],self.cuts[ci+1]
  def shot(n):s=self.tl['shots'][n];return s['file'],s['start'],self.w,self.h,self.o['fit'],repr(self.configs[n].get('color'))
  if ci and name in self.configs[ci-1]['names'] and i<a+min(round(carjump.INN*self.fps),round((b-a)*.6)):
   if self.landed is None or self.landed[0]!=ci:self.landed=ci,carjump.cut(self.opening(ci)[0],shot(ci),self.check)
   g=carjump.land(g,self.landed[1],(i-a)/self.fps,effects.strong(self.configs[ci-1],name)*.01,ci)
  if ci+1<len(self.configs) and name in self.configs[ci]['names']:
   edge=min(round(carjump.OUT*self.fps),round((b-a)*.8))
   if edge and i>=b-edge:
    p=(i-(b-edge)+1)/(edge+1)
    if self.next is None or self.next[0]!=(ci+1,name):
     new=self.opening(ci+1)[0];mask=carjump.cut(new,shot(ci+1),self.check);self.next=(ci+1,name),new,mask
     if mask is None:self.log(f'클립 {ci+2} · 차가 화면에서 많이 잘렸거나 찾지 못해 점프 없이 착지 효과만 넣습니다.')
    new,mask=self.next[1:]
    if mask is not None:
     # 솟아오르는 동안에는 지금 차 뒤에 가려지도록 지금 차도 찾습니다.
     start=(ci,b-edge);front=carjump.cut(g,(*shot(ci),i),self.check) if p<carjump.PEAK else None
     if front is not None and (self.below is None or self.below[0]!=start):self.below=start,carjump.box(front),True
     g=carjump.fly(g,new,mask,p,1/(edge+1),effects.strong(self.configs[ci],name)*.01,front,self.below[1] if self.below and self.below[0]==start else None)
  return g
 def through_part(self,g,ci,i):
  """Tail light or wheel transition. It also belongs to the clip before the cut."""
  a,b=self.cuts[ci],self.cuts[ci+1];half=(b-a)//2
  def chosen(n):return next((k for k in partcut.NAMES if k in self.configs[n]['names']),None)
  if ci+1<len(self.configs) and (name:=chosen(ci)):
   edge=min(round(partcut.OUT*self.fps),half)
   if edge and i>=b-edge:
    if self.next is None or self.next[0]!=(ci+1,name):
     new,_,mask=self.opening(ci+1,name);self.next=(ci+1,name),new,mask
    return partcut.draw(g,*self.next[1:],name,(i-(b-edge)+1)/(edge+1),effects.strong(self.configs[ci],name))
  if ci and (name:=chosen(ci-1)):
   edge=min(round(partcut.INN*self.fps),half)
   if edge and i<a+edge:return partcut.settle(g,.5*(1-(i-a)/edge),effects.strong(self.configs[ci-1],name))
  return g
 def jump(self,g,ci,i):
  """Warp jump. It belongs to the clip before the cut and also moves the next clip in."""
  g=self.replay(self.melt(self.burst(self.fall(self.angelic(g,ci,i),ci,i),ci,i),ci,i),ci,i);a,b=self.cuts[ci],self.cuts[ci+1];half=(b-a)//2;name=warps.JUMP
  edge=min(round(warps.OUT*self.fps),half)
  if edge and ci+1<len(self.configs) and name in self.configs[ci]['names'] and i>=b-edge:return warps.jump(g,(i-(b-edge)+1)/edge,effects.strong(self.configs[ci],name)*.01,False)
  edge=min(round(warps.INN*self.fps),half)
  if edge and ci and name in self.configs[ci-1]['names'] and i<a+edge:return warps.jump(g,1-(i-a)/edge,effects.strong(self.configs[ci-1],name)*.01,True)
  return g
 def angelic(self,g,ci,i):
  """다크엔젤 전환 (angel.py). 컷 앞의 클립에 저장되고, 차가 천사로 변했다가 다음 클립의 차로 돌아옵니다."""
  a,b=self.cuts[ci],self.cuts[ci+1]
  def chosen(n):return next((k for k in angel.NAMES if k in self.configs[n]['names']),None)
  def car():
   mask,found=self.car_mask(g,ci,i);return mask if found else None
  def missing():
   if 'angel' not in self.told:self.told.add('angel');self.log('천사 그림 파일(dark_angel.zip)이 없어 다크엔젤 전환 없이 계속합니다.')
  if ci+1<len(self.configs) and (name:=chosen(ci)):
   edge=max(1,min(round(angel.OUT*self.fps),round((b-a)*.8)))
   if i>=b-edge:
    if not angel.ready():missing();return g
    p=angel.CUT*(i-(b-edge)+1)/(edge+1);new=None
    if p>angel.CUT-.11:   # 컷 바로 앞에서 배경이 다음 장면으로 미리 넘어갑니다
     if self.next is None or self.next[0]!=(ci+1,name):self.next=(ci+1,name),self.opening(ci+1)[0]
     new=self.next[1]
    return angel.draw(g,car(),p,name,effects.strong(self.configs[ci],name)*.01,new)
  if ci and (name:=chosen(ci-1)):
   edge=max(1,min(round(angel.INN*self.fps),round((b-a)*.7)))
   if i<a+edge:
    if not angel.ready():missing();return g
    return angel.draw(g,car(),angel.CUT+(1-angel.CUT)*(i-a)/edge,name,effects.strong(self.configs[ci-1],name)*.01)
  return g
 def fall(self,g,ci,i):
  """블랙홀 전환 (warps.collapse). 컷 앞의 클립에 저장되고, 다음 클립은 가운데 점이 커지며 시작합니다."""
  a,b=self.cuts[ci],self.cuts[ci+1];half=(b-a)//2;name=warps.FALL
  edge=min(round(warps.FALL_OUT*self.fps),half)
  if edge and ci+1<len(self.configs) and name in self.configs[ci]['names'] and i>=b-edge:return warps.collapse(g,(i-(b-edge)+1)/edge,effects.strong(self.configs[ci],name)*.01,False)
  edge=min(round(warps.FALL_INN*self.fps),half)
  if edge and ci and name in self.configs[ci-1]['names'] and i<a+edge:return warps.collapse(g,1-(i-a)/edge,effects.strong(self.configs[ci-1],name)*.01,True)
  return g
 def burst(self,g,ci,i):
  """빛 폭발 전환 (negative.burst). 컷 앞의 클립에 저장되고, 다음 클립은 하얀 빛에서 터져 나옵니다."""
  a,b=self.cuts[ci],self.cuts[ci+1];half=(b-a)//2;name=negative.BURST
  edge=min(round(negative.OUT*self.fps),half)
  if edge and ci+1<len(self.configs) and name in self.configs[ci]['names'] and i>=b-edge:return negative.burst(g,(i-(b-edge)+1)/edge,effects.strong(self.configs[ci],name)*.01,False)
  edge=min(round(negative.INN*self.fps),half)
  if edge and ci and name in self.configs[ci-1]['names'] and i<a+edge:return negative.burst(g,1-(i-a)/edge,effects.strong(self.configs[ci-1],name)*.01,True)
  return g
 def melt(self,g,ci,i):
  """흐림 겹침 전환 (negative.melt). 컷 앞의 클립에 저장되고 다음 클립에서 끝납니다."""
  a,b=self.cuts[ci],self.cuts[ci+1];name=negative.MELT
  def edges(n):return tuple(max(1,min(round(v*self.fps),(self.cuts[k+1]-self.cuts[k])//2)) for v,k in ((negative.MELT_OUT,n),(negative.MELT_INN,n+1)))
  if ci+1<len(self.configs) and name in self.configs[ci]['names']:
   out,inn=edges(ci)
   if i>=b-out:
    if self.next is None or self.next[0]!=(ci+1,name):self.next=(ci+1,name),self.opening(ci+1)[0]
    return negative.melt(g,self.next[1],(i-(b-out)+1)/(out+inn+1),effects.strong(self.configs[ci],name)*.01)
  if ci and name in self.configs[ci-1]['names']:
   out,inn=edges(ci-1)
   if i<a+inn:
    if self.past is None or self.past[0]!=ci-1:self.past=ci-1,self.opening(ci-1,last=True)[0]
    return negative.melt(self.past[1],g,(i-a+out+1)/(out+inn+1),effects.strong(self.configs[ci-1],name)*.01)
  return g
 def replay(self,g,ci,i):
  """등장 반복 (negative.replay). 컷 앞의 클립 끝에서 다음 장면의 첫 화면이 세 번 나타납니다. 짧은 클립에서는 횟수를 줄입니다."""
  a,b=self.cuts[ci],self.cuts[ci+1];name=negative.REPLAY
  if ci+1>=len(self.configs) or name not in self.configs[ci]['names']:return g
  k=min(len(self.grid)-1,max(1,int(np.searchsorted(self.grid,b))));gap=negative.rhythm((self.grid[k]-self.grid[k-1])/self.fps) if len(self.grid)>1 else .2
  step=gap*self.fps;count=min(negative.TIMES,int((b-a)*.8/step));begin=b-count*step
  if i<begin or not count:return g
  if self.next is None or self.next[0]!=(ci+1,name):self.next=(ci+1,name),self.opening(ci+1)[0]
  n=min(count-1,int((i-begin)/step));return negative.replay(self.next[1],(i-begin-n*step)/self.fps,gap,n,effects.strong(self.configs[ci],name)*.01)
 def turned(self,g,ci,i):
  """Turning match cut and the walk around the car. They belong to the clip before the cut and are finished by the next clip."""
  half=(self.cuts[ci+1]-self.cuts[ci])//2
  for way in (spin,orbit):g=self.turn_by(way,g,ci,i,half)
  return g
 def turn_by(self,way,g,ci,i,half):
  name=way.NAME;edge=min(round(way.OUT*self.fps),half)
  if edge and ci+1<len(self.configs) and name in self.configs[ci]['names'] and i>=self.cuts[ci+1]-edge:
   if self.next is None or self.next[0]!=(ci+1,name):self.next=(ci+1,name),self.opening(ci+1)[0]
   a,b,turn=self.partners(ci,name);return way.draw(g,a,b,(i-(self.cuts[ci+1]-edge)+1)/(edge+1),effects.strong(self.configs[ci],name)*.01,turn,self.next[1])
  edge=min(round(way.INN*self.fps),half)
  if edge and ci and name in self.configs[ci-1]['names'] and i<self.cuts[ci]+edge:
   a,b,turn=self.partners(ci-1,name);return way.draw(g,b,a,1-(i-self.cuts[ci]+1)/(edge+1),effects.strong(self.configs[ci-1],name)*.01,turn)
  return g
 def rolled(self,g,ci,i):
  """Block turning sideways or up and down. It belongs to the clip before the cut and is finished by the next clip."""
  a,b=self.cuts[ci],self.cuts[ci+1];half=(b-a)//2
  def edges(n):return tuple(min(round(v*self.fps),(self.cuts[k+1]-self.cuts[k])//2) for v,k in ((cube.OUT,n),(cube.INN,n+1)))
  if ci+1<len(self.configs) and (name:=cube.chosen(self.configs[ci])):
   out,_=edges(ci)
   if out and i>=b-out:
    if self.next is None or self.next[0]!=(ci+1,name):self.next=(ci+1,name),self.opening(ci+1)[0]
    return cube.draw(g,self.next[1],.5*(i-(b-out)+.5)/out,.5/out,name,cube.way(self.configs,ci),effects.strong(self.configs[ci],name)*.01)
  if ci and (name:=cube.chosen(self.configs[ci-1])):
   _,inn=edges(ci-1)
   if inn and i<a+inn:
    if self.past is None or self.past[0]!=ci-1:self.past=ci-1,self.opening(ci-1,last=True)[0]
    return cube.draw(self.past[1],g,.5+.5*(i-a+.5)/inn,.5/inn,name,cube.way(self.configs,ci-1),effects.strong(self.configs[ci-1],name)*.01)
  return g
 def partners(self,ci,name):
  """Places of the cars before and after the cut behind clip ci, and the way to turn. The turn follows the movement of the picture, or for the walk around the car the angles from which it is seen."""
  key=ci,name
  if key not in self.pairs:
   rows=[]
   for s,k in ((self.tl['shots'][ci],-1),(self.tl['shots'][ci+1],0)):
    try:rows.append(relation.moment(s['file'],s['start']+(s['frames']-1 if k else 0),read_info(s['file']),(self.w,self.h),self.o['fit'],self.check))
    except (ValueError,OSError,cv.error):rows.append(relation.PLAIN)   # turns around the middle instead
   if name==orbit.NAME:turn=relation.direction(*(relation.view(s['file'],s['start']+s['frames']//2,read_info(s['file']),self.check) for s in self.tl['shots'][ci:ci+2]))
   else:turn=-1 if rows[0]['flow'][0]>=0 else 1
   self.pairs[key]=*(spin.place(m['car']) for m in rows),turn
  return self.pairs[key]
 def rushing(self,g,now,ci,i,beat,dt):
  """Streaks behind the car. The car is looked for a few times per second, because that is the slow part."""
  v=drive.level(now,beat,dt)*effects.strong(now,drive.RUSH)*.01
  return drive.rush(g,self.car_mask(g,ci,i)[0],v) if v>=.02 else g
 def swapped(self,g,now,ci,i,beat,dt,period):
  """차 배경 반전과 바퀴 차 배경 점등 (negative.py)의 지금 단계와 차의 마스크. 그릴 것이 없으면 빈 dict."""
  a,b=self.cuts[ci:ci+2];r=next((r for r in reversed(self.configs[ci].get('ranges',())) if r['name'] in negative.STAGES and r['a']<=i-a<effects.end(r,b-a)),None)
  which=negative.stage(now,beat,dt,period,(i-a-(r['a'] if r else 0))/self.fps)
  if not which:return {}
  name,which=which
  if which==negative.WHEEL:
   if (disc:=self.wheel_mask(g,ci,i)) is not None:return dict(swap=(disc,which,name))
   which=negative.CAR   # 바퀴를 찾지 못하면 차가 조금 더 오래 반전됩니다
  self.car_mask(g,ci,i);mask=self.car[3]   # 차를 찾은 장면의 마스크만. 타원으로 대신한 것은 쓰지 않습니다
  if mask is None and negative.SWAP not in self.told:self.told.add(negative.SWAP);self.log(f'클립 {ci+1} · 차를 오려 내지 못한 장면은 화면 전체를 반전합니다.')
  return dict(swap=(None if mask is None else negative.crisp(mask),which,name))
 def wheel_mask(self,g,ci,i):
  """바퀴(타이어까지)의 마스크, 없으면 None. car_mask처럼 1초에 열두 번만 찾고, 잠깐 놓치면 앞의 것을 씁니다."""
  key=ci,i//max(1,round(self.fps/12))
  if self.round is None or self.round[0]!=key:
   try:found=[wheels.ellipse(p) for p in wheels.boxed(g)]
   except (ValueError,OSError,ImportError,cv.error) as ex:
    found=[]
    if negative.WHEEL not in self.told:self.told.add(negative.WHEEL);self.log(str(ex)+' 바퀴 점등 없이 계속합니다.')
   m=np.zeros((self.h,self.w),np.uint8)
   for c,S in found:cv.fillPoly(m,[np.rint(wheels.outline(c,S*wheels.TIRE**2)*16).astype(np.int32)],255,cv.LINE_AA,4)
   old=self.round[1] if self.round and self.round[0][0]==ci else None
   self.round=key,m.astype(np.float32)/255 if found else old
  return self.round[1]
 def car_mask(self,g,ci,i):
  """차의 부드러운 마스크와 차를 찾았는지. 찾는 일이 느려서 1초에 열두 번만 찾습니다. 배경 질주와 차 배경 반전이 함께 씁니다."""
  step=max(1,round(self.fps/12));key=ci,i//step
  if self.car is None or self.car[0]!=key:
   mask,found=carzoom.cutout(g,self.check);real=mask if found else None
   if self.car and self.car[0][0]==ci:
    old=self.car[3]
    if old is not None:real=cv.addWeighted(old,.4,mask,.6,0) if found else old
    # Within a clip the outline changes softly, and a picture where the car is missed keeps the last outline.
    if found or not self.car[2]:mask=cv.addWeighted(self.car[1],.4,mask,.6,0)
    else:mask,found=self.car[1:3]
   self.car=key,mask,found,real
  return self.car[1:3]
 def opening(self,ci,part=None,last=False):
  """First picture of clip ci with its colours and beat zoom, but without its other effects.
  Also the same picture before a change of colour, or with part the place of the car part as a mask. last = the last picture of the clip instead."""
  s=self.tl['shots'][ci];i=self.cuts[ci];k=s['start']
  if last:size=self.cuts[ci+1]-i;i+=size-1;k+=int((size-1)*s['frames']/size)
  file,ai,small=self.source(ci);cap=cv.VideoCapture(file)
  try:
   cap.set(cv.CAP_PROP_POS_FRAMES,k);ok,f=cap.read()
  finally:cap.release()
  if not ok:raise ValueError('프레임을 읽을 수 없습니다. '+Path(s['file']).name)
  f=self.wheeled(ci,i,self.plated(s,f,k),k,self.now(ci,i))   # 전환에 보이는 첫 장면과 끝 장면의 바퀴도 이어지게
  beat=max(0,int(np.searchsorted(self.grid,i,side='right'))-1)
  g=corrected(f,self.w,self.h,self.o,ai,small);big=dict(big=wide(f,self.w,self.h,self.o,ai,small));cfg=self.configs[ci];keep=[k for k in cfg['names'] if k==effects.night.NAME];plain=dict(cfg,names=keep);dt=(i-self.grid[beat])/self.fps
  first=[k for k in reveal.NAMES if k in cfg['names']];clear=motion(g,plain,beat,dt,self.o,big)
  new=motion(g,dict(plain,names=keep+first),beat,dt,self.o,self.age(ci,i)) if first else clear
  if not part:return new,clear
  # Move the mask with the same zoom and tilt as the picture.
  # 전환에 보이는 다음 장면도 밤으로 보이게 밤 분위기(keep)는 남기고, 마스크에는 쓰지 않습니다.
  def shape(m):return motion(m,dict(plain,names=[],color={}),beat,dt,self.o)
  p,how=partcut.outline(s,part,None if ai or small else f);m=shape(partcut.place(p,f.shape[1],f.shape[0],self.w,self.h,self.o['fit'])) if how else None
  if m is None or not partcut.usable(m):
   m=partcut.middle(part,self.w,self.h);self.log(f'클립 {ci+1} · {part}의 위치를 찾지 못해 화면 가운데를 사용합니다. 타임라인 편집의 위치 지정으로 정할 수 있습니다.')
  return new,clear,m[:,:,0].astype(np.float32)/255
 def age(self,ci,i):
  """Seconds since the clip began, and its length."""
  a,b=self.cuts[ci:ci+2];return dict(age=(i-a)/self.fps,length=(b-a)/self.fps)
 def twin(self):
  """같은 설정으로 다른 구간을 그리는 일꾼. 그리는 동안 바뀌는 값만 따로 가집니다."""
  t=copy.copy(self);t.first=t.next=t.car=t.past=t.landed=t.below=t.round=None;t.plates={};t.pairs={};return t
 def parts(self):
  """따로 그려도 결과가 같은 구간의 시작과 끝. 어차피 원본 파일을 새로 여는 컷에서만 나눕니다."""
  shots=self.tl['shots'];least=self.fps//2;rows=[0]
  for k in range(1,len(shots)):
   if self.key(shots[k])!=self.key(shots[k-1]) and self.cuts[k]-rows[-1]>=least:rows.append(self.cuts[k])
  return list(zip(rows,rows[1:]+[self.n]))
 def all_frames(self):
  """완성 영상의 모든 프레임을 순서대로. 가능하면 여러 코어로 나누어 그립니다."""
  parts=self.parts();count=min(reading.workers(self.w*self.h*3),len(parts))
  # 부품 자동 점등과 번호판 문구는 앞에서 그린 화면을 이어받으므로 한 줄로 그립니다.
  if count<2 or any(t.auto for t in self.tracks.values()) or any(plate.active(self.tl,s) for s in self.tl['shots']):return self.frames(range(self.n))
  return reading.ordered(lambda p:self.twin().frames(range(*p)),parts,count,self.w*self.h*3)
 def frames(self,positions):
  o=self.o;fps=self.fps;n=self.n;grid=self.grid;w=self.w;h=self.h
  cap=None;source=None;current=-1;last=-1;f=frame=big=None
  trail=None;before=0;echo=None
  try:
   for i,emit in self.with_lead_in(positions):
    self.check()
    ci=self.at(i)
    if ci!=current:
     shot=self.tl['shots'][ci];cfg=self.configs[ci];key=self.key(shot);current=ci;trail=None;echo=aefx.Echo() if self.echoing(ci) else None
     a,b=self.cuts[ci],self.cuts[ci+1];start,span=shot['start'],shot['frames']
     file,ai,small=self.source(ci)   # 같은 영상이라도 클립에 따라 원본이나 작은 사본을 씁니다
     if (key,file)!=source:
      if cap is not None:cap.release()
      cap=cv.VideoCapture(file);source=key,file;last=-1
     if start<last or start>last+max(1,cap.get(cv.CAP_PROP_FPS))*2:
      cap.set(cv.CAP_PROP_POS_FRAMES,start);last=start-1
    held=a+effects.hold(cfg,i-a,fps,b-a);now=self.now(ci,i)
    if effects.warped(cfg):k=start+min(span-1,int(effects.ramp(cfg,(held-a)/(b-a))*span))
    else:k=start+min(span-1,int((held-a)*span/(b-a)))
    if k>last:
     for _ in range(last+1,k):cap.grab()
     ok,f=cap.read()
     if not ok:raise ValueError('프레임을 읽을 수 없습니다. '+Path(shot['file']).name)
     f=self.plated(shot,f,k)
     frame=None if key in self.tracks else corrected(f,w,h,o,ai,small);last=k;big=wide(f,w,h,o,ai,small)
    g=frame;deep=big   # deep = 이 프레임의 줌에 쓸 큰 그림
    beat=max(0,int(np.searchsorted(grid,i,side='right'))-1)
    dt=(i-grid[beat])/fps
    if key in self.tracks:
     period=(grid[beat+1]-grid[beat])/fps if beat+1<len(grid) else 60/o['bpm']
     lit=self.wheeled(ci,i,self.tracks[key].light(f,k,cfg,beat,dt,period),k,now);g=corrected(lit,w,h,o,ai);deep=wide(lit,w,h,o,ai)
    elif wheels.used(now):lit=self.wheeled(ci,i,f,k,now);g=corrected(lit,w,h,o,ai);deep=wide(lit,w,h,o,ai)
    gap=(grid[beat+1]-grid[beat])/fps if beat+1<len(grid) else 60/o['bpm']
    flip=self.swapped(g,now,ci,i,beat,dt,gap)   # 배경이 번지기 전의 그림에서 차를 찾습니다
    still=g;g=self.rushing(g,now,ci,i,beat,dt)
    if g is not still:deep=None   # 배경 질주를 그린 화면은 큰 그림에 없습니다
    g=motion(g,now,beat,dt,o,dict(i=i,t=i/fps,fps=fps,period=gap,big=deep,**flip,**self.whip(ci,i),**self.age(ci,i)))
    if effects.trail(now):
     if trail is None:trail=g.astype(np.float32)
     else:cv.accumulateWeighted(g,trail,1-math.exp(-(i-before)/fps/effects.trail(now)))
     before=i;g=cv.convertScaleAbs(trail) if emit else g
    else:trail=None
    if echo:g=echo.add(g,i,fps,effects.strong(now,aefx.ECHO)*.01 if aefx.ECHO in now['names'] else 0,emit)
    if not emit:continue
    if drive.GAUGE in now['names']:
     period=(grid[beat]-grid[beat-1])/fps if beat else 60/o['bpm']
     g=drive.gauge(g,drive.rpm(beat,dt,period),ci%drive.GEARS+1,effects.power(now,drive.GAUGE)*.01,self.tl.get('gauge'))
    g=self.rolled(self.turned(self.slide_in(self.jump(self.through_part(self.jump_car(self.zoom_car(g,ci,i),ci,i),ci,i),ci,i),ci,i),ci,i),ci,i)
    if o['flash']:
     alpha=.93*math.exp(-((i-self.lastbeat)/(.067*fps))**2)
     if alpha>.001:g=cv.convertScaleAbs(g,alpha=1-alpha,beta=255*alpha)
    if i==0:self.first=g.copy()
    if self.tl['loop'] and not self.tl['closed'] and n-i<=.14*fps:
     if self.first is None:
      opening=Composer(o,self.tl,w,h,0,1,self.check)
      for _ in opening.frames([0]):pass
      self.first=opening.first
     v=(n-1-i)/(.14*fps);v=v*v*(3-2*v)
     g=cv.addWeighted(g,v,self.first,1-v,0)
    # Extra scenes made with HyperFrames cover the clips and their effects.
    if self.tl.get('films'):g=hyper.draw(g,self.tl['films'],i)
    # Text stays on top of every effect. The logo is drawn last.
    if self.tl.get('titles'):g=titles.draw(g,self.tl['titles'],i,fps,dt if dt>=0 else 9)
    if self.mark:g=self.mark.apply(g.copy() if g is frame else g,i/n)
    yield g
  finally:
   if cap is not None:cap.release()

def run(o,log=print,progress=lambda p:None,cancel=lambda:False,planned=lambda tl:None,ask=None):
 """Export one MP4. Uses o['timeline'] as edited, or plans a new one and reports it to planned."""
 out=check_output(o);label=new_label();target=out/(label+'.mp4')
 def check():
  if cancel():raise InterruptedError('취소했습니다.')
 tl=o.get('timeline')
 if tl:
  lost=sorted({Path(s['file']).name for s in tl['shots'] if not Path(s['file']).is_file()})
  if lost:raise ValueError('타임라인의 원본 영상을 찾을 수 없습니다. '+', '.join(lost)[:200])
  if any(not Path(r['dir']).is_dir() for r in tl.get('films',()) if r['on']):log('추가 장면 파일이 없어 그 장면은 빼고 만듭니다.')
  log('타임라인 음원 준비 중');x=load_audio(tl)
 else:
  tl,x=plan(o,log,progress,cancel,label,ask);planned(tl)
 check()
 fps=tl['fps'];n=fps*tl['duration'];w,h=dims(o['ratio'],o['resolution']);cuts=timeline.cuts(tl)
 with tempfile.TemporaryDirectory(prefix='.beatcut-',dir=out) as td:
  tmp=Path(td);wav=tmp/'track.wav';mp4=tmp/'edit.mp4'
  writeaudio(wav,finish_audio(o,tl,x));progress(6)
  tempo=round(60/np.median(np.diff(tl['beats'])),1)
  log(f'{tempo} BPM · {len(cuts)-1}컷 · {w}×{h} · {fps}fps')
  art=Composer(o,tl,w,h,check=check,log=log)
  plain=sum(not quality.source(f,quality.AI,min(w,h))[1] for f in {s['file'] for s in tl['shots']}) if o.get('quality')==quality.AI else 0
  log(f"{'타임라인' if o.get('timeline') else o.get('order','순차')} · {len(cuts)-1}컷 · 영상 출력 중{f' · 기본 보정 {plain}개' if plain else ''}")
  shots=[dict(index=s['index'],file=Path(s['file']).name,start=s['start'],frames=s['frames'],effects=c) for s,c in zip(tl['shots'],art.configs)]
  # style: 업로드 문구 추천(posting.py)이 읽는 장르. 내 음악이나 원래 소리이면 비워 둡니다.
  (tmp/'beats.json').write_text(json.dumps(dict(style=o.get('style','') if o['mode'] in (MODES[0],MODES[3]) else '',zones=o.get('zones',[]),order=o.get('order','순차'),shots=shots,estimated_bpm=tempo,beats=tl['beats'],cuts=cuts,fps=fps),indent=2))
  args=[FF,'-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','pipe:0','-i',str(wav),'-map','0:v:0','-map','1:a:0','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast','-threads','5','-crf',str(PACK[bool(o.get('lightpack'))]),'-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart',str(mp4)]
  proc=sp.Popen(args,stdin=sp.PIPE,stderr=sp.PIPE,creationflags=HIDE);drawn=art.all_frames()
  try:
   for i,g in enumerate(drawn):
    proc.stdin.write(g.tobytes())
    if i%max(1,fps//4)==0:progress(6+92*(i+1)/n)
   proc.stdin.close()
   if proc.wait()!=0:raise RuntimeError(proc.stderr.read().decode(errors='replace')[-400:])
  finally:
   if proc.poll() is None:proc.kill();proc.wait()
   drawn.close()   # 취소하거나 실패해도 그리던 일꾼을 멈춥니다
  check();verify=cv.VideoCapture(str(mp4))
  ok=verify.isOpened() and int(verify.get(7))==n and abs(verify.get(5)-fps)<.01
  verify.release()
  if not ok:raise ValueError('완성본 프레임 수 확인에 실패했습니다.')
  for key,tr in art.tracks.items():
   if tr.auto and not tr.auto.total:log(art.names[key]+'에서 선택한 부품을 찾지 못했습니다.')
  os.replace(mp4,target)
  if tl['mode']==MODES[0]:
   # The library keeps the song without the equalizer, so using it again does not apply it twice.
   if equalizer.active(o.get('eq')):writeaudio(wav,finish_audio(dict(o,eq=None),tl,x))
   shutil.move(wav,music_dir(o,out)/(label+'.wav'))   # the shared folder may be on another drive
   from tracks import remember
   try:remember(music_dir(o,out))
   except OSError:pass
  os.replace(tmp/'beats.json',out/(label+'.json'))
  progress(100);log('완료 · '+target.name);return target
