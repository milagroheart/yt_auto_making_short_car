"""Window of 'AI 자동 완성': choose the music, the extra scenes and a few texts, then autopilot.py does the rest."""
import queue,threading
import tkinter as tk
from tkinter import messagebox as mb,ttk
import chime   # 작업이 끝나면 울리는 알림음
import autopilot,director,eta,hyper,impact,relation
from effect_guide import Guide   # 세기마다 나오는 효과를 보여 주는 안내 창
from engine import read_info
from intro_ui import Picker   # 인트로의 차와 배경색
from library_ui import center
from lyric_archive import record
from main_ui import BG,P,T,M,A,B,F,Choice,small
from music import DB,MODES,PRESETS,vault
from recommend import recommend
from song import FIELDS,MODELS,available,generate,lyric_prompt,normalize_song
from tracks import BASE
import random

ANY='AI가 고르기'
DAY,NIGHT='원본 그대로','밤처럼'
WRITE,OWN,NONE='AI가 쓰기','직접 쓰기','가사 없이 목소리만'
SCENES=dict(intro='제목 인트로',trio='3분할 화면',scan='차 조준 그래픽',outro='엔딩 글자')

class Auto:
 last={}   # choices of the last run, until the program is closed
 def __init__(self,app):
  self.plan=None   # answer of the AI outside this PC. One answer is used for the lyrics and the video, so it is paid once.
  self.app=app;self.stop=threading.Event();self.q=queue.Queue();self.working=False;self.style=None;self.after=None
  w=self.w=tk.Toplevel(app.r);w.title('BeatCut   /   AI 자동 완성');w.configure(bg=P,padx=22,pady=16);w.transient(app.r);old=self.last
  self.text(w,'영상만 있으면 됩니다. AI가 음악, 컷 길이, 효과, 효과음을 정해 완성합니다.',14,T).pack(fill='x')
  self.text(w,f"영상 {len(app.files)}개  ·  {app.var['duration'].get()}초  ·  {app.var['ratio'].get()}",12,A).pack(fill='x',pady=(4,8))
  self.brain=tk.StringVar(value=old.get('brain',director.LOCAL));row=self.row('구상하는 AI');Choice(row,self.brain,[(k,k) for k in (director.LOCAL,*director.SERVICES)],size=13).pack(side='left')
  self.about=self.text(w,'',11,M);self.about.pack(fill='x')
  self.music=tk.StringVar(value=old.get('music',autopilot.AI));self.fields={}
  row=self.row('음악');Choice(row,self.music,[(k,k) for k in (autopilot.AI,autopilot.OWN,autopilot.PAID)],size=13).pack(side='left')
  # A chosen genre is used for the song, the look, the texts and the lyrics.
  row=self.row('장르');self.genre=tk.StringVar(value=old.get('genre',ANY));box=ttk.Combobox(row,textvariable=self.genre,values=[ANY,*PRESETS],state='readonly',font=(F,13),width=24,height=16);box.pack(side='left')
  self.text(row,'고르면 그 장르 안에서 새로 만듭니다',11,M).pack(side='left',padx=10);self.genre.trace_add('write',lambda *_:self.new_brain())
  self.spot=tk.Frame(w,bg=P);self.spot.pack(fill='x');self.build_song(old)
  # How neighbouring scenes are chosen and joined, see relation.py.
  self.joint=tk.StringVar(value=old.get('joint',relation.AUTO));row=self.row('장면 연결');Choice(row,self.joint,[(k,k) for k in relation.WAYS],size=13).pack(side='left')
  # 효과 세기. 강부터는 큰 비트에 여러 충격 효과를 겹칩니다 (impact.py)
  self.force=tk.StringVar(value=old.get('force',impact.USUAL));row=self.row('효과 세기');Choice(row,self.force,[(k,k) for k in impact.FORCES],size=13).pack(side='left');self.force_hint=self.text(row,'',11,M);self.force_hint.pack(side='left',padx=10)
  small(row,'효과 안내',lambda:Guide(w),A,12,pady=3).pack(side='right')   # 세기별 효과 표와 만드는 방법 (effect_guide.py)
  def tell(*_):self.force_hint.config(text=impact.HINTS[self.force.get()])
  self.force.trace_add('write',tell);tell()
  # 시간대. '밤처럼'은 낮에 찍은 장면을 밤으로 바꿉니다 (night.py)
  self.time=tk.StringVar(value=old.get('time',DAY));row=self.row('시간대');Choice(row,self.time,[(k,k) for k in (DAY,NIGHT)],size=13).pack(side='left');self.text(row,'밤처럼: 낮 장면을 밤 분위기로 바꿉니다',11,M).pack(side='left',padx=10)
  row=self.row('추가 장면');self.scenes={}
  for k,name in SCENES.items():
   v=self.scenes[k]=tk.BooleanVar(value=k in old.get('scenes',SCENES));tk.Checkbutton(row,text=name,variable=v,font=(F,13),bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0).pack(side='left',padx=(0,12))
  self.intro=Picker(self.row('인트로'),w,app.files.copy(),old.get('car',''),old.get('back',''));self.intro.pack(side='left')   # 고르지 않으면 AI가 정합니다 (introcar.py)
  for k,name,hint in (('title','제목','예: 내 첫 M4'),('small','작은 글자','예: 510마력의 소리'),('end','마지막 글자','예: 구독 부탁드려요')):
   row=self.row(name);self.fields[k]=self.entry(row,old.get(k,''));self.text(row,hint,11,M).pack(side='left',padx=10)
  self.text(w,'글자를 비워 두면 영상 분위기에 맞는 영어 문구를 넣습니다.',11,M).pack(fill='x',pady=(2,4))
  if not hyper.installed():self.text(w,'추가 장면을 만드는 프로그램(약 210MB)을 처음 한 번만 공유 폴더(SharedTools)에 내려받습니다.',11,M).pack(fill='x')
  # 예상 시간. 영상을 하나씩 열어 보는 일은 뒤에서 하고, 끝나면 poll이 받습니다 (eta.py).
  self.found=None;self.times=eta.load();self.guess=tk.StringVar(value='예상 시간 계산 중…');tk.Label(w,textvariable=self.guess,font=(F,13),bg=P,fg=T,anchor='w').pack(fill='x',pady=(6,0))
  for v in self.scenes.values():v.trace_add('write',lambda *_:self.show_guess())
  threading.Thread(target=lambda files=app.files.copy():self.q.put(('found',eta.look(files))),daemon=True).start()
  self.say=tk.StringVar();tk.Label(w,textvariable=self.say,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=760).pack(fill='x',pady=(6,0))
  row=tk.Frame(w,bg=P);row.pack(fill='x',pady=(8,0));self.go=small(row,'시작',self.start,BG,16,True,8);self.go.config(bg=A);self.go.pack(side='right');small(row,'닫기',self.close,size=14,pady=8).pack(side='right',padx=8)
  self.music.trace_add('write',lambda *_:self.show());self.brain.trace_add('write',lambda *_:self.new_brain());self.how.trace_add('write',lambda *_:self.show());self.show()
  w.protocol('WM_DELETE_WINDOW',self.close);center(w,app.r);w.grab_set();self.poll()
 def text(self,p,t,size,color):return tk.Label(p,text=t,font=(F,size),bg=P,fg=color,anchor='w',justify='left')
 def row(self,name,parent=None):
  row=tk.Frame(parent or self.w,bg=P);row.pack(fill='x',pady=4);tk.Label(row,text=name,font=(F,13),bg=P,fg=M,width=10,anchor='w').pack(side='left');return row
 def entry(self,row,value,width=26):
  v=tk.StringVar(value=value);tk.Entry(row,textvariable=v,font=(F,14),bg=B,fg=T,insertbackground=T,bd=0,width=width).pack(side='left',ipady=5);return v
 def build_song(self,old):
  """Choices for a new ElevenLabs song. Shown only while it is chosen."""
  box=self.song_box=tk.Frame(self.spot,bg=P,highlightthickness=1,highlightbackground='#5a6672',padx=12,pady=6)
  self.voice=tk.StringVar(value=old.get('voice','여성'));self.language=tk.StringVar(value=old.get('language','한국어'));self.how=tk.StringVar(value=old.get('how',WRITE))
  Choice(self.row('목소리',box),self.voice,[(k,k) for k in FIELDS['voice']],size=12).pack(side='left')
  Choice(self.row('가사',box),self.how,[(k,k) for k in (WRITE,OWN,NONE)],size=12).pack(side='left')
  self.words=tk.Frame(box,bg=P);Choice(self.row('언어',self.words),self.language,[(k,k) for k in FIELDS['language']],size=12).pack(side='left')
  row=self.topic_row=self.row('노래 주제',self.words);self.topic=self.entry(row,old.get('topic',''));self.write=small(row,'가사 쓰기 (무료)',lambda:self.prepare(None),A);self.write.pack(side='left',padx=8)
  self.lyrics=tk.Text(self.words,height=4,width=56,wrap='word',font=(F,12),bg=B,fg=T,insertbackground=T,bd=0,padx=8,pady=5);self.lyrics.pack(fill='x',pady=4);self.lyrics.insert('1.0',old.get('lyrics','') if old.get('how')==OWN or old.get('secs')==self.app.var['duration'].get() else '')   # written lyrics fit one length only
  self.text(box,'시작을 누르면 크레딧을 쓰기 전에 한 번 더 확인합니다. 만든 곡은 음원 보관함에 남습니다.',11,M).pack(side='bottom',fill='x')
 def new_brain(self):self.plan=self.style=None;self.show()
 def wanted(self):return None if self.genre.get() not in PRESETS else self.genre.get()   # genre chosen by the user
 def external(self):return self.brain.get()!=director.LOCAL
 def show_guess(self):
  """지금 고른 음악과 추가 장면으로 시작하면 걸릴 시간."""
  if self.found is None:return
  try:o=self.app.job()
  except ValueError:self.guess.set('');return
  total=sum(eta.guess(o,dict(music=self.music.get(),scenes=[k for k,v in self.scenes.items() if v.get()]),self.found,self.times).values());n=self.found[1]
  self.guess.set(f'예상 시간  {eta.span(total,len(self.times))}'+(f'  ·  처음 분석하는 영상 {n}개' if n else '')+('' if len(self.times)>=3 else '  ·  몇 번 만들면 더 정확해집니다'))
 def show(self):
  self.show_guess()
  self.about.config(text='줄인 장면 사진(최대 12장)을 보내 분위기, 문구, 장면 순서와 가사를 정합니다. API 요금은 따로 듭니다.' if self.external() else '움직임과 밝기를 보고 정해진 문구와 장르에서 고릅니다. 사진을 밖으로 보내지 않습니다.')
  self.write.config(text='가사 쓰기 (유료)' if self.external() else '가사 쓰기 (무료)')
  if self.music.get()==autopilot.PAID:self.song_box.pack(fill='x',pady=4)
  else:self.song_box.pack_forget();self.spot.config(height=1)
  if self.how.get()==NONE:self.words.pack_forget()
  else:self.words.pack(fill='x')
  self.w.geometry('');center(self.w,self.app.r)   # follow the new height and stay on the screen

 # ---- lyrics by the Qwen model on this PC, which cost nothing
 def prepare(self,after):
  """Choose the genre and, when wanted, write lyrics in the background. after = what to do next, None to let the user read the lyrics."""
  if self.working:return
  a=self.app
  try:d,_=int(a.var['duration'].get()),int(a.var['bpm'].get())
  except ValueError:self.say.set('메인 화면의 길이와 BPM을 확인하세요.');return
  name=self.brain.get();far=self.external();sung=self.music.get()==autopilot.PAID and self.how.get()==WRITE
  need=sung and (after is None or not self.lines());song=normalize_song(dict(a.vocals,voice=self.voice.get(),language=self.language.get(),topic=self.topic.get(),source='영상 기반',start='처음부터'))
  model=next((m for m in (song['model'],*MODELS) if available(m)),None)
  if far:
   if not director.ready(name):self.say.set(f'{name} API 키가 없습니다. 메인 화면의 설정 · API 키에서 먼저 저장하세요.');return
   # Pictures leave this PC and cost money, so the user is asked every time.
   if not mb.askyesno(f'{name}에 사진 보내기',f'영상에서 뽑은 작은 사진(최대 12장)과 주제를 {name}에 보냅니다.\n얼굴이나 번호판이 찍혀 있으면 함께 전송되고, API 요금이 듭니다.\n계속할까요?',parent=self.w):return
  if need and not far and not model:self.say.set('가사를 쓰는 Qwen 모델을 찾지 못했습니다. 가사를 직접 쓰거나 가사 없이 만들어 주세요.');return
  files=a.files.copy();samples=a.samples.get();style=self.wanted() or self.style;last=a.var['style'].get();self.after=after;self.working=a.busy=True;self.stop.clear();self.buttons();self.say.set('영상을 살펴보는 중…')
  topic=self.topic.get() if sung else '';ratio=a.var['ratio'].get()
  genre_now=self.wanted()
  def work():
   try:
    if far:
     self.q.put(('say',f'{name}가 장면을 보고 구상하는 중… (1분쯤)'));cache={}
     def info(p):
      if p not in cache:cache[p]=read_info(p)
      return cache[p]
     plan=dict(director.advise(name,files,info,d,ratio,topic,song if need else None,genre_now,last),name=name)
     if plan['lyrics']:
      try:record(plan['lyrics'],name,'자동',dict(song,lyrics=plan['lyrics']))
      except OSError:pass
     self.q.put(('plan',plan));self.q.put(('ready',(plan['genre'],plan['lyrics'])));return
    genre=style or autopilot.choose_music(files,random.Random(),last)[0];words=None
    if need:
     self.q.put(('say',f'{genre} 분위기로 가사 쓰는 중… (Qwen {model})'));info=PRESETS[genre];song['sing']=autopilot.SING[autopilot.mood(genre)]
     words=generate(model,lyric_prompt(song,recommend(files,samples,describe=True),info[-1],info[0],d),song['device'],BASE/'.cache/codex/lyrics',self.stop)['text']
     try:record(words,model,'자동',dict(song,lyrics=words))
     except OSError:pass
    self.q.put(('ready',(genre,words)))
   except Exception as ex:self.q.put(('fail',str(ex)[:300]))
  threading.Thread(target=work,daemon=True).start()
 def buttons(self):
  for b in (self.go,self.write):b.config(state='disabled' if self.working else 'normal')
 def lines(self):return self.lyrics.get('1.0','end-1c').strip()
 def poll(self):
  while not self.q.empty():
   k,x=self.q.get()
   if k=='say':self.say.set(x);continue
   if k=='plan':self.plan=x;continue
   if k=='found':self.found=x;self.show_guess();continue
   self.working=self.app.busy=False;self.buttons()
   if k=='fail':self.say.set(x)
   else:
    self.style,words=x
    if words:chime.ring();self.lyrics.delete('1.0','end');self.lyrics.insert('1.0',words);self.say.set(f'{self.style} 곡에 맞춘 가사입니다. 고칠 곳을 고친 뒤 시작을 누르세요.'+self.spent())
    elif self.after:
     self.say.set('');self.after()
     if not self.w.winfo_exists():return
  self.job=self.w.after(120,self.poll)
 def spent(self):return f" ({self.plan['name']} 약 {self.plan['cost']:.3f}달러)" if self.plan else ''
 def song(self):
  """Settings of the new song in the form that song.py knows."""
  s=normalize_song(dict(voice=self.voice.get(),language=self.language.get(),sing=autopilot.SING[autopilot.mood(self.style)],start='처음부터',arrangement='새 노래',lyrics=self.lines(),origin=self.how.get()))
  s['enabled']=self.how.get()!=NONE;s['kind']=FIELDS['kind'][0 if s['enabled'] else 1]   # without lyrics it is background music with a voice
  # Without lyrics the voice sings a long tune, because a short repeated one sounds monotonous.
  if not s['enabled']:s.update(lyrics='',chop='남녀' if s['voice']=='혼성' else s['voice'],melody=FIELDS['melody'][1])
  return s
 def close(self):
  if self.working:self.stop.set();self.say.set('중지하는 중… 끝나면 닫을 수 있습니다.');return
  self.keep();self.w.after_cancel(self.job);self.w.destroy()
 def keep(self):
  Auto.last=dict({k:v.get() for k,v in self.fields.items()},music=self.music.get(),brain=self.brain.get(),genre=self.genre.get(),joint=self.joint.get(),force=self.force.get(),time=self.time.get(),car=self.intro.car,back=self.intro.color,secs=self.app.var['duration'].get(),scenes=[k for k,v in self.scenes.items() if v.get()],voice=self.voice.get(),language=self.language.get(),how=self.how.get(),topic=self.topic.get(),lyrics=self.lines())
 def start(self):
  a=self.app;kind=self.music.get();wish={k:v.get() for k,v in self.fields.items()};wish.update(found=self.found,music=kind,style=self.wanted(),joint=self.joint.get(),force=self.force.get(),night=self.time.get()==NIGHT,car=self.intro.car,back=self.intro.color,scenes=[k for k,v in self.scenes.items() if v.get()])
  if kind==autopilot.OWN and a.var['mode'].get()==MODES[3]:self.say.set('메인 화면의 음악이 ElevenLabs로 되어 있습니다. 여기서 새 노래를 고르거나, 메인 화면에서 내 음악을 고르세요.');return
  if kind==autopilot.PAID:
   if not vault().exists() and not DB.is_file():self.say.set('ElevenLabs API 키가 없습니다. 메인 화면의 설정 · API 키에서 먼저 저장하세요.');return
   if self.how.get()==OWN and not self.lines():self.say.set('부를 가사를 적어 주세요.');return
   # New lyrics are always shown first. Without them only the genre is still missing.
   if self.how.get()==WRITE and not self.lines():self.prepare(None);return
   if not self.style:self.prepare(self.start);return
   try:o=a.job()
   except ValueError:self.say.set('메인 화면의 길이와 BPM을 확인하세요.');return
   wish.update(style=self.style,song=self.song())
   if not a.paid_check(dict(o,song=wish['song'],style=self.style,bpm=PRESETS[self.style][0]),self.w):return
  if self.external():
   if not self.plan:self.prepare(self.start);return
   wish.update(plan=self.plan,style=self.style)
  if a.timeline and not mb.askyesno('AI 자동 완성','지금 타임라인을 새로 만든 것으로 바꿉니다. 추가한 음악, 제목, 효과음도 사라집니다. 계속할까요?',parent=self.w):return
  self.keep();self.w.after_cancel(self.job);self.w.destroy();a.start('ai',wish)
