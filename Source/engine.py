import parts
import effects
from watermark import Mark
from sequence import arrange
from mix_voice import soundtrack
from music import *
def read_info(path):
 v=cv.VideoCapture(str(path))
 rate=v.get(cv.CAP_PROP_FPS);count=int(v.get(cv.CAP_PROP_FRAME_COUNT))
 ok,_=v.read();v.release()
 if not ok or not 0<rate<500 or count<1:raise ValueError('영상 정보를 읽을 수 없습니다. '+Path(path).name)
 return rate,count
def fit(f,w,h,mode):
 ih,iw=f.shape[:2]
 def scale(r):
  return cv.resize(f,(max(1,round(iw*r)),max(1,round(ih*r))),interpolation=cv.INTER_AREA if r<1 else cv.INTER_LINEAR)
 def cover():
  u=scale(max(w/iw,h/ih));y=(len(u)-h)//2;x=(u.shape[1]-w)//2
  return u[y:y+h,x:x+w].copy()
 if mode=='중앙 크롭' or abs(iw/ih-w/h)<.002:return cover()
 fg=scale(min(w/iw,h/ih));bg=cv.resize(cv.GaussianBlur(cv.resize(cover(),(72,100)),(17,17),6),(w,h))//2
 y=(h-len(fg))//2;x=(w-fg.shape[1])//2;bg[y:y+len(fg),x:x+fg.shape[1]]=fg
 return bg
def motion(g,cfg,beat,dt,o):
     h,w=g.shape[:2];amount=o['amount']/100
     env=math.exp(-max(0,dt)*12) if dt>=0 else 0
     scale=1 if cfg['mute'] else 1+amount*(.10*env+(.045 if o['shake'] else 0))
     tilt=amount*env*1.6*(-1)**beat if o['shake'] else 0
     if scale>1.0001:
      m=cv.getRotationMatrix2D((w/2,h/2),tilt,scale)
      if o['shake']:m[:,2]+=[tilt*w*.009,math.sin(56*dt)*env*amount*h*.018]
      g=cv.warpAffine(g,m,(w,h),borderMode=cv.BORDER_REFLECT_101)
     g=effects.apply(g,cfg,beat,dt)
     return g

