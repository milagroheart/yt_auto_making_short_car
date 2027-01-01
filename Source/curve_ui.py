"""Speed graph like CapCut: preset pictures on the left, a graph with points to drag on the right."""
import tkinter as tk
import numpy as np
import effects,timeline

BG='#0b0e11';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';Y='#ffd84a';F='맑은 고딕'
ICON=78,46;HIGH=128;SIDE=50,24;TOP=12,42   # free space around the graph: left and right, top and bottom. 아래에는 시간 두 줄이 들어갑니다
STEPS=.1,.2,.5,1,2,5,10,20,30,60   # 시간 눈금 간격(초)
SHORT=dict(zip(effects.CURVES,('없음','몽타주','영웅','총알','점프 컷','플래시 인','플래시 아웃')))
ORDER=['일정',effects.CUSTOM,*list(effects.CURVES)[1:]]

def height(v):
 """Place of a speed on the graph: 0 at 0.1x, 0.5 at 1x, 1 at 10x."""
 return (np.log10(np.clip(v,.1,10))+1)/2

class CurveBox(tk.Frame):
 """Shows the real speed at every moment of the clip. win = timeline window, box = GradeBox that holds the values."""
 def __init__(self,parent,win,box):
  super().__init__(parent,bg=P);self.win=win;self.box=box;self.sel=None;self.held=None
  left=tk.Frame(self,bg=P);left.pack(side='left',fill='y');self.icons={}
  for n,k in enumerate(ORDER):
   c=self.icons[k]=tk.Canvas(left,width=ICON[0],height=ICON[1],bg=B,highlightthickness=2,cursor='hand2');c.grid(row=n//4,column=n%4,padx=(0,4),pady=(0,4))
   c.bind('<ButtonPress-1>',lambda e,k=k:self.choose(k));self.picture(c,k)
  right=tk.Frame(self,bg=P);right.pack(side='left',fill='both',expand=True,padx=(4,0))
  bar=tk.Frame(right,bg=P);bar.pack(side='right',fill='y',padx=(6,0));self.keys=[]
  for t,fn in (('점 추가',self.add),('점 삭제',self.remove),('초기화',self.flat)):
   b=tk.Button(bar,text=t,command=fn,font=(F,10),bg=B,fg=T,activebackground=A,activeforeground=BG,disabledforeground='#66717c',relief='flat',bd=0,padx=7,pady=3,takefocus=0);b.pack(fill='x',pady=(0,4));self.keys.append(b)
  self.real=tk.StringVar();tk.Label(bar,textvariable=self.real,font=(F,9),bg=P,fg=M,justify='left',anchor='nw',height=2,width=11).pack(anchor='w')
  g=self.graph=tk.Canvas(right,height=HIGH,width=200,bg=BG,highlightthickness=0);g.pack(fill='both',expand=True)
  g.bind('<Configure>',lambda e:self.draw());g.bind('<ButtonPress-1>',self.press);g.bind('<B1-Motion>',self.motion);g.bind('<ButtonRelease-1>',self.release)
  g.bind('<Double-Button-1>',self.double);g.bind('<Button-3>',self.press_right);g.bind('<Motion>',lambda e:g.config(cursor='' if self.near(e) is None else 'fleur'))
 def picture(self,c,k):
  """Small drawing on a preset button."""
  w,h=ICON;mid=17
  c.create_text(w/2+2,h-6,text='사용자 지정' if k==effects.CUSTOM else SHORT[k],font=(F,9),fill=T)
  if k=='일정':c.create_oval(w/2-8,mid-9,w/2+10,mid+9,outline=M,width=2);c.create_line(w/2-5,mid-6,w/2+7,mid+6,fill=M,width=2)
  elif k==effects.CUSTOM:
   for y,x in ((8,30),(17,44),(26,54)):c.create_line(20,y,w-18,y,fill=Y,width=2);c.create_oval(x-3,y-3,x+3,y+3,fill=B,outline=Y,width=2)
  else:
   v=height(effects.speeds(k)[::25]);c.create_line([q for n,y in enumerate(v) for q in (12+n*(w-22)/40,34-y*30)],fill=Y,width=2)

 # ---- data
 @property
 def total(self):return self.win.shot.get('speed',100)/100
 def points(self):
  """Points as (position, real speed). Presets are shown with the same average speed that they play at."""
  k=self.box.curve.get()
  if k=='일정':return [(0,self.total),(1,self.total)]
  rows=self.box.points if k==effects.CUSTOM else effects.CURVES[k]
  return [(x,v*self.gain(k)) for x,v in rows]
 def gain(self,k):
  """Factor from stored speeds to real ones. 1 as long as the average speed was not changed afterwards."""
  if k==effects.CUSTOM:
   mean=effects.speeds(self.key()).mean()/100
   return .01 if round(mean*100)==round(self.total*100) else self.total/mean/100
  return self.total/effects.speeds(k).mean()
 def key(self):return tuple(map(tuple,self.box.points))
 def write(self,rows,undo=True):
  """Store points. Their average becomes the speed of the clip, so 1x on the graph is the speed of the original."""
  rows=[[round(float(x),3),int(np.clip(round(v*100),10,1000))] for x,v in rows]
  def fn():
   self.box.points=rows;self.box.curve.set(effects.CUSTOM);mean=round(float(effects.speeds(self.key()).mean()));self.box.apply_speed(mean)
   self.win.shot['effects']=self.win.settings()
   if undo:self.win.share()   # while dragging, the other selected clips follow in release
  if undo:self.win.edit(fn)
  else:fn()
 def finish(self):
  if self.win.auto.get():self.win.play()
 def choose(self,k):
  if k==self.box.curve.get():return
  self.sel=None
  if k==effects.CUSTOM:
   rows=self.points();self.write([(0,rows[0][1]),(.5,rows[0][1]),(1,rows[0][1])] if len(rows)==2 else rows)
   self.win.msg.set('점을 끌어 속도를 정하세요. 빈 곳을 두 번 누르면 점이 생깁니다.')
  else:self.box.curve.set(k);self.win.changed()
 def refresh(self):
  k=self.box.curve.get();n=len(self.points())
  if self.sel is not None and self.sel>=n:self.sel=None
  for q,c in self.icons.items():c.config(highlightbackground=A if q==k else P,bg='#36424e' if q==k else B)
  self.keys[0].config(state='normal' if n<effects.POINTS else 'disabled')
  self.keys[1].config(state='normal' if self.sel not in (None,0,n-1) else 'disabled')
  self.draw()

 # ---- drawing
 def spans(self):
  """화면에 나오는 시간과 그동안 쓰는 원본 시간(초). 원본을 읽을 수 없으면 원본 시간은 None입니다."""
  w=self.win;s=w.shot;a,b=timeline.cuts(w.tl)[w.i:w.i+2]
  try:return (b-a)/w.tl['fps'],s['frames']/w.info(s['file'])[0]
  except ValueError:return (b-a)/w.tl['fps'],None
 def ruler(self):
  """시간 눈금. 윗줄은 화면 시간, 아랫줄은 그때까지 지나간 원본 시간이라 빠른 곳일수록 아랫줄 숫자가 크게 늘어납니다."""
  g=self.graph;shown,source=self.spans();h=max(2,g.winfo_height());left,_=self.at(0,1);right,_=self.at(1,1);low=h-TOP[1];wide=right-left
  step=next((q for q in STEPS if q*wide/shown>=46),STEPS[-1]);cfg=self.win.settings()
  rows=[k*step for k in range(int(shown/step)+1) if (shown-k*step)*wide/shown>=46 or k==0]+[shown]   # 끝 시간과 겹치는 눈금은 뺍니다
  for y,t,c in ((low+14,'화면',M),(low+30,'원본',Y)):g.create_text(left-18,y,anchor='e',text=t,font=(F,9),fill=c)
  for q in rows:
   x=left+q/shown*wide;end=q==shown;g.create_line(x,TOP[0],x,low+5,fill='#2b343d')
   g.create_text(x,low+14,text=f'{q:.2f}초' if end else f'{q:.1f}',font=(F,9),fill=M)
   # 완성 영상과 같은 계산(ramp)을 써서 속도 램프 효과까지 반영합니다.
   g.create_text(x,low+30,text='-' if source is None else f'{effects.ramp(cfg,q/shown)*source:.2f}'+('초' if end else ''),font=(F,9),fill=Y)
 def at(self,x,v):
  w,h=max(2,self.graph.winfo_width()),max(2,self.graph.winfo_height())
  return SIDE[0]+x*(w-sum(SIDE)),TOP[0]+(1-height(v))*(h-sum(TOP))
 def value(self,x,y):
  w,h=self.graph.winfo_width(),self.graph.winfo_height();u=min(1,max(0,(x-SIDE[0])/(w-sum(SIDE))));v=min(1,max(0,1-(y-TOP[0])/(h-sum(TOP))))
  # A light pull to 1x makes the original speed easy to hit.
  return u,1 if abs(v-.5)<.035 else 10**(2*v-1)
 def draw(self):
  g=self.graph;w=self.win;g.delete('all')
  if not hasattr(w,'grade'):return
  for v,t in ((10,'10x'),(3.1623,''),(1,'1x'),(.31623,''),(.1,'0.1x')):
   a,y=self.at(0,v);b,_=self.at(1,v);g.create_line(a,y,b,y,fill='#5a6672' if v==1 else '#2b343d',dash=() if v in (10,.1) else (4,3))
   if t:g.create_text(a-6,y,anchor='e',text=t,font=(F,9),fill=M)
  self.ruler();shown=self.spans()[0]
  k=self.box.curve.get();rows=self.points()
  if k=='일정':line=np.full(1001,self.total)
  else:line=effects.speeds(self.key() if k==effects.CUSTOM else k)*self.gain(k)
  g.create_line([q for n in range(0,1001,5) for q in self.at(n/1000,line[n])],fill=T,width=2)
  for n,(x,v) in enumerate(rows):
   px,py=self.at(x,v);on=n==self.sel
   if on:g.create_line(px,TOP[0],px,g.winfo_height()-TOP[1],fill=A)
   g.create_oval(px-5,py-5,px+5,py+5,fill=A if on else T,outline=BG,width=2)
   if on:
    # Keep the number inside the graph, and off the point. 속도 옆에 그 점의 화면 시간도 씁니다.
    low=py<TOP[0]+18;g.create_text(min(g.winfo_width()-50,max(SIDE[0]+42,px)),py+(14 if low else -13),text=(f'{v:.2g}x' if v<10 else '10x')+f' · {x*shown:.2f}초',font=(F,10,'bold'),fill=A)
  self.measure()
 def measure(self):
  """Average speed that really plays. A short source cannot be played as fast as asked."""
  w=self.win;s=w.shot
  try:rate,count=w.info(s['file'])
  except ValueError:self.real.set('');return
  a,b=timeline.cuts(w.tl)[w.i:w.i+2];real=s['frames']*w.tl['fps']/rate/(b-a)
  self.real.set(f'평균 {real:.2g}x'+('\n원본이 짧음' if s['frames']>=count and real<self.total*.97 else ''))

 # ---- mouse
 def near(self,e):
  best=min(((abs(e.x-x)+abs(e.y-y),n) for n,(x,y) in enumerate(self.at(*r) for r in self.points())),default=(99,None));return best[1] if best[0]<16 else None
 def press(self,e):
  self.win.w.focus_set();n=self.near(e);self.sel=n;self.held=None
  if n is not None:self.win.stop();self.win.remember();s=self.win.shot;self.held=dict(rows=self.points(),x=e.x,y=e.y,moved=False);self.box.was=s['start'],s['frames']
  self.refresh();self.win.still_soon()
 def motion(self,e):
  h=self.held
  if not h or not h['moved'] and abs(e.x-h['x'])+abs(e.y-h['y'])<4:return
  h['moved']=True;n=self.sel;rows=list(h['rows']);x,v=self.value(e.x,e.y)
  # The first and last point stay at the clip ends. Points cannot pass each other.
  x=0 if n==0 else 1 if n==len(rows)-1 else min(rows[n+1][0]-.03,max(rows[n-1][0]+.03,x))
  # Without a curve the whole line moves, which is an even speed.
  rows=[(q,v) for q,_ in rows] if self.box.curve.get()=='일정' and len(rows)==2 else rows
  rows[n]=(x,v)
  try:
   if self.box.curve.get()=='일정':self.box.apply_speed(round(v*100))
   else:self.write(rows,False)
  except ValueError as ex:self.win.msg.set(str(ex)[:120]);return
  self.win.times();self.refresh()
  if not self.win.later:self.win.still_soon()
 def release(self,e):
  h=self.held;self.held=None
  if not h:return
  try:self.win.share()
  except ValueError as ex:self.win.restore(self.win.undo[-1]);self.win.msg.set(str(ex)[:120])
  self.win.forget();self.win.select(self.win.i)
  if h['moved']:self.finish()
 def double(self,e):
  if self.near(e) is None:self.insert(*self.value(e.x,e.y))
 def press_right(self,e):
  """Right-click removes a point."""
  n=self.near(e)
  if n is not None:self.sel=n;self.remove()
 def insert(self,x,v):
  rows=self.points();n=next((k for k,r in enumerate(rows) if r[0]>x),len(rows)-1)
  if len(rows)>=effects.POINTS:self.win.msg.set(f'점은 {effects.POINTS}개까지 넣을 수 있습니다.');return
  if n<1 or x-rows[n-1][0]<.03 or rows[n][0]-x<.03:return
  rows.insert(n,(x,v));self.sel=n;self.write(rows);self.finish()
 def add(self):
  """New point on the line, in the middle of the widest gap."""
  rows=self.points();n=max(range(1,len(rows)),key=lambda k:rows[k][0]-rows[k-1][0]);x=(rows[n][0]+rows[n-1][0])/2
  k=self.box.curve.get();v=self.total if k=='일정' else effects.speeds(self.key() if k==effects.CUSTOM else k)[round(x*1000)]*self.gain(k);self.insert(x,v)
 def remove(self):
  rows=self.points()
  if self.sel in (None,0,len(rows)-1):self.win.msg.set('양 끝의 점은 지울 수 없습니다.');return
  rows.pop(self.sel);self.sel=None;self.write(rows);self.finish()
 def flat(self):
  """Back to the original speed with three points at 1x."""
  self.sel=None;self.write([(0,1),(.5,1),(1,1)]);self.finish()
