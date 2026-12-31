"""Window for converting single videos: larger picture, more frames per second and a clearer picture. Separate from the editing."""
import os,queue,threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk,filedialog as fd,messagebox as mb
import chime   # 작업이 끝나면 울리는 알림음
import convert,quality
from library_ui import center
from main_ui import Choice,Sorter,natural,small,BG,P,T,M,A,F

class Convert:
 def __init__(self,app):
  self.app=app;self.stop=threading.Event();self.q=queue.Queue();self.running=False;self.infos={};self.made=[];self.state={};self.files=list(dict.fromkeys(map(str,app.files)))
  w=self.w=tk.Toplevel(app.r);w.title('BeatCut   /   영상 변환');w.configure(bg=P,padx=20,pady=16);w.transient(app.r)
  self.text('고른 영상을 더 크게, 더 부드럽게, 더 또렷하게 만들어 새 파일로 저장합니다. 원본과 타임라인은 바뀌지 않습니다.',13,T)
  s=ttk.Style(w);s.configure('Conv.Treeview',font=(F,12),rowheight=30,background=BG,fieldbackground=BG,foreground=T);s.configure('Conv.Treeview.Heading',font=(F,11));s.map('Conv.Treeview',background=[('selected','#385444')],foreground=[('selected',T)])
  box=tk.Frame(w,bg=BG);box.pack(fill='both',expand=True,pady=(10,4));self.table=ttk.Treeview(box,columns=('now','to','state'),height=7,selectmode='extended',style='Conv.Treeview');bar=ttk.Scrollbar(box,command=self.table.yview);self.table.config(yscrollcommand=bar.set)
  bar.pack(side='right',fill='y');self.table.pack(side='left',fill='both',expand=True)
  for c,t,n in (('#0','영상 (Ctrl이나 Shift로 여러 개 선택)',320),('now','지금',190),('to','변환 뒤',265),('state','상태',115)):self.table.heading(c,text=t,anchor='w');self.table.column(c,width=n,anchor='w')
  # 번호가 아니라 파일 이름으로, 크기는 화면 넓이로 비교합니다. 변환도 보이는 순서대로 합니다.
  self.sorter=Sorter(self.table,{'#0':lambda k:natural(Path(self.files[int(k)]).name),'now':lambda k:(lambda i:(i[0]*i[1],float(i[2])) if i else (0,0))(self.info(self.files[int(k)]))})
  row=self.row();self.open_btn=small(row,'다른 파일 열기',self.more);self.open_btn.pack(side='left');small(row,'모두 선택',lambda:self.table.selection_set(self.table.get_children())).pack(side='left',padx=6)
  self.size=tk.StringVar(value='1080p');self.fps=tk.StringVar(value='60fps');self.clear=tk.StringVar(value='끄기');self.method=tk.StringVar(value=list(convert.METHODS)[1])
  self.choices=[]
  for title,var,items in (('크기',self.size,convert.SIZES),('프레임',self.fps,convert.RATES),('화질 개선',self.clear,convert.CLEAR),('AI 방식',self.method,convert.METHODS)):
   row=self.row();tk.Label(row,text=title,font=(F,13),width=8,anchor='w',bg=P,fg=M).pack(side='left');c=Choice(row,var,[(k,k) for k in items],size=13);c.pack(side='left');self.choices.append(c)
   var.trace_add('write',lambda *_:self.picked())
  self.bar=ttk.Progressbar(w,maximum=100);self.bar.pack(fill='x',pady=(12,4))
  self.note=tk.StringVar();tk.Label(w,textvariable=self.note,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=880,height=3).pack(fill='x')
  row=self.row();self.leave=small(row,'닫기',self.close);self.leave.pack(side='right')
  self.go=small(row,'선택한 영상 변환',self.start,BG,13,True);self.go.config(bg=A);self.go.pack(side='right',padx=6)
  self.use=small(row,'만든 영상을 목록에 추가',self.add);self.use.pack(side='right');self.show=small(row,'저장 폴더 열기',self.folder);self.show.pack(side='right',padx=6)
  self.text('AI는 그래픽카드를 사용하며 오래 걸릴 수 있습니다. 빠르게 움직이거나 가려지는 부분은 새 프레임이 조금 뭉개질 수 있습니다. 화질 개선은 AI가 세부를 추측해 그립니다.  ·  RIFE, Real-ESRGAN',10,M)
  w.protocol('WM_DELETE_WINDOW',self.close);self.fill()
  if self.files:self.table.selection_set('0')
  center(w,app.r);w.grab_set();self.poll()
 def row(self):r=tk.Frame(self.w,bg=P);r.pack(fill='x',pady=(8,0));return r
 def text(self,t,size,color):tk.Label(self.w,text=t,font=(F,size),bg=P,fg=color,justify='left',anchor='w',wraplength=890).pack(fill='x',pady=(4,0))
 def out(self):return Path(self.app.var['out'].get()).resolve()/'영상 변환'

 # ---- list
 def info(self,f):
  if f not in self.infos:
   try:self.infos[f]=convert.info(f)
   except ValueError:self.infos[f]=None
  return self.infos[f]
 def plan(self,f):
  """New size and frame rate as text, or empty when nothing would change."""
  i=self.info(f)
  if not i:return ''
  big,factor=convert.target(*i[:3],self.size.get(),self.fps.get())
  if not big and factor==1 and not self.better():return ''
  w,h=big or i[:2];return f'{w}×{h}  ·  {float(i[2]*factor):.4g}fps'+('  ·  개선' if self.better() else '')
 def better(self):return convert.CLEAR[self.clear.get()]>0
 def picked(self):
  if self.better() and self.method.get()==convert.BASIC:self.method.set(list(convert.METHODS)[1])   # comes back here
  else:self.fill()
 def fill(self):
  for n,f in enumerate(self.files):
   i=self.info(f);to=self.plan(f);row=dict(text=f'{n+1:02}   {Path(f).name}',values=(f'{i[0]}×{i[1]}  ·  {i[2]:.4g}fps' if i else '읽을 수 없음',to or ('이미 충분함' if i else ''),self.state.get(f,'')))
   if self.table.exists(str(n)):self.table.item(str(n),**row)
   else:self.table.insert('','end',iid=str(n),**row)
  busy=self.running
  for b,on in ((self.go,not busy and self.files),(self.open_btn,not busy),(self.use,not busy and self.made),(self.show,not busy and self.made)):b.config(state='normal' if on else 'disabled')
  for n,c in enumerate(self.choices):
   # The method matters only when the picture gets larger or clearer, and only the AI makes it clearer.
   for k,b in c.items.items():b.config(state='disabled' if busy or n==3 and (not convert.SIZES[self.size.get()] and not self.better() or k==convert.BASIC and self.better()) else 'normal')
  self.leave.config(text='취소' if busy else '닫기')
 def more(self):
  p=fd.askopenfilenames(parent=self.w,title='변환할 영상',filetypes=[('영상','*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),('전체','*.*')])
  self.take(p)
 def take(self,p):
  new=[str(x) for x in p if str(x) not in self.files];first=len(self.files);self.files+=new;self.fill();self.sorter.again()
  if new:self.table.selection_set([str(k) for k in range(first,len(self.files))]);self.table.see(str(len(self.files)-1))

 # ---- work in the background
 def start(self):
  if self.running:return
  rows=[f for f in (self.files[int(k)] for k in self.table.selection()) if self.plan(f)]
  if not rows:self.note.set('변환할 영상을 목록에서 선택하세요. "이미 충분함"인 영상은 더 큰 크기나 프레임, 화질 개선을 골라야 합니다.');return
  size,fps,method,folder=self.size.get(),self.fps.get(),self.method.get(),self.out();clear=self.clear.get()
  need=[];model=convert.METHODS[method];grow=self.better() or any(convert.target(*self.info(f)[:3],size,fps)[0] for f in rows);faster=any(convert.target(*self.info(f)[:3],size,fps)[1]!=1 for f in rows)
  if grow and model and not (quality.tool() and quality.has(model)):need.append((quality.install,'업스케일 AI (약 48MB)'))
  if faster and not convert.installed():need.append((convert.install,'프레임 AI (약 12MB)'))
  self.stop.clear();self.running=self.app.busy=True;self.bar['value']=0
  for f in rows:self.state[f]='대기'
  self.fill()
  def check():
   if self.stop.is_set():raise InterruptedError()
  say=lambda s:self.q.put(('say',s))
  def work():
   bad=0;now=None;ok=False   # ok: 저장한 영상이 있어 알림음을 울릴지
   try:
    for fn,name in need:say(f'처음 한 번만 설치합니다. {name}');fn(lambda s,name=name:say(f'{name}   {s}'),check)
    if grow and model and not quality.has(model):raise ValueError('이 AI 모델을 설치하지 못했습니다. 다른 방식을 골라 주세요.')
    for n,f in enumerate(rows,1):
     now=f;check();self.q.put(('state',(f,'변환 중')));say(f'{n}/{len(rows)}   {Path(f).name}   준비 중')
     def progress(done,total,left,n=n,f=f):
      self.q.put(('bar',100*done/total));say(f'{n}/{len(rows)}   {Path(f).name}   {done}/{total} 프레임   ·   '+(f'약 {round(left/60)}분 남음' if left>90 else f'약 {round(left)}초 남음'))
     try:self.q.put(('made',(f,convert.convert(f,size,fps,method,clear,folder,progress,check))))
     except InterruptedError:raise
     except Exception as ex:
      bad+=1;self.q.put(('state',(f,'실패')));last=str(ex)[:500] or type(ex).__name__
      if len(rows)==1:raise
    ok=bad<len(rows);out=f'{len(rows)-bad}개 영상을 저장했습니다.  {folder}'+(f'\n{bad}개는 실패했습니다. {last}' if bad else '')
   except InterruptedError:out='취소했습니다. 끝난 영상은 남아 있습니다.'
   except Exception as ex:out=str(ex)[:500] or type(ex).__name__
   self.q.put(('end',(out,ok)))
  threading.Thread(target=work,daemon=True).start()
 def poll(self):
  while not self.q.empty():
   k,x=self.q.get()
   if k=='say':self.note.set(x)
   elif k=='bar':self.bar['value']=x
   elif k=='state':self.state[x[0]]=x[1];self.fill()
   elif k=='made':self.state[x[0]]='완료';self.made.append(str(x[1]));self.fill()
   else:
    self.running=self.app.busy=False;self.note.set(x[0])
    if x[1]:chime.ring()
    for f,s in self.state.items():
     if s in ('대기','변환 중'):self.state[f]=''
    self.fill()
  self.job=self.w.after(150,self.poll)
 def add(self):p=self.made;self.made=[];self.close();self.app.add_files(p)
 def folder(self):
  try:os.startfile(str(self.out()))
  except OSError:self.note.set('폴더를 열 수 없습니다. '+str(self.out()))
 def close(self):
  if self.running:
   if not self.stop.is_set() and mb.askyesno('영상 변환','변환을 취소할까요? 끝난 영상은 남습니다.',parent=self.w):self.stop.set();self.note.set('취소 중…')
   return
  self.w.after_cancel(self.job);self.w.destroy()