def run(o,log=print,progress=lambda p:None,cancel=lambda:False):
 files=o['files'];fps=o['fps'];duration=o['duration'];mode=MODES.index(o['mode'])
 if not files:raise ValueError('영상을 추가하세요.')
 if not 5<=duration<=90 or not 70<=o['bpm']<=200:raise ValueError('길이는 5~90초, BPM은 70~200으로 설정하세요.')
 if not o['out'].strip():raise ValueError('저장 위치를 선택하세요.')
 if mode==1 and not Path(o['music']).is_file():raise ValueError('음악 파일을 선택하세요.')
 w,h=dims(o['ratio'],o['resolution']);n=fps*duration
 mark=Mark(o['watermark'],w,h) if o.get('watermark',{}).get('enabled') else None
 out=Path(o['out']);out.mkdir(exist_ok=True,parents=True)
 if shutil.disk_usage(out).free<350*1024**2:raise ValueError('저장 공간이 부족합니다.')
 if any(isinstance(c,dict) and c.get('car') for c in [o.get('fx'),*o.get('fx_rows',[])]):
  from car_ai import session
  session()
 info=[read_info(p) for p in files]
 sp.run([FF,'-version'],stdout=sp.DEVNULL,stderr=sp.DEVNULL,check=True,creationflags=HIDE)
 label='BeatCut_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:4]
 target=out/(label+'.mp4')
 def check():
  if cancel():raise InterruptedError('취소했습니다.')
 check()
 with tempfile.TemporaryDirectory(prefix='.beatcut-',dir=out) as td:
  tmp=Path(td);wav=tmp/'track.wav';mp4=tmp/'edit.mp4'
  if mode==0:
   log('음악 작곡 중');x,beats=compose(duration,o['bpm'],o['style'])
  else:
   if mode==3:
    log('음원 준비 중');path=soundtrack(out/(label+'_ElevenLabs.mp3'),o)
   else:path=o['music'] if mode==1 else files[0]
   log('음악 분석 중');x=fit_audio(decode(path,duration),RATE*duration,o['loop']);beats=analyze(x,o['bpm'])
  check()
  if mode==0 and not o['loop']:x[-12000:]*=np.linspace(1,0,12000)[:,None]
  if len(beats)<2:beats=np.arange(0,duration,60/o['bpm'])
  x=x*(o.get('volume',100)/100)
  if o.get('breakend') and len(beats):
   b=next((b for b in reversed(beats) if b<duration-.19),duration-.4)
   x=x*np.clip(1-(np.arange(len(x))/RATE-b-.07)/.12,0,1)[:,None]
  writeaudio(wav,x);progress(6)
  step=o['step'];grid=np.unique(np.clip(np.rint(beats*fps).astype(int),0,n-1))
  if grid[0]>.20*fps:grid=np.r_[0,grid]
  cuts=[0]+([int(k) for k in grid[step::step] if .15*fps<k<n-.15*fps] if step else [])+[n]
  tempo=round(60/np.median(np.diff(beats)),1)
  log(f'{tempo} BPM · {len(cuts)-1}컷 · {w}×{h} · {fps}fps')
  plan=arrange(o,info,cuts,x,RATE,log,check)
  rows=o.get('fx_rows',[])
  configs=[effects.clean((rows[j] if j<len(rows) else None) or o.get('fx')) for j in range(len(files))]
  regions=o.get('zones',[]);tracks={}
  for j,c in enumerate(configs):
   z=regions[j] if j<len(regions) else []
   used=[q['start']+q['frames']-1 for q in plan if q['index']==j]
   if (z or c['car']) and used:
    log(f'{j+1}번 영상 · 포인트 추적 중')
    tracks[j]=parts.Track(files[j],z,max(used),check,c)
    if tracks[j].lost:log(f'{j+1}번 영상 · 추적이 끊긴 포인트는 이후 숨깁니다.')
  for shot in plan:shot['effects']=configs[shot['index']]
  log(f"{o.get('order','순차')} · {len(plan)}컷 · 영상 출력 중")
  (tmp/'beats.json').write_text(json.dumps(dict(zones=regions,order=o.get('order','순차'),shots=plan,estimated_bpm=tempo,beats=beats.tolist(),cuts=cuts,fps=fps),indent=2))
  args=[FF,'-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','pipe:0','-i',str(wav),'-map','0:v:0','-map','1:a:0','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast','-threads','5','-crf','17','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart',str(mp4)]
  proc=sp.Popen(args,stdin=sp.PIPE,stderr=sp.PIPE,creationflags=HIDE)
  amount=o['amount']/100;first=None;lastbeat=grid[grid<n-.19*fps][-1] if np.any(grid<n-.19*fps) else n-1
  cap=None;current=-1;last=-1
  try:
   for ci,(a,b) in enumerate(zip(cuts,cuts[1:])):
    cfg=plan[ci]['effects']
    idx=plan[ci]['index'];rate,count=info[idx]
    if idx!=current:
     if cap is not None:cap.release()
     cap=cv.VideoCapture(str(files[idx]));current=idx;last=-1
    span=plan[ci]['frames'];start=plan[ci]['start']
    if start<last or start>last+rate*2:
     cap.set(cv.CAP_PROP_POS_FRAMES,start);last=start-1
    for i in range(a,b):
     check()
     k=start+min(span-1,int((i-a)*span/(b-a)))
     if k>last:
      for _ in range(last+1,k):cap.grab()
      ok,f=cap.read()
      if not ok:raise ValueError('프레임을 읽을 수 없습니다. '+Path(files[idx]).name)
      frame=None if idx in tracks else fit(f,w,h,o['fit']);last=k
     g=frame
     beat=max(0,int(np.searchsorted(grid,i,side='right'))-1)
     dt=(i-grid[beat])/fps
     if idx in tracks:g=fit(tracks[idx].light(f,k,cfg,beat,dt,(grid[beat+1]-grid[beat])/fps if beat+1<len(grid) else 60/o['bpm']),w,h,o['fit'])
     g=motion(g,cfg,beat,dt,o)
     if o['flash']:
      alpha=.93*math.exp(-((i-lastbeat)/(.067*fps))**2)
      if alpha>.001:g=cv.convertScaleAbs(g,alpha=1-alpha,beta=255*alpha)
     if i==0:first=g.copy()
     if o['loop'] and o.get('closing') is None and n-i<=.14*fps:
      v=(n-1-i)/(.14*fps);v=v*v*(3-2*v)
      g=cv.addWeighted(g,v,first,1-v,0)
     if mark:g=mark.apply(g.copy() if g is frame else g,i/n)
     proc.stdin.write(g.tobytes())
     if i%max(1,fps//4)==0:progress(6+92*(i+1)/n)
   proc.stdin.close()
   if proc.wait()!=0:raise RuntimeError(proc.stderr.read().decode(errors='replace')[-400:])
  finally:
   if cap is not None:cap.release()
   if proc.poll() is None:proc.kill();proc.wait()
  check();verify=cv.VideoCapture(str(mp4))
  ok=verify.isOpened() and int(verify.get(7))==n and abs(verify.get(5)-fps)<.01
  verify.release()
  if not ok:raise ValueError('완성본 프레임 수 확인에 실패했습니다.')
  for j,tr in tracks.items():
   if tr.auto and not tr.auto.total:log(f'{j+1}번 영상에서 선택한 부품을 찾지 못했습니다.')
  os.replace(mp4,target)
  if mode==0:
   os.replace(wav,out/(label+'.wav'))
   from tracks import remember
   try:remember(out)
   except OSError:pass
  os.replace(tmp/'beats.json',out/(label+'.json'))
  progress(100);log('완료 · '+target.name);return target
