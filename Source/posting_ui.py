"""업로드 문구 창: 틱톡과 유튜브에 올릴 제목, 설명, 해시태그, 태그를 추천하고 복사합니다. 내용은 posting.py가 만듭니다."""
import queue,threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog as fd,messagebox as mb
import carname,director,posting
import chime   # 작업이 끝나면 울리는 알림음
from engine import read_info
from library_ui import center
from music import MODES
from main_ui import BG,P,T,M,A,B,F,Choice,small

ROWS=(('tiktok','틱톡\n제목 + 해시태그',3),('youtube','유튜브\n제목',2),('about','유튜브\n설명 + 해시태그',7),('tags','유튜브\n태그',4))

class Posting:
 last={}   # 프로그램을 끌 때까지 기억하는 입력
 found={}   # AI가 이미 본 영상 -> 찾은 결과. 같은 영상을 다시 분석하지 않습니다.
 def __init__(self,app,video=None):
  self.app=app;self.q=queue.Queue();self.working=False;self.stop=threading.Event();self.data=None;self.n=0;old=self.last;self.auto=old.get('auto','')
  video=video or app.result;self.video=str(video) if video and Path(video).is_file() else ''
  w=self.w=tk.Toplevel(app.r);w.title('BeatCut   /   업로드 문구 추천');w.configure(bg=P,padx=20,pady=14);w.transient(app.r)
  row=self.row('영상');self.name=tk.Label(row,font=(F,13),bg=P,fg=T,anchor='w');self.pick=small(row,'다른 영상 고르기',self.choose,size=13,pady=3);self.pick.pack(side='right');self.name.pack(side='left',fill='x',expand=True)
  # AI가 다른 영상에서 찾은 이름은 이어 쓰지 않습니다. 직접 적은 이름은 그대로 둡니다.
  name=old.get('car','')
  if name and name==self.auto and old.get('video')!=self.video:name=self.auto=''
  self.car=self.entry('차 이름',name,'예: BMW M4 (비우면 "이 차"로 씁니다)');row=self.car_row
  self.eye=small(row,'',self.look,size=13,pady=3);self.eye.pack(side='right')   # 사진을 보고 차 이름 찾기, carname.py
  self.topic=self.entry('영상 내용',old.get('topic',''),'예: 야간 드라이브, 배기음 (쉼표로 구분, 비워도 됨)')
  row=self.row('언어');self.lang=tk.StringVar(value=old.get('lang',posting.LANGS[0]));Choice(row,self.lang,[(k,k) for k in posting.LANGS],size=13).pack(side='left')
  tk.Label(row,text='추천 방법',font=(F,14),bg=P,fg=M).pack(side='left',padx=(24,10));self.brain=tk.StringVar(value=old.get('brain',director.LOCAL));Choice(row,self.brain,[(k,k) for k in (director.LOCAL,*director.SERVICES)],size=13).pack(side='left')
  row=self.row('');self.go=small(row,'추천 받기',self.start,BG,14,True);self.go.config(bg=A);self.go.pack(side='left');self.more=small(row,'다른 제목 보기',self.other);self.more.pack(side='left',padx=8)
  self.say=tk.StringVar();tk.Label(row,textvariable=self.say,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=620).pack(side='left',fill='x',expand=True)
  self.box={}
  for k,title,high in ROWS:
   row=self.row(title,'n');b=small(row,'복사',None,size=13);b.config(command=lambda k=k,b=b:self.copy(k,b));b.pack(side='right',anchor='n',padx=(8,0))
   t=self.box[k]=tk.Text(row,height=high,width=66,wrap='word',font=(F,14),bg=B,fg=T,insertbackground=T,bd=0,padx=8,pady=5,undo=True);t.pack(side='left',fill='both',expand=True)
   if k=='about':tall=row;row.pack(fill='both',expand=True)   # 창을 키우면 설명 칸이 늘어납니다
   if k=='tags':tags=row
  hint=tk.Label(w,text='글은 여기서 고칠 수 있습니다. 유튜브 태그는 업로드 화면의 "자세히 보기" 아래쪽 태그 칸에 붙여 넣으세요.',font=(F,12),bg=P,fg=M,anchor='w');hint.pack(fill='x',pady=(6,0))
  row=self.row('');self.leave=small(row,'닫기',self.close);self.leave.pack(side='right');self.keep=small(row,'텍스트 파일로 저장',self.save);self.keep.pack(side='right',padx=8)
  self.tube=small(row,'유튜브에 올리기 · 예약',self.youtube,A);self.tube.pack(side='left')   # youtube_ui.py
  # 설명 아래쪽은 창 바닥에 붙여서, 창을 줄이면 설명 칸만 줄고 단추는 가려지지 않습니다.
  for part in (row,hint,tags):part.pack(side='bottom',before=tall)
  w.update_idletasks();w.minsize(w.winfo_reqwidth(),w.winfo_reqheight()-self.box['about'].winfo_reqheight()//2)
  w.protocol('WM_DELETE_WINDOW',self.close);self.show();center(w,app.r);w.grab_set();self.poll()
  if self.brain.get()==director.LOCAL:self.start()   # 무료 추천은 바로 보여 줍니다
  if self.video and not self.car.get().strip() and carname.installed():self.look(True)   # 이름이 비어 있으면 AI가 찾아 채웁니다
 def row(self,name,anchor='w'):
  r=tk.Frame(self.w,bg=P);r.pack(fill='x',pady=4);tk.Label(r,text=name,font=(F,13),bg=P,fg=M,width=14,anchor=anchor+'w' if anchor=='n' else anchor,justify='left').pack(side='left',anchor=anchor);return r
 def entry(self,name,value,hint):
  row=self.row(name);v=tk.StringVar(value=value);self.car_row=row if name=='차 이름' else self.car_row;tk.Entry(row,textvariable=v,font=(F,14),bg=B,fg=T,insertbackground=T,bd=0,width=30).pack(side='left',ipady=4);tk.Label(row,text=hint,font=(F,12),bg=P,fg=M).pack(side='left',padx=10);return v
 def show(self):
  self.name.config(text=Path(self.video).name if self.video else '선택한 영상 없음')
  self.eye.config(text='중지' if self.working=='look' else 'AI로 차 이름 찾기' if carname.installed() else f'차 이름 AI 설치 ({carname.need()/1e9:.1f}GB)',state='normal' if self.working in (False,'look') else 'disabled')
  for b,on in ((self.go,not self.working),(self.pick,not self.working),(self.more,not self.working and self.data),(self.keep,not self.working and self.data),(self.tube,not self.working and self.data)):b.config(state='normal' if on else 'disabled')
 def choose(self):
  folder=Path(self.app.var['out'].get());p=fd.askopenfilename(parent=self.w,title='올릴 영상',initialdir=str(folder) if folder.is_dir() else None,filetypes=[('영상','*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),('전체','*.*')])
  if not p:return
  if self.car.get().strip()==self.auto:self.car.set('');self.auto=''   # 앞 영상에서 AI가 찾은 이름은 지웁니다
  self.video=p;self.show();self.say.set('추천 받기를 누르면 이 영상으로 다시 추천합니다.')
  if not self.car.get().strip() and carname.installed():self.look(True)

 # ---- 차 이름 찾기
 def look(self,quiet=False):
  """완성 영상의 사진을 이 PC의 AI가 보고 차 이름 칸을 채웁니다. quiet = 창을 열 때 스스로 시작한 것"""
  if self.working=='look':self.stop.set();self.say.set('중지하는 중…');return
  if self.working:return
  install=not carname.installed()
  if install:
   if not carname.runner().is_file():self.say.set(f'사진을 보는 실행기가 없습니다. {carname.runner()}');return
   if not mb.askyesno('차 이름 AI 설치',f'{carname.TITLE}을 한 번만 내려받습니다.\nhuggingface.co에서 {carname.need()/1e9:.1f}GB를 받아 아래 폴더에 저장합니다.\n그 뒤에는 인터넷 없이 무료로 쓰고, 사진은 PC 밖으로 나가지 않습니다. 계속할까요?\n{carname.HOME}',parent=self.w):return
  elif not self.video:self.say.set('차 이름을 찾을 완성 영상을 먼저 고르세요.');return
  self.begun=self.words();video=self.video;key=(video,Path(video).stat().st_mtime) if video and Path(video).is_file() else None
  if quiet and key in self.found:self.named(self.found[key]);return   # 이미 본 영상. 단추를 누르면 다시 봅니다
  self.quiet=quiet;self.stop.clear();self.working='look';self.app.busy=True;self.show();self.say.set('영상에서 차 이름을 찾는 중…')
  def check():
   if self.stop.is_set():raise InterruptedError('중지했습니다.')
  def work():
   try:
    tell=lambda s:self.q.put(('say',s))
    if install:carname.install(tell,check)
    got=carname.look(video,read_info,tell,check) if key else None
    if got:Posting.found[key]=got
    self.q.put(('car',got))
   except Exception as ex:self.q.put(('bad',str(ex)[:300] or type(ex).__name__))
  threading.Thread(target=work,daemon=True).start()
 def words(self):return {k:self.read(k) for k in self.box}
 def named(self,got):
  """찾은 이름을 칸에 넣고, 문구를 아직 고치지 않았으면 그 이름으로 다시 만듭니다."""
  if not got:self.say.set('설치했습니다. 영상을 고르고 AI로 차 이름 찾기를 누르세요.');return
  name,maybe=got
  if not name:self.say.set('차 이름을 확실히 알 수 없어 비워 두었습니다.'+(f' 혹시 {maybe}인가요? 맞으면 직접 적어 주세요.' if maybe else ''));return
  self.car.set(name);self.auto=name;Posting.last=dict(self.last,car=name,auto=name,video=self.video)
  tail=f' 모델은 {maybe} 중에서 확실하지 않습니다. 알면 직접 적어 주세요.' if maybe else ''
  if self.brain.get()==director.LOCAL and self.words()==self.begun:self.start();self.say.set(f'AI가 찾은 이름: {name}.'+(tail or ' 다르면 고친 뒤 추천 받기를 누르세요.'))
  else:self.say.set(f'AI가 찾은 이름: {name}.'+(tail or ' 맞으면 추천 받기를 누르세요.'))

 # ---- 추천
 def start(self):
  if self.working:return
  name=self.brain.get();car=' '.join(self.car.get().split())[:60];topic=self.topic.get().strip()[:350];lang=self.lang.get()
  Posting.last=dict(car=car,topic=topic,lang=lang,brain=name,auto=self.auto,video=self.video);video=self.video;a=self.app
  # 화면의 장르는 방금 만든 영상이고 그 장르로 음악을 만들었을 때만 맞습니다.
  genre=posting.genre_of(video,a.var['style'].get() if a.var['mode'].get() in (MODES[0],MODES[3]) and (not video or video==str(a.result)) else None)
  if name==director.LOCAL:self.fill(posting.suggest(car,topic,genre,lang));self.say.set('차 이름과 영상 내용을 적고 다시 누르면 더 잘 맞습니다.' if not car else '');return
  if not video:self.say.set('AI에게 보여 줄 완성 영상을 먼저 고르세요.');return
  if not director.ready(name):self.say.set(f'{name} API 키가 없습니다. 메인 화면의 설정 · API 키에서 먼저 저장하세요.');return
  # 사진이 PC 밖으로 나가고 요금이 들기 때문에 매번 묻습니다.
  if not mb.askyesno(f'{name}에 사진 보내기',f'영상에서 뽑은 작은 사진(최대 12장)과 적은 내용을 {name}에 보냅니다.\n얼굴이나 번호판이 찍혀 있으면 함께 전송되고, API 요금이 듭니다.\n계속할까요?',parent=self.w):return
  self.working=self.app.busy=True;self.show();self.say.set(f'{name}가 영상을 보고 쓰는 중… (1분쯤)')
  def work():
   try:self.q.put((posting.advise(name,video,read_info,car,topic,genre,lang),''))
   except Exception as ex:self.q.put((None,str(ex)[:300] or type(ex).__name__))
  threading.Thread(target=work,daemon=True).start()
 def poll(self):
  while not self.q.empty():
   got,bad=self.q.get()
   if got=='say':   # 차 이름을 찾는 동안의 안내
    if not self.stop.is_set():self.say.set(bad)
    continue
   self.working=self.app.busy=False
   if not self.quiet if got=='car' else got and got!='bad':chime.ring()   # 창을 열 때 스스로 찾은 이름은 조용히 넣습니다
   if got=='car':self.named(bad);self.show();continue
   if got=='bad':got=None
   if got:self.fill(got[0]);self.say.set(f'요금 약 {got[1]:.3f}달러')
   else:self.say.set(bad)
   self.show()
  self.job=self.w.after(150,self.poll)
 def fill(self,data):
  self.data=data;self.n=0
  for k,text in posting.boxes(data,0).items():self.put(k,text)
  self.show()
 def put(self,k,text):self.box[k].delete('1.0','end');self.box[k].insert('1.0',text)
 def other(self):
  """제목만 다음 후보로 바꿉니다. 고쳐 쓴 설명과 태그는 그대로 두고, 요금도 들지 않습니다."""
  self.n+=1;new=posting.boxes(self.data,self.n);self.put('tiktok',new['tiktok']);self.put('youtube',new['youtube'])

 # ---- 내보내기
 def read(self,k):return self.box[k].get('1.0','end-1c').strip()
 def copy(self,k,button):
  self.w.clipboard_clear();self.w.clipboard_append(self.read(k));button.config(text='복사됨',fg=A);self.w.after(1200,lambda:button.winfo_exists() and button.config(text='복사',fg=T))
 def save(self):
  """영상 옆에 같은 이름의 텍스트 파일로 저장합니다."""
  folder=Path(self.video).parent if self.video else Path(self.app.var['out'].get());dest=folder/((Path(self.video).stem if self.video else 'BeatCut')+'_업로드 문구.txt')
  if dest.exists() and not mb.askyesno('업로드 문구','이미 저장한 문구가 있습니다. 바꿀까요?\n'+dest.name,parent=self.w):return
  try:folder.mkdir(parents=True,exist_ok=True);dest.write_text('\n\n'.join(f"[{title.replace(chr(10),' ')}]\n{self.read(k)}" for k,title,_ in ROWS)+'\n',encoding='utf-8-sig');self.say.set('저장했습니다.  '+dest.name)
  except OSError as ex:self.say.set(f'저장하지 못했습니다. {ex}'[:200])
 def youtube(self):
  """지금 칸에 있는 제목, 설명, 태그로 유튜브 올리기 창을 엽니다."""
  if not self.video or not Path(self.video).is_file():self.say.set('올릴 영상을 먼저 고르세요.');return
  from youtube_ui import YouTube
  return YouTube(self.app,self.video,' '.join(self.read('youtube').split()),self.read('about'),self.read('tags'),self.w)
 def close(self):
  if self.working=='look':self.stop.set();self.app.busy=False;self.working=False   # 차 이름 찾기는 멈추고 닫습니다
  if self.working:self.say.set('답을 받는 중입니다. 잠시만 기다려 주세요.');return   # 요금이 든 답을 잃지 않도록
  self.w.after_cancel(self.job);self.w.destroy()
