"""Film strip of the source video. The bright box is the part used by the selected clip and can be dragged."""
import threading
import tkinter as tk
import cv2 as cv
import scenes,timeline
from timeline_player import photo

BG='#0b0e11';P='#1b2027';M='#aab5c1';A='#a6f4a1';Y='#ffe27a';F='맑은 고딕'
HIGH=46;BAR=6;EDGE=2   # height of the pictures, of the car line below, and space on the left and right

class Strip:
 def __init__(self,parent,win):
  self.win=win;self.films={};self.scores={};self.photos={};self.job=None;self.grab=None
  c=self.canvas=tk.Canvas(parent,height=HIGH+BAR,width=200,bg=BG,highlightthickness=0,cursor='hand2')
  c.bind('<Configure>',lambda e:(self.photos.clear(),self.draw()));c.bind('<ButtonPress-1>',self.press);c.bind('<B1-Motion>',self.motion);c.bind('<ButtonRelease-1>',self.release)
  c.bind('<MouseWheel>',self.wheel)
 @property
 def shot(self):return self.win.shot
 def info(self):
  try:return self.win.info(self.shot['file'])
  except ValueError:return None
 def x(self,frame,info):return EDGE+frame/info[1]*(self.canvas.winfo_width()-2*EDGE)

 # ---- pictures and cars, read in the background
 def look(self):
  """Read the video of the selected clip. Changing to another video stops the old search."""
  path=self.shot['file'];info=self.info()
  if self.job and self.job[0]==path or info is None:return
  self.close();self.films.setdefault(path,{})
  if path not in self.scores and (old:=scenes.known(path,info)):self.scores[path]=old
  if len(self.films[path])==len(scenes.places(info)) and path in self.scores:return
  stop=threading.Event();self.job=path,stop;have=set(self.films[path]);results=self.win.results
  def check():
   if stop.is_set():raise InterruptedError()
  def work():
   try:
    for n,f in scenes.pictures(path,info,check):
     if n in have:continue
     h,w=f.shape[:2];r=2*HIGH/h;results.put(('strip',(path,n,cv.resize(f,(max(2,round(w*r)),2*HIGH),interpolation=cv.INTER_AREA))))
    v=scenes.search(path,info,check);results.put(('strip',(path,None,v)))
   except InterruptedError:pass
   except Exception:results.put(('strip',(path,None,None)))   # the strip also works without the car line
  threading.Thread(target=work,daemon=True).start()
 def arrived(self,path,n,data):
  if n is not None:self.films.setdefault(path,{})[n]=data
  else:
   if data:self.scores[path]=data
   if self.job and self.job[0]==path:self.job=path,self.job[1]
  if path==self.shot['file']:self.draw()
 def close(self):
  if self.job:self.job[1].set();self.job=None

 # ---- drawing
 def picture(self,path,n,wide):
  """Picture n cut to the width of its cell."""
  key=path,n,wide
  if key not in self.photos:
   g=self.films[path][n];r=max(wide/g.shape[1],HIGH/g.shape[0]);g=cv.resize(g,(max(wide,round(g.shape[1]*r)),max(HIGH,round(g.shape[0]*r))),interpolation=cv.INTER_AREA)
   a,b=(g.shape[1]-wide)//2,(g.shape[0]-HIGH)//2
   if len(self.photos)>400:self.photos.clear()
   self.photos[key]=photo(g[b:b+HIGH,a:a+wide].copy(),self.win.w)
  return self.photos[key]
 def draw(self):
  c=self.canvas;c.delete('all');info=self.info();w=c.winfo_width()
  if info is None or w<50:return
  s=self.shot;path=s['file'];film=self.films.get(path,{});count=len(scenes.places(info));v=self.scores.get(path)
  for n in range(count):
   a,b=round(EDGE+n*(w-2*EDGE)/count),round(EDGE+(n+1)*(w-2*EDGE)/count)
   if n in film and b>a:c.create_image(a,0,anchor='nw',image=self.picture(path,n,b-a))
   # Green below the pictures = a car can be seen there.
   if v:c.create_rectangle(a,HIGH+1,b,HIGH+BAR,fill='#5fd06a' if v[n]>=scenes.SURE else '#39424d',width=0)
  # Yellow lines: parts of this video that other clips already use.
  for n,q in enumerate(self.win.tl['shots']):
   if q is s or q['file']!=path:continue
   a,b=self.x(q['start'],info),self.x(q['start']+q['frames'],info);c.create_rectangle(a,0,max(a+3,b),5,fill=Y,outline=BG,tags='used')
   if b-a>16:c.create_text((a+b)/2,14,text=str(n+1),font=(F,9,'bold'),fill=Y,tags='used')
  self.box()
 def box(self):
  """Dim everything but the used part, and frame that part."""
  c=self.canvas;c.delete('box');info=self.info()
  if info is None:return
  s=self.shot;w=c.winfo_width();a,b=self.x(s['start'],info),self.x(s['start']+s['frames'],info)
  if b-a<10:m=(a+b)/2;a,b=max(EDGE,m-5),min(w-EDGE,m+5)   # keep very short parts easy to grab
  for p,q in ((0,a),(b,w)):
   if q>p:c.create_rectangle(p,0,q,HIGH,fill='black',stipple='gray25',width=0,tags='box')
  c.create_rectangle(a+1,1,b-1,HIGH-1,outline=A,width=3,tags='box');c.tag_raise('used');self.edges=a,b

 # ---- mouse
 def move(self,start):
  """Use the video from this frame on. The preview follows while dragging."""
  w=self.win
  try:timeline.slide(w.tl,w.i,start,w.info)
  except ValueError as ex:w.msg.set(str(ex));return
  self.box();w.times()
  if not w.later:w.still_soon()
 def frame(self,x,info):return (x-EDGE)/max(1,self.canvas.winfo_width()-2*EDGE)*info[1]
 def press(self,e):
  info=self.info();w=self.win;w.w.focus_set()
  if info is None:return
  s=self.shot;w.stop();w.peek=None;w.remember();old=s['start'];a,b=self.edges
  # Inside the box it is picked up where it is, elsewhere its middle jumps to the pointer.
  if not a<=e.x<=b:self.move(self.frame(e.x,info)-s['frames']/2)
  self.grab=dict(x=e.x,start=s['start'],old=old,info=info)
 def motion(self,e):
  d=self.grab
  if d:self.move(max(0,d['start']+self.frame(e.x,d['info'])-self.frame(d['x'],d['info'])))
 def release(self,e):
  d=self.grab;self.grab=None
  if not d:return
  w=self.win;w.forget();w.select(w.i)
  if self.shot['start']!=d['old'] and w.auto.get():w.play()
 def wheel(self,e):
  """Fine steps of 3 frames."""
  w=self.win;s=self.shot
  if self.grab or self.info() is None:return
  w.edit(lambda:timeline.slide(w.tl,w.i,max(0,s['start']+(-3 if e.delta>0 else 3)),w.info))
