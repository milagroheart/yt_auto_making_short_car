"""Settings strip for the text on the licence plate."""
import tkinter as tk
from tkinter import ttk
import plate
from effect_picker import Slider

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'
ALL,OWN,NONE='모든 영상에 같은 문구','이 영상만 다른 문구','이 영상은 빼기'

class PlateBox(tk.Frame):
 """Changes go through the timeline window, so they can be undone."""
 def __init__(self,parent,win):
  super().__init__(parent,bg=P,highlightthickness=2,highlightbackground='#5a6672',padx=8,pady=4)
  self.win=win;self.filling=self.typing=False;self.pause=None;self.text=tk.StringVar();self.style=tk.StringVar();self.scope=tk.StringVar();self.least=tk.IntVar(value=12);self.on=tk.BooleanVar(value=True);self.state=tk.StringVar()
  row=self.line();self.label(row,'번호판 문구',A)
  e=self.entry=tk.Entry(row,textvariable=self.text,font=(F,13),bg=B,fg=T,insertbackground=T,disabledbackground=P,relief='flat',width=10);e.pack(side='left',fill='x',expand=True,ipady=3,padx=4)
  e.bind('<Return>',lambda ev:win.w.focus_set());self.text.trace_add('write',self.typed)
  self.label(row,'색');self.combo(row,self.style,tuple(plate.STYLES),15,lambda:self.change(style=self.style.get()))
  self.combo(row,self.scope,(ALL,OWN,NONE),19,self.set_scope)
  row=self.line();self.label(row,'이 크기부터 나오기')
  Slider(row,self.least,self.on,self.drag,win.drop_music,P,low=plate.LEAST[0],high=plate.LEAST[1]).pack(side='left',fill='x',expand=True,padx=3)
  tk.Label(row,textvariable=self.least,font=(F,10),width=3,bg=P,fg=M).pack(side='left');self.label(row,'%')
  tk.Label(row,textvariable=self.state,font=(F,11),bg=P,fg=A,anchor='e',width=34).pack(side='right')
 def line(self):row=tk.Frame(self,bg=P);row.pack(fill='x',pady=2);return row
 def label(self,row,text,color=M):tk.Label(row,text=text,font=(F,11,'bold' if color==A else 'normal'),bg=P,fg=color).pack(side='left',padx=(0,3))
 def combo(self,row,var,values,width,fn):
  c=ttk.Combobox(row,textvariable=var,values=values,state='readonly',width=width,font=(F,11));c.pack(side='left',padx=(0,6));c.bind('<<ComboboxSelected>>',lambda e:fn())

 # ---- data
 @property
 def file(self):return self.win.shot['file']
 @property
 def row(self):return plate.chosen(self.win.tl,self.file)
 def edited(self,**new):
  """The settings in use for this video, changed. The first change makes the row for all videos."""
  rows=self.win.tl.setdefault('plate',[]);r=self.row
  if r is None:r=dict(plate.DEFAULT);rows.append(r)
  r.update(new)
 def refresh(self):
  r=self.row or plate.DEFAULT;self.filling=True
  # Leave the entry alone while typing, because the cleaned text can differ by a space.
  if not self.typing or self.text.get()[:plate.LONGEST]!=r['text']:self.text.set(r['text'])
  self.style.set(r['style']);self.least.set(r['least']);self.scope.set(ALL if not r['file'] else OWN if r['text'].strip() else NONE);self.filling=False;self.tell()
 def tell(self):
  """Say what was found in the selected clip."""
  s=self.win.shot;r=plate.active(self.win.tl,s['file'])
  if not r:self.state.set('');return
  try:t=plate.track(s['file'],s['start'],s['frames'],wait=False)
  except OSError:self.state.set('');return
  if t is None:self.state.set('이 클립에서 번호판 찾는 중...');return
  if not t.found:self.state.set('이 클립에는 번호판이 없습니다');return
  big=max(t.wide)*100;self.state.set(f"가장 클 때 {big:.0f}%"+(' · 작아서 안 나옵니다' if big<r['least']*.95 else ' · 문구가 나옵니다'))
 def change(self,**new):self.win.edit(lambda:self.edited(**new))
 def set_scope(self):
  """One text for all videos, another one for this video, or none here."""
  new=self.scope.get();old=dict(self.row or plate.DEFAULT)
  def fn():
   rows=[r for r in self.win.tl.get('plate',[]) if r['file']!=self.file]
   if new!=ALL:rows.append(dict(old,file=self.file,text='' if new==NONE else old['text'].strip() or 'BEATCUT'))
   if rows:self.win.tl['plate']=rows
   else:self.win.tl.pop('plate',None)
  self.win.edit(fn)
 def typed(self,*_):
  """Typing without a long pause is one undo step."""
  if self.filling:return
  w=self.win
  if not self.typing:w.stop();w.remember();self.typing=True
  if self.pause:self.after_cancel(self.pause)
  self.pause=self.after(1500,self.rest)
  self.edited(text=self.text.get()[:plate.LONGEST]);w.name_plate();self.tell();w.still_soon();w.warm_soon()
 def rest(self):self.pause=None;self.typing=False
 def drag(self,first):
  if first:self.win.stop();self.win.remember()
  else:self.edited(least=self.least.get());self.tell();self.win.still_soon()
