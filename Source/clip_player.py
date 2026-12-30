"""Plays one source video with its sound inside the main window. FFmpeg decodes, so large phone videos stay smooth."""
import queue,subprocess as sp,tempfile,threading,time
from pathlib import Path
import cv2 as cv,numpy as np
import soundmeter   # 소리를 틀고 LED로 보여 줌
from music import APP,FF,HIDE

FPS=24
class ClipPlayer:
 def __init__(self,w,show,ended):
  """show(image) draws one BGR frame. ended(message) is called when playing stops; message is empty unless it failed."""
  self.w=w;self.show=show;self.ended=ended;self.path=None;self.event=None;self.job=None;self.temp=None;self.procs=[];self.at=self.length=0;self.zero=None;self.size=2,2
 def stop(self,message=''):
  """Safe to call at any time."""
  if self.event is None:return
  self.event.set();self.event=self.path=None
  if self.job:self.w.after_cancel(self.job);self.job=None
  soundmeter.stop()
  for p in self.procs:
   if p.poll() is None:p.kill()
  # The sound file is removed after FFmpeg has let go of it.
  temp,procs=self.temp,self.procs;self.temp=None;self.procs=[]
  def clean():
   for p in procs:p.wait()
   if temp:temp.cleanup()
  threading.Thread(target=clean,daemon=True).start();self.ended(message)
 def where(self):
  """(지금 위치, 전체 길이) 초. 재생 중이 아니거나 길이를 모르면 None."""
  if self.event is None or not self.length:return None
  return min(self.length,self.at+(time.perf_counter()-self.zero if self.zero else 0)),self.length
 def seek(self,at):
  """at초부터 다시 틉니다. FFmpeg가 그 자리부터 새로 풉니다."""
  if self.event is not None:self.play(self.path,*self.size,max(0,min(at,self.length-.5)))
 def play(self,path,width,height,at=0):
  if not at:   # 위치를 옮길 때는 이미 아는 길이를 씁니다
   v=cv.VideoCapture(str(path));rate=v.get(cv.CAP_PROP_FPS);self.length=max(0,v.get(cv.CAP_PROP_FRAME_COUNT)/rate) if rate>0 else 0;v.release()
  self.stop();ev=self.event=threading.Event();self.path=path;self.at=at;self.zero=None;self.size=width,height
  skip=['-ss',f'{at:.3f}'] if at else []
  w,h=max(2,width//2*2),max(2,height//2*2);frames=queue.Queue(FPS);state=dict(sound=None,error='')
  self.temp=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True);wav=Path(self.temp.name)/'clip.wav'
  def start(args,**k):
   p=sp.Popen([FF,'-v','error','-nostdin','-y',*args],stdin=sp.DEVNULL,creationflags=HIDE,**k);self.procs.append(p);return p
  try:
   # The picture is made small by FFmpeg already. 24 frames a second are enough to check a clip.
   video=start([*skip,'-i',str(path),'-map','0:v:0','-an','-vf',f'fps={FPS},scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x101419,setsar=1','-f','rawvideo','-pix_fmt','bgr24','-'],stdout=sp.PIPE,stderr=sp.DEVNULL)
   audio=start([*skip,'-i',str(path),'-map','0:a:0','-vn','-ac','2','-ar','44100',str(wav)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
  except OSError:self.stop('영상을 재생할 수 없습니다.');return
  def put(x):
   while not ev.is_set():
    try:frames.put(x,timeout=.1);return
    except queue.Full:pass
  def read():
   size=w*h*3
   while not ev.is_set():
    data=video.stdout.read(size)
    if len(data)<size:break
    put(np.frombuffer(data,np.uint8).reshape(h,w,3))
   put(None)
  threading.Thread(target=read,daemon=True).start()
  def begin():
   # Picture and sound start together. A video without sound plays silently.
   self.job=None
   if audio.poll() is None or not frames.full() and video.poll() is None:self.job=self.w.after(30,begin);return
   if audio.returncode==0 and wav.is_file() and wav.stat().st_size>1000:soundmeter.play(wav)
   zero=self.zero=time.perf_counter();count=[0]
   def tick():
    self.job=None;due=int((time.perf_counter()-zero)*FPS);img=None
    # Late frames are skipped, so the picture keeps up with the sound.
    while count[0]<=due:
     try:x=frames.get_nowait()
     except queue.Empty:break
     if x is None:self.stop('' if count[0] or at else '영상을 재생할 수 없습니다.');return
     img=x;count[0]+=1
    if img is not None:self.show(img)
    self.job=self.w.after(max(5,round(1000*((due+1)/FPS-time.perf_counter()+zero))),tick)
   tick()
  begin()
