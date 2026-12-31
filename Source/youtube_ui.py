"""유튜브 올리기 창: 로그인, 공개 방식과 예약 시간, 재생목록 고르기, 올리기. 이미 올린 영상을 고치는 창(Edit)도 있습니다. 업로드 문구 창(posting_ui.py)의 글을 그대로 씁니다. 실제 전송은 youtube.py가 합니다."""
import queue,threading,time,webbrowser
import tkinter as tk
from datetime import datetime,timedelta
from pathlib import Path
from tkinter import filedialog as fd,messagebox as mb,ttk
import youtube
import chime   # 작업이 끝나면 울리는 알림음
from library_ui import center
from main_ui import BG,P,T,M,A,B,F,Choice,SideBar,small

GUIDE='처음 한 번만 준비하면 됩니다. 채널을 가진 Google 계정으로 하세요.\n1. "키 만들기"를 눌러 데스크톱 앱(Desktop app)을 고르고 JSON 파일을 내려받습니다.\n2. "유튜브 기능 켜기"에서 같은 프로젝트를 고르고 "사용"을 누릅니다.\n3. "키 파일 고르기"로 받은 JSON 파일을 고른 뒤 로그인합니다.'
DAYS='월화수목금토일'
NONE='넣지 않음'

class Worker:
 """창이 멈추지 않도록 뒤에서 일하고 결과를 화면에 돌려주는 부분. 두 창이 함께 씁니다."""
 def __init__(self,app):self.app=app;self.q=queue.Queue();self.working=False;self.stop=threading.Event();self.say=tk.StringVar()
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
   if kind=='part':self.part(value);continue
   self.working=self.app.busy=False
   if kind=='ok':self.say.set('');then(value)
   else:self.say.set((str(value) or type(value).__name__)[:300]);self.failed(value)
   self.show()
  self.job=self.w.after(150,self.poll)
 def failed(self,ex):pass
 # 두 창에 똑같이 나오는 부분
 def row(self,name,parent=None):
  r=tk.Frame(parent or self.w,bg=P);r.pack(fill='x',pady=5);tk.Label(r,text=name,font=(F,13),bg=P,fg=M,width=12,anchor='w').pack(side='left',anchor='n');return r
 def when_row(self,row,t):
  """날짜와 시각 칸, 하루 앞뒤 단추."""
  self.day=tk.StringVar(value=t.strftime('%Y-%m-%d'));self.clock=tk.StringVar(value=t.strftime('%H:%M'))
  self.times=[tk.Entry(row,textvariable=v,width=n,justify='center',font=(F,15),bg=B,fg=T,disabledbackground=P,disabledforeground='#66717c',insertbackground=T,bd=0) for v,n in ((self.day,11),(self.clock,6))]
  for e in self.times:e.pack(side='left',ipady=4,padx=(0,8))
  for text,n in (('하루 앞',-1),('하루 뒤',1)):b=small(row,text,lambda n=n:self.shift(n),size=13,pady=3);b.pack(side='left',padx=(0,6));self.times.append(b)
  self.hint=tk.Label(row,font=(F,13),bg=P,fg=M);self.hint.pack(side='left',padx=6)
 def when_show(self,free,plan):
  for e in self.times:e.config(state='normal' if free and plan else 'disabled')
  try:t=datetime.strptime(self.day.get().strip(),'%Y-%m-%d');self.hint.config(text=f'({DAYS[t.weekday()]}) 이 PC의 시간 기준' if plan else '')
  except ValueError:self.hint.config(text='')
 def shift(self,n):
  try:self.day.set((datetime.strptime(self.day.get().strip(),'%Y-%m-%d')+timedelta(days=n)).strftime('%Y-%m-%d'))
  except (ValueError,OverflowError):self.day.set(youtube.next_time().strftime('%Y-%m-%d'))
 def tell(self,row,var,no,yes):
  """고른 값을 단추 옆에 글로도 보여 줍니다. "예"는 노란색입니다."""
  t=tk.Label(row,font=(F,12),bg=P);t.pack(side='left',padx=10);show=lambda *_:t.config(text={'예':yes,'아니요':no}.get(var.get(),'아직 정하지 않았습니다.'),fg='#ffd479' if var.get()=='예' else M);var.trace_add('write',show);show()

