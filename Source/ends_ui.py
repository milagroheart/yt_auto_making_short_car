"""Window of the timeline editor: add a video before or after everything, or cut seconds off either side."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog as fd,ttk
import ends
from library_ui import center
from main_ui import BG,P,T,M,A,B,F,Choice,small

class Ends:
 def __init__(self,win):
  self.win=win;self.app=win.app;w=self.w=tk.Toplevel(win.w);w.title('BeatCut   /   앞뒤 붙이기 · 자르기');w.configure(bg=P,padx=22,pady=16);w.transient(win.w)
  self.front=tk.BooleanVar(value=False);self.play=tk.BooleanVar(value=True);self.add=tk.StringVar(value='3');self.cut=tk.StringVar(value='1');self.cut_front=tk.BooleanVar(value=False);self.now=tk.StringVar()
  tk.Label(w,textvariable=self.now,font=(F,13),bg=P,fg=A,anchor='w').pack(fill='x')
  self.head('영상 붙이기');Choice(self.row('위치'),self.front,[(True,'맨 앞에'),(False,'맨 뒤에')],size=13).pack(side='left')
  row=self.row('영상');self.box=ttk.Combobox(row,state='readonly',font=(F,12),width=34);self.box.pack(side='left');small(row,'다른 파일 가져오기',self.fetch,size=12).pack(side='left',padx=8)
  self.seconds(self.row('길이'),self.add)
  Choice(self.row('음악'),self.play,[(True,'이어지게'),(False,'소리 없이')],size=13).pack(side='left')
  b=small(self.row(''),'붙이기',self.attach,BG,14,True);b.config(bg=A);b.pack(side='left')
  self.head('자르기');Choice(self.row('위치'),self.cut_front,[(True,'앞에서'),(False,'뒤에서')],size=13).pack(side='left')
  self.seconds(self.row('길이'),self.cut);small(self.row(''),'자르기',self.trim,T,14,True).pack(side='left')
  self.say=tk.StringVar(value='붙인 뒤에는 클립을 눌러 사용할 구간을 고를 수 있습니다. Ctrl+Z로 되돌립니다.');tk.Label(w,textvariable=self.say,font=(F,11),bg=P,fg=M,anchor='w',justify='left',wraplength=560).pack(fill='x',pady=(10,0))
  small(w,'닫기',self.close,size=13).pack(anchor='e',pady=(8,0));self.fill();w.protocol('WM_DELETE_WINDOW',self.close);w.bind('<Escape>',lambda e:self.close());w.bind('<Control-z>',lambda e:self.back());w.bind('<Control-y>',lambda e:self.again());center(w,win.w);w.grab_set()
 def head(self,text):tk.Label(self.w,text=text,font=(F,14,'bold'),bg=P,fg=T,anchor='w').pack(fill='x',pady=(12,2))
 def row(self,name):
  row=tk.Frame(self.w,bg=P);row.pack(fill='x',pady=4);tk.Label(row,text=name,font=(F,13),bg=P,fg=M,width=6,anchor='w').pack(side='left');return row
 def seconds(self,row,var):
  Choice(row,var,[(str(n),f'{n}초') for n in (1,2,3,5,10)],size=13).pack(side='left');tk.Label(row,text='직접',font=(F,12),bg=P,fg=M).pack(side='left',padx=(12,4))
  tk.Entry(row,textvariable=var,width=4,font=(F,13),bg=B,fg=T,insertbackground=T,bd=0,justify='center').pack(side='left',ipady=5)
 def fill(self,row=None):
  self.box['values']=[f'{n+1:02}   {Path(f).name}' for n,f in enumerate(self.app.files)]
  if self.app.files:self.box.current(row if row is not None else max(0,self.box.current()))
  self.now.set(f"지금 {self.win.tl['duration']}초  ·  {ends.SHORTEST}~{ends.LONGEST}초까지 만들 수 있습니다.")
 def fetch(self):
  """Add a video to the project, then choose it here."""
  p=fd.askopenfilename(parent=self.w,title='붙일 영상',filetypes=[('영상','*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),('전체','*.*')])
  if not p:return
  n=len(self.app.files);auto=self.app.auto.get();self.app.auto.set(False)   # no new music suggestion for this
  try:self.app.add_files([p])
  finally:self.app.auto.set(auto)
  if len(self.app.files)>n:self.fill(n)
 def number(self,var):
  try:return int(var.get())
  except ValueError:raise ValueError('길이는 초 단위 숫자로 적어 주세요.') from None
 def attach(self):
  """Add the chosen video as one new clip."""
  n=self.box.current();win=self.win
  if n<0:self.say.set('붙일 영상을 고르세요.');return
  try:
   secs=self.number(self.add);f=str(self.app.files[n]);rate,count=win.info(f)
   if secs>max(1,int(count/rate)):raise ValueError(f'이 영상은 {count/rate:.1f}초입니다. 더 짧게 적어 주세요.')
  except ValueError as ex:self.say.set(str(ex)[:150]);return
  front=self.front.get();music=self.app.var['music'].get(),win.tl.get('begin',0),win.tl.get('wait',0)   # 타임라인을 배치할 때 쓴 위치
  self.run(lambda:ends.attach(win.tl,f,n,secs,front,win.info,self.play.get(),music),lambda:0 if front else len(win.tl['shots'])-1,f"{'맨 앞' if front else '맨 뒤'}에 {secs}초를 붙였습니다.")
 def trim(self):
  try:secs=self.number(self.cut)
  except ValueError as ex:self.say.set(str(ex));return
  front=self.cut_front.get();self.run(lambda:ends.trim(self.win.tl,secs,front,self.win.info),lambda:0 if front else len(self.win.tl['shots'])-1,f"{'앞' if front else '뒤'}에서 {secs}초를 잘랐습니다.")
 def run(self,fn,at,text):
  """One change as one undo step of the editor."""
  self.say.set('음악을 맞추는 중…');self.w.update_idletasks();self.win.msg.set('')
  if self.win.edit(fn):self.win.many={0};self.win.only(at());self.win.load_wave();self.win.draw();self.say.set(text+' Ctrl+Z로 되돌립니다.')
  else:self.say.set(self.win.msg.get())
  self.fill()
 def back(self):self.win.undo_last();self.fill()
 def again(self):self.win.redo_last();self.fill()   # Ctrl+Y: 되돌린 것을 다시 실행
 def close(self):self.w.destroy();self.win.w.grab_set();self.win.w.focus_set()
