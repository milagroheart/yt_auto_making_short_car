"""Preview playback for the timeline. Starts while later frames are still being drawn."""
import tempfile,threading,time
from pathlib import Path
import cv2 as cv,numpy as np
import tkinter as tk
import soundmeter   # 소리를 틀고 L · R 막대로 보여 줌
from music import APP

FPS=24
def in_time(spots,done,rate):
 """지금 재생을 시작해도 되는지. spots = 아직 없던 화면의 재생 순서, done = 그중 그린 수, rate = 1초에 그리는 수.
 모든 화면이 나올 차례보다 먼저 그려지면 True라서, 뒤쪽 클립만 고쳤으면 앞부분부터 바로 재생합니다."""
 left=np.asarray(spots[done:],float)
 return bool((1.25*np.arange(1,len(left)+1)/max(rate,.001)<=left/FPS).all())
def pack(img):return cv.imencode('.jpg',img,[cv.IMWRITE_JPEG_QUALITY,88])[1]
def photo(img,master):
 h,w=img.shape[:2]
 return tk.PhotoImage(data=b'P6 %d %d 255\n'%(w,h)+cv.cvtColor(img,cv.COLOR_BGR2RGB).tobytes(),master=master)

class Store:
 """그려 둔 미리보기 화면. dict처럼 쓰며 90초 분량까지는 메모리에, 그보다 많으면 임시 파일에 둡니다.
 10분을 모두 메모리에 두면 2GB 가까이 됩니다. 임시 파일은 창을 닫으면 없어집니다."""
 def __init__(self,room=90*FPS):self.room=room;self.near={};self.far={};self.spots={};self.file=None;self.lock=threading.Lock()
 def __setitem__(self,j,hit):
  key,data=hit;data=bytes(data)
  with self.lock:
   if j in self.near or len(self.near)<self.room:self.near[j]=hit;return
   if self.file is None:self.file=tempfile.TemporaryFile(prefix='beatcut-preview-')
   # 다시 그린 화면이 예전 자리에 들어가면 그 자리를 다시 써서 파일이 계속 커지지 않게 합니다.
   at,size=self.spots.get(j,(0,-1))
   if len(data)>size:at=self.file.seek(0,2);size=len(data)*5//4;self.file.truncate(at+size);self.spots[j]=at,size
   self.file.seek(at);self.file.write(data);self.far[j]=key,at,len(data)
 def key(self,j):
  """화면을 읽지 않고 그릴 때의 설정만 확인합니다. 없으면 None."""
  with self.lock:hit=self.near.get(j) or self.far.get(j);return hit[0] if hit else None
 def get(self,j):
  with self.lock:
   if j in self.near:return self.near[j]
   if j not in self.far:return None
   key,at,size=self.far[j];self.file.seek(at);return key,np.frombuffer(self.file.read(size),np.uint8)
 def close(self):
  with self.lock:
   self.near={};self.far={};self.spots={};self.room=0
   if self.file is not None:self.file.close();self.file=None

class Player:
 def __init__(self,w,show,msg,moved,ended):
  self.w=w;self.show=show;self.msg=msg;self.moved=moved;self.ended=ended
  self.event=None;self.job=None;self.temp=None;self.rate=0   # rate = 지난번에 1초에 그린 화면 수
 def stop(self):
  if self.event:self.event.set();self.event=None
  if self.job:self.w.after_cancel(self.job);self.job=None
  if self.temp:soundmeter.stop();self.temp.cleanup();self.temp=None
 def start(self,steps,frame,missing,sound,render):
  """steps: frames at 24 fps. frame(step) returns a stored frame or None. missing = steps 안에서 아직 그리지 않은 순서들.
  render(check) draws the missing ones and yields after each. sound() returns the audio."""
  self.stop();ev=self.event=threading.Event();state=dict(done=0,first=None,error=None,audio=None)
  self.msg.set('미리보기 준비 중…')
  def check():
   if ev.is_set():raise InterruptedError()
  def work():
   try:
    state['audio']=sound();check()
    if missing:
     for _ in render(check):
      if state['first'] is None:state['first']=time.perf_counter()
      state['done']+=1
   except InterruptedError:pass
   except Exception as e:state['error']=str(e) or type(e).__name__
  def ready():
   """True once drawing will stay ahead of playback."""
   if state['audio'] is None:return False
   done=state['done']
   if done>=len(missing):return True
   # 첫 화면이 나와야 번호판이나 차를 찾는 준비가 끝난 것입니다. 그 뒤 24장까지는 지난번 속도로 어림합니다.
   if not done or done<FPS and not self.rate:return False
   if done>=FPS:self.rate=(done-1)/max(.001,time.perf_counter()-state['first'])
   return in_time(missing,done,self.rate)
  def poll():
   self.job=None
   if state['error']:self.stop();self.msg.set(state['error'][:110]);return
   if not ready():
    if missing:self.msg.set(f"미리보기 준비 중…  {100*state['done']//len(missing)}%")
    self.job=self.w.after(60,poll);return
   try:
    self.temp=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
    wav=Path(self.temp.name)/'beat.wav';soundmeter.play(wav,state['audio'])
   except Exception as e:self.stop();self.msg.set(str(e)[:80]);return
   begin=time.perf_counter();total=len(steps)/FPS
   def tick():
    self.job=None;t=time.perf_counter()-begin;j=int(t*FPS)
    if state['error']:self.stop();self.msg.set(state['error'][:110]);return
    if j>=len(steps):self.stop();self.msg.set('미리보기 완료');self.ended();return
    data=frame(steps[j])
    if data is not None:self.show(cv.imdecode(data,1))
    self.moved(steps[0]/FPS+t);self.msg.set(f'재생 중  {t:.1f} / {total:.1f}초')
    self.job=self.w.after(max(1,round(1000*((j+1)/FPS-time.perf_counter()+begin))),tick)
   tick()
  threading.Thread(target=work,daemon=True).start();poll()
