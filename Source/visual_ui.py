"""타임라인의 '추가 장면 ▼ → 비주얼라이저 넣기'에서 여는 창 (그리는 부분은 visualizer.py)."""
import copy,queue,threading
import tkinter as tk
from pathlib import Path
import chime,visualizer
from engine import dims,finish_audio,load_audio
from library_ui import center
from main_ui import BG,P,T,M,A,B,F,Choice,small

class Visual:
 """자리, 길이, 바탕을 고르면 지금 음악에 맞춰 그려 넣습니다. win = 타임라인 창."""
 def __init__(self,win):
  self.win=win;self.app=win.app;self.q=queue.Queue();self.stop=threading.Event();self.working=False
  w=self.w=tk.Toplevel(win.w);w.withdraw();w.title('BeatCut   /   비주얼라이저');w.configure(bg=P,padx=22,pady=16);w.transient(win.w)
  tk.Label(w,text='금빛 프랙탈 문양이 음악에 맞춰 움직입니다.',font=(F,14),bg=P,fg=T,anchor='w').pack(fill='x')
  tk.Label(w,text='영상 길이는 그대로이고, 고른 부분을 덮습니다.',font=(F,11),bg=P,fg=M,anchor='w').pack(fill='x',pady=(0,8))
  self.front=tk.BooleanVar(value=False);self.secs=tk.StringVar(value='5');self.look=tk.StringVar(value='dark')
  Choice(self.row('위치'),self.front,[(True,'맨 앞 (인트로)'),(False,'맨 뒤 (끝부분)')],size=13).pack(side='left')
  row=self.row('길이');Choice(row,self.secs,[(str(n),f'{n}초') for n in (3,5,8)],size=13).pack(side='left');tk.Label(row,text='직접',font=(F,12),bg=P,fg=M).pack(side='left',padx=(12,4))
  tk.Entry(row,textvariable=self.secs,width=4,font=(F,13),bg=B,fg=T,insertbackground=T,bd=0,justify='center').pack(side='left',ipady=5)
  Choice(self.row('바탕'),self.look,[('dark','어두운 배경'),('over','영상이 비치게')],size=13).pack(side='left')
  self.say=tk.StringVar();tk.Label(w,textvariable=self.say,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=480).pack(fill='x',pady=(8,0))
  row=tk.Frame(w,bg=P);row.pack(fill='x',pady=(8,0));self.go=small(row,'만들어 넣기',self.start,BG,15,True,7);self.go.config(bg=A);self.go.pack(side='right');small(row,'닫기',self.close,size=13,pady=7).pack(side='right',padx=8)
  w.protocol('WM_DELETE_WINDOW',self.close);w.bind('<Escape>',lambda e:self.close());center(w,win.w);w.grab_set();self.poll()
 def row(self,name):
  row=tk.Frame(self.w,bg=P);row.pack(fill='x',pady=4);tk.Label(row,text=name,font=(F,13),bg=P,fg=M,width=6,anchor='w').pack(side='left');return row
 def start(self):
  if self.working:return
  tl=copy.deepcopy(self.win.tl);most=min(visualizer.LONG,tl['duration'])
  try:secs=float(self.secs.get())
  except ValueError:secs=0
  if not visualizer.SHORT<=secs<=most:self.say.set(f'길이는 {visualizer.SHORT}~{most}초로 적어 주세요.');return
  try:o=self.win.job()
  except ValueError:self.say.set('메인 화면의 길이와 BPM을 확인하세요.');return
  front,look=self.front.get(),self.look.get();size=dims(o['ratio'],min(1080,o['resolution']))   # 다른 추가 장면처럼 1080까지 그립니다
  self.working=True;self.stop.clear();self.go.config(state='disabled');self.say.set('음악을 듣는 중…')
  def check():
   if self.stop.is_set():raise InterruptedError('취소했습니다.')
  def work():
   try:self.q.put(('done',(visualizer.make(tl,finish_audio(o,tl,load_audio(tl)),secs,front,look,size,Path(tl['audio']).parent,check,lambda v:self.q.put(('part',v))),front)))
   except InterruptedError:self.q.put(('fail','취소했습니다. 바뀐 것은 없습니다.'))
   except Exception as ex:self.q.put(('fail','만들지 못했습니다. 바뀐 것은 없습니다.\n'+str(ex)[:200]))
  threading.Thread(target=work,daemon=True).start()
 def poll(self):
  while not self.q.empty():
   k,x=self.q.get()
   if k=='part':
    if not self.stop.is_set():self.say.set(f'그리는 중 {x:.0f}%')
    continue
   self.working=False;self.go.config(state='normal')
   if k=='fail':self.say.set(x);continue
   row,front=x;win=self.win;chime.ring();self.close()
   if win.edit(lambda:visualizer.put(win.tl,row,front)):
    half=win.tl['fps']//2;win.play((max(0,row['a']-half),min(win.total,row['a']+row['n']+half)))   # 넣은 부분을 바로 보여 줍니다
    win.msg.set("비주얼라이저를 넣었습니다. '추가 장면 ▼'에서 끄거나 뺄 수 있고, Ctrl+Z로 되돌립니다.")
   return
  self.job=self.w.after(120,self.poll)
 def close(self):
  if self.working:self.stop.set();self.say.set('취소하는 중…');return
  self.w.after_cancel(self.job);self.w.destroy();self.win.w.grab_set();self.win.w.focus_set()
