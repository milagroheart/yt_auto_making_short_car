"""Strip with the speed, speed curve and colour of the selected clip."""
import tkinter as tk
import effects,timeline
from effect_picker import Slider
from curve_ui import CurveBox

P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'
LABELS=dict(light='밝기',contrast='대비',rich='채도',warm='색온도',sharp='선명도')

class GradeBox(tk.Frame):
 def __init__(self,parent,win):
  super().__init__(parent,bg=P,highlightthickness=2,highlightbackground='#5a6672',padx=8,pady=4);self.win=win;self.was=None
  self.on=tk.BooleanVar(value=True);self.speed=tk.IntVar(value=100);self.curve=tk.StringVar(value='일정');self.points=None;self.colors={k:tk.IntVar() for k in effects.COLORS}
  row=tk.Frame(self,bg=P);row.pack(fill='x')
  tk.Label(row,text='평균 속도 %',font=(F,11,'bold'),bg=P,fg=A).pack(side='left')
  Slider(row,self.speed,self.on,self.drag_speed,win.drop_power,P,low=25,high=300).pack(side='left',fill='x',expand=True,padx=4)
  tk.Label(row,textvariable=self.speed,font=(F,10),width=4,bg=P,fg=T).pack(side='left')
  tk.Button(row,text='속도 · 색 초기화',command=self.reset,font=(F,10),bg=B,fg=T,activebackground=A,relief='flat',bd=0,padx=7,pady=2,takefocus=0).pack(side='right',padx=(10,0))
  self.lines=CurveBox(self,win,self);self.lines.pack(fill='x',pady=(4,0))
  row=tk.Frame(self,bg=P);row.pack(fill='x',pady=(1,0))
  for n,(k,text) in enumerate(LABELS.items()):
   cell=tk.Frame(row,bg=P);cell.grid(row=0,column=n,sticky='ew',padx=(0 if n==0 else 10,0));row.columnconfigure(n,weight=1,uniform='color')
   tk.Label(cell,text=text,font=(F,11),bg=P,fg=T).pack(side='left')
   Slider(cell,self.colors[k],self.on,win.drag_power,win.drop_power,P,low=-100).pack(side='left',fill='x',expand=True,padx=3)
   tk.Label(cell,textvariable=self.colors[k],font=(F,10),width=4,bg=P,fg=M).pack(side='left')
 def values(self):
  """Part of the clip's effect settings that is edited here."""
  return dict(curve=self.curve.get(),points=self.points,color={k:v.get() for k,v in self.colors.items()})
 def fill(self,cfg):
  self.was=None
  self.speed.set(self.win.shot.get('speed',100));self.curve.set(cfg['curve']);self.points=cfg['points']
  for k,v in self.colors.items():v.set(cfg['color'].get(k,0))
  self.lines.refresh()
 def changed(self):
  """True when this clip has something set here."""
  return self.speed.get()!=100 or self.curve.get()!='일정' or any(v.get() for v in self.colors.values())
 def drag_speed(self,first):
  w=self.win;s=w.shot
  if first:w.stop();w.remember();self.was=s['start'],s['frames'];return
  try:self.apply_speed(self.speed.get())
  except ValueError as ex:w.msg.set(str(ex)[:120]);return
  w.times();self.lines.refresh();w.still_soon()
 def apply_speed(self,v):
  """Average speed of the clip in percent."""
  s=self.win.shot
  # While dragging, always start from the part used before, so its middle does not drift.
  if self.was:s['start'],s['frames']=self.was
  timeline.set_speed(self.win.tl,[s],max(10,min(1000,v)),self.win.info);self.speed.set(s.get('speed',100))
 def reset(self):
  w=self.win
  def fn():
   timeline.set_speed(w.tl,[w.shot],100,w.info);self.curve.set('일정')
   for v in self.colors.values():v.set(0)
   w.shot['effects']=w.settings();w.share(('curve','color','speed'))   # also the other selected clips
  w.edit(fn)
