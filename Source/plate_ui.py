"""Settings strip for the text on the licence plate."""
import tkinter as tk
from tkinter import ttk
import cv2 as cv
import plate,plate_spot_ui,timeline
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
  row=self.line()
  # 번호판이 없는 차에 직접 놓기, 고른 클립에서만 끄기
  self.place_btn=win.btn(row,'직접 놓기',self.place);self.place_btn.config(font=(F,11,'bold'),pady=1);self.place_btn.pack(side='left',padx=(0,6))
  self.off=tk.BooleanVar();win.check(row,'이 클립에서 끄기',self.off,self.switch).pack(side='left',padx=(0,8))
  self.label(row,'이 크기부터 나오기')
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
  self.off.set(bool(self.win.shot.get('plate_off')));self.place_btn.config(text='직접 놓기 ●' if plate.anchors(self.win.tl,self.win.shot) else '직접 놓기')
  self.style.set(r['style']);self.least.set(r['least']);self.scope.set(ALL if not r['file'] else OWN if r['text'].strip() else NONE);self.filling=False;self.tell()
 def tell(self):
  """Say what was found in the selected clip."""
  s=self.win.shot;r=plate.active(self.win.tl,s)
  if not r:self.state.set('이 클립에서는 껐습니다' if s.get('plate_off') else '');return
  try:t=plate.find(self.win.tl,s,wait=False)
  except OSError:self.state.set('');return
  if t is None:self.state.set('이 클립에서 번호판 찾는 중...');return
  if t.found and self.hidden():self.state.set('이 클립은 추가 장면에 가려집니다');return
  if not t.found:self.state.set('놓은 자리를 따라가지 못했습니다' if plate.anchors(self.win.tl,s) else "번호판이 없습니다 · '직접 놓기'");return
  if t.hand:self.state.set('직접 놓은 번호판이 나옵니다' if t.whole else '일부 장면은 놓침 · 그 장면에 다시 놓기');return
  big=max(t.wide)*100;self.state.set(f"가장 클 때 {big:.0f}%"+(' · 작아서 안 나옵니다' if big<r['least']*.95 else ' · 문구가 나옵니다'))
 def hidden(self):
  """클립의 절반 넘게 인트로, 3분할, 엔딩에 가려지는지. 그 화면의 번호판은 추가 장면을 만들 때 들어갑니다 (autopilot.gather)."""
  a,b=timeline.cuts(self.win.tl)[self.win.i:self.win.i+2]
  return sum(max(0,min(b,r['a']+r['n'])-max(a,r['a'])) for r in self.win.tl.get('films',[]) if r['on'] and r['kind']!='scan')*2>b-a
 def change(self,**new):self.win.edit(lambda:self.edited(**new))
 def switch(self):
  """고른 클립(여러 개면 모두)에서 번호판 문구를 끄거나 다시 켭니다."""
  off=self.off.get()
  def fn():
   for s in (self.win.shot,*self.win.others()):
    if off:s['plate_off']=True
    else:s.pop('plate_off',None)
  self.win.edit(fn)
 def place(self):
  """번호판이 없는 차에 번호판을 놓는 창을 엽니다 (plate_spot_ui.py)."""
  w=self.win;s=w.shot;w.stop()
  def accept(keys,shape):
   def fn():
    plate.put(w.tl,s,keys,shape)
    if keys:
     s.pop('plate_off',None)   # 놓았으면 이 클립에서 보여야 합니다
     if not plate.active(w.tl,s):self.edited(text='BEATCUT')
   if w.edit(fn) and keys and any(r['kind']=='intro' and r['on'] for r in w.tl.get('films',[])):w.msg.set("첫 화면(인트로)의 차에도 넣으려면 '추가 장면 ▼ → 인트로의 차 · 배경색 바꾸기'에서 다시 만들기를 누르세요.")
  try:plate_spot_ui.Place(w.w,w.tl,s,accept)
  except (ValueError,OSError,cv.error) as ex:w.msg.set(str(ex)[:120])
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
