"""Preview playback for the timeline. Starts while later frames are still being drawn."""
import tempfile,threading,time,winsound
from pathlib import Path
import cv2 as cv
import tkinter as tk
from music import APP,writeaudio

FPS=24
def pack(img):return cv.imencode('.jpg',img,[cv.IMWRITE_JPEG_QUALITY,88])[1]
def photo(img,master):
 h,w=img.shape[:2]
 return tk.PhotoImage(data=b'P6 %d %d 255\n'%(w,h)+cv.cvtColor(img,cv.COLOR_BGR2RGB).tobytes(),master=master)

class Player:
 def __init__(self,w,show,msg,moved,ended):
  self.w=w;self.show=show;self.msg=msg;self.moved=moved;self.ended=ended
  self.event=None;self.job=None;self.temp=None
 def stop(self):
  if self.event:self.event.set();self.event=None
  if self.job:self.w.after_cancel(self.job);self.job=None
  if self.temp:winsound.PlaySound(None,0);self.temp.cleanup();self.temp=None
 def start(self,steps,frame,missing,sound,render):
  """steps: frames at 24 fps. frame(step) returns a stored frame or None.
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
   left=missing-state['done']
   if left<=0:return True
   if state['done']<FPS:return False
   rate=(state['done']-1)/max(.001,time.perf_counter()-state['first'])
   return left/rate<.8*len(steps)/FPS
  def poll():
   self.job=None
   if state['error']:self.stop();self.msg.set(state['error'][:110]);return
   if not ready():
    if missing:self.msg.set(f"미리보기 준비 중…  {100*state['done']//missing}%")
    self.job=self.w.after(60,poll);return
   try:
    self.temp=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
    wav=Path(self.temp.name)/'beat.wav';writeaudio(wav,state['audio'])
    winsound.PlaySound(str(wav),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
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
