"""도움말 창. 메인 화면 왼쪽 위의 BEATCUT 글자를 더블클릭하면 열립니다. 내용은 help_info.py에 있습니다.

새 항목을 더하려면 PAGES에 (이름, 그리는 함수) 한 줄을 넣습니다.
"""
import os,queue,threading,webbrowser
import tkinter as tk
from tkinter import ttk
import help_info as info,version
from library_ui import center
from main_ui import Choice,small,BG,P,T,M,A,F

def size(n):return f'{n/1e9:.1f}GB' if n>=1e9 else f'{max(1,round(n/1e6))}MB'

class Help:
 def __init__(self,app):
  self.app=app;self.q=queue.Queue();self.state={};self.job=None
  w=self.w=tk.Toplevel(app.r);w.title('BeatCut   /   도움말');w.configure(bg=P,padx=20,pady=16);w.transient(app.r)
  self.PAGES={'AI 목록':self.ais,'단축키':self.keys,'폴더':self.folders,'바뀐 점':self.changes,'출처':self.sources}
  top=tk.Frame(w,bg=P);top.pack(fill='x');self.page=tk.StringVar(value='AI 목록');Choice(top,self.page,[(k,k) for k in self.PAGES],size=13).pack(side='left')
  tk.Label(top,text=f'{version.label()}  ·  {version.DATE}',font=(F,12),bg=P,fg=M).pack(side='right')
  box=tk.Frame(w,bg=BG);box.pack(fill='both',expand=True,pady=(12,10))
  t=self.t=tk.Text(box,width=84,height=27,font=(F,12),bg=BG,fg=T,relief='flat',bd=0,padx=20,pady=14,wrap='word',cursor='arrow',spacing1=2,spacing3=2,highlightthickness=0,tabs=(230,))
  bar=ttk.Scrollbar(box,command=t.yview);t.config(yscrollcommand=bar.set);bar.pack(side='right',fill='y');t.pack(side='left',fill='both',expand=True)
  for tag,o in dict(head=dict(font=(F,15,'bold'),foreground=A,spacing1=14,spacing3=6),name=dict(font=(F,13,'bold'),spacing1=10),dim=dict(foreground=M),ok=dict(foreground=A),no=dict(foreground='#ffc46b'),row=dict(lmargin2=230)).items():t.tag_configure(tag,**o)
  small(w,'닫기',self.close).pack(side='right')
  self.page.trace_add('write',lambda *_:self.show());w.bind('<Escape>',lambda e:self.close());w.protocol('WM_DELETE_WINDOW',self.close)
  self.show();center(w,app.r);w.focus_set()
  # 설치 여부와 크기는 디스크를 읽어야 하므로 창이 멈추지 않게 뒤에서 알아봅니다.
  threading.Thread(target=self.look,daemon=True).start();self.poll()
 def close(self):
  if self.job:self.w.after_cancel(self.job)
  self.w.destroy()
 def look(self):
  for name,*_,check in [(r[0],r[3]) for r in (*info.AIS,*info.PAID)]:
   try:self.q.put((name,check()))
   except Exception:self.q.put((name,None))   # 읽을 수 없으면 확인 못 함으로 보여 줍니다
  self.q.put(None)
 def poll(self):
  while not self.q.empty():
   got=self.q.get()
   if got is None:   # 모두 알아본 뒤 한 번만 다시 그려 화면이 깜박이지 않게 합니다
    self.job=None
    if self.page.get()=='AI 목록':self.show(True)
    return
   self.state[got[0]]=got[1]
  self.job=self.w.after(100,self.poll)

 # ---- 내용 그리기
 def show(self,keep=False):
  t=self.t;at=t.yview()[0];t.config(state='normal')
  for c in t.winfo_children():c.destroy()
  t.delete('1.0','end');self.PAGES[self.page.get()]();t.config(state='disabled');t.yview_moveto(at if keep else 0)
 def put(self,text,tag=None):self.t.insert('end',text+'\n',tag or ())
 def link(self,text,run):
  """누르면 run을 실행하는 단추를 한 줄에 넣습니다."""
  self.t.window_create('end',window=small(self.t,text,run,A,11,pady=1));self.put('')
 def ais(self):
  self.put('AI 자동 완성은 어떻게 고르나요?','head');self.put(info.INTRO)
  self.put('이 PC에서 무료로 쓰는 AI','head');self.put('인터넷 없이 이 PC에서 실행하고, 영상과 사진을 밖으로 보내지 않습니다. 설치할 때만 인터넷이 필요합니다.','dim')
  for name,does,where,_,none in info.AIS:
   self.put(name,'name');self.put(does);self.put('쓰이는 곳: '+where,'dim')
   if name not in self.state:self.put('설치 확인 중…','dim');continue
   s=self.state[name]
   if s is None:self.put('설치 여부를 확인하지 못했습니다.','no');continue
   on,used,need,path,*more=s
   if on:self.put('설치됨  ·  '+size(used)+(f"  ·  {more[0]}" if more else ''),'ok')
   else:self.put('설치 안 됨'+(f'  ·  받을 크기 {need}' if need else '')+f'  ·  {none}','no')
   self.put(str(path),'dim')
  self.put('인터넷으로 쓰는 유료 AI','head');self.put('메인 화면의 설정 · API 키에 키를 저장하고 직접 골랐을 때만 씁니다. 쓴 만큼 비용이 듭니다.','dim')
  for name,does,where,_ in info.PAID:
   self.put(name,'name');self.put(does);self.put('쓰이는 곳: '+where,'dim')
   if name not in self.state:self.put('키 확인 중…','dim');continue
   on=self.state[name];self.put('확인하지 못했습니다.' if on is None else 'API 키 있음' if on else 'API 키 없음','ok' if on else 'dim')
 def keys(self):
  for head,rows in info.KEYS:
   self.put(head,'head')
   for key,does in rows:self.put(f'{key}\t{does}','row')
 def folders(self):
  for name,does,path in info.folders():
   self.put(name,'name');self.put(does);self.put(str(path),'dim')
   if path.is_dir():self.link('폴더 열기',lambda p=path:self.open(p))
   else:self.put('아직 없습니다. 필요할 때 만들어집니다.','no')
 def open(self,path):
  try:os.startfile(str(path))
  except OSError:self.app.info.set('폴더를 열 수 없습니다. '+str(path))
 def changes(self):
  for n,(number,text) in enumerate(info.CHANGES):self.put(f'v{number}'+('  (지금 버전)' if number==version.VERSION else ''),'name');self.put(text)
 def sources(self):
  for head,rows in info.SOURCES:
   self.put(head,'head')
   for name,terms,url in rows:
    self.put(name,'name');self.put(terms)
    if url:self.link(url,lambda u=url:webbrowser.open(u))
