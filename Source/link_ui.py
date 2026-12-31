"""Window for saving a YouTube or TikTok link: paste, check the audio tracks, save."""
import os,queue,threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk,messagebox as mb
import link_save
import chime   # 작업이 끝나면 울리는 알림음
from tracks import MUSIC
from library_ui import center
from quality_ui import BG,P,T,M,A,B,F

class LinkSave:
 def __init__(self,app):
  self.app=app;self.stop=threading.Event();self.q=queue.Queue();self.running=False;self.info=None;self.url=None;self.checks={};self.done=None
  w=self.w=tk.Toplevel(app.r);w.title('BeatCut   /   링크로 저장');w.configure(bg=P,padx=20,pady=16);w.transient(app.r)
  self.text(w,'유튜브나 틱톡 링크를 붙여넣으면 원본 영상(mp4)과 음성(mp3)을 저장합니다. 음성 트랙이 여러 개면 트랙마다 mp3를 만듭니다.',12,T)
  row=self.row();self.link=tk.StringVar()
  self.go=self.button(row,'불러오기',self.load,True);self.paste_btn=self.button(row,'붙여넣기',self.paste)
  self.entry=tk.Entry(row,textvariable=self.link,font=(F,13),bg=BG,fg=T,insertbackground=T,bd=0);self.entry.pack(side='left',fill='x',expand=True,ipady=7);self.entry.bind('<Return>',lambda e:self.load())
  self.title=tk.StringVar(value='링크를 넣고 불러오기를 누르세요.');tk.Label(w,textvariable=self.title,font=(F,13,'bold'),bg=P,fg=A,anchor='w',justify='left',wraplength=800).pack(fill='x',pady=(8,4))
  # Dubbed videos can have twenty tracks or more, so the list scrolls.
  box=tk.Frame(w,bg=BG);box.pack(fill='both',expand=True);self.area=tk.Canvas(box,bg=BG,height=170,highlightthickness=0);bar=ttk.Scrollbar(box,command=self.area.yview)
  self.area.config(yscrollcommand=bar.set);bar.pack(side='right',fill='y');self.area.pack(side='left',fill='both',expand=True);self.rows=tk.Frame(self.area,bg=BG);self.area.create_window(0,0,window=self.rows,anchor='nw')
  self.rows.bind('<Configure>',lambda e:self.area.config(scrollregion=(0,0,e.width,max(e.height,self.area.winfo_height()))));w.bind('<MouseWheel>',lambda e:self.area.yview_scroll(-1 if e.delta>0 else 1,'units') if e.widget is not self.log else None)
  row=self.row();tk.Label(row,text='화질',font=(F,12),bg=P,fg=M).pack(side='left');self.quality=tk.StringVar(value=link_save.EASY)
  self.kinds=ttk.Combobox(row,textvariable=self.quality,values=[link_save.EASY,link_save.BEST],state='readonly',width=16,font=(F,12));self.kinds.pack(side='left',padx=8)
  self.save_btn=self.button(row,'영상 저장',self.save,True);self.save_btn.config(width=15)   # 글자가 바뀌어도 크기는 그대로. 글자는 name_save에서 정함
  self.none=self.button(row,'모두 해제',lambda:self.mark(False));self.every=self.button(row,'모두 선택',lambda:self.mark(True))
  self.bar=ttk.Progressbar(w,maximum=100);self.bar.pack(fill='x',pady=(6,4))
  # Long messages scroll, and their text can be selected and copied.
  box=tk.Frame(w,bg=BG);box.pack(fill='x');self.log=tk.Text(box,font=(F,12),bg=BG,fg=A,height=5,wrap='char',bd=0,padx=8,pady=5,highlightthickness=0,state='disabled',cursor='arrow')
  side=ttk.Scrollbar(box,command=self.log.yview);self.log.config(yscrollcommand=side.set);side.pack(side='right',fill='y');self.log.pack(side='left',fill='both',expand=True)
  self.note=tk.StringVar();self.note.trace_add('write',lambda *_:self.write())
  row=self.row();self.leave=self.button(row,'닫기',self.close);self.update=self.button(row,'도구 업데이트',self.refresh_tools)
  self.use=self.button(row,'영상 목록에 추가',self.add);self.show=self.button(row,'저장 폴더 열기',self.folder)
  self.text(w,'내가 올린 영상이나 사용 허락을 받은 영상만 저장하세요. 비공개, 로그인, 유료, 보호된 영상은 지원하지 않습니다.',10,M)
  w.protocol('WM_DELETE_WINDOW',self.close);self.fill();center(w,app.r);w.grab_set();self.entry.focus_set();self.poll()
 def write(self):
  self.log.config(state='normal');self.log.delete('1.0','end');self.log.insert('1.0',self.note.get());self.log.config(state='disabled')
 def row(self):r=tk.Frame(self.w,bg=P);r.pack(fill='x',pady=(8,2));return r
 def text(self,p,t,size,color):tk.Label(p,text=t,font=(F,size),bg=p['bg'],fg=color,justify='left',anchor='w',wraplength=820).pack(fill='x')
 def button(self,box,t,fn,bright=False):
  b=tk.Button(box,text=t,command=fn,font=(F,12,'bold' if bright else 'normal'),bg=A if bright else B,fg=BG if bright else T,disabledforeground='#66717c',activebackground=A,relief='flat',bd=0,padx=10,pady=5);b.pack(side='right',padx=(6,0));return b
 def fill(self):
  """Only offer what can be done now."""
  busy=self.running;ready=self.info is not None and not busy
  for b,on in ((self.go,not busy),(self.paste_btn,not busy),(self.entry,not busy),(self.save_btn,ready),(self.every,ready),(self.none,ready),(self.update,not busy),(self.use,not busy and self.done),(self.show,not busy and self.done)):b.config(state='normal' if on else 'disabled')
  self.kinds.config(state='disabled' if busy else 'readonly');self.leave.config(text='취소' if busy else '닫기')

 # ---- steps
 def paste(self):
  try:self.link.set(self.w.clipboard_get().strip())
  except tk.TclError:self.note.set('복사한 링크가 없습니다.');return
  self.load()
 def load(self):
  if self.running:return
  try:url=link_save.clean_url(self.link.get())
  except ValueError as ex:self.note.set(str(ex));return
  self.info=self.done=None;self.tracks([]);self.title.set('불러오는 중…')
  def fn(say,check):
   if not link_save.installed():
    say('처음 한 번만 내려받기 도구를 설치합니다. (약 60MB)');link_save.install(say,check)
   say('영상 정보를 읽는 중…');return 'loaded',link_save.probe(url,check)
  self.run(fn)
 def tracks(self,rows):
  for c in self.rows.winfo_children():c.destroy()
  self.checks={}
  for t in rows:
   v=self.checks[t['id']]=tk.BooleanVar(value=True);v.trace_add('write',lambda *_:self.name_save())
   # 음성이 여러 개일 때만 언어 이름을 붙여 구분합니다.
   tk.Checkbutton(self.rows,text='mp3 음성 저장'+(f"  ·  {t['name']}" if len(rows)>1 else ''),variable=v,font=(F,12),bg=BG,fg=T,selectcolor=P,activebackground=BG,activeforeground=A,bd=0,anchor='w').pack(anchor='w',padx=10,pady=2)
  self.area.yview_moveto(0);self.name_save()
 def name_save(self):
  """mp3를 하나라도 체크했을 때만 저장 단추에 + mp3를 붙입니다."""
  self.save_btn.config(text='영상 + mp3 저장' if any(v.get() for v in self.checks.values()) else '영상 저장')
 def describe(self):
  if not self.info:return
  s=int(self.info.get('duration') or 0);n=len(link_save.audio_tracks(self.info))
  def size(kind):
   f=link_save.pick_video(self.info,kind);return f"{f['width']}×{f['height']}" if f.get('width') and f.get('height') else '크기 미확인'
  # A site can offer other sizes for each format, so both are shown before saving.
  self.title.set(f"{str(self.info.get('title') or '제목 없음')[:90]}\n{s//60}분 {s%60:02}초  ·  음성 트랙 {max(1,n)}개\n해상도    {link_save.EASY}  {size(link_save.EASY)}    /    {link_save.BEST}  {size(link_save.BEST)}")
 def mark(self,on):
  for v in self.checks.values():v.set(on)
 def save(self):
  if self.running or not self.info:return
  info,quality=self.info,self.quality.get();chosen=[k for k,v in self.checks.items() if v.get()];folder=Path(self.app.var['out'].get()).resolve()/'링크 저장'
  self.done=None
  self.run(lambda say,check:('saved',link_save.save(info,quality,chosen,folder,say,lambda p:self.q.put(('bar',p)),check,MUSIC)))
 def refresh_tools(self):self.run(lambda say,check:('say','최신 도구로 바꿨습니다. 다시 불러오세요.' if link_save.install(say,check) else '이미 최신 도구입니다.'))
 def add(self):
  mp4=self.done[0];self.close();self.app.add_files([str(mp4)])
 def folder(self):
  try:os.startfile(str(self.done[0].parent))
  except OSError:self.note.set('폴더를 열 수 없습니다. '+str(self.done[0].parent))

 # ---- work in the background
 def run(self,fn):
  self.stop.clear();self.running=self.app.busy=True;self.bar['value']=0;self.note.set('');self.fill()
  def check():
   if self.stop.is_set():raise InterruptedError()
  def work():
   try:out=fn(lambda s:self.q.put(('say',s)),check)
   except InterruptedError:out='fail','취소했습니다.'
   except Exception as ex:out='fail',str(ex)[:1500] or type(ex).__name__
   self.q.put(('end',out))
  threading.Thread(target=work,daemon=True).start()
 def poll(self):
  while not self.q.empty():
   k,x=self.q.get()
   if k=='say':self.note.set(x)
   elif k=='bar':self.bar['value']=x
   else:
    self.running=self.app.busy=False;kind,x=x;self.note.set('')
    if kind!='fail':chime.ring()
    if kind=='loaded':
     self.info=x;rows=link_save.audio_tracks(x)
     # Sound inside the video counts as one track.
     self.tracks(rows or [dict(id='in',name='기본 음성')]);self.describe();self.note.set('저장할 음성을 확인하고 저장을 누르세요.')
    elif kind=='saved':
     self.done=x;self.note.set(f'저장했습니다.  영상 1개, mp3 {len(x[1])}개\n영상  {x[0].parent}'+(f'\n음악  {x[1][0][1].parent}' if x[1] else ''))
     try:
      from tracks import remember
      if x[1]:remember(x[1][0][1].parent)   # the MP3 files also appear in the music library
     except OSError:pass
    else:
     self.note.set(x);self.bar['value']=0
     if not self.info:self.title.set('링크를 넣고 불러오기를 누르세요.')
    self.fill()
  self.job=self.w.after(150,self.poll)
 def close(self):
  if self.running:self.stop.set();self.note.set('취소 중…');return
  self.w.after_cancel(self.job);self.w.destroy()
