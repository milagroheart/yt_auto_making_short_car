"""Window of the ten-band equalizer. The main window and the timeline editor both open it."""
import queue,threading,time
import tkinter as tk
import equalizer,soundmeter
from equalizer import BANDS,MOST
from library_ui import center
from main_ui import BG,P,T,M,A,B,F,ON,small
from music import RATE,writeaudio
from sfx_ui import Speaker

class Bands(tk.Canvas):
 """Ten upright sliders. Drag to change, double-click for 0, wheel for 1 dB."""
 STEP,HIGH,TOP,LOW=62,300,34,256   # column width, height, and where +12 and -12 dB are
 def __init__(self,parent,gains,moved,done):
  super().__init__(parent,width=self.STEP*len(BANDS)+44,height=self.HIGH,bg=BG,highlightthickness=0,cursor='hand2')
  self.gains=gains;self.moved=moved;self.done=done;self.held=None;self.lit=True;self.job=None
  self.bind('<ButtonPress-1>',self.press);self.bind('<B1-Motion>',self.drag);self.bind('<ButtonRelease-1>',self.release)
  self.bind('<Double-Button-1>',self.zero);self.bind('<MouseWheel>',self.wheel);self.draw()
 def x(self,n):return 44+self.STEP*n+self.STEP//2
 def y(self,v):return self.TOP+(MOST-v)*(self.LOW-self.TOP)/(2*MOST)
 def at(self,e):return max(0,min(len(BANDS)-1,(e.x-44)//self.STEP))
 def put(self,n,v):
  v=max(-MOST,min(MOST,v))
  if v!=self.gains[n]:self.gains[n]=v;self.moved();self.draw()
 def press(self,e):self.held=self.at(e);self.drag(e)
 def drag(self,e):
  if self.held is not None:self.put(self.held,round(MOST-(e.y-self.TOP)*2*MOST/(self.LOW-self.TOP)))
 def release(self,e):
  if self.held is not None:self.held=None;self.done()
 def zero(self,e):n=self.at(e);self.held=None;self.put(n,0);self.done()
 def wheel(self,e):
  self.put(self.at(e),self.gains[self.at(e)]+(1 if e.delta>0 else -1))
  # Several turns of the wheel are one change.
  if self.job:self.after_cancel(self.job)
  self.job=self.after(350,self.settled)
 def settled(self):self.job=None;self.done()
 def flush(self):
  """Finish a wheel change that is still waiting."""
  if self.job:self.after_cancel(self.job);self.settled()
 def draw(self):
  self.delete('all');right=44+self.STEP*len(BANDS)
  for v in (12,6,0,-6,-12):
   self.create_line(44,self.y(v),right,self.y(v),fill='#3a444f' if v==0 else '#222a33');self.create_text(36,self.y(v),text=f'{v:+d}' if v else '0',font=(F,10),fill=M,anchor='e')
  for n,(f,v) in enumerate(zip(BANDS,self.gains)):
   x=self.x(n);y=self.y(v);color=A if self.lit else '#5a6672'
   self.create_line(x,self.TOP,x,self.LOW,fill='#3a444f',width=4,capstyle='round')
   if v:self.create_line(x,self.y(0),x,y,fill=color,width=6)
   self.create_rectangle(x-15,y-6,x+15,y+6,fill=T if self.lit else '#8693a0',outline='')
   self.create_text(x,14,text=f'{v:+d}' if v else '0',font=(F,12,'bold'),fill=color if v else M)
   self.create_text(x,self.HIGH-18,text=f'{f//1000}kHz' if f>=1000 else f'{f}Hz',font=(F,11),fill=T)

class Equalizer:
 """source() is called in the window's thread and returns (load, finish, start) or a message:
 load() gives the sound before the equalizer, finish(sound, eq) the final one, start the second to play from.
 change(eq) stores new settings. back() undoes one step, where there is an undo list.
 live: 부른 창에서 이미 듣던 소리를 끊지 않고 이어받을 때만 줍니다. live(남은 초)는 그 소리의 폴더를,
 부른 창이 그사이 멈췄으면 None을 돌려줍니다. live(None)은 멈추라는 뜻입니다."""
 def __init__(self,parent,app,source,change,back=None,again=None,live=None):
  self.parent=parent;self.app=app;self.source=source;self.change=change;self.eq=equalizer.clean(app.eq)
  self.speaker=Speaker();self.playing=None;self.raw=None;self.job=None;self.live=self.wait=None;self.waiting=self.closing=False   # waiting: 새 소리를 준비하는 중. closing: 창은 닫았고 그 소리만 기다리는 중
  w=self.w=tk.Toplevel(parent);w.title('BeatCut   /   이퀄라이저');w.configure(bg=P,padx=22,pady=16);w.transient(parent);w.resizable(False,False)
  head=tk.Frame(w,bg=P);head.pack(fill='x')
  tk.Label(head,text='주파수별 소리 조절',font=(F,15,'bold'),bg=P,fg=T).pack(side='left')
  self.power=small(head,'',self.flip,size=13,bold=True);self.power.pack(side='right')
  self.hear=small(head,'▶ 듣기',self.toggle,A,13,True);self.hear.config(width=7);self.hear.pack(side='right',padx=8)
  tk.Label(w,text='완성 영상의 음악과 효과음 전체에 적용됩니다. 왼쪽은 저음, 오른쪽은 고음입니다.',font=(F,11),bg=P,fg=M,anchor='w').pack(fill='x',pady=(4,10))
  row=tk.Frame(w,bg=P);row.pack(fill='x',pady=(0,10));self.presets={}
  for n,(name,gains) in enumerate(equalizer.PRESETS.items()):
   b=self.presets[name]=small(row,name,lambda g=gains:self.choose(g),size=11,pady=4);b.config(padx=6);b.grid(row=0,column=n,sticky='ew',padx=(0,5));row.columnconfigure(n,weight=1)
  self.bands=Bands(w,self.eq['gains'],self.touched,self.store);self.bands.pack()
  self.say=tk.StringVar(value='끌어서 조절, 휠로 1dB씩, 더블클릭하면 0입니다.'+(' Ctrl+Z로 되돌립니다.' if back else ''))
  tk.Label(w,textvariable=self.say,font=(F,11),bg=P,fg=M,anchor='w').pack(fill='x',pady=(10,0))
  small(w,'닫기',self.close,size=13).pack(anchor='e',pady=(6,0))
  if back:w.bind('<Control-z>',lambda e:self.undo(back))
  if again:w.bind('<Control-y>',lambda e:self.undo(again))   # 되돌린 것을 다시 실행
  w.bind('<space>',lambda e:self.toggle());w.bind('<Escape>',lambda e:self.close());w.protocol('WM_DELETE_WINDOW',self.close)
  self.show();w.bind('<Destroy>',lambda e:self.forget() if e.widget is w else None);center(w,parent);w.grab_set();w.focus_set()
  if live:self.join(live)
 def show(self):
  on=self.eq['on'];self.power.config(text='켜짐' if on else '꺼짐',bg=ON if on else B,fg=A if on else M)
  now=equalizer.named(self.eq['gains'])
  for name,b in self.presets.items():b.config(bg=ON if on and name==now else B,fg=A if on and name==now else T)
  self.bands.lit=on;self.bands.draw()
 def touched(self):self.eq['on']=True;self.show()   # moving a slider switches the equalizer on
 def store(self):
  """Keep the settings, and play on with the new sound."""
  if self.eq!=equalizer.clean(self.app.eq):
   self.change(equalizer.clean(self.eq))
   if self.playing:self.render()
 def choose(self,gains):self.eq['gains'][:]=gains;self.eq['on']=True;self.show();self.store()
 def flip(self):self.bands.flush();self.eq['on']=not self.eq['on'];self.show();self.store()
 def undo(self,back):
  self.bands.flush();back();new=equalizer.clean(self.app.eq);self.eq['on']=new['on'];self.eq['gains'][:]=new['gains'];self.show()
  if self.playing:self.render()

 # ---- listening
 def forget(self):
  """창이 없어질 때 남은 예약을 지웁니다. 없어진 창을 부르는 오류를 막습니다."""
  for n in (self.job,self.wait):
   if n:self.w.after_cancel(n)
 def join(self,live):
  """부른 창에서 듣던 소리를 그대로 이어받습니다. 설정을 바꿀 때만 같은 자리에서 새 소리로 바꿉니다."""
  at=soundmeter.spot();got=self.source()
  if not at or isinstance(got,str):return
  self.live=live;self.load,self.finish,_=got;self.playing=dict(at=0,began=None);self.hear.config(text='■ 정지');self.last(at[1]-at[0])
 def last(self,left):
  """소리가 끝나는 때에 단추를 되돌립니다."""
  if self.job:self.w.after_cancel(self.job)
  self.job=self.w.after(int(left*1000)+200,self.stop)
 def swap(self,x):
  """이어받은 소리를 새 설정의 소리로 바꿉니다. 파일을 먼저 써 두고 바꿔서 거의 끊기지 않습니다."""
  folder=self.live(0)
  if folder and soundmeter.spot():
   try:
    f=folder/f'eq-{time.perf_counter_ns()}.wav';writeaudio(f,x);at=soundmeter.spot()
    if at:
     soundmeter.play(f,None,at[0]);left=at[1]-at[0];self.live(left);self.last(left)
     for old in folder.glob('*.wav'):   # 지난 소리는 지웁니다. 아직 쓰는 중이면 듣기를 멈출 때 지워집니다
      if old not in (soundmeter.FILE,soundmeter.PART):
       try:old.unlink()
       except OSError:pass
     if self.closing:self.w.destroy()
     return
   except Exception:self.say.set('오디오 출력 장치를 확인하세요.')
  self.stop()
 def toggle(self):
  if self.playing:self.stop();return
  got=self.source()
  if isinstance(got,str):self.say.set(got);return
  self.load,self.finish,start=got;self.raw=None
  self.playing=dict(at=start,began=None);self.hear.config(text='준비 중');self.render()
 def render(self):
  """Prepare the sound in the background. Only the newest request is played."""
  self.waiting=True;now=self.playing;turn=now['turn']=now.get('turn',0)+1;q=queue.Queue();eq=equalizer.clean(self.eq);load,finish,raw=self.load,self.finish,self.raw
  def work():
   try:x=load() if raw is None else raw;q.put((x,finish(x,eq)))
   except Exception as ex:q.put(str(ex)[:120] or type(ex).__name__)
  def poll():
   if self.playing is not now or now['turn']!=turn:return
   if q.empty():self.wait=self.w.after(40,poll);return
   got=q.get()
   if isinstance(got,str):self.stop();self.say.set(got);return
   self.raw,x=got;self.start(x)
  threading.Thread(target=work,daemon=True).start();poll()
 def start(self,x):
  """Go on at the same place in the music."""
  self.waiting=False
  if self.live:self.swap(x);return
  now=self.playing;at=now['at']+(time.perf_counter()-now['began'] if now['began'] else 0);left=len(x)/RATE-at
  if left<=0:self.stop();return
  try:self.speaker.play(x[int(at*RATE):])
  except Exception:self.stop();self.say.set('오디오 출력 장치를 확인하세요.');return
  now.update(at=at,began=time.perf_counter());self.hear.config(text='■ 정지');self.last(left)
 def stop(self):
  if self.job:self.w.after_cancel(self.job);self.job=None
  self.playing=None;self.waiting=False;self.speaker.stop();self.hear.config(text='▶ 듣기')
  if self.live:live,self.live=self.live,None;live(None)
  if self.closing:self.w.destroy()
 def close(self):
  self.bands.flush()
  if not self.live:self.stop();self.w.destroy()
  elif self.waiting:self.closing=True;self.w.grab_release();self.w.withdraw()   # 방금 바꾼 설정의 소리까지 준비해 넘긴 뒤 없앱니다
  else:self.w.destroy()   # 이어받은 소리는 창을 닫아도 계속 들립니다
  # The timeline editor keeps its own hold on the mouse and keyboard.
  if self.parent is not self.app.r:self.parent.grab_set()
  self.parent.focus_set()
