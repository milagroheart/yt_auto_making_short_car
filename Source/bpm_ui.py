"""박자를 못 찾은 음악의 BPM을 묻는 창. 닫힌 뒤 value에 입력한 숫자가 남고, 취소하면 None입니다."""
import tkinter as tk
from pathlib import Path
from library_ui import center

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'

class AskBpm:
 def __init__(self,app,path,start):
  self.value=None;w=self.w=tk.Toplevel(app.r);w.withdraw();w.title('BeatCut   /   BPM 입력');w.configure(bg=P,padx=22,pady=18);w.transient(app.r);w.resizable(False,False)
  def text(t,size,color):tk.Label(w,text=t,font=(F,size),bg=P,fg=color,justify='left',anchor='w',wraplength=520).pack(fill='x')
  text('이 음악에서 박자를 찾지 못했습니다.',15,T);text(Path(path).name,12,A)
  text('컷을 나눌 빠르기를 70~200 사이로 입력하세요. 숫자가 클수록 컷이 빨라집니다. 잘 모르면 그대로 확인을 누르세요.',12,M)
  row=tk.Frame(w,bg=P);row.pack(fill='x',pady=(12,4));self.text=tk.StringVar(value=str(start))
  tk.Label(row,text='BPM',font=(F,14),bg=P,fg=T).pack(side='left',padx=(0,10))
  box=self.box=tk.Entry(row,textvariable=self.text,font=(F,16),width=6,justify='center',bg=B,fg=T,insertbackground=T,bd=0);box.pack(side='left',ipady=6)
  for t,fn,on in (('작업 취소',w.destroy,False),('확인',self.done,True)):
   tk.Button(row,text=t,command=fn,font=(F,13,'bold' if on else 'normal'),bg=A if on else B,fg=BG if on else T,activebackground='#c6fac4',relief='flat',bd=0,padx=14,pady=6).pack(side='right',padx=(6,0))
  self.say=tk.Label(w,text='',font=(F,12),bg=P,fg='#ffb4a8',anchor='w');self.say.pack(fill='x')
  w.bind('<Return>',lambda e:self.done());w.bind('<Escape>',lambda e:w.destroy())
  center(w,app.r);w.grab_set();box.focus_set();box.select_range(0,'end');w.wait_window()   # 답할 때까지 여기서 기다립니다
 def done(self):
  s=self.text.get().strip()
  if not (s.isdecimal() and 70<=int(s)<=200):self.say.config(text='70~200 사이의 숫자를 입력하세요.');return
  self.value=int(s);self.w.destroy()
