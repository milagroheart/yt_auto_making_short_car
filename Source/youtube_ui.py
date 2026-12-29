"""유튜브 올리기 창: 로그인, 공개 방식과 예약 시간 고르기, 올리기. 업로드 문구 창(posting_ui.py)의 글을 그대로 씁니다. 실제 전송은 youtube.py가 합니다."""
import queue,threading,time,webbrowser
import tkinter as tk
from datetime import datetime,timedelta
from pathlib import Path
from tkinter import filedialog as fd,messagebox as mb,ttk
import youtube
from library_ui import center
from main_ui import BG,P,T,M,A,B,F,Choice,small

GUIDE='처음 한 번만 준비하면 됩니다. 채널을 가진 Google 계정으로 하세요.\n1. "키 만들기"를 눌러 데스크톱 앱(Desktop app)을 고르고 JSON 파일을 내려받습니다.\n2. "유튜브 기능 켜기"에서 같은 프로젝트를 고르고 "사용"을 누릅니다.\n3. "키 파일 고르기"로 받은 JSON 파일을 고른 뒤 로그인합니다.'
DAYS='월화수목금토일'

class YouTube:
 def __init__(self,app,video,title,about,tags,parent):
  self.app=app;self.parent=parent;self.video=str(video);self.text=(title,about,tags);self.q=queue.Queue();self.working=False;self.stop=threading.Event();self.done=None;self.account={}
  w=self.w=tk.Toplevel(parent);w.title('BeatCut   /   유튜브에 올리기');w.configure(bg=P,padx=22,pady=16);w.transient(parent);w.resizable(False,False)
  row=self.row('채널');self.who=tk.Label(row,font=(F,13,'bold'),bg=P,fg=T,anchor='w');self.sign=small(row,'로그인',self.login,size=12,pady=3);self.sign.pack(side='right');self.file=small(row,'키 파일 고르기',self.choose,size=12,pady=3);self.file.pack(side='right',padx=8);self.who.pack(side='left',fill='x',expand=True)
  # 키가 없을 때만 보이는 준비 안내
  self.guide=tk.Frame(w,bg=BG,padx=14,pady=10);tk.Label(self.guide,text=GUIDE,font=(F,12),bg=BG,fg=T,justify='left',anchor='w',wraplength=680).pack(fill='x')
  line=tk.Frame(self.guide,bg=BG);line.pack(anchor='w',pady=(8,0));small(line,'키 만들기',lambda:webbrowser.open(youtube.SETUP),size=12,pady=3).pack(side='left');small(line,'유튜브 기능 켜기',lambda:webbrowser.open(youtube.ENABLE),size=12,pady=3).pack(side='left',padx=8)
  self.first=row=self.row('영상');tk.Label(row,text=Path(self.video).name,font=(F,12),bg=P,fg=T,anchor='w',wraplength=560,justify='left').pack(side='left')
  row=self.row('제목');tk.Label(row,text=title,font=(F,12),bg=P,fg=T,anchor='w',wraplength=560,justify='left').pack(side='left')
  row=self.row('공개 방식');self.mode=tk.StringVar(value=youtube.MODES[0]);self.how=Choice(row,self.mode,[(m,m) for m in youtube.MODES],size=12);self.how.pack(side='left')
  row=self.row('예약 시간');t=youtube.next_time();self.day=tk.StringVar(value=t.strftime('%Y-%m-%d'));self.clock=tk.StringVar(value=t.strftime('%H:%M'))
  self.times=[tk.Entry(row,textvariable=v,width=n,justify='center',font=(F,14),bg=B,fg=T,disabledbackground=P,disabledforeground='#66717c',insertbackground=T,bd=0) for v,n in ((self.day,11),(self.clock,6))]
  for e in self.times:e.pack(side='left',ipady=4,padx=(0,8))
  for text,n in (('하루 앞','-1'),('하루 뒤','1')):b=small(row,text,lambda n=int(n):self.shift(n),size=12,pady=3);b.pack(side='left',padx=(0,6));self.times.append(b)
  self.hint=tk.Label(row,font=(F,12),bg=P,fg=M);self.hint.pack(side='left',padx=6)
  row=self.row('아동용 영상');self.kids=tk.StringVar(value='아니요');Choice(row,self.kids,[(k,k) for k in ('아니요','예')],size=12).pack(side='left');tk.Label(row,text='유튜브가 꼭 묻는 항목입니다.',font=(F,11),bg=P,fg=M).pack(side='left',padx=10)
  row=self.row('AI 장면 표시');self.fake=tk.StringVar(value='아니요');Choice(row,self.fake,[(k,k) for k in ('아니요','예')],size=12).pack(side='left');tk.Label(row,text='실제처럼 보이는 장면을 AI로 만들거나 바꿨으면 "예"를 고르세요.',font=(F,11),bg=P,fg=M).pack(side='left',padx=10)
  self.bar=ttk.Progressbar(w,maximum=100);self.bar.pack(fill='x',pady=(12,4))
  self.say=tk.StringVar();tk.Label(w,textvariable=self.say,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=700,height=2).pack(fill='x')
  row=tk.Frame(w,bg=P);row.pack(fill='x',pady=(6,0));self.leave=small(row,'닫기',self.close);self.leave.pack(side='right')
  self.go=small(row,'유튜브에 올리기',self.start,BG,14,True);self.go.config(bg=A);self.go.pack(side='right',padx=8);self.see=small(row,'YouTube 스튜디오에서 보기',lambda:webbrowser.open(youtube.studio(self.done)));self.see.pack(side='left')
  for v in (self.mode,self.day,self.clock):v.trace_add('write',lambda *_:self.show())
  w.protocol('WM_DELETE_WINDOW',self.close);self.show();center(w,parent);w.grab_set();self.poll()
  self.run('로그인 정보를 확인하는 중…',youtube.load,self.loaded)   # Windows 암호화를 푸는 데 1초쯤 걸려 따로 읽습니다
 def row(self,name):
  r=tk.Frame(self.w,bg=P);r.pack(fill='x',pady=5);tk.Label(r,text=name,font=(F,12),bg=P,fg=M,width=12,anchor='w').pack(side='left',anchor='n');return r
 def show(self):
  a=self.account;free=not self.working;plan=self.mode.get()==youtube.MODES[0]
  self.who.config(text=a.get('channel') or ('로그인하지 않음' if a.get('id') else '준비 전'),fg=T if a.get('channel') else M)
  self.sign.config(text='로그아웃' if a.get('refresh') else '로그인',command=self.logout if a.get('refresh') else self.login,state='normal' if free and a.get('id') else 'disabled')
  self.file.config(state='normal' if free else 'disabled')
  if a.get('id') or self.working and not a:self.guide.pack_forget()
  elif not self.guide.winfo_manager():self.guide.pack(fill='x',pady=6,before=self.first)
  for e in self.times:e.config(state='normal' if free and plan else 'disabled')
  try:t=datetime.strptime(self.day.get().strip(),'%Y-%m-%d');self.hint.config(text=f'({DAYS[t.weekday()]}) 이 PC의 시간 기준' if plan else '')
  except ValueError:self.hint.config(text='')
  self.go.config(state='normal' if free and a.get('refresh') and not self.done else 'disabled',text='예약하고 올리기' if plan else '유튜브에 올리기')
  self.see.config(state='normal' if self.done else 'disabled');self.leave.config(text='취소' if self.working else '닫기')
 def shift(self,n):
  try:self.day.set((datetime.strptime(self.day.get().strip(),'%Y-%m-%d')+timedelta(days=n)).strftime('%Y-%m-%d'))
  except (ValueError,OverflowError):self.day.set(youtube.next_time().strftime('%Y-%m-%d'))

 # ---- 창이 멈추지 않도록 뒤에서 하는 일
 def check(self):
  if self.stop.is_set():raise InterruptedError
 def run(self,note,work,then):
  self.stop.clear();self.working=self.app.busy=True;self.say.set(note);self.show()
  def job():
   try:self.q.put(('ok',work(),then))
   except InterruptedError:self.q.put(('bad',InterruptedError('취소했습니다.'),None))
   except Exception as ex:self.q.put(('bad',ex,None))
  threading.Thread(target=job,daemon=True).start()
 def poll(self):
  while not self.q.empty():
   kind,value,then=self.q.get()
   if kind=='part':self.bar['value']=100*value;self.say.set(f'올리는 중… {100*value:.0f}%' if value<1 else '유튜브가 받은 것을 확인하는 중…');continue
   self.working=self.app.busy=False
   if kind=='ok':self.say.set('');then(value)
   else:
    self.bar['value']=0
    if isinstance(value,youtube.LoginNeeded):self.account={k:v for k,v in self.account.items() if k in ('id','secret')}   # 다시 로그인 단추를 보여 줍니다
    self.say.set((str(value) or type(value).__name__)[:300])
   self.show()
  self.job=self.w.after(150,self.poll)

 # ---- 로그인
 def loaded(self,d):self.account=d
 def choose(self):
  p=fd.askopenfilename(parent=self.w,title='Google에서 받은 키 파일',filetypes=[('JSON','*.json'),('전체','*.*')])
  if not p:return
  try:d=youtube.read_client(p)
  except ValueError as ex:self.say.set(str(ex));return
  def saved(d):self.account=d;self.say.set('키를 암호화해 저장했습니다. 이제 로그인하세요. 받은 JSON 파일은 지워도 됩니다.')
  self.run('키를 저장하는 중…',lambda:(youtube.store(d),d)[1],saved)
 def login(self):
  a=self.account
  def work():d=youtube.login(a,self.check);youtube.store(d);return d
  def then(d):self.account=d;self.say.set(f"{d['channel']} 채널에 연결했습니다.");self.w.lift()
  self.run('열린 브라우저에서 로그인하고 모든 항목을 허용하세요.',work,then)
 def logout(self):
  a=self.account
  def then(ok):self.account={k:a.get(k,'') for k in ('id','secret')};self.say.set('로그아웃했습니다.' if ok else '이 PC에서 로그아웃했습니다. Google 쪽 권한은 Google 계정의 "서드 파티 앱 및 서비스"에서 지우세요.')
  self.run('로그아웃하는 중…',lambda:youtube.logout(a),then)

 # ---- 올리기
 def start(self):
  if self.working or self.done:return
  mode=self.mode.get();a=self.account
  try:
   when=youtube.parse_time(self.day.get(),self.clock.get()) if mode==youtube.MODES[0] else None
   info=youtube.body(*self.text,mode,when,self.kids.get()=='예',self.fake.get()=='예');mark=youtube.mark(self.video);old=youtube.uploaded(self.video)
  except OSError:self.say.set('영상 파일을 찾지 못했습니다.');return
  except ValueError as ex:self.say.set(str(ex));return
  plan=f'{when:%Y-%m-%d} ({DAYS[when.weekday()]}) {when:%H:%M}에 공개' if when else {youtube.MODES[1]:'올리는 즉시 모두에게 공개',youtube.MODES[2]:'나만 볼 수 있게 비공개'}[mode]
  # 밖으로 공개되는 일이라 올리기 전에 한 번 확인합니다.
  if not mb.askyesno('유튜브에 올리기',('이미 올린 영상입니다. 한 번 더 올라갑니다.\n\n' if old else '')+f"채널: {a.get('channel')}\n제목: {info['snippet']['title']}\n공개: {plan}\n\n이대로 올릴까요?",parent=self.w):return
  last=[0.]
  def part(v):
   if v>=1 or time.monotonic()-last[0]>.2:last[0]=time.monotonic();self.q.put(('part',v,None))
  def work():
   d=youtube.upload(self.video,info,a,part,self.check);note=''
   try:youtube.remember(mark,d,info['snippet']['title'],when)
   except OSError:note=' (올린 기록은 저장하지 못했습니다)'
   return d,note
  def then(got):
   d,note=got;self.done=d['id'];self.bar['value']=100;s=d.get('status') or {}
   # 유튜브가 실제로 적용한 값이 요청과 다르면 알려 줍니다.
   same=s.get('privacyStatus')==info['status']['privacyStatus'] and bool(s.get('publishAt'))==bool(when)
   self.say.set((f'올렸습니다. {plan}됩니다.' if when else '올렸습니다. '+plan+'입니다.')+note if same else '올렸지만 공개 설정이 요청과 다릅니다. YouTube 스튜디오에서 확인하세요.'+note)
  self.run('올릴 준비를 하는 중…',work,then)
 def close(self):
  if self.working:self.stop.set();self.say.set('취소하는 중…');return
  self.w.after_cancel(self.job);self.w.destroy()
  if self.parent.winfo_exists():self.parent.grab_set()   # 업로드 문구 창으로 돌아갑니다