class YouTube(Worker):
 def __init__(self,app,video,title,about,tags,parent):
  super().__init__(app);self.parent=parent;self.video=str(video);self.text=(title,about,tags);self.done=None;self.account={};self.lists=[]
  w=self.w=tk.Toplevel(parent);w.title('BeatCut   /   유튜브에 올리기');w.configure(bg=P,padx=22,pady=16);w.transient(parent);w.resizable(False,False)
  row=self.row('채널');self.who=tk.Label(row,font=(F,14,'bold'),bg=P,fg=T,anchor='w');self.sign=small(row,'로그인',self.login,size=13,pady=3);self.sign.pack(side='right');self.file=small(row,'키 파일 고르기',self.choose,size=13,pady=3);self.file.pack(side='right',padx=8);self.who.pack(side='left',fill='x',expand=True)
  # 키가 없을 때만 보이는 준비 안내
  self.guide=tk.Frame(w,bg=BG,padx=14,pady=10);tk.Label(self.guide,text=GUIDE,font=(F,13),bg=BG,fg=T,justify='left',anchor='w',wraplength=736).pack(fill='x')
  line=tk.Frame(self.guide,bg=BG);line.pack(anchor='w',pady=(8,0));small(line,'키 만들기',lambda:webbrowser.open(youtube.SETUP),size=13,pady=3).pack(side='left');small(line,'유튜브 기능 켜기',lambda:webbrowser.open(youtube.ENABLE),size=13,pady=3).pack(side='left',padx=8)
  self.first=row=self.row('영상');tk.Label(row,text=Path(self.video).name,font=(F,13),bg=P,fg=T,anchor='w',wraplength=606,justify='left').pack(side='left')
  row=self.row('제목');tk.Label(row,text=title,font=(F,13),bg=P,fg=T,anchor='w',wraplength=606,justify='left').pack(side='left')
  row=self.row('공개 방식');self.mode=tk.StringVar(value=youtube.MODES[0]);self.how=Choice(row,self.mode,[(m,m) for m in youtube.MODES],size=13);self.how.pack(side='left')
  row=self.row('예약 시간');self.when_row(row,youtube.next_time())
  row=self.row('재생목록');self.pick=ttk.Combobox(row,values=[NONE],state='readonly',font=(F,14),width=30,height=14);self.pick.current(0);self.pick.pack(side='left')
  self.allow=small(row,'재생목록 권한 받기',self.login,A,13,pady=3)   # 재생목록 기능이 생기기 전에 로그인했을 때만 보입니다
  self.change=small(row,'이미 올린 영상 바꾸기',self.manage,size=13,pady=3);self.change.pack(side='right')
  row=self.row('아동용 영상');self.kids=tk.StringVar(value='아니요');Choice(row,self.kids,[(k,k) for k in ('아니요','예')],size=13).pack(side='left');self.tell(row,self.kids,'현재 아니요: 아동용이 아닌 영상으로 올립니다.','현재 예: 아동용으로 올립니다. 댓글과 알림이 꺼집니다.')
  row=self.row('AI 장면 표시');self.fake=tk.StringVar(value='아니요');Choice(row,self.fake,[(k,k) for k in ('아니요','예')],size=13).pack(side='left');self.tell(row,self.fake,'현재 아니요: 실제 같은 장면을 AI로 만들었으면 "예"를 고르세요.','현재 예: AI로 만들거나 바꾼 장면이 있다고 표시합니다.')
  self.bar=ttk.Progressbar(w,maximum=100);self.bar.pack(fill='x',pady=(12,4))
  tk.Label(w,textvariable=self.say,font=(F,13),bg=P,fg=A,anchor='w',justify='left',wraplength=758,height=2).pack(fill='x')
  row=tk.Frame(w,bg=P);row.pack(fill='x',pady=(6,0));self.leave=small(row,'닫기',self.close,size=14);self.leave.pack(side='right')
  self.go=small(row,'유튜브에 올리기',self.start,BG,15,True);self.go.config(bg=A);self.go.pack(side='right',padx=8);self.see=small(row,'YouTube 스튜디오에서 보기',lambda:webbrowser.open(youtube.studio(self.done)),size=14);self.see.pack(side='left')
  for v in (self.mode,self.day,self.clock):v.trace_add('write',lambda *_:self.show())
  w.protocol('WM_DELETE_WINDOW',self.close);self.show();center(w,parent);w.grab_set();self.poll()
  self.run('로그인 정보를 확인하는 중…',lambda:self.ready(youtube.load()),self.loaded)   # Windows 암호화를 푸는 데 1초쯤 걸려 따로 읽습니다
 def show(self):
  a=self.account;free=not self.working;plan=self.mode.get()==youtube.MODES[0]
  self.who.config(text=a.get('channel') or ('로그인하지 않음' if a.get('id') else '준비 전'),fg=T if a.get('channel') else M)
  self.sign.config(text='로그아웃' if a.get('refresh') else '로그인',command=self.logout if a.get('refresh') else self.login,state='normal' if free and a.get('id') else 'disabled')
  self.file.config(state='normal' if free else 'disabled')
  can=free and bool(a.get('refresh') and a.get('lists'));self.pick.config(state='readonly' if can and not self.done else 'disabled');self.change.config(state='normal' if can else 'disabled')
  if a.get('refresh') and not a.get('lists'):self.pick.pack_forget();self.allow.pack(side='left');self.allow.config(state='normal' if free else 'disabled')
  else:self.allow.pack_forget();self.pick.pack(side='left')
  if a.get('id') or self.working and not a:self.guide.pack_forget()
  elif not self.guide.winfo_manager():self.guide.pack(fill='x',pady=6,before=self.first)
  self.when_show(free,plan)
  self.go.config(state='normal' if free and a.get('refresh') and not self.done else 'disabled',text='예약하고 올리기' if plan else '유튜브에 올리기')
  self.see.config(state='normal' if self.done else 'disabled');self.leave.config(text='취소' if self.working else '닫기')
 def part(self,v):self.bar['value']=100*v;self.say.set(f'올리는 중… {100*v:.0f}%' if v<1 else '유튜브가 받은 것을 확인하는 중…')
 def failed(self,ex):
  self.bar['value']=0
  if isinstance(ex,youtube.LoginNeeded):self.account={k:v for k,v in self.account.items() if k in ('id','secret')}   # 다시 로그인 단추를 보여 줍니다

 # ---- 로그인
 def ready(self,d):
  """로그인 정보와 재생목록을 함께 읽습니다. 재생목록을 못 읽어도 올리기는 할 수 있습니다."""
  if not d.get('refresh'):return d,[],''
  if not d.get('lists'):return d,[],'재생목록에 넣거나 올린 영상을 고치려면 "재생목록 권한 받기"를 눌러 다시 로그인하세요. 올리기는 그대로 할 수 있습니다.'
  try:return d,youtube.playlists(youtube.token(d)),''
  except youtube.LoginNeeded as ex:return {k:d.get(k,'') for k in ('id','secret')},[],str(ex)
  except ValueError as ex:return d,[],'재생목록을 읽지 못했습니다. '+str(ex)
 def loaded(self,got):
  self.account,self.lists,note=got;last=next((r.get('list','') for r in reversed(youtube.records())),'');ids=[p for p,_ in self.lists]
  self.pick.config(state='normal',values=[NONE,*(name for _,name in self.lists)]);self.pick.current(ids.index(last)+1 if last in ids else 0);self.say.set(note)   # 지난번에 고른 재생목록
 def manage(self):return Edit(self)
 def choose(self):
  p=fd.askopenfilename(parent=self.w,title='Google에서 받은 키 파일',filetypes=[('JSON','*.json'),('전체','*.*')])
  if not p:return
  try:d=youtube.read_client(p)
  except ValueError as ex:self.say.set(str(ex));return
  def saved(d):self.account=d;self.say.set('키를 암호화해 저장했습니다. 이제 로그인하세요. 받은 JSON 파일은 지워도 됩니다.')
  self.run('키를 저장하는 중…',lambda:(youtube.store(d),d)[1],saved)
 def login(self):
  a=self.account
  def work():d=youtube.login(a,self.check);youtube.store(d);return self.ready(d)
  def then(got):self.loaded(got);self.say.set(f"{got[0].get('channel','')} 채널에 연결했습니다. {got[2]}");self.w.lift();chime.ring()
  self.run('열린 브라우저에서 로그인하고 모든 항목을 허용하세요.',work,then)
 def logout(self):
  a=self.account
  def then(ok):self.account={k:a.get(k,'') for k in ('id','secret')};self.lists=[];self.pick.config(state='normal',values=[NONE]);self.pick.current(0);self.say.set('로그아웃했습니다.' if ok else '이 PC에서 로그아웃했습니다. Google 쪽 권한은 Google 계정의 "서드 파티 앱 및 서비스"에서 지우세요.')
  self.run('로그아웃하는 중…',lambda:youtube.logout(a),then)

 # ---- 올리기
 def start(self):
  if self.working or self.done:return
  mode=self.mode.get();a=self.account;n=self.pick.current();goal=self.lists[n-1] if a.get('lists') and 0<n<=len(self.lists) else None   # (재생목록 id, 이름)
  try:
   when=youtube.parse_time(self.day.get(),self.clock.get()) if mode==youtube.MODES[0] else None
   info=youtube.body(*self.text,mode,when,self.kids.get()=='예',self.fake.get()=='예');mark=youtube.mark(self.video);old=youtube.uploaded(self.video)
  except OSError:self.say.set('영상 파일을 찾지 못했습니다.');return
  except ValueError as ex:self.say.set(str(ex));return
  plan=f'{when:%Y-%m-%d} ({DAYS[when.weekday()]}) {when:%H:%M}에 공개' if when else {youtube.MODES[1]:'올리는 즉시 모두에게 공개',youtube.MODES[2]:'나만 볼 수 있게 비공개'}[mode]
  # 밖으로 공개되는 일이라 올리기 전에 한 번 확인합니다.
  if not mb.askyesno('유튜브에 올리기',('이미 올린 영상입니다. 한 번 더 올라갑니다.\n\n' if old else '')+f"채널: {a.get('channel')}\n제목: {info['snippet']['title']}\n공개: {plan}\n재생목록: {goal[1] if goal else NONE}\n아동용 영상: {self.kids.get()}\nAI 장면 표시: {self.fake.get()}\n\n이대로 올릴까요?",parent=self.w):return
  last=[0.];bar=getattr(self.app,'links',None);place=youtube.home(self.video,bar and bar.folder)
  def part(v):
   if v>=1 or time.monotonic()-last[0]>.2:last[0]=time.monotonic();self.q.put(('part',v,None))
  def work():
   d=youtube.upload(self.video,info,a,part,self.check);note=''
   try:youtube.remember(mark,d,info['snippet']['title'],when,goal[0] if goal else '',info['status']['selfDeclaredMadeForKids'],place)
   except OSError:note=' (올린 기록은 저장하지 못했습니다)'
   if place:
    try:youtube.keep_link(place,d['id'],title=info['snippet']['title'],when=when.isoformat() if when else '',mode=mode)   # 프로젝트를 열면 보이는 링크
    except OSError:note+=' (프로젝트에 링크를 저장하지 못했습니다)'
   if goal:
    try:self.q.put(('part',1,None));youtube.join(youtube.token(a),d['id'],goal[0]);note+=f' 재생목록: {goal[1]}'
    except ValueError as ex:note+=f' 재생목록에는 넣지 못했습니다. {ex} "이미 올린 영상 바꾸기"에서 다시 넣을 수 있습니다.'
   return d,note
  def then(got):
   chime.ring();d,note=got;self.done=d['id'];bar and bar.show();self.bar['value']=100;s=d.get('status') or {}
   # 유튜브가 실제로 적용한 값이 요청과 다르면 알려 줍니다.
   kids=info['status']['selfDeclaredMadeForKids'];wrong=any(k in s and bool(s[k])!=kids for k in ('selfDeclaredMadeForKids','madeForKids'))
   if wrong:note+=f' 아동용 설정이 고른 값({self.kids.get()})과 다릅니다. YouTube 스튜디오의 시청자층을 확인하세요.'
   same=s.get('privacyStatus')==info['status']['privacyStatus'] and bool(s.get('publishAt'))==bool(when)
   self.say.set((f'올렸습니다. {plan}됩니다.' if when else '올렸습니다. '+plan+'입니다.')+note if same else '올렸지만 공개 설정이 요청과 다릅니다. YouTube 스튜디오에서 확인하세요.'+note)
  self.run('올릴 준비를 하는 중…',work,then)
 def close(self):
  if self.working:self.stop.set();self.say.set('취소하는 중…');return
  self.w.after_cancel(self.job);self.w.destroy()
  if self.parent.winfo_exists():self.parent.grab_set()   # 업로드 문구 창으로 돌아갑니다

