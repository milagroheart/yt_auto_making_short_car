"""완성한 쇼츠 여러 개의 순서를 정하고 하나로 이어 붙이는 창. 계산은 stitch.py에 있습니다."""
import os,queue,threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk,filedialog as fd,messagebox as mb
import cv2 as cv
import chime   # 작업이 끝나면 울리는 알림음
import stitch
from library_ui import center
from main_ui import Sorter,natural,small,BG,P,T,M,A,F

THUMB=64   # 목록 그림의 높이

def clock(s):s=round(s);return f'{s//60}:{s%60:02}'

class Stitch:
 def __init__(self,app):
  self.app=app;self.stop=threading.Event();self.q=queue.Queue();self.running=False;self.files=[];self.infos={};self.pics={};self.made=None;self.drag=None
  w=self.w=tk.Toplevel(app.r);w.title('BeatCut   /   쇼츠 이어 붙이기');w.configure(bg=P,padx=20,pady=16);w.transient(app.r)
  self.text('완성한 쇼츠를 추가하고 순서를 정하면 하나의 영상으로 붙입니다. 각 영상의 내용과 소리는 그대로이고 원본도 바뀌지 않습니다.',13,T)
  s=ttk.Style(w);s.configure('Stitch.Treeview',font=(F,13),rowheight=THUMB+8,background=BG,fieldbackground=BG,foreground=T);s.configure('Stitch.Treeview.Heading',font=(F,11));s.map('Stitch.Treeview',background=[('selected','#385444')],foreground=[('selected',T)])
  box=tk.Frame(w,bg=BG);box.pack(fill='both',expand=True,pady=(10,4));self.table=ttk.Treeview(box,columns=('size','length'),height=6,selectmode='extended',style='Stitch.Treeview');bar=ttk.Scrollbar(box,command=self.table.yview);self.table.config(yscrollcommand=bar.set)
  bar.pack(side='right',fill='y');self.table.pack(side='left',fill='both',expand=True)
  for c,t,n in (('#0','순서 (끌어서 바꾸기, 두 번 클릭하면 재생)',560),('size','크기',210),('length','길이',90)):self.table.heading(c,text=t,anchor='w');self.table.column(c,width=n,anchor='w')
  # 정렬하면 붙이는 순서도 함께 바뀝니다.
  i=self.infos;self.sorter=Sorter(self.table,{'#0':lambda f:natural(Path(f).name),'size':lambda f:(i[f][0]*i[f][1],float(i[f][2])),'length':lambda f:i[f][3]/i[f][2]},self.sort)
  t=self.table;t.bind('<ButtonPress-1>',self.press);t.bind('<B1-Motion>',self.pull);t.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None));t.bind('<Double-1>',self.watch);t.bind('<Delete>',lambda e:self.drop())
  row=self.row();self.tools=[small(row,x,fn) for x,fn in (('쇼츠 파일 추가',self.more),('▲ 위로',lambda:self.shift(-1)),('▼ 아래로',lambda:self.shift(1)),('목록에서 빼기',self.drop))]
  for b in self.tools:b.pack(side='left',padx=(0,6))
  self.sum=tk.StringVar();tk.Label(row,textvariable=self.sum,font=(F,13),bg=P,fg=T).pack(side='right')
  self.bar=ttk.Progressbar(w,maximum=100);self.bar.pack(fill='x',pady=(12,4))
  self.note=tk.StringVar();tk.Label(w,textvariable=self.note,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=860,height=2).pack(fill='x')
  row=self.row();self.leave=small(row,'닫기',self.close);self.leave.pack(side='right')
  self.go=small(row,'하나로 붙이기',self.start,BG,13,True);self.go.config(bg=A);self.go.pack(side='right',padx=6)
  self.play=small(row,'결과 재생',lambda:self.launch(self.made));self.play.pack(side='right');self.words=small(row,'업로드 문구',self.post);self.words.pack(side='right',padx=6);self.show=small(row,'저장 폴더 열기',lambda:self.launch(self.out()));self.show.pack(side='right')
  w.protocol('WM_DELETE_WINDOW',self.close);self.fill();center(w,app.r);w.grab_set();self.poll()
 def row(self):r=tk.Frame(self.w,bg=P);r.pack(fill='x',pady=(8,0));return r
 def text(self,t,size,color):tk.Label(self.w,text=t,font=(F,size),bg=P,fg=color,justify='left',anchor='w',wraplength=870).pack(fill='x',pady=(4,0))
 def out(self):return Path(self.app.var['out'].get()).resolve()/'이어 붙인 영상'

 # ---- 목록. 줄의 이름은 파일 경로라서 순서를 바꿔도 선택이 따라갑니다.
 def fill(self):
  t=self.table
  for f in t.get_children():
   if f not in self.files:t.delete(f)
  for n,f in enumerate(self.files):
   i=self.infos[f];row=dict(text=f'  {n+1:02}   {Path(f).name}',values=(f'{i[0]}×{i[1]}  ·  {i[2]:.4g}fps',clock(i[3]/i[2])))
   if t.exists(f):t.item(f,**row);t.move(f,'',n)
   else:t.insert('',n,iid=f,image=self.pics[f],**row)
  if self.files:
   W,H,fps=stitch.target([self.infos[f] for f in self.files]);self.sum.set(f'{len(self.files)}개   ·   전체 {clock(sum(self.infos[f][3]/self.infos[f][2] for f in self.files))}   ·   {W}×{H}  {float(fps):.4g}fps')
  else:self.sum.set('')
  busy=self.running
  for b,on in ((self.go,not busy and len(self.files)>1),(self.play,not busy and self.made),(self.show,not busy and self.made),(self.words,not busy and self.made),*((b,not busy and (self.files or b is self.tools[0])) for b in self.tools)):b.config(state='normal' if on else 'disabled')
  self.leave.config(text='취소' if busy else '닫기')
 def more(self):
  folder=Path(self.app.var['out'].get())   # 완성한 쇼츠가 저장되는 폴더에서 시작
  self.take(fd.askopenfilenames(parent=self.w,title='이어 붙일 쇼츠 (Ctrl이나 Shift로 여러 개 선택)',initialdir=str(folder) if folder.is_dir() else None,filetypes=[('영상','*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),('전체','*.*')]))
 def take(self,paths):
  bad=[];new=[]
  for f in dict.fromkeys(map(str,paths)):
   if f in self.files:continue
   try:
    if f not in self.infos:
     i,img=stitch.look(f);k=THUMB/img.shape[0];img=cv.resize(img,(max(1,round(img.shape[1]*k)),THUMB),interpolation=cv.INTER_AREA)
     self.pics[f]=tk.PhotoImage(master=self.w,data=cv.imencode('.png',img)[1].tobytes());self.infos[f]=i
    self.files.append(f);new.append(f)
   except ValueError:bad.append(Path(f).name)
  if new:self.sorter.clear()   # 새 영상은 맨 뒤에 붙습니다
  self.fill()
  if new:self.table.selection_set(new);self.table.see(new[-1])
  self.note.set('읽을 수 없어 뺐습니다: '+', '.join(bad) if bad else '')
 def sort(self,files):
  """제목을 눌러 정한 순서. 붙이는 중에는 바꾸지 않습니다."""
  if self.running:return False
  self.files=list(files);self.fill()
  if files:self.note.set('정렬한 순서대로 붙입니다. 끌어서 다시 바꿀 수 있습니다.')
  return True
 def chosen(self):return [f for f in self.files if f in self.table.selection()]
 def shift(self,d):
  """선택한 영상들을 한 칸 옮깁니다. 여러 개이면 서로의 순서는 그대로입니다."""
  if self.running:return
  pick=set(self.chosen());f=self.files
  for n in (range(len(f)) if d<0 else range(len(f)-1,-1,-1)):
   if f[n] in pick and 0<=n+d<len(f) and f[n+d] not in pick:f[n],f[n+d]=f[n+d],f[n];self.sorter.clear()
  self.fill()
  if pick:self.table.see(next(x for x in (f if d<0 else f[::-1]) if x in pick))
 def drop(self):
  if self.running:return
  pick=self.chosen();self.files=[f for f in self.files if f not in pick];self.fill()
 def press(self,e):self.drag=None if self.running or e.state&5 else self.table.identify_row(e.y) or None   # Ctrl, Shift는 여러 개 선택용
 def pull(self,e):
  """끌고 있는 줄을 마우스가 있는 자리로 옮깁니다."""
  if not self.drag or self.running:return
  h=self.table.winfo_height()
  if e.y<30:self.table.yview_scroll(-1,'units')
  elif e.y>h-10:self.table.yview_scroll(1,'units')
  to=self.table.identify_row(max(30,min(e.y,h-10)))
  if to and to!=self.drag:n=self.files.index(to);self.files.remove(self.drag);self.files.insert(n,self.drag);self.sorter.clear();self.fill()
  return 'break'
 def watch(self,e):
  f=self.table.identify_row(e.y)
  if f:self.launch(f)
 def post(self):p=self.made;self.close();self.app.posting(p)   # 붙인 영상의 제목과 태그 추천으로 넘어갑니다
 def launch(self,path):
  """Windows에 연결된 프로그램으로 엽니다."""
  try:os.startfile(str(path))
  except OSError:self.note.set('열 수 없습니다. '+str(path))

 # ---- 붙이기는 뒤에서 실행하고 화면은 poll에서만 바꿉니다.
 def start(self):
  if self.running or len(self.files)<2:return
  files=list(self.files);folder=self.out();self.stop.clear();self.running=self.app.busy=True;self.bar['value']=0;self.fill()
  total=sum(self.infos[f][3]/self.infos[f][2] for f in files);before=[sum(self.infos[f][3]/self.infos[f][2] for f in files[:n]) for n in range(len(files)+1)]
  def check():
   if self.stop.is_set():raise InterruptedError()
  def progress(n,part):
   last=n==len(files);self.q.put(('bar',97*(before[n]+(0 if last else part*(before[n+1]-before[n])))/total))
   self.q.put(('say','영상을 하나로 붙이는 중' if last else f'{n+1}/{len(files)}   {Path(files[n]).name}'))
  def work():
   made=None
   try:made=stitch.join(files,folder,progress,check);out=f'영상을 저장했습니다.  {made}'
   except InterruptedError:out='취소했습니다.'
   except Exception as ex:out=str(ex)[:400] or type(ex).__name__
   self.q.put(('end',(made,out)))
  threading.Thread(target=work,daemon=True).start()
 def poll(self):
  while not self.q.empty():
   k,x=self.q.get()
   if k=='say':
    if not self.stop.is_set():self.note.set(x)
   elif k=='bar':self.bar['value']=x
   else:
    self.running=self.app.busy=False;self.note.set(x[1]);self.bar['value']=100 if x[0] else 0
    if x[0]:self.made=x[0];chime.ring()
    self.fill()
  self.job=self.w.after(150,self.poll)
 def close(self):
  if self.running:
   if not self.stop.is_set() and mb.askyesno('쇼츠 이어 붙이기','붙이기를 취소할까요?',parent=self.w):self.stop.set();self.note.set('취소 중…')
   return
  self.w.after_cancel(self.job);self.w.destroy()
