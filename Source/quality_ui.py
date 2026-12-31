"""Window for the AI enlargement: install the program once, then convert the videos of this project."""
import threading,queue
import tkinter as tk
from pathlib import Path
from tkinter import ttk,filedialog as fd,messagebox as mb
import cv2 as cv
import chime   # 작업이 끝나면 울리는 알림음
import quality
from library_ui import center
from main_ui import Sorter,natural

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'

class Upscale:
 def __init__(self,app):
  self.side=int(app.var['resolution'].get())   # 고른 출력 화질. 4K이면 4K용 사본을 만듭니다
  self.app=app;self.stop=threading.Event();self.q=queue.Queue();self.running=False;self.sizes={}
  w=self.w=tk.Toplevel(app.r);w.title('BeatCut   /   AI 업스케일');w.configure(bg=P,padx=20,pady=16);w.transient(app.r)
  self.text('작은 영상을 AI로 크게 만듭니다. 영상마다 한 번만 변환하고 다음부터는 바로 씁니다. 원본은 바뀌지 않습니다.\n변환하지 않은 영상은 기본 보정으로 나옵니다. 번호판이나 로고 모양이 원본과 조금 달라질 수 있습니다.',12,T)
  box=tk.Frame(w,bg=P);box.pack(fill='x',pady=(10,6));self.state=tk.StringVar();tk.Label(box,textvariable=self.state,font=(F,12,'bold'),bg=P,fg=A).pack(side='left')
  self.pick=self.button(box,'받아 둔 zip으로 설치',self.from_file);self.auto=self.button(box,'자동 설치 (약 48MB)',self.install,True)
  self.table=ttk.Treeview(w,columns=('size','state'),height=9,selectmode='extended');s=ttk.Style(w);s.configure('AI.Treeview',font=(F,12),rowheight=30,background=BG,fieldbackground=BG,foreground=T);s.configure('AI.Treeview.Heading',font=(F,11))
  s.map('AI.Treeview',background=[('selected','#385444')],foreground=[('selected',T)])
  self.table.config(style='AI.Treeview')
  for c,t,n in (('#0','영상',420),('size','크기',250),('state','상태',190)):self.table.heading(c,text=t);self.table.column(c,width=n,anchor='w')
  self.sorter=Sorter(self.table,{'#0':lambda k:natural(Path(self.files()[int(k)]).name),'size':lambda k:(lambda s:s[0]*s[1])(self.size(self.files()[int(k)]))})   # 번호가 아니라 이름과 화면 넓이로 비교
  self.table.pack(fill='both',expand=True,pady=6)
  box=tk.Frame(w,bg=P);box.pack(fill='x',pady=4)
  tk.Label(box,text='모델',font=(F,12),bg=P,fg=M).pack(side='left');self.model=tk.StringVar(value=next(iter(quality.MODELS)))
  self.models=ttk.Combobox(box,textvariable=self.model,values=list(quality.MODELS),state='readonly',width=16,font=(F,12));self.models.pack(side='left',padx=8)
  self.drop=self.button(box,'선택한 AI 영상 삭제',self.delete);self.one=self.button(box,'선택한 영상만 변환',lambda:self.start(True));self.all=self.button(box,'모두 변환',lambda:self.start(False),True)
  self.bar=ttk.Progressbar(w,maximum=100);self.bar.pack(fill='x',pady=(8,4))
  self.note=tk.StringVar(value='');tk.Label(w,textvariable=self.note,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=840).pack(fill='x')
  box=tk.Frame(w,bg=P);box.pack(fill='x',pady=(8,0));self.leave=self.button(box,'닫기',self.close)
  self.text('Real-ESRGAN · 프로그램은 MIT, 모델은 BSD 3-Clause 프로젝트에서 공개한 것입니다.',10,M)
  w.protocol('WM_DELETE_WINDOW',self.close);self.fill();center(w,app.r);w.grab_set();self.poll()
 def text(self,t,size,color):tk.Label(self.w,text=t,font=(F,size),bg=P,fg=color,justify='left',anchor='w').pack(fill='x')
 def button(self,box,t,fn,bright=False):
  b=tk.Button(box,text=t,command=fn,font=(F,12,'bold' if bright else 'normal'),bg=A if bright else B,fg=BG if bright else T,disabledforeground='#66717c',activebackground=A,relief='flat',bd=0,padx=10,pady=5);b.pack(side='right',padx=(6,0));return b

 # ---- list
 def files(self):return list(dict.fromkeys(map(str,self.app.files)))
 def size(self,f):
  if f not in self.sizes:
   v=cv.VideoCapture(f);self.sizes[f]=int(v.get(3)),int(v.get(4)),int(v.get(7));v.release()
  return self.sizes[f]
 def status(self,f):
  w,h,n=self.size(f)
  if not w or n<1:return '읽을 수 없음'
  if quality.copy_of(f,self.side,(w,h)).is_file():return '변환 완료'
  return '변환 필요' if quality.target(w,h,self.side) else '이미 충분함'
 def fill(self):
  keep=self.table.selection();self.table.delete(*self.table.get_children())
  for n,f in enumerate(self.files()):
   w,h,_=self.size(f);to=quality.target(w,h,self.side) if w else None
   self.table.insert('','end',iid=str(n),text=f'{n+1:02}   {Path(f).name}',values=(f'{w}×{h}'+(f'  →  {to[0]}×{to[1]}' if to else ''),self.status(f)))
  self.sorter.again()
  self.table.selection_set([k for k in keep if self.table.exists(k)])
  ready=quality.installed();self.state.set(f'AI 프로그램 설치됨  ·  {quality.HOME}' if ready else 'AI 프로그램이 설치되지 않았습니다.')
  usable=[k for k,m in quality.MODELS.items() if quality.has(m)] or list(quality.MODELS);self.models.config(values=usable)
  if self.model.get() not in usable:self.model.set(usable[0])
  busy=self.running
  for b,on in ((self.auto,not busy and not (ready and all(map(quality.has,quality.MODELS.values())))),(self.pick,not busy and not ready),(self.one,not busy and ready),(self.all,not busy and ready),(self.drop,not busy)):b.config(state='normal' if on else 'disabled')
  self.models.config(state='disabled' if busy else 'readonly');self.leave.config(text='취소' if busy else '닫기')

 # ---- work in the background
 def run(self,fn):
  self.stop.clear();self.running=self.app.busy=True;self.bar['value']=0;self.fill()
  def check():
   if self.stop.is_set():raise InterruptedError()
  def work():
   ok=False   # 끝까지 마쳤을 때만 알림음을 울립니다
   try:out=fn(lambda s:self.q.put(('say',s)),check);ok=True
   except InterruptedError:out='취소했습니다. 끝난 영상은 그대로 쓸 수 있습니다.'
   except Exception as ex:out=(str(ex)[:700] or type(ex).__name__)+'\n그동안 기본 보정으로 계속 쓸 수 있습니다.'
   self.q.put(('end',(out,ok)))
  threading.Thread(target=work,daemon=True).start()
 def install(self,file=None):
  def fn(say,check):
   try:quality.install(say,check,file)
   except OSError as ex:raise ValueError(f'설치 폴더에 저장하지 못했습니다. {quality.HOME}\n원인: '+quality.reason(ex)) from ex
   say('그래픽카드 확인 중');quality.test(check);return '설치했습니다. 이제 영상을 변환하세요.'
  self.run(fn)
 def from_file(self):
  f=fd.askopenfilename(parent=self.w,title=quality.TOOL.rsplit('/',1)[1],filetypes=[('zip','*.zip')])
  if f:self.install(f)
 def start(self,chosen):
  every=self.files();rows=[every[int(k)] for k in self.table.selection()] if chosen else every
  # A chosen video that is done is made again, for example with the other model.
  rows=[f for f in rows if self.status(f)=='변환 필요' or chosen and self.status(f)=='변환 완료' and quality.target(*self.size(f)[:2],self.side)]
  if not rows:self.note.set('변환할 영상을 목록에서 선택하세요.' if chosen else '변환이 필요한 영상이 없습니다.');return
  model=quality.MODELS[self.model.get()]
  def fn(say,check):
   for n,f in enumerate(rows,1):
    say(f'{n}/{len(rows)}   {Path(f).name}   준비 중')
    def progress(done,total,left,n=n,f=f):
     self.q.put(('bar',100*done/total));say(f'{n}/{len(rows)}   {Path(f).name}   {done}/{total} 프레임   ·   이 영상 약 {max(1,round(left/60))}분 남음' if left>90 else f'{n}/{len(rows)}   {Path(f).name}   {done}/{total} 프레임   ·   이 영상 약 {round(left)}초 남음')
    quality.convert(f,model,progress,check,self.side);self.q.put(('fill',None))
   return f'{len(rows)}개 영상을 변환했습니다. 미리보기와 완성 영상에 바로 쓰입니다.'
  self.run(fn)
 def delete(self):
  every=self.files();rows=[f for f in (every[int(k)] for k in self.table.selection()) if self.status(f)=='변환 완료']
  if not rows:self.note.set('삭제할 AI 영상을 목록에서 선택하세요. 원본은 지워지지 않습니다.');return
  if not mb.askyesno('AI 영상 삭제',f'{len(rows)}개의 AI 영상을 삭제할까요? 원본은 그대로 남습니다.',parent=self.w):return
  try:
   for f in rows:quality.copy_of(f,self.side,self.size(f)[:2]).unlink()
  except OSError:self.note.set('사용 중인 영상은 지울 수 없습니다. 잠시 뒤 다시 시도하세요.')
  self.fill()
 def poll(self):
  while not self.q.empty():
   k,x=self.q.get()
   if k=='say':self.note.set(x)
   elif k=='bar':self.bar['value']=x
   elif k=='fill':self.bar['value']=0;self.fill()
   else:
    self.running=self.app.busy=False;self.note.set(x[0]);self.fill()
    if x[1]:chime.ring()
  self.job=self.w.after(150,self.poll)
 def close(self):
  if self.running:
   if not self.stop.is_set() and mb.askyesno('AI 변환','변환을 취소할까요? 끝난 영상은 남습니다.',parent=self.w):self.stop.set();self.note.set('취소 중…')
   return
  self.w.after_cancel(self.job);self.w.destroy()