class Edit(Worker):
 """이미 올린 영상을 고치는 창: 제목, 설명, 태그, 공개 방식과 예약 시간, 아동용, 재생목록. 바꾼 것만 유튜브에 보냅니다."""
 def __init__(self,owner):
  super().__init__(owner.app);self.owner=owner;self.account=owner.account;self.lists=list(owner.lists);self.videos=[];self.video=None;self.old={};self.have=set();self.want=set();self.fixed=True
  w=self.w=tk.Toplevel(owner.w);w.title('BeatCut   /   이미 올린 영상 바꾸기');w.configure(bg=P,padx=20,pady=12);w.transient(owner.w);w.resizable(False,False)
  # 아래쪽 단추부터 놓아서 낮은 화면에서도 가려지지 않게 합니다.
  low=tk.Frame(w,bg=P);low.pack(side='bottom',fill='x',pady=(4,0));self.leave=small(low,'닫기',self.close,size=14);self.leave.pack(side='right');self.keep=small(low,'바꾼 내용 저장',self.save,BG,15,True);self.keep.config(bg=A);self.keep.pack(side='right',padx=8)
  self.see=small(low,'YouTube 스튜디오에서 보기',lambda:webbrowser.open(youtube.studio(self.video)),size=14);self.see.pack(side='left')
  tk.Label(w,textvariable=self.say,font=(F,13),bg=P,fg=A,anchor='w',justify='left',wraplength=1040,height=2).pack(side='bottom',fill='x',pady=(4,0))
  side=tk.Frame(w,bg=P);side.pack(side='left',fill='y',padx=(0,16));form=tk.Frame(w,bg=P);form.pack(side='left',fill='both',expand=True)
  self.left=self.table(side,'최근에 올린 영상 (50개까지)',10);self.right=self.table(side,'재생목록 (눌러서 켜고 끄기)',7)
  self.left.bind('<<ListboxSelect>>',lambda e:self.choose());self.right.bind('<<ListboxSelect>>',lambda e:self.toggle())
  self.box={}
  for k,name,high in (('title','제목',2),('description','설명',7),('tags','태그',3)):
   row=self.row(name,form);t=self.box[k]=tk.Text(row,height=high,width=52,wrap='word',font=(F,13),bg=B,fg=T,insertbackground=T,bd=0,padx=8,pady=4,undo=True);t.pack(side='left',fill='x',expand=True)
  row=self.row('공개 방식',form);self.mode=tk.StringVar();self.how=Choice(row,self.mode,[(m,m) for m in youtube.MODES],size=13);self.how.pack(side='left');self.open=tk.Label(row,font=(F,12),bg=P,fg=M);self.open.pack(side='left',padx=10)
  self.when_row(self.row('예약 시간',form),youtube.next_time())
  row=self.row('아동용 영상',form);self.kids=tk.StringVar();self.child=Choice(row,self.kids,[(k,k) for k in ('아니요','예')],size=13);self.child.pack(side='left')
  self.tell(row,self.kids,'현재 아니요: 아동용이 아닌 영상입니다.','현재 예: 아동용입니다. 댓글과 알림이 꺼집니다.')
  for v in (self.mode,self.day):v.trace_add('write',lambda *_:self.show())
  w.protocol('WM_DELETE_WINDOW',self.close);self.paint();self.show();center(w,owner.w);w.grab_set();self.poll()
  self.run('올린 영상을 읽는 중…',lambda:youtube.recent(youtube.token(self.account)),self.loaded)
 def table(self,parent,title,high):
  tk.Label(parent,text=title,font=(F,13),bg=P,fg=M,anchor='w').pack(fill='x',pady=(4,4));f=tk.Frame(parent,bg=P);f.pack(fill='x')
  t=tk.Listbox(f,width=32,height=high,font=(F,13),bg=B,fg=T,selectbackground='#385444',selectforeground=T,disabledforeground='#66717c',exportselection=False,activestyle='none',bd=0,highlightthickness=0)
  bar=SideBar(f,t.yview);bar.config(height=1);t.config(yscrollcommand=bar.set);bar.pack(side='right',fill='y');t.pack(side='left',fill='x',expand=True);return t
 def show(self):
  free=not self.working;on=bool(free and self.video);state=lambda v:'normal' if v else 'disabled'
  self.left.config(state=state(free));self.right.config(state=state(on));self.keep.config(state=state(on));self.see.config(state=state(self.video));self.leave.config(state=state(free))
  for t in self.box.values():t.config(state=state(on),fg=T if on else '#66717c')
  for b in self.how.items.values():b.config(state=state(on and not self.fixed))
  for b in self.child.items.values():b.config(state=state(on))
  self.when_show(on and not self.fixed,self.mode.get()==youtube.MODES[0])
 def paint(self):
  """재생목록을 다시 그립니다. ☑ = 이 영상이 들어 있는 재생목록"""
  t=self.right;top=t.yview()[0];t.config(state='normal');t.delete(0,'end')
  for p,name in self.lists:t.insert('end',('☑  ' if p in self.want else '☐  ')+name)
  t.yview_moveto(top)
 def read(self,k):return self.box[k].get('1.0','end-1c').strip()
 def now(self):
  """화면에 있는 값. 태그는 쉼표 앞뒤의 빈칸을 무시하고 견줍니다."""
  return dict(title=' '.join(self.read('title').split()),description=self.read('description'),tags=youtube.split_tags(self.read('tags')),mode=self.mode.get(),time=(self.day.get().strip(),self.clock.get().strip()) if self.mode.get()==youtube.MODES[0] else None,kids=self.kids.get(),lists=set(self.want))
 def changed(self):
  if not self.video:return set()
  new=self.now();return {k for k in new if new[k]!=self.old[k]}
 def fill(self,d):
  """유튜브에서 읽은 정보를 칸에 넣습니다."""
  n=d['snippet'];s=d['status'];t=youtube.planned(d);privacy=s.get('privacyStatus');self.fixed=privacy!='private'
  for k,v in (('title',n.get('title','')),('description',n.get('description','')),('tags',', '.join(n.get('tags') or ()))):
   self.box[k].config(state='normal');self.box[k].delete('1.0','end');self.box[k].insert('1.0',v);self.box[k].edit_reset()
  self.mode.set('' if self.fixed else youtube.MODES[0] if t else youtube.MODES[2]);self.open.config(text={'public':'이미 공개된 영상입니다.','unlisted':'일부 공개 영상입니다.'}.get(privacy,''))
  t=t or youtube.next_time();self.day.set(t.strftime('%Y-%m-%d'));self.clock.set(t.strftime('%H:%M'))
  own=s.get('selfDeclaredMadeForKids');self.kids.set('' if own is None else '예' if own else '아니요');self.paint();self.old=self.now()
  self.speech='defaultAudioLanguage' in n
  return ' 유튜브가 이 영상을 아동용으로 정했습니다. 스튜디오에서 확인하세요.' if s.get('madeForKids') and own is False else ''
 def loaded(self,rows):
  done=self.owner.done
  if done and done not in [v for v,_ in rows]:rows=[(done,self.owner.text[0])]+rows   # 막 올린 영상은 목록에 늦게 나올 수 있습니다
  self.videos=rows;self.left.config(state='normal');self.left.delete(0,'end')
  for _,title in rows:self.left.insert('end',title)
  if not rows:self.say.set('올린 영상이 없습니다.');return
  self.left.selection_set(next((n for n,(v,_) in enumerate(rows) if v==done),0));self.choose()
 def drop(self):return not self.changed() or mb.askyesno('이미 올린 영상 바꾸기','저장하지 않은 변경이 있습니다. 버릴까요?',parent=self.w)
 def choose(self):
  pick=self.left.curselection()
  if self.working or not pick or self.videos[pick[0]][0]==self.video:return
  if not self.drop():
   self.left.selection_clear(0,'end');self.left.selection_set(next(n for n,(v,_) in enumerate(self.videos) if v==self.video));return
  self.fetch(self.videos[pick[0]][0])
 def fetch(self,video,note='',work=lambda access:None):
  """work를 한 뒤 영상 정보와 재생목록을 유튜브에서 다시 읽어 보여 줍니다."""
  ids=[p for p,_ in self.lists]
  def job():access=youtube.token(self.account);d=work(access) or youtube.details(access,video);return d,set(youtube.places(access,video,ids))
  def then(got):
   if note:chime.ring()   # 저장했을 때만. 영상 정보를 읽는 것은 알리지 않습니다
   d,have=got;bar=getattr(self.app,'links',None);bar and bar.show();self.video=video;self.have=have;self.want=set(have);more=self.fill(d);self.say.set((note or '고칠 내용을 바꾼 뒤 저장하세요.')+more)
   for n,(v,title) in enumerate(self.videos):
    if v==video and title!=d['snippet']['title']:self.videos[n]=(v,d['snippet']['title']);self.left.config(state='normal');self.left.delete(n);self.left.insert(n,d['snippet']['title']);self.left.selection_set(n)
  self.back=video if note else None;self.video=None;self.run('저장하는 중…' if note else '영상 정보를 읽는 중…',job,then)
 back=None   # 저장하는 중인 영상
 def failed(self,ex):
  if self.back:self.video=self.back   # 저장에 실패해도 고친 글을 남겨 다시 저장할 수 있게 합니다
  else:self.left.config(state='normal');self.left.selection_clear(0,'end')   # 다시 고르면 유튜브에서 새로 읽습니다
  if isinstance(ex,youtube.LoginNeeded):self.owner.failed(ex);self.owner.show()
 def toggle(self):
  pick=self.right.curselection()
  if self.working or not self.video or not pick:return
  self.want^={self.lists[pick[0]][0]};self.paint();self.show()
 def save(self):
  if self.working or not self.video:return
  diff=self.changed();new=self.now();video=self.video;when=None;words=None
  if not diff:self.say.set('바꾼 내용이 없습니다.');return
  try:
   if diff&{'title','description','tags'}:
    full=youtube.texts(self.read('title'),self.read('description'),self.read('tags'));words={k:full[k] for k in ('title','description','tags') if k in diff}
   mode=new['mode'] if diff&{'mode','time'} else None
   if mode==youtube.MODES[0]:when=youtube.parse_time(*new['time'])
  except ValueError as ex:self.say.set(str(ex));return
  kids=new['kids']=='예' if 'kids' in diff else None
  # 밖에 보이는 내용이 바뀌므로 무엇을 바꾸는지 보여 주고 한 번 확인합니다.
  rows=[f"제목: {new['title']}"]*('title' in diff)+['설명 바꿈']*('description' in diff)+['태그 바꿈']*('tags' in diff)
  if mode:rows.append('공개: '+(f'{when:%Y-%m-%d} ({DAYS[when.weekday()]}) {when:%H:%M}에 공개' if when else '저장하는 즉시 모두에게 공개' if mode==youtube.MODES[1] else '비공개 (예약 없음)'))
  if kids is not None:rows.append(f"아동용 영상: {new['kids']}")
  if 'lists' in diff:rows.append('재생목록: '+(', '.join(name for p,name in self.lists if p in self.want) or '없음'))
  if words and not self.speech:rows.append('\n이 영상은 음성 언어가 비어 있어, 저장하면 유튜브가 영어(미국)로 정할 수 있습니다. 스튜디오에서 바꿀 수 있습니다.')
  if not mb.askyesno('바꾼 내용 저장','\n'.join(rows)+'\n\n이대로 저장할까요?',parent=self.w):return
  want=set(self.want);ids=[p for p,_ in self.lists];bar=getattr(self.app,'links',None);place=bar.folder if bar and any(r['id']==video for r in youtube.links(bar.folder)) else None
  def work(access):
   d=None
   if words or mode or kids is not None:d=youtube.edit(access,video,words,kids,mode,when)
   if mode:
    try:youtube.reschedule(video,when)
    except OSError:pass   # 기록을 못 고쳐도 유튜브에는 저장됐습니다
   # 이 프로젝트에서 올린 영상이면 저장한 링크의 제목과 예약 시간도 고칩니다
   if place and d:
    try:youtube.keep_link(place,video,title=d['snippet']['title'],**(dict(when=when.isoformat() if when else '',mode=mode) if mode else {}))
    except OSError:pass
   if 'lists' in diff:youtube.move(access,video,want,ids)
   return d
  self.fetch(video,'저장했습니다.',work)
 def close(self):
  if self.working or not self.drop():return
  self.w.after_cancel(self.job);self.w.destroy()
  if self.owner.w.winfo_exists():self.owner.w.grab_set()
