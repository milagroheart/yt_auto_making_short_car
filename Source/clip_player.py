"""Plays one source video with its sound inside the main window. FFmpeg decodes, so large phone videos stay smooth."""
import queue,subprocess as sp,tempfile,threading,time
from pathlib import Path
import tkinter as tk
import cv2 as cv,numpy as np
import soundmeter   # 소리를 틀고 LED로 보여 줌
from music import APP,FF,HIDE

FPS=24
class ClipPlayer:
 def __init__(self,w,show,ended):
  """show(image) draws one BGR frame. ended(message) is called when playing stops; message is empty unless it failed."""
  self.w=w;self.show=show;self.ended=ended;self.path=None;self.event=None;self.job=None;self.temp=None;self.procs=[];self.at=self.length=0;self.zero=None;self.size=2,2;self.held=None   # held: 일시정지한 자리(초)
 def stop(self,message=''):
  """Safe to call at any time."""
  if self.event is None and self.held is None:return
  self.halt();self.path=self.held=None;self.ended(message)
 def pause(self):
  """그 자리에서 멈추고 화면을 그대로 둡니다. FFmpeg는 끝내고, 이어 볼 때 그 자리부터 다시 풉니다."""
  if self.event is None or not self.length:return
  self.held=self.where()[0];self.halt()
 def resume(self):
  """일시정지한 자리부터 이어서 봅니다."""
  if self.held is not None:self.play(self.path,*self.size,min(self.held,max(0,self.length-.5)) or .001)
 def halt(self):
  """영상과 소리를 풀던 일을 끝냅니다."""
  if self.event is None:return
  self.event.set();self.event=None
  if self.job:self.w.after_cancel(self.job);self.job=None
  soundmeter.stop()
  for p in self.procs:
   if p.poll() is None:p.kill()
  # The sound file is removed after FFmpeg has let go of it.
  temp,procs=self.temp,self.procs;self.temp=None;self.procs=[]
  def clean():
   for p in procs:p.wait()
   if temp:temp.cleanup()
  threading.Thread(target=clean,daemon=True).start()
 def where(self):
  """(지금 위치, 전체 길이) 초. 재생 중이 아니거나 길이를 모르면 None."""
  if self.held is not None:return self.held,self.length
  if self.event is None or not self.length:return None
  return min(self.length,self.at+(time.perf_counter()-self.zero if self.zero else 0)),self.length
 def seek(self,at):
  """at초부터 다시 틉니다. FFmpeg가 그 자리부터 새로 풉니다."""
  if self.held is not None:self.held=max(0,min(at,self.length-.05));self.still();return
  if self.event is not None:self.play(self.path,*self.size,max(0,min(at,self.length-.5)))
 def still(self):
  """일시정지한 채로 위치를 옮기면 그 자리의 그림을 보여 줍니다."""
  v=cv.VideoCapture(str(self.path));v.set(cv.CAP_PROP_POS_MSEC,self.held*1000);ok,f=v.read();v.release()
  if not ok:return
  w,h=self.size;r=min(w/f.shape[1],h/f.shape[0]);f=cv.resize(f,(max(1,int(f.shape[1]*r)),max(1,int(f.shape[0]*r))),interpolation=cv.INTER_AREA if r<1 else cv.INTER_LINEAR)
  self.show(f)
 def play(self,path,width,height,at=0):
  if self.held is not None:self.held=None   # 일시정지에서 이어 볼 때는 멈춤을 알리지 않습니다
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

class Controls(tk.Canvas):
 """재생, 일시정지, 정지 단추. 글꼴에 따라 모양이 달라지지 않게 직접 그립니다. 지금 상태의 단추는 초록색입니다."""
 WIDE,HIGH=32,28
 def __init__(self,parent,play,pause,stop):
  super().__init__(parent,width=3*self.WIDE,height=self.HIGH,bg=parent['bg'],highlightthickness=0,bd=0,cursor='hand2');self.now='';self.calls=play,pause,stop
  self.bind('<Button-1>',lambda e:self.calls[max(0,min(2,e.x//self.WIDE))]());self.mark(None)
 def mark(self,now):
  """now: play, pause, 또는 멈춰 있으면 None."""
  if now==self.now:return
  self.now=now;self.delete('all');on='#a6f4a1';off='#f3f5f7' ;dim='#66717c'
  for n in range(3):self.create_rectangle(n*self.WIDE,1,(n+1)*self.WIDE-4,self.HIGH-1,fill='#303946',outline='')
  c=on if now=='play' else off;self.create_polygon(9,7,9,21,21,14,fill=c,outline=c)
  c=on if now=='pause' else off if now else dim;x=self.WIDE;self.create_rectangle(x+8,8,x+12,21,fill=c,outline=c);self.create_rectangle(x+16,8,x+20,21,fill=c,outline=c)
  c=off if now else dim;x*=2;self.create_rectangle(x+8,8,x+20,20,fill=c,outline=c)
