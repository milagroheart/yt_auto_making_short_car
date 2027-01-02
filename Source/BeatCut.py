import parts
import version   # 버전 번호와 날짜. 화면 표시에 씁니다
import tune as tuning
import equalizer
import autopilot,hyper,layers,titles,quality,sfx,translate,sounds
from effect_picker import Slider
import effects
from main_ui import Choice,Length,Fold,ClipList,Sorter,natural,WEIGHTS,shape,shares,small
from mark_ui import Editor
from watermark import Mark
import mark_store
from projects import Projects,asset
from links_ui import Links
from tracks import MUSIC,clock
from clip_player import ClipPlayer,Controls
from voice_bank import confirm_text
from mix_voice import soundtrack
from bpm_ui import AskBpm   # 박자를 못 찾았을 때 BPM을 묻는 창
from song import FIELDS,normalize_song,payload,chop_voice,sound_name,effective,background
from library_ui import Library,center,place,screen_area
from sequence import MODES_ORDER,estimate
from engine import *
from recommend import recommend
import eta   # AI 자동 완성의 예상 시간과 남은 시간
import soundmeter   # 소리를 틀고 LED로 보여 줌
import chime   # 작업이 끝나면 울리는 알림음
import copy
# from stock_ui import Browser  # 모듈 없음
import tkinter as tk
from tkinter import ttk,filedialog as fd,messagebox as mb
import threading,queue,base64,traceback
BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e'
class UI:
 def __init__(self,root,remember=True):
  self.vocals=normalize_song({});self.playing=self.play_job=self.play_dir=None
  self.search_prefs={};self.session=None
  self.song_set={}   # 노래 만들기 창에서 따로 정한 장르, BPM, 길이. 비어 있으면 메인 화면의 값을 씁니다
  self.r=root;root.title(f'BeatCut {version.label()}   /   리듬 영상 편집기');root.configure(bg=BG)
  try:root.iconbitmap(default=str(Path(__file__).with_name('BeatCut.ico')))   # 모든 창의 아이콘. 그림은 make_icon.py로 만듭니다
  except tk.TclError:pass   # 아이콘 파일이 없어도 프로그램은 켜집니다
  place(root,size=(1500,940))   # 메인 창도 화면 한가운데에서 시작
  root.minsize(1300,930)
  root.option_add('*Font',('맑은 고딕',20));root.option_add('*TCombobox*Listbox.font',('맑은 고딕',20))
  self.sound_info={}   # 영상 소리 안내에 쓰는 길이와 소리 유무 (video_sound)
  self.q=queue.Queue();self.files=[];self.running=False;self.result=None;self.stop=threading.Event()
  self.var={k:(tk.BooleanVar(value=v) if isinstance(v,bool) else tk.StringVar(value=str(v))) for k,v in defaults().items() if k!='files'}
  self.var['step'].set('2박');self.var['duration'].set('20')
  style=ttk.Style();style.theme_use('clam')
  style.configure('TCombobox',fieldbackground=B,background=B,foreground=T,arrowcolor=T,arrowsize=30,padding=5,borderwidth=0)
  style.map('TCombobox',fieldbackground=[('readonly',B)],foreground=[('readonly',T)],selectbackground=[('readonly',B)],selectforeground=[('readonly',T)])
  style.configure('Horizontal.TProgressbar',troughcolor=B,background=A,borderwidth=0,lightcolor=A,darkcolor=A)
  top=tk.Frame(root,bg=BG);top.pack(fill='x',padx=24,pady=(18,14))
  self.links=Links(root,top)   # 올린 유튜브 링크. 링크가 있는 프로젝트에서만 제목 줄 아래에 나옵니다
  logo=self.txt(top,'BEATCUT',21,A,'bold');logo.config(cursor='hand2');logo.pack(side='left');logo.bind('<Double-Button-1>',lambda e:self.help())   # 더블클릭하면 도움말, help_ui.py
  self.help_win=None
  tk.Label(top,text=f'{version.label()}  ·  {version.DATE}',font=('맑은 고딕',12),bg=BG,fg=M).pack(side='left',padx=(8,0),pady=(8,0))   # 설명서와 맞춰 볼 버전
  self.busy=False;self.auto=tk.BooleanVar(value=True);self.vol=tk.IntVar(value=100);self.loud=tk.IntVar(value=100);self.end=tk.BooleanVar();self.samples=tk.IntVar(value=12);self.extra=tk.StringVar();self.extra_en=tk.StringVar();self.info=tk.StringVar(value='영상 추가 시 음악 추천');self.tmp=None
  # The English text belongs to one Korean text. Changing the Korean text clears it.
  self.extra_from='';self.extra.trace_add('write',lambda *_:self.extra.get()!=self.extra_from and self.extra_en.set(''));self.extra_en.trace_add('write',lambda *_:self.extra_en.get() and setattr(self,'extra_from',self.extra.get()))
  self.project_name=tk.StringVar(value='프로젝트  ▾')
  menu=tk.Menubutton(top,textvariable=self.project_name,font=('맑은 고딕',14),bg=B,fg=T,activebackground=B,activeforeground=A,padx=14,pady=9,relief='flat',cursor='hand2')
  items=tk.Menu(menu,tearoff=False,font=('맑은 고딕',14))
  menu.config(menu=items);menu.pack(side='left',padx=20)
  for label,kind in [('새 프로젝트   Ctrl+N','new'),('프로젝트 열기   Ctrl+O','open'),('저장   Ctrl+S','save'),('프로젝트 폴더 열기','folder'),('안 쓰는 파일 정리','clean')]:   # 정리 창은 cleanup_ui.py
   items.add_command(label=label,command=lambda k=kind:self.project_action(k))
  for key,kind in [('n','new'),('o','open'),('s','save')]:
   root.bind('<Control-'+key+'>',lambda event,k=kind:self.project_action(k))
  small(top,'설정 · API 키',self.options,size=14,pady=7).pack(side='right')
  self.mark=mark_store.load();self.mark_label=tk.StringVar(value='워터마크  OFF')
  small(top,'',lambda:Editor(self),size=14,pady=7).pack(side='right',padx=8);top.winfo_children()[-1].config(textvariable=self.mark_label)
  small(top,'영상 변환',self.convert,size=14,pady=7).pack(side='right')
  small(top,'쇼츠 이어 붙이기',self.stitch,size=14,pady=7).pack(side='right',padx=8)   # 완성한 쇼츠 여러 개를 하나로, stitch_ui.py
  self.manual_style=False;self.auto_note=''
  self.eq=equalizer.clean({});self.eq_label=tk.StringVar(value=equalizer.label(self.eq))   # equalizer of the finished sound
  self.after_stock=False
  bot=tk.Frame(root,bg=BG);bot.pack(side='bottom',fill='x',padx=24,pady=(12,18))
  self.create=tk.Button(bot,text='영상 만들기',command=self.start,width=9,font=('맑은 고딕',20,'bold'),bg=A,fg=BG,activebackground='#c6fac4',activeforeground=BG,relief='flat',bd=0,padx=16,pady=9,cursor='hand2');self.create.pack(side='right')
  self.timeline=None;self.tl_view={}
  self.edit=self.btn(bot,'타임라인 편집 · 효과',self.open_timeline);self.edit.config(font=('맑은 고딕',17),pady=13);self.edit.pack(side='right',padx=10)
  # From the videos alone to a finished short, see autopilot.py.
  self.ai=self.btn(bot,'AI 자동 완성',self.autopilot);self.ai.config(font=('맑은 고딕',17,'bold'),fg=A,pady=13);self.ai.pack(side='right')
  # 지금 들리는 소리의 주파수별 크기. 가운데에 뜨는 창에 가려지지 않게 왼쪽 아래 모서리에 둡니다.
  # 그 왼쪽의 세로 볼륨은 듣는 소리만 바꿉니다(loud). 완성 영상의 음량은 설정 창의 음량(vol)입니다.
  self.loud.trace_add('write',lambda *_:soundmeter.volume(self.loud.get()));soundmeter.volume(self.loud.get())
  self.loud_bar=soundmeter.Volume(bot,self.loud,98,bg=BG);self.loud_bar.pack(side='left',padx=(0,4))
  self.leds=soundmeter.spectrum(bot,bg=BG,cursor='hand2');self.leds.pack(side='left')
  # 그래프 오른쪽의 이퀄라이저 상태. 그래프나 이 글씨를 더블클릭하면 설정 창이 열립니다.
  self.eq_state=tk.Label(bot,font=('맑은 고딕',11,'bold'),bg=BG,width=4,cursor='hand2');self.eq_state.pack(side='left',padx=(4,10))
  for part in (self.leds,self.eq_state):part.bind('<Double-Button-1>',lambda e:self.equalize())
  self.eq_label.trace_add('write',lambda *_:self.show_eq());self.show_eq()
  side=tk.Frame(bot,bg=BG);side.pack(side='left',fill='both',expand=True,padx=(0,14))
  # LED 때문에 폭이 좁아져서 단추는 상태 글 옆이 아니라 맨 아래 줄에 둡니다.
  line=tk.Frame(side,bg=BG);line.pack(side='bottom',fill='x')
  small(line,'저장 폴더',self.folder,size=12,pady=1).pack(side='right',padx=(6,0))
  small(line,'업로드 문구',self.posting,size=12,pady=1).pack(side='right',padx=(6,0))   # 제목 · 설명 · 태그 추천, posting_ui.py
  self.open=small(line,'결과 재생',self.play,size=12,pady=1);self.open.pack(side='right');self.open.config(state='disabled')
  self.status=tk.Label(side,text='영상 파일을 추가해 주세요.',font=('맑은 고딕',13),bg=BG,fg=M,anchor='w');self.status.pack(fill='x')
  # 진행 막대와 그 오른쪽의 경과 시간. AI 자동 완성과 영상 만들기를 시작하면 흐르고, 끝나면 걸린 시간이 남습니다.
  row=tk.Frame(side,bg=BG);row.pack(fill='x',pady=(2,2));self.began=0;self.eta=None   # eta: AI 자동 완성 중일 때만 남은 시간을 셉니다
  self.clock=tk.Label(row,text='',font=('맑은 고딕',12),bg=BG,fg=A,anchor='e');self.clock.pack(side='right')
  self.bar=ttk.Progressbar(row,maximum=100);self.bar.pack(side='left',fill='x',expand=True)
  tk.Label(side,textvariable=self.info,font=('맑은 고딕',12),bg=BG,fg=A,anchor='w').pack(fill='x')
  mid=tk.Frame(root,bg=BG);mid.pack(fill='both',expand=True,padx=24)
  left=tk.Frame(mid,bg=P,padx=17,pady=13,width=600);left.pack(side='left',fill='both');left.pack_propagate(False)
  # A narrow window takes the space from the video list, so that the settings stay readable.
  mid.bind('<Configure>',lambda e:left.config(width=max(500,min(600,round(e.width*.4)))) if e.widget is mid else None)
  right=tk.Frame(mid,bg=BG);right.pack(side='right',fill='both',expand=True,padx=(12,0))
  self.fx=effects.clean({});self.fx_rows=[];self.zones=[]
  self.pins=[None,None];self.order='순차';self.weights=[];self.avoid=False;self.exclusive=True;self.find_cars=True   # find_cars: prefer scenes that show a car
  head=tk.Frame(left,bg=P);head.pack(fill='x')
  self.txt(head,'1    영상 넣기',17,T,'bold').pack(side='left')
  self.order_label=tk.StringVar();self.sizes={}
  tk.Label(head,textvariable=self.order_label,font=('맑은 고딕',12),bg=P,fg=A).pack(side='right')
  tools=tk.Frame(left,bg=P);tools.pack(fill='x',pady=(9,4))
  add=small(tools,'+ 영상 추가',self.add,BG,15,True);add.config(bg=A);add.pack(side='left')
  small(tools,'링크로 저장',self.link_save,size=14,pady=6).pack(side='left',padx=8)
  small(tools,'장면 배치 · 비중',self.sequencing).pack(side='right')
  for k in ['step','duration','bpm','fps','mode']:self.var[k].trace_add('write',self.summary)
  self.summary()
  self.frame_image=None;self.redraw=None;self.split_ratio=.58
  self.split_area=tk.Frame(left,bg=P,height=1,width=1)
  self.thumb=tk.Label(self.split_area,bg='#101419',fg=M,text='여기에 첫 장면이 표시됩니다',bd=0,padx=0,pady=0,wraplength=440)
  self.divider=tk.Label(self.split_area,text='━━━━  ↕  ━━━━',bg='#303946',fg=T,cursor='sb_v_double_arrow',font=('맑은 고딕',10,'bold'),bd=0,pady=0)
  self.divider.bind('<Enter>',lambda e:self.divider.config(bg='#385444',fg=A))
  self.divider.bind('<Leave>',lambda e:self.divider.config(bg='#303946',fg=T))
  self.divider.bind('<ButtonPress-1>',lambda e:setattr(self,'grip_y',e.y))
  self.divider.bind('<B1-Motion>',self.drag_split)
  self.divider.bind('<Double-Button-1>',self.reset_split)
  self.list=ClipList(self.split_area)
  # 제목을 누르면 영상의 순서가 정렬됩니다. 비중은 숫자로 비교합니다.
  self.sorter=Sorter(self.list,dict(name=lambda n:natural(Path(self.files[int(n)]).name),share=lambda n:self.weights[int(n)]),self.sort_files)
  self.shown=None;self.list.bind('<<TreeviewSelect>>',self.picked)
  # Two clicks on a video play it. Two more clicks, or another video, stop it.
  self.clip=ClipPlayer(root,self.show_frame,self.clip_ended);self.list.bind('<Double-1>',self.toggle_clip);self.list.bind('<Triple-1>',lambda e:'break')   # a third quick click must not stop it again
  # 원본 영상의 재생 위치 막대. 영상 바로 아래에 항상 보입니다 (자리는 layout_split)
  self.clip_seek=soundmeter.Seeker(self.split_area,self.say_clip,self.clip.stop,jump=self.clip.seek,where=self.clip.where)
  self.clip_btns=Controls(self.split_area,self.play_clip,self.pause_clip,self.clip.stop)   # 재생, 일시정지, 정지
  self.split_area.bind('<Configure>',self.layout_split)
  self.thumb.bind('<Configure>',self.schedule_image)
  actions=tk.Frame(left,bg=P);actions.pack(side='bottom',fill='x',pady=(9,0))
  for label,fun in [('↑ 위로',lambda:self.move(-1)),('↓ 아래로',lambda:self.move(1)),('제외',self.remove)]:small(actions,label,fun).pack(side='left',padx=(0,6))
  # The share of the chosen video can be changed right here.
  small(actions,'+',lambda:self.change_weight(1),A,14,True,4).pack(side='right')
  self.weight_label=tk.StringVar(value='–');tk.Label(actions,textvariable=self.weight_label,font=('맑은 고딕',14,'bold'),width=4,bg=P,fg=T).pack(side='right')
  small(actions,'−',lambda:self.change_weight(-1),A,14,True,4).pack(side='right')
  tk.Label(actions,text='비중',font=('맑은 고딕',12),bg=P,fg=M).pack(side='right',padx=8)
  self.split_area.pack(fill='both',expand=True,pady=(6,0))
  music=tk.Frame(right,bg=P,padx=20,pady=9);music.pack(fill='x')
  head=tk.Frame(music,bg=P);head.pack(fill='x')
  self.txt(head,'2    음악 고르기',17,T,'bold').pack(side='left')
  small(head,'영상에 맞는 장르 추천',lambda:self.suggest(True),A).pack(side='right')
  source=Choice(music,self.var['mode'],[(m,*t) for m,t in zip(MODES,[('자동 작곡','무료'),('내 음악','파일 · 보관함'),('영상 소리','첫 영상 사용'),('ElevenLabs','AI 노래 · 배경음악')])],True);source.pack(fill='x',pady=(8,6))
  for m,b in source.items.items():b.config(command=lambda m=m:self.pick_source(m))   # 고르면서 필요한 창도 엽니다. 이미 고른 단추를 다시 눌러도 열립니다
  self.paid_btn=source.items[MODES[3]]   # 가사를 켰는지 이 단추에 보여 줍니다
  line=tk.Frame(music,bg=P);line.pack(fill='x')
  self.txt(line,f'장르 {len(STYLES)}개',14,M).pack(side='left',padx=(0,8))
  self.genre_box=ttk.Combobox(line,textvariable=self.var['style'],values=STYLES,height=14,state='readonly',width=20,font=('맑은 고딕',15));self.genre_box.pack(side='left')
  self.genre_box.bind('<<ComboboxSelected>>',lambda event:self.apply_style(True))
  self.hear=small(line,'▶ 듣기',self.audition,A,14,True);self.hear.config(width=7);self.hear.pack(side='left',padx=8)
  self.songs=tk.Frame(line,bg=P)
  # 듣는 음악의 재생 위치 막대와 시간. 누르거나 끌어서 듣고 싶은 곳으로 옮깁니다.
  # 멈춰 있어도 항상 보입니다. 이 줄이 차지하는 만큼 둘레 여백을 줄여 아래 설정이 가려지지 않게 했습니다
  spot=tk.Frame(music,bg=P);spot.pack(fill='x',pady=(3,0));self.heard=tk.StringVar()
  tk.Label(spot,textvariable=self.heard,font=('맑은 고딕',12,'bold'),width=12,anchor='e',bg=P,fg=A).pack(side='right')
  self.seeker=soundmeter.Seeker(spot,lambda at,all:self.heard.set(f'{clock(at)} / {clock(all)}'),lambda:(self.hush(),self.info.set('재생 위치를 옮기지 못했습니다. 다시 들어 주세요.')),self.play_left);self.seeker.pack(side='left',fill='x',expand=True)
  # What stands below the genre depends on the music source. See show_tune.
  self.slot=tk.Frame(music,bg=P);self.slot.pack(fill='x')
  self.file_row=tk.Frame(self.slot,bg=P)
  small(self.file_row,'파일 선택',self.song).pack(side='right',padx=(6,0))   # 음원 보관함은 위의 내 음악 단추로 엽니다
  music_file=self.ent(self.file_row,'music');music_file.config(font=('맑은 고딕',13));music_file.pack(side='left',fill='x',expand=True,ipady=7)
  # 내 음악을 어디부터 쓸지. 들으면서 고르고, 미리보기 · 편집 · 완성 영상이 모두 이 위치부터 씁니다 (music.begin)
  self.begin_row=tk.Frame(self.slot,bg=P);self.begin_text=tk.StringVar()
  tk.Label(self.begin_row,textvariable=self.begin_text,font=('맑은 고딕',14),width=14,anchor='w',bg=P,fg=T).pack(side='left')
  for text,fn,color in (('여기부터 쓰기',self.begin_here,A),('−0.5초',lambda:self.set_begin(self.begin()-.5,True),T),('+0.5초',lambda:self.set_begin(self.begin()+.5,True),T),('처음부터',lambda:self.set_begin(0,True),T)):small(self.begin_row,text,fn,color,12,pady=3).pack(side='left',padx=(0,6))
  # 노래 지연과 헷갈리지 않게 오른쪽에 넣은 설명. 시작은 노래의 앞부분을 잘라 내고, 지연은 노래가 나오는 때를 늦춥니다
  self.hint(self.begin_row,'노래의 어느 부분을\n쓸지 (앞은 잘림)')
  self.var['music'].trace_add('write',lambda *_:self.var['begin'].set('0'));self.var['begin'].trace_add('write',lambda *_:self.show_begin())
  # ElevenLabs can repeat a short voice even when no lyrics are written.
  self.chop=tk.StringVar(value=self.vocals['chop']);self.chop_row=tk.Frame(self.slot,bg=P)
  self.melody=tk.StringVar(value=self.vocals['melody'])
  # First the kind of sound, then which voice or animal. A new sound is mixed at random. See sounds.py.
  self.sound=tk.StringVar(value=sounds.group(self.chop.get()));self.enter_box=tk.Frame(self.chop_row,bg=P);self.sound_box=tk.Frame(self.enter_box,bg=P)   # 소리 종류가 늘어서, 고를 소리는 아랫줄의 소리 시작 옆에 둡니다
  self.sound_pick=ttk.Combobox(self.sound_box,textvariable=self.chop,state='readonly',width=11,font=('맑은 고딕',13))
  self.remix=small(self.sound_box,'다시 섞기',self.mix_sound,A)
  self.sound.trace_add('write',lambda *_:self.pick_sound());self.chop.trace_add('write',lambda *_:self.keep_voice('chop',self.chop))
  for n,title,var,rows in ((0,'넣을 소리',self.sound,[(g,'없음' if g==sounds.NONE else g) for g in sounds.GROUPS]),(1,'노래 방식',self.melody,[(v,v) for v in FIELDS['melody']])):
   cells=tk.Label(self.chop_row,text=title,font=('맑은 고딕',14),bg=P,fg=M,width=8,anchor='w'),Choice(self.chop_row,var,rows,size=13)
   for b in cells[1].items.values() if not n else ():b.config(padx=8)
   for c,cell in enumerate(cells):cell.grid(row=n,column=c,sticky='w',pady=(0,6))
  self.melody.trace_add('write',lambda *_:self.keep_voice('melody',self.melody))
  # 배경음악에서 넣을 소리가 나오기 시작하는 때. 그 전에는 반주만 나옵니다 (song.entrance)
  self.enter=tk.StringVar(value=self.vocals['enter']);self.enter_box.grid(row=1,column=1,sticky='e',pady=(0,6))   # 좁은 창에서도 잘리지 않게 노래 방식 단추 옆 빈자리에 둡니다
  self.sound_box.pack(side='left',padx=(0,10));tk.Label(self.enter_box,text='소리',font=('맑은 고딕',13),bg=P,fg=M).pack(side='left',padx=(0,6));ttk.Combobox(self.enter_box,textvariable=self.enter,values=FIELDS['enter'],state='readonly',width=7,font=('맑은 고딕',13)).pack(side='left')
  self.enter.trace_add('write',lambda *_:self.keep_voice('enter',self.enter))
  # Sung lyrics, or background music. The mood and the wordless voice belong to background music.
  self.kind=tk.StringVar(value=self.vocals['kind']);self.mood=tk.StringVar(value=self.vocals['mood']);self.kind_row=tk.Frame(self.slot,bg=P)
  tk.Label(self.kind_row,text='종류',font=('맑은 고딕',14),bg=P,fg=M,width=8,anchor='w').pack(side='left');Choice(self.kind_row,self.kind,[(v,v) for v in FIELDS['kind']],size=13).pack(side='left')
  self.mood_box=tk.Frame(self.kind_row,bg=P);tk.Label(self.mood_box,text='분위기',font=('맑은 고딕',14),bg=P,fg=M).pack(side='left',padx=(14,6))
  ttk.Combobox(self.mood_box,textvariable=self.mood,values=FIELDS['mood'],state='readonly',width=11,font=('맑은 고딕',13)).pack(side='left')
  for k,var in (('kind',self.kind),('mood',self.mood)):var.trace_add('write',lambda *_,k=k,var=var:self.keep_voice(k,var))
  # Given backing music with a voice has no order to choose, so it is made and heard with this button.
  self.mix_btn=small(self.kind_row,'합쳐서 듣기',lambda:self.listen(self.r),A)
  # A new song can be made and heard on this PC before ElevenLabs is paid.
  self.first=tk.StringVar(value=self.vocals['first']);self.first_row=tk.Frame(self.slot,bg=P)
  tk.Label(self.first_row,text='순서',font=('맑은 고딕',14),bg=P,fg=M,width=8,anchor='w').pack(side='left');order=Choice(self.first_row,self.first,[(v,v) for v in FIELDS['first']],size=13);order.pack(side='left')
  for v,b in order.items.items():b.config(command=lambda v=v:self.pick_first(v))   # a press asks first and then starts the work
  self.first.trace_add('write',lambda *_:self.keep_voice('first',self.first))
  self.note=tk.Label(self.slot,font=('맑은 고딕',13),bg=P,fg=M,anchor='w',justify='left')
  self.tune_part=tk.Frame(self.slot,bg=P);self.build_tune(self.tune_part)
  form=tk.Frame(right,bg=P,padx=20,pady=9);form.pack(fill='both',expand=True,pady=(12,0))
  self.txt(form,'3    영상 모양',17,T,'bold').pack(anchor='w')
  def line(title,make):
   row=tk.Frame(form,bg=P);row.pack(fill='x',pady=(6,0))
   tk.Label(row,text=title,font=('맑은 고딕',14),width=7,anchor='w',bg=P,fg=M).pack(side='left');make(row).pack(side='left')
  line('비율',lambda p:Choice(p,self.var['ratio'],[('9:16','9:16 세로'),('4:5','4:5'),('1:1','1:1'),('16:9','16:9 가로')]))
  line('길이',lambda p:Length(p,self.var['duration']))
  line('컷 속도',lambda p:Choice(p,self.var['step'],[('1박','빠르게 1박'),('2박','보통 2박'),('4박','느리게 4박'),('8박','8박'),('컷 없이','컷 없이')]))
  def quality_and_wait(p):
   # 노래 지연: 영상이 먼저 나오고 노래가 뒤에 들어옵니다 (music.later). 모든 음악 종류에 씁니다
   box=tk.Frame(p,bg=P);Choice(box,self.var['resolution'],[('720','720'),('1080','1080'),('2160','4K')]).pack(side='left')   # 4K = 짧은 변 2160
   self.txt(box,'노래 지연',14,M).pack(side='left',padx=(28,8));pick=ttk.Combobox(box,textvariable=self.var['wait'],values=list(WAITS),state='readonly',width=6,font=('맑은 고딕',14));pick.pack(side='left')
   pick.bind('<<ComboboxSelected>>',lambda e:self.show_wait())
   self.hint(box,'영상이 먼저 나오고\n노래는 이만큼 늦게 시작');return box   # 시작 설정과의 차이를 알려 주는 설명
  line('화질',quality_and_wait)
  self.detail=Fold(form,'세부 설정','BPM · fps · 화면 맞춤 · 화질 보정 · 비트 줌 · 흔들림 등',lambda:(self.tune_fold.set(False),self.show_tune()));self.detail.after=self.show_tune
  self.tune_fold.before=lambda:self.detail.set(False)
  grid=tk.Frame(self.detail.box,bg=P);grid.pack(fill='x')
  for n,(title,k,opts) in enumerate([('기준 BPM','bpm',None),('fps','fps',[24,30,60]),('화면 맞춤','fit',['중앙 크롭','전체 보기']),('비트 줌 (%)','amount',[0,20,35,55,75,100]),('화질 보정','quality',list(quality.MODES))]):
   cell=tk.Frame(grid,bg=P);cell.grid(row=n//3,column=n%3,sticky='w',padx=(0,14),pady=4,columnspan=2 if k=='quality' else 1)
   tk.Label(cell,text=title,font=('맑은 고딕',13),width=8,anchor='w',bg=P,fg=M).pack(side='left')
   if opts:box=ttk.Combobox(cell,textvariable=self.var[k],values=opts,state='readonly',width=12 if k=='quality' else 8 if k=='fit' else 5,font=('맑은 고딕',13));box.pack(side='left')
   else:box=self.bpm_box=self.ent(cell,k);box.config(font=('맑은 고딕',13),disabledbackground=P,disabledforeground=M);box.pack(side='left',ipady=6)
   # Choosing the AI again opens its window again.
   if k=='quality':box.bind('<<ComboboxSelected>>',lambda event:self.upscale() if self.var['quality'].get()==quality.AI else None)
  flags=tk.Frame(self.detail.box,bg=P);flags.pack(fill='x',pady=(4,0))
  for label,k in [('흔들림','shake'),('엔딩 플래시','flash'),('반복 연결','loop')]:
   tk.Checkbutton(flags,text=label,variable=self.var[k],font=('맑은 고딕',13),bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0).pack(side='left',padx=(0,14))
  # 화질 옵션 세 가지. 처음에는 모두 켜져 있습니다 (engine.py의 clean, wide, PACK)
  flags=tk.Frame(self.detail.box,bg=P);flags.pack(fill='x',pady=(4,0))
  for label,k in [('필름 그레인 빼기','nograin'),('원본에서 줌','deepzoom'),('저장 압축 줄이기','lightpack')]:
   tk.Checkbutton(flags,text=label,variable=self.var[k],font=('맑은 고딕',13),bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0).pack(side='left',padx=(0,14))
  self.bpm_auto=tk.StringVar(value='자동');self.asked={}   # asked = 박자를 못 찾은 음악에 사용자가 넣은 BPM
  self.var['mode'].trace_add('write',self.mode);self.mode();self.var['bpm'].trace_add('write',self.lock_bpm)
  self.var['style'].trace_add('write',self.mode)
  for k in ('music','duration','bpm'):self.var[k].trace_add('write',lambda *_:self.hush())
  for k in ('ratio','fit'):self.var[k].trace_add('write',lambda *_:self.relabel())
  for key in ('ratio','fit','resolution'):self.var[key].trace_add('write',lambda *_:self.schedule_image())
  # 4K는 오래 걸리므로 고를 때 알려 줍니다
  self.var['resolution'].trace_add('write',lambda *_:self.info.set('4K는 오래 걸리니 마지막에만 고르세요. 작은 원본은 키워서 넣습니다.') if self.var['resolution'].get()=='2160' else None)
  root.protocol('WM_DELETE_WINDOW',self.close);root.after(120,self.pump)
  if remember:self.session=Projects(self)
 def project_action(self,kind):
  if self.session and not self.r.grab_current():self.session.action(kind)
  return 'break'
 def txt(self,p,t,size=10,color=T,weight='normal'):
    size = max(size, 15)
    return tk.Label(p,text=t,bg=p['bg'],fg=color,font=('맑은 고딕',size,weight),anchor='w')
 def hint(self,p,t):
  """설정 칸 오른쪽에 붙이는 두 줄짜리 작은 설명."""
  tk.Label(p,text=t,font=('맑은 고딕',10),bg=P,fg=M,justify='left',anchor='w',pady=0).pack(side='left',padx=(8,0))
 def btn(self,p,t,f,bright=False):
  return tk.Button(p,text=t,command=f,bg=A if bright else B,fg=BG if bright else T,activebackground='#c6fac4',activeforeground=BG,relief='flat',bd=0,padx=13,pady=6,cursor='hand2')
 def ent(self,p,k):
  return tk.Entry(p,textvariable=self.var[k],bg=B,fg=T,insertbackground=T,bd=0,width=9)
 def apply_style(self,manual=False):
  style=self.var['style'].get()
  bpm,step,amount,shake,flash,_=PRESETS[style]
  for key,value in dict(bpm=bpm,step=f'{step}박',amount=amount,shake=shake,flash=flash).items():
   self.var[key].set(value)
  if manual:
   self.manual_style=True
   self.info.set(f'{style} · {bpm} BPM · {step}박 · 줌 {amount}%')
 def reanalyze(self):
  if self.files and not self.busy and not self.running:
   self.manual_style=False
   self.suggest()
 def upscale(self):
  if self.busy or self.running:self.info.set('현재 작업이 끝나면 AI 업스케일을 다시 골라 주세요.');return
  from quality_ui import Upscale
  self.hush();return Upscale(self)
 def link_save(self):
  if self.busy or self.running:self.info.set('현재 작업이 끝나면 열어 주세요.');return
  from link_ui import LinkSave
  self.hush();return LinkSave(self)
 def convert(self):
  if self.busy or self.running:self.info.set('현재 작업이 끝나면 열어 주세요.');return
  from convert_ui import Convert
  self.hush();return Convert(self)
 def stitch(self):
  """완성한 쇼츠 여러 개를 순서대로 붙이는 창을 엽니다."""
  if self.busy or self.running:self.info.set('현재 작업이 끝나면 열어 주세요.');return
  from stitch_ui import Stitch
  self.hush();return Stitch(self)
 def help(self):
  """AI 목록, 단축키, 폴더 등을 보여 주는 도움말. 이미 열려 있으면 그 창을 앞으로 가져옵니다."""
  if self.help_win and self.help_win.w.winfo_exists():self.help_win.w.lift();self.help_win.w.focus_set();return self.help_win
  from help_ui import Help
  self.help_win=Help(self);return self.help_win
 def posting(self,video=None):
  """틱톡과 유튜브에 올릴 제목, 설명, 태그를 추천하는 창을 엽니다."""
  if self.busy or self.running:self.info.set('현재 작업이 끝나면 열어 주세요.');return
  from posting_ui import Posting
  self.hush();return Posting(self,video)
 def pick_source(self,m):
  """음악 종류 단추. 내 음악은 음원 보관함을, ElevenLabs(AI 노래)는 노래 만들기 창을 함께 엽니다."""
  self.var['mode'].set(m)
  if m==MODES[1]:self.library(self.r)
  elif m==MODES[3]:self.local_song()
 def video_sound(self):
  """영상 소리를 골랐을 때의 안내. 소리를 쓰는 영상(항상 목록의 첫 번째)의 정보와, 지금 선택한 영상이 그 영상인지 알려 줍니다."""
  if not self.files:return '목록의 첫 번째 영상 소리를 씁니다. 왼쪽에서 영상을 먼저 추가하세요.'
  def name(n):
   s=Path(self.files[n]).name;return f'{n+1:02}  '+(s if len(s)<=36 else s[:24]+' … '+s[-9:])
  p=self.files[0]
  if not Path(p).is_file():about='파일을 찾을 수 없습니다'
  else:
   if p not in self.sound_info:   # 파일마다 한 번만 읽습니다
    try:text=sp.run([FF,'-hide_banner','-nostdin','-i',p],stdin=sp.DEVNULL,capture_output=True,creationflags=HIDE,timeout=20).stderr.decode('utf8','replace')
    except (OSError,sp.SubprocessError):text=None
    v=cv.VideoCapture(p);long=v.get(7)/(v.get(5) or 30);v.release()
    self.sound_info[p]=clock(long)+' · '+('소리 확인 불가' if text is None else '소리 있음' if 'Audio:' in text else '소리 없음 (다른 음악을 고르세요)')
   w,h=self.size_of(p);about=f'{w} × {h} · {self.sound_info[p]}'
  i=(self.list.curselection() or (0,))[0]
  text=f'소리를 쓰는 영상 (목록의 첫 번째)  {name(0)}\n{about}'
  if hasattr(self,'detail') and self.detail.opened:return text   # 세부 설정을 펼치면 자리가 좁아 두 줄만 보여 줍니다
  return text+'\n'+('지금 선택한 영상이 이 영상입니다.' if not 0<i<len(self.files) else f'지금 선택한 영상은 {name(i)}\n선택한 영상의 소리를 쓰려면 ↑ 위로를 눌러 맨 위로 옮기세요.')
 def show_source(self):
  """영상 목록이나 선택이 바뀌면 영상 소리 안내도 새로 씁니다."""
  if self.var['mode'].get()==MODES[2]:self.note.config(text=self.video_sound())
 def local_song(self,note=''):
  """노래 만들기 창을 엽니다. 곡 설정, 가사와 목소리, 추가 요청, 만들기와 듣기가 모두 이 창에 있습니다."""
  if self.busy or self.running:self.info.set('현재 작업이 끝나면 열어 주세요.');return
  from local_song_ui import LocalSong
  self.hush();return LocalSong(self,note)
 def pick_first(self,way):
  """One of the two ways to a new song was pressed. Say what will happen and start only after a yes."""
  if self.busy or self.running:mb.showinfo('노래 만들기','현재 작업이 끝나면 다시 눌러 주세요.',parent=self.r);return
  self.first.set(way);s=effective(self.vocals)
  if way==FIELDS['first'][0]:
   if mb.askyesno('로컬로 먼저 듣기 · 무료','이 PC에서 '+('배경음악을' if background(s) else '노래를')+' 만들어 먼저 들어 봅니다.\nElevenLabs에는 아무것도 보내지 않고 요금도 없습니다.\n\n노래 만들기 창을 열까요?',parent=self.r):self.local_song()
   return
  if not vault().exists() and not DB.is_file():mb.showinfo('바로 ElevenLabs','ElevenLabs API 키가 없습니다. 설정 · API 키에서 먼저 저장하세요.',parent=self.r);return
  words=[l.strip() for l in s['lyrics'].splitlines() if l.strip()] if s['enabled'] else []
  what='종류: 배경음악만 (가사 없음) · 넣을 소리 '+sound_name(dict(song=s,style=self.var['style'].get()))+' · 분위기 '+s['mood'] if background(s) else f'가사: {words[0][:40]} … 모두 {len(words)}줄' if words else ''
  self.listen(self.r,f"지금 ElevenLabs에서 바로 만듭니다. 완성되면 재생하고 내 음악으로 선택합니다.\n\n장르: {self.var['style'].get()} · {self.var['bpm'].get()} BPM\n{what}\n\n아니요를 누르면 순서만 바뀌고 아무것도 보내지 않습니다.\n\n")
 def local_first(self):
  """True when a new song has to be heard on this PC before ElevenLabs gets it. Existing backing music never goes that way."""
  s=effective(self.vocals);return self.var['mode'].get()==MODES[3] and s['first']==FIELDS['first'][0] and not (s['enabled'] and s['arrangement']!='새 노래')
 def request(self):
  """Extra request sent to ElevenLabs: the English translation if there is one, else the text as written."""
  return (self.extra_en.get().strip() or self.extra.get().strip())[:400]
 def paid_check(self,o,parent,note=''):
  """Ask before anything is paid. note = what is about to happen; No is then the default answer."""
  s=o['song']
  if s.get('kind')==FIELDS['kind'][0] and not s['enabled']:mb.showinfo('가사가 필요합니다','보컬 있는 노래를 골랐지만 부를 가사가 없습니다.\n노래 만들기에서 가사를 정하거나, 종류를 배경음악만으로 바꾸세요.',parent=parent);return False
  try:conversion=confirm_text(s)
  except ValueError as ex:mb.showerror('음색 설정',str(ex),parent=parent);return False
  if s['enabled'] and s['arrangement']!='새 노래':
   if not Path(s['backing']).is_file():mb.showerror('반주 확인','반주 파일을 다시 선택하세요.',parent=parent);return False
   if s['arrangement']=='기존 반주 + 보컬 파일':
    if not Path(s['stem']).is_file():mb.showerror('보컬 확인','보컬 파일을 다시 선택하세요.',parent=parent);return False
    if conversion:return mb.askyesno('ElevenLabs 음색 변환 · 크레딧 사용',conversion+'\n변환 비용이 발생할 수 있습니다. 계속할까요?',parent=parent)
    return True
  try:payload(o,'','')
  except ValueError as ex:mb.showerror('가사 설정',str(ex),parent=parent);return False
  s=o['song']
  use=(s['voice']+' · '+s['sing']+' · '+s['language']+' · '+s['start']+'\n가사와 음악 설정을 ElevenLabs에 전송합니다.') if s['enabled'] else self.voice_text(o)
  if s['enabled'] and s['arrangement']=='기존 반주 + 새 보컬':
   use+='\n기존 반주 '+Path(s['backing']).name+'은 PC에 유지합니다.\n노래 생성 후 새로 만든 곡을 업로드해 보컬을 분리합니다. 두 요청에 각각 비용이 들 수 있습니다.\n플랜에 따라 분리만 실패할 수 있으며 박자와 음정은 보장되지 않습니다.'
  if o.get('extra'):
   use+='\n추가 요청: '+o['extra']
   if translate.korean(o['extra']):use+='\n(한국어 그대로 보냅니다. 노래 만들기에서 영어로 번역할 수 있습니다.)'
  if conversion:use=conversion
  if o.get('guide'):use+='\n들어 본 노래 파일도 업로드합니다. 업로드에도 노래 생성과 같은 크레딧이 들어 모두 약 2배입니다. 저작권 검사에 걸려도 일부가 차감될 수 있습니다.'
  return mb.askyesno('ElevenLabs 크레딧 사용',note+f"{o['duration']}초 · {use}\n크레딧이 차감될 수 있습니다. 계속할까요?",parent=parent,default=mb.NO if note else mb.YES)
 def keep_voice(self,k,var):
  """Remember the voice and the kind of melody with the other vocal settings of the project."""
  if var.get()!=self.vocals[k]:
   self.vocals[k]=var.get()
   if k=='kind' and not background(self.vocals) and self.vocals['lyrics'].strip():self.vocals['enabled']=True   # the written lyrics are sung again
   self.mode()
 def pick_sound(self):
  """Another kind of sound was pressed: take the first of its names."""
  g=self.sound.get()
  if sounds.group(self.chop.get())==g:return
  if g==sounds.NEW and not sounds.valid(self.vocals['recipe']):self.vocals['recipe']=sounds.mix()
  self.chop.set(sounds.GROUPS[g][0])
 def mix_sound(self):self.vocals['recipe']=sounds.mix(self.vocals['recipe']);self.mode()   # another sound that does not exist
 def show_sound(self):
  g=sounds.group(self.chop.get());self.sound.set(g)
  for part in (self.sound_pick,self.remix):part.pack_forget()
  self.sound_box.pack_forget()
  if g==sounds.NONE:self.enter_box.grid_remove()
  else:self.enter_box.grid()
  def show():self.sound_box.pack(side='left',padx=(0,10),before=self.enter_box.winfo_children()[1])
  if g==sounds.NEW:self.remix.pack(side='left');show()
  elif len(sounds.GROUPS[g])>1:self.sound_pick.config(values=sounds.GROUPS[g]);self.sound_pick.pack(side='left');show()
 def voice_text(self,o):
  """What an ElevenLabs song without written lyrics will be."""
  return self.voice_kind(o)+(f" 반주로 시작해 소리는 {o['song']['enter']}에 나옵니다." if chop_voice(o) and o['song']['enter']!=FIELDS['enter'][0] else '')
 def voice_kind(self,o):
  who=chop_voice(o);long=o['song']['melody']!=FIELDS['melody'][0]
  if who and who not in sounds.PLAIN:return sound_name(o)+(' 소리가 긴 멜로디를 맡는 곡을 요청합니다.' if long else ' 소리를 박자에 맞춰 반복하는 곡을 요청합니다.')
  if long:return f'{who} 목소리의 긴 멜로디와 전개가 있는 곡을 요청합니다.' if who else '악기 멜로디와 전개가 있는 반주를 요청합니다.'
  return f'짧은 {who} 목소리를 반복하는 곡을 요청합니다.' if who else '반주만 생성합니다.'
 def lock_bpm(self,*_):
  """가지고 있는 음악은 박자를 직접 찾으므로 기준 BPM 칸을 잠그고 '자동'으로 보여 줍니다. 새로 만드는 음악에서는 입력할 수 있습니다."""
  own=self.var['mode'].get() in MODES[1:3];self.bpm_box.config(textvariable=self.bpm_auto if own else self.var['bpm'],state='disabled' if own else 'normal')
  now=self.var['bpm'].get()
  if own and not (now.isdecimal() and 70<=int(now)<=200):self.var['bpm'].set(PRESETS[self.var['style'].get()][0])   # 잠긴 칸의 잘못된 값 때문에 막히지 않게 합니다
 def mode(self,*_):
  self.lock_bpm()
  enabled=effective(self.vocals)['enabled'];self.kind.set(self.vocals['kind']);self.mood.set(self.vocals['mood']);self.first.set(self.vocals['first']);self.chop.set(self.vocals['chop']);self.melody.set(self.vocals['melody']);self.enter.set(self.vocals['enter']);self.show_sound()
  self.paid_btn.config(text='ElevenLabs\nAI 노래 · '+('가사 ON' if enabled else '배경음악'))
  self.note.config(text=['로컬에서 직접 작곡합니다. 별도 비용이 없습니다.','음악에서 박자를 찾습니다. 못 찾을 때만 BPM을 물어봅니다.','','작곡 설명만 전송합니다. 생성 시 계정 크레딧이 사용됩니다.'][MODES.index(self.var['mode'].get())])
  self.show_source()   # 영상 소리는 어떤 영상인지 알려 줍니다
  if not enabled and self.var['mode'].get()==MODES[3]:self.note.config(text=self.voice_text(dict(song=self.vocals,style=self.var['style'].get()))+' 생성 시 계정 크레딧이 사용됩니다.')
  if enabled and self.var['mode'].get()==MODES[3]:
   self.note.config(text='보컬 · '+self.vocals['voice']+' / '+self.vocals['language']+' · 유료 생성 시 가사도 전송합니다.')
   if self.vocals['arrangement']=='기존 반주 + 보컬 파일':self.note.config(text='기존 반주와 보컬 파일을 PC에서 합칩니다. API 비용 없음')
   elif self.vocals['arrangement']=='기존 반주 + 새 보컬':self.note.config(text='기존 반주 유지 · 유료 노래 생성 + 보컬 분리')
   if self.vocals.get('voice_id'):self.note.config(text='유료 음색 변환 · '+self.vocals['voice_name']+' / '+self.vocals['arrangement'])
  if self.local_first():self.note.config(text='무료로 만들어 들어 본 뒤, 마음에 들면 ElevenLabs로 넘깁니다.')
  # The line below the choices tells what the new sound is mixed of.
  if self.var['mode'].get()==MODES[3] and background(self.vocals) and self.vocals['chop']==sounds.NEW:self.note.config(text='섞은 소리: '+(self.vocals['recipe'] or sounds.FIRST)+('  ·  무료로 먼저 듣기' if self.local_first() else '  ·  생성 시 크레딧 사용'))
  self.show_tune()

 # ---- free composer controls and listening
 def build_tune(self,parent):
  """Sliders for the free composer. Each genre remembers its own values."""
  fold=self.tune_fold=Fold(parent,'곡 분위기 조절','분위기 · 세기 · 멜로디 · 저음 · 울림');fold.button.pack(pady=(9,0));box=self.tune_box=fold.box
  self.tunes={};self.tune_vars={k:tk.IntVar(value=50) for k,*_ in tuning.LABELS};on=tk.BooleanVar(value=True)
  # Another tune of the same genre is chosen next to the genre itself.
  self.song_no=tk.StringVar();self.tune_btns=[small(self.songs,'◀ 이전',lambda:self.change_song(-1)),small(self.songs,'다음 ▶',lambda:self.change_song(1))]
  self.tune_btns[0].pack(side='left');tk.Label(self.songs,textvariable=self.song_no,font=('맑은 고딕',13,'bold'),width=6,bg=P,fg=T).pack(side='left');self.tune_btns[1].pack(side='left')
  grid=tk.Frame(box,bg=P);grid.pack(fill='x')
  for n,(k,title,left,right) in enumerate(tuning.LABELS):
   c=n%3;cell=tk.Frame(grid,bg=P);cell.grid(row=n//3,column=c,sticky='ew',padx=(0 if c==0 else 14,0));grid.columnconfigure(c,weight=1,uniform='tune')
   tk.Label(cell,text=title,font=('맑은 고딕',12,'bold'),bg=P,fg=T).grid(row=0,column=0,padx=(0,6))
   tk.Label(cell,text=left,font=('맑은 고딕',10),bg=P,fg=M).grid(row=0,column=1)
   cell.columnconfigure(2,weight=1);Slider(cell,self.tune_vars[k],on,lambda first:None,self.keep_tune,P).grid(row=0,column=2,sticky='ew',padx=4)
   tk.Label(cell,text=right,font=('맑은 고딕',10),bg=P,fg=M).grid(row=0,column=3)
  reset=small(grid,'기본값',self.reset_tune,size=12,pady=2);reset.grid(row=1,column=2,sticky='e');self.tune_btns.append(reset)
 def tune(self):return tuning.clean(self.tunes.get(self.var['style'].get()))
 def show_tune(self):
  """Refresh the controls after the genre, music source or project changes."""
  if not hasattr(self,'song_no'):return
  self.hush();mode=MODES.index(self.var['mode'].get());style=self.var['style'].get();t=self.tune()
  for k,v in self.tune_vars.items():v.set(t[k])
  self.song_no.set(f"곡 {t['song']}")
  # The free composer shows its controls. The other sources show one line of help.
  for part in (self.songs,self.file_row,self.begin_row,self.note,self.tune_part,self.kind_row,self.first_row,self.chop_row):part.pack_forget()
  if mode==0:self.songs.pack(side='left');self.tune_part.pack(fill='x')
  elif mode==1:self.file_row.pack(fill='x',pady=(9,0))
  s=effective(self.vocals);alone=background(s)
  if mode==3:
   self.kind_row.pack(fill='x',pady=(9,0));self.mood_box.pack_forget();self.mix_btn.pack_forget()
   if alone:self.mood_box.pack(side='left')
   if s['enabled'] and s['arrangement']!='새 노래':self.mix_btn.pack(side='left',padx=10)
  if mode==3 and not (s['enabled'] and s['arrangement']!='새 노래'):
   self.first_row.pack(fill='x',pady=(9,0))
  # Background music may hold a wordless voice, made on this PC or by ElevenLabs.
  # Opened detail settings need the space of these rows.
  tight=hasattr(self,'detail') and self.detail.opened
  if mode==3 and tight:self.first_row.pack_forget()
  self.show_source()
  if mode==1 and not tight:self.begin_row.pack(fill='x',pady=(6,0));self.show_begin()
  if mode==3 and alone and not tight:self.chop_row.pack(fill='x',pady=(9,0))
  if mode:self.note.pack(fill='x',pady=(9,0))
  # Paid music is never started from this button.
  self.hear.config(state='disabled' if mode==3 else 'normal')
 def keep_tune(self,**new):
  """Save the sliders for this genre and play the result."""
  style=self.var['style'].get();t=tuning.clean({**self.tune(),**{k:v.get() for k,v in self.tune_vars.items()},**new})
  if t==self.tune():return
  if t==tuning.DEFAULT:self.tunes.pop(style,None)
  else:self.tunes[style]=t
  self.show_tune();self.audition()
  if self.timeline:self.status.config(text="만들어 둔 타임라인에는 '다시 자동 배치'를 눌러야 새 곡이 들어갑니다.")
 def change_song(self,step):self.keep_tune(song=max(1,min(999,self.tune()['song']+step)))
 def reset_tune(self):
  for v in self.tune_vars.values():v.set(50)
  self.keep_tune(song=1)
 def hush(self):
  """Stop listening, also to a source video. Safe to call at any time."""
  self.clip.stop()
  if self.playing is None:return
  self.playing.set();self.playing=None;self.hear.config(text='▶ 듣기')
  if self.play_job:self.r.after_cancel(self.play_job);self.play_job=None
  if self.play_dir:soundmeter.stop();self.play_dir.cleanup();self.play_dir=None
 def begin(self):return float(self.var['begin'].get() or 0)
 def show_begin(self):
  v=self.begin();self.begin_text.set(f'시작  {clock(v)}.{round(v*10)%10}부터' if v else '시작  처음부터')
 def show_wait(self):
  """노래 지연을 고르면 무엇이 달라지는지 알려 줍니다."""
  v=self.var['wait'].get();text='노래가 처음부터 나옵니다.' if not WAITS.get(v) else f'영상이 먼저 나오고 {v} 뒤에 노래가 시작됩니다.'
  if self.moved():text+=' 만들어 둔 편집에는 다시 자동 배치해야 반영됩니다.'
  self.status.config(text=text)
 def begin_here(self):
  """지금 들리는 자리를 음악의 시작 위치로 정합니다."""
  at=soundmeter.spot() if self.play_dir and self.seeker.span else None
  if at:self.set_begin(at[0])
  else:self.info.set('▶ 듣기를 누르고 원하는 곳에서 여기부터 쓰기를 누르세요.')
 def set_begin(self,v,hear=False):
  """시작 위치를 v초로 바꿉니다. hear = 듣는 중이면 그 자리부터 다시 들려줍니다."""
  at=soundmeter.spot() if self.play_dir and self.seeker.span else None;v=round(max(0,min(v,LONGEST-1,at[1]-1 if at else LONGEST)),1)
  self.var['begin'].set(f'{v:g}');text='음악을 '+(f'{clock(v)}.{round(v*10)%10}부터' if v else '처음부터')+' 씁니다.'
  try:d=int(self.var['duration'].get())
  except ValueError:d=0
  if at:
   self.seeker.span=v,v+d
   if at[1]-v<d:text+=' 남은 음악이 영상보다 짧아 이 위치부터 반복됩니다.'
   if hear:
    try:soundmeter.seek(v);self.play_left(at[1]-v)
    except Exception:self.hush()
  if self.timeline:text+=' 만들어 둔 편집에는 다시 자동 배치해야 반영됩니다.'
  self.info.set(text)
 def play_left(self,left):
  """재생 위치를 옮긴 뒤, 남은 시간(초)에 맞춰 끝나게 합니다."""
  if self.play_job:self.r.after_cancel(self.play_job)
  self.play_job=self.r.after(round(left*1000)+200,self.hush)
 def show_spot(self):
  """메인 화면의 두 재생 위치 막대(음악, 원본 영상)를 지금 자리로 옮깁니다. 팝업창에서 트는 소리는 그 창의 막대가 보여 줍니다."""
  at=soundmeter.spot() if self.play_dir else None
  if at or self.seeker.at:self.seeker.show(at)
  if not at and self.heard.get():self.heard.set('')
  at=self.clip.where()
  if at or self.clip_seek.at:self.clip_seek.show(at)
  self.clip_btns.mark('pause' if self.clip.held is not None else 'play' if self.clip.path else None)
 def say_clip(self,at,whole):
  if not self.running:self.status.config(text=f"{'재생 중' if self.clip.held is None else '일시정지'}  {clock(at)} / {clock(whole)}")
 def play_clip(self):
  """재생 단추. 일시정지한 자리가 있으면 이어서, 없으면 고른 영상을 처음부터 봅니다."""
  if self.clip.held is not None:self.clip.resume();return
  if self.clip.path:return
  i=self.list.curselection() or self.list.get_children()[:1]
  if not i or int(i[0])>=len(self.files):self.status.config(text='영상을 먼저 추가하세요.');return
  self.start_clip(int(i[0]))
 def pause_clip(self):
  """일시정지 단추. 한 번 더 누르면 이어서 봅니다."""
  if self.clip.held is not None:self.clip.resume()
  else:self.clip.pause()
 def show_eq(self):on=equalizer.active(self.eq);self.eq_state.config(text='EQ\n'+('ON' if on else 'OFF'),fg=A if on else M)
 def set_eq(self,eq):self.eq=eq;self.eq_label.set(equalizer.label(eq))
 def equalize(self):
  """Open the equalizer. Its listening button plays the same music as the one here."""
  from eq_ui import Equalizer
  self.hush()
  def source():
   volume=self.vol.get()/100
   if self.var['mode'].get()!=MODES[3]:
    got=self.tune_source();return got if isinstance(got,str) else (got[0],lambda x,eq:equalizer.apply(x,eq)*volume,0)
   # ElevenLabs music costs money, so only what is already on the timeline can be played.
   if not self.timeline:return '타임라인을 만든 뒤 들을 수 있습니다.'
   try:o=self.job()
   except ValueError:return '길이와 BPM은 정수로 입력하세요.'
   tl=copy.deepcopy(self.timeline);return lambda:load_audio(tl),lambda x,eq:finish_audio(dict(o,eq=eq),tl,x),0
  return Equalizer(self.r,self,source,self.set_eq)
 def tune_source(self):
  """(function that makes the chosen free music, its seconds), or a message. Nothing here is paid."""
  mode=MODES.index(self.var['mode'].get())
  try:
   d=int(self.var['duration'].get());b=int(self.var['bpm'].get())
   if not(SHORTEST<=d<=LONGEST and 70<=b<=200):raise ValueError()
  except ValueError:return f'길이 {SHORTEST}~{LONGEST}초와 BPM 70~200을 확인하세요.'
  path=self.var['music'].get() if mode==1 else self.files[0] if mode==2 and self.files else ''
  if mode and not Path(path).is_file():return '음악 파일을 먼저 선택하세요.' if mode==1 else '영상을 먼저 추가하세요.'
  style=self.var['style'].get();tune=self.tune();loop=self.var['loop'].get()
  at=self.begin() if mode==1 else 0
  return lambda:compose(d,b,style,tune)[0] if mode==0 else fit_audio(decode(path,d,at),RATE*d,loop),d
 def audition(self):
  """Play the free tune, the chosen file or the first video's sound, with the equalizer."""
  if self.playing is not None:self.hush();return
  self.clip.stop()
  if self.var['mode'].get()==MODES[3] or self.running:return
  got=self.tune_source()
  if isinstance(got,str):self.info.set(got);return
  load,d=got;at=0;self.seeker.span=None
  if self.var['mode'].get()==MODES[1]:   # 내 음악은 시작 위치를 고를 수 있게 곡 전체를 시작 위치부터 들려줍니다
   path=self.var['music'].get();load=lambda:decode(path,LONGEST);at=self.begin();self.seeker.span=at,at+d
  stop=self.playing=threading.Event();q=queue.Queue();volume=self.vol.get()/100;eq=copy.deepcopy(self.eq)
  self.hear.config(text='준비 중')
  def work():
   try:q.put(equalizer.apply(load(),eq)*volume)
   except Exception as ex:q.put(str(ex)[:120] or type(ex).__name__)
  def poll():
   self.play_job=None
   if stop.is_set():return
   if q.empty():self.play_job=self.r.after(50,poll);return
   x=q.get()
   if isinstance(x,str):self.hush();self.info.set(x);return
   if at>=len(x)/RATE:self.hush();self.info.set('시작 위치가 곡보다 뒤에 있습니다. 처음부터를 눌러 주세요.');return
   try:
    self.play_dir=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
    f=Path(self.play_dir.name)/'music.wav';soundmeter.play(f,x,at)
   except Exception:self.hush();self.info.set('오디오 출력 장치 확인');return
   self.hear.config(text='■ 정지');self.play_left(len(x)/RATE-at)
  threading.Thread(target=work,daemon=True).start();poll()
 def genre_choices(self,picks,why):
  w=tk.Toplevel(self.r);w.title('영상 분석 · 추천 장르');w.transient(self.r);w.configure(bg=P,padx=18,pady=16)
  self.txt(w,why,12,A,'bold').pack(pady=6)
  def choose(style):
   self.var['style'].set(style);self.apply_style(True);w.destroy()
  for num,style in enumerate(picks,1):
   bpm,step,amount=PRESETS[style][:3]
   tk.Button(w,text=f'{num}   {style}   ·   {bpm} BPM   ·   {step}박   ·   줌 {amount}%',command=lambda v=style:choose(v),font=('맑은 고딕',14),bg=B,fg=T,relief='flat',padx=12,pady=8).pack(fill='x',pady=4)
  self.txt(w,'선택하면 장르와 편집 설정이 바뀝니다. 닫으면 기존 설정을 유지합니다.',10,M).pack()
  center(w,self.r);w.grab_set()
 def suggest(self,show_choices=False):
  if show_choices and not self.files:mb.showinfo('장르 추천','영상을 추가하세요.',parent=self.r);return
  if show_choices and (self.busy or self.running):self.status.config(text='현재 작업 완료 후 다시 선택하세요.');return
  if not self.files or self.busy or self.running:return
  self.busy=True;self.info.set('영상 분석 중…')
  files=self.files.copy();count=self.samples.get()
  def worker():
   try:self.q.put(('suggest',(files,(*recommend(files,count,ranked=True),show_choices))))
   except Exception:self.q.put(('suggest',(files,None)))
  threading.Thread(target=worker,daemon=True).start()
 def library(self,parent):
  if self.busy or self.running:mb.showinfo('음원 보관함','현재 작업이 끝난 후 열어 주세요.',parent=parent);return
  self.hush();return Library(self,parent)
 def options(self):
  w=tk.Toplevel(self.r);w.title('BeatCut   /   음악과 API 설정');w.configure(bg=P,padx=22,pady=15);w.transient(self.r)
  def title(s):self.txt(w,s,11,A,'bold').pack(anchor='w',pady=(8,4))
  def row():
   bar=tk.Frame(w,bg=P);bar.pack(fill='x',pady=4);return bar
  def button(p,t,f):self.btn(p,t,f).pack(side='left',padx=(0,6))
  def check(p,t,v):tk.Checkbutton(p,text=t,variable=v,bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=T).pack(side='left')
  title('01   로컬 영상 분석')
  # Two separate settings, each with a line that tells what it does. Pictures never leave this PC here.
  a=row();check(a,'영상을 넣으면 음악 장르 자동 추천',self.auto);button(a,'다시 분석',self.reanalyze)
  self.txt(w,'영상의 밝기, 움직임, 자동차 여부를 보고 어울리는 장르로 바꿉니다. 직접 고른 장르는 그대로 둡니다.',9,M).pack(anchor='w')
  a=row();self.txt(a,'살펴볼 장면 수',10,M).pack(side='left')
  ttk.Combobox(a,textvariable=self.samples,values=[6,12,24],width=4,state='readonly').pack(side='left',padx=6)
  self.txt(a,'영상 전체에서 고르게 뽑는 합계입니다 (영상마다 최소 2장). 보통은 12면 됩니다.',9,M).pack(side='left')
  tk.Label(w,textvariable=self.info,bg=P,fg=T).pack(anchor='w')
  title('02   음악 공통 설정')   # songs are made and heard in the main window
  self.txt(w,'음악을 만든 뒤 이 PC에서 적용합니다. 음악 끊기는 완성 영상의 끝에만 들어갑니다. 추가 요청은 노래 만들기 창에 있습니다.',9,M).pack(anchor='w')
  a=row();self.txt(a,'음량 (%)',10,M).pack(side='left')
  ttk.Combobox(a,textvariable=self.vol,values=[25,50,75,90,100],width=5,state='readonly').pack(side='left',padx=6)
  check(a,'마지막 비트 뒤 음악 끊기',self.end);button(a,'음원 보관함',lambda:self.library(w))   # one row less, so the window keeps its height
  self.txt(w,'생성곡은 MP3, 기존 반주와 보컬을 합친 결과는 WAV로 저장합니다.',9,M).pack(anchor='w',pady=4)
  title('03   API 키')
  self.txt(w,'ElevenLabs는 음악, OpenAI와 Claude는 AI 자동 완성의 구상에 씁니다. 이 PC에 암호화해 저장합니다.',9,M).pack(anchor='w')
  # One line for each service. The key itself is never shown, only its last four letters.
  def service(label,name):
   a=row();tk.Label(a,text=label,bg=P,fg=T,width=11,anchor='w').pack(side='left');val=tk.StringVar();msg=tk.StringVar(value='확인 중…')
   tk.Entry(a,textvariable=val,show='●',bg=BG,fg=T,insertbackground=T,width=24,bd=0).pack(side='left',ipady=6,padx=(0,6))
   def refresh():
    if name!='eleven' and not vault(name).exists():msg.set('미등록');return
    try:msg.set(('' if vault(name).exists() else 'yt_automation ')+'••••'+getkey(name)[-4:]+' 등록됨')
    except Exception:msg.set('미등록 또는 읽기 실패')
   def save():
    try:setkey(val.get().strip(),name);refresh()
    except Exception:msg.set('저장 실패 · 키를 확인하세요.')
    finally:val.set('')
   def reset():
    ask='BeatCut 전용 키를 지우고 기존 연동으로 돌아갈까요?' if name=='eleven' else f'{label} 키를 이 PC에서 지울까요?'
    if vault(name).exists() and mb.askyesno('키 삭제',ask,parent=w):vault(name).unlink();refresh()
   button(a,'저장',save);button(a,'삭제',reset);tk.Label(a,textvariable=msg,bg=P,fg=M).pack(side='left');w.after(100,refresh)
  for label,name in (('ElevenLabs','eleven'),('OpenAI','openai'),('Claude','claude')):service(label,name)
  self.btn(w,'닫기',w.destroy).place(relx=1,y=0,anchor='ne')   # in the corner, so the window stays low enough for the screen
  center(w,self.r);w.grab_set();w.after(200,lambda:w.winfo_exists() and place(w,self.r))   # 키 상태 글자가 들어와 넓어진 뒤 다시 가운데로
 def listen(self,w,note=''):
  if self.busy or self.running:return
  o={k:v.get() for k,v in self.var.items()};mode=MODES.index(o['mode'])
  try:
   d=int(o['duration']);b=int(o['bpm']);assert SHORTEST<=d<=LONGEST and 70<=b<=200
  except Exception:mb.showerror('설정',f'길이 {SHORTEST}~{LONGEST}초와 BPM 70~200을 확인하세요.',parent=w);return
  o.update(song=effective(self.vocals),duration=d,extra=self.request())
  if self.local_first():self.local_song('노래를 만들어 들어 본 뒤 쓸 노래를 고르세요.');return   # nothing is paid before listening
  if mode==3 and not self.paid_check(o,w,note):return
  if mode==3:self.status.config(text='ElevenLabs에서 노래를 만드는 중… (1~3분)')
  o.update(bpm=b,duration=d);files=self.files.copy()
  self.hush();tune=self.tune();eq=copy.deepcopy(self.eq);self.busy=True;self.info.set('음원 준비 중…')
  def worker():
   try:
    out=Path(o['out']).resolve();out.mkdir(parents=True,exist_ok=True)
    path=None
    if mode==0:x=compose(d,b,o['style'],tune)[0]
    else:
     if mode==3:
      MUSIC.mkdir(parents=True,exist_ok=True);path=soundtrack(MUSIC/('Music_'+uuid.uuid4().hex[:10]+'.mp3'),o)
     x=decode(path or (o['music'] if mode==1 else files[0]),d,begin(o))
    self.q.put(('listen',(equalizer.apply(x,eq),path)))
   except Exception as e:self.q.put(('listen_error',str(e)[:300]))
  threading.Thread(target=worker,daemon=True).start()

 def summary(self,*_):
  try:
   v=self.var;d=int(v['duration'].get());b=int(v['bpm'].get());f=int(v['fps'].get())
   if not (SHORTEST<=d<=LONGEST and 70<=b<=200):raise ValueError()
   s=v['step'].get();step=int(s[0]) if s[0].isdigit() else 0
   n=estimate(d,b,step,f,v['mode'].get()==MODES[0])
   first,last=self.pins
   pool=len(self.files)-len(set(self.pins)-{None}) if self.exclusive else len(self.files)
   pool=pool or len(self.files)
   mid=max(0,n-sum(i is not None for i in self.pins))
   capacity=min(n,len(self.files),min(mid,pool)+len(set(self.pins)-{None}))
   self.order_label.set(f'{self.order}  ·  예상 {n}컷  ·  최대 {capacity}개 영상')
  except (ValueError,IndexError):self.order_label.set('길이와 BPM을 확인하세요.')
 def sequencing(self):
  if self.running:return
  w=tk.Toplevel(self.r);w.title('장면 배치와 영상별 비중');w.configure(bg=BG,padx=18,pady=14);w.transient(self.r)
  font=('맑은 고딕',13)
  def row():
   p=tk.Frame(w,bg=BG);p.pack(fill='x',pady=5);return p
  def label(p,t):tk.Label(p,text=t,font=font,bg=BG,fg=T).pack(side='left',padx=4)
  def btn(p,t,fn):tk.Button(p,text=t,font=font,command=fn,bg=B,fg=T,relief='flat',padx=10).pack(side='left',padx=4)
  def combo(p,v,values,width):
   ttk.Combobox(p,textvariable=v,values=values,state='readonly',font=font,width=width).pack(side='left',padx=6)
  mode=tk.StringVar(value=self.order);avoid=tk.BooleanVar(value=self.avoid);exclusive=tk.BooleanVar(value=self.exclusive);cars=tk.BooleanVar(value=self.find_cars)
  p=row();label(p,'배치 방식');combo(p,mode,MODES_ORDER,10)
  for text,v in [('자동차 장면 먼저',cars),('연속 중복 방지',avoid),('고정 영상은 양 끝에서만',exclusive)]:
   tk.Checkbutton(p,text=text,variable=v,font=font,bg=BG,fg=T,selectcolor=P,activebackground=BG,activeforeground=T).pack(side='left')
  names=['고정 안 함']+[f'{i+1:02}   '+Path(path).name for i,path in enumerate(self.files)]
  pins=[tk.StringVar(value=names[i+1] if i is not None else names[0]) for i in self.pins]
  for title,v in zip(['첫 장면','끝 장면'],pins):
   p=row();label(p,title);combo(p,v,names,48)
  def preset():
   if not self.files:mb.showinfo('영상 선택','먼저 영상을 추가하세요.',parent=w);return
   mode.set('AI 자동');avoid.set(True);exclusive.set(True);pins[0].set(names[1]);pins[1].set(names[-1])
  p=row();btn(p,'목록 처음·끝 고정 + AI 중간 편집',preset)
  def reset():
   for v in pins:v.set(names[0])
  btn(p,'고정 해제',reset)
  label(row(),'중간에 사용할 다른 영상이 없으면 고정 영상도 재사용합니다.')
  label(row(),'끝을 고정하면 화면 반복 전환은 생략합니다. 음원 반복은 유지됩니다.')
  weights=self.weights.copy();p=row();p.pack_configure(fill='both',expand=True)   # 창을 늘리면 이 목록이 함께 커집니다
  box=tk.Listbox(p,bg=P,fg=T,font=font,width=60,height=6,selectbackground='#315953',selectforeground=T,exportselection=False,selectmode='extended',activestyle='none')   # Ctrl, Shift, 끌기로 여러 개 선택
  sb=ttk.Scrollbar(p,command=box.yview);box.configure(yscrollcommand=sb.set);box.pack(side='left',fill='both',expand=True);sb.pack(side='left',fill='y')
  picked=tk.StringVar();state=dict(rows=set(),job=None)   # rows: 직전에 선택된 줄, job: 예약한 미리보기
  def fill(rows):
   # 비중이 바뀌면 목록을 다시 채웁니다. 선택한 줄과 스크롤 위치는 그대로 둡니다
   top=box.yview()[0];box.delete(0,'end')
   for n,weight in enumerate(weights):box.insert('end',f' {weight:g}×    '+names[n+1])
   for i in rows:box.selection_set(i)
   box.yview_moveto(top);count()
  def count():
   state['rows']=set(box.curselection());picked.set(f"{len(state['rows'])}개 선택")
  def look(i):
   # 메인 화면의 목록에서 같은 영상을 고르면 메인 미리보기에 장면이 나옵니다 (picked)
   state['job']=None
   if i<len(self.files):self.list.selection_set(str(i));self.list.see(str(i))
  def choose(event=None):
   # 방금 고른 영상을 보여 줍니다. 여러 개를 끌어서 고를 때는 마지막 영상만 읽도록 잠깐 기다립니다
   old=state['rows'];count();now=state['rows'];new=now-old or (now if len(now)==1 else set())
   if not new:return
   if state['job']:self.r.after_cancel(state['job'])
   anchor=box.index('anchor');i=max(new,key=lambda n:abs(n-anchor));state['job']=self.r.after(60,lambda:look(i))
  def play(event):
   # 두 번 누르면 메인 미리보기에서 재생하고, 다시 두 번 누르면 멈춥니다
   if event.state&5:return   # Shift나 Ctrl을 누른 채면 선택만 바꿉니다
   i=box.nearest(event.y)
   if not 0<=i<len(self.files):return
   if self.clip.path==self.files[i]:self.clip.stop()
   else:self.start_clip(i)
  def every(event=None):box.selection_set(0,'end');count();return 'break'
  box.bind('<<ListboxSelect>>',choose);box.bind('<Double-Button-1>',play);box.bind('<Triple-Button-1>',lambda e:'break');box.bind('<Control-a>',every)
  start=(self.list.curselection() or (0,))[0];fill([start] if weights else []);box.see(start);box.selection_anchor(start);box.activate(start)
  def change(value):
   # 선택한 영상 모두에 같은 비중을 넣습니다
   for i in box.curselection():weights[i]=value
   fill(box.curselection())
  label(row(),'누르면 메인 화면에 장면 표시 · 두 번 누르면 재생 · Ctrl, Shift, 끌기로 여러 개 선택')
  p=row();label(p,'사용 비중')
  for value in [.5,1,2,3,4]:btn(p,f'{value:g}×',lambda v=value:change(v))
  btn(p,'전체 선택',every);tk.Label(p,textvariable=picked,font=font,bg=BG,fg=A).pack(side='left',padx=4)
  label(row(),'비중은 중간 컷의 상대 빈도입니다. 중복 방지가 우선합니다.')
  def save():
   indices=[names.index(v.get())-1 for v in pins]
   self.pins=[i if i>=0 else None for i in indices]
   self.weights=weights;self.order=mode.get();self.avoid=avoid.get();self.exclusive=exclusive.get();self.find_cars=cars.get()
   w.destroy();self.summary()
   if self.files:self.refresh((self.list.curselection() or [0])[0])
  p=row();btn(p,'적용',save);btn(p,'취소',w.destroy)
  # 목록 6줄일 때가 창의 최소 크기입니다. 처음에는 화면에 들어가는 만큼 최대 14줄까지 보여 줍니다 (90 = 제목 줄과 여백)
  w.withdraw();w.update_idletasks();H=screen_area(self.r)[3]
  wide,high=w.winfo_reqwidth(),w.winfo_reqheight();w.minsize(wide,high);line=max(1,box.winfo_reqheight()//6)
  # box의 높이 설정은 6줄로 두고 창만 키웁니다. 그래야 창을 줄여도 아래 단추가 잘리지 않습니다
  place(w,self.r,(wide,high+line*max(0,min(8,(H-90-high)//line))));w.deiconify();w.grab_set();box.focus_set()   # 화면 한가운데에 엽니다
 def order_config(self):
  return dict(fx=self.fx,fx_rows=self.fx_rows.copy(),zones=self.zones.copy(),order=self.order,avoid=self.avoid,exclusive=self.exclusive,cars=self.find_cars,opening=self.pins[0],closing=self.pins[1],weights=self.weights.copy())
 def add(self):
  p=fd.askopenfilenames(parent=self.r,title='영상 추가',filetypes=[('영상','*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),('전체','*.*')])
  self.add_files(p)
 def add_files(self,p):
  if p and self.session:
   try:
    if not self.session.file:raise ValueError('프로젝트를 먼저 선택하세요.')
    self.status.config(text='영상 파일을 프로젝트에 복사 중…');self.r.update_idletasks()
    p=[asset(self.session.file.parent,x) for x in p]
   except Exception as ex:mb.showerror('영상 가져오기',str(ex),parent=self.r);return
  if p:self.files.extend(p);self.refresh(len(self.files)-len(p))
  if p and self.auto.get():self.suggest()
 def refresh(self,i):
  self.clip.stop();self.sorter.clear()   # 정렬한 뒤에 순서나 목록이 바뀌면 표시를 지웁니다
  self.zones.extend([] for _ in range(len(self.files)-len(self.zones)))
  self.fx_rows.extend([None]*(len(self.files)-len(self.fx_rows)))
  self.weights.extend([1.]*(len(self.files)-len(self.weights)));self.summary()
  self.relabel(i)
  if self.files:
   self.preview()
  else:self.frame_image=self.shown=None;self.thumb.config(image='',text='영상을 추가해 주세요.')
 def relabel(self,i=None):
  if i is None:i=(self.list.curselection() or (0,))[0]
  o=self.var;w,h=SIZES[o['ratio'].get()];part=shares(self.weights,self.pins,self.exclusive);rows=[]
  for n,p in enumerate(self.files):
   mark=''
   if not Path(p).is_file():mark+='[누락] '
   if self.zones[n]:mark+=f'[포인트 {len(self.zones[n])}] '
   c=self.fx_rows[n] or self.fx
   if c.get('car'):mark+='[AI] '
   if self.fx_rows[n] is not None or c['names'] or c['mute']:mark+=('[개별 ' if self.fx_rows[n] else '[전체 ')+str(len(c['names']))+'] '
   pin='첫 장면' if n==self.pins[0] else '끝 장면' if n==self.pins[1] else ''
   share=f'{self.weights[n]:g}×  ·  {part[n]*100:.0f}%' if part[n] is not None else pin
   rows.append((f'{n+1:02}  '+mark+Path(p).name+(f'  ({pin})' if pin and part[n] is not None else ''),shape(self.size_of(p),w/h,o['fit'].get()=='중앙 크롭'),share))
  self.list.fill(rows,i);self.show_weight();self.show_source()
 def size_of(self,p):
  """Width and height of a video. Each file is opened only once."""
  if p not in self.sizes:
   v=cv.VideoCapture(p);size=int(v.get(3)),int(v.get(4));v.release()
   if not size[0]:return size   # a missing file may come back later
   self.sizes[p]=size
  return self.sizes[p]
 def show_weight(self):
  i=self.list.curselection();self.weight_label.set(f'{self.weights[i[0]]:g}×' if i and i[0]<len(self.weights) else '–')
 def change_weight(self,step):
  """Use the chosen video more or less often than the others."""
  if self.running or not self.list.curselection():return
  i=self.list.curselection()[0];now=min(range(len(WEIGHTS)),key=lambda k:abs(WEIGHTS[k]-self.weights[i]))
  self.weights[i]=float(WEIGHTS[max(0,min(len(WEIGHTS)-1,now+step))]);self.relabel(i)
  if self.timeline:self.status.config(text="만들어 둔 타임라인에는 '다시 자동 배치'를 눌러야 새 비중이 들어갑니다.")
 def picked(self,event=None):
  """The user chose another row. Nothing to draw when it is the video already shown."""
  self.show_weight();self.show_source();i=self.list.curselection()
  if i and i[0]<len(self.files) and self.files[i[0]]!=self.shown:self.preview()
 def toggle_clip(self,event):
  row=self.list.identify_row(event.y)
  if not row or int(row)>=len(self.files):return
  if self.clip.path==self.files[int(row)]:self.clip.stop();return 'break'
  self.start_clip(int(row));return 'break'
 def start_clip(self,row):
  """목록의 row번째 원본 영상을 처음부터 틉니다."""
  p=self.files[row]
  if not Path(p).is_file():self.status.config(text='원본 파일을 찾을 수 없습니다.');return
  # Show the video first, so that the late selection event finds nothing to change and does not stop it.
  if p!=self.shown:self.list.selection_set(str(row));self.preview()
  self.hush();self.clip.play(p,self.thumb.winfo_width(),self.thumb.winfo_height())
  if self.clip.path and not self.running:self.status.config(text='재생 중')
 def show_frame(self,img):
  h,w=img.shape[:2];self.pic=tk.PhotoImage(data=b'P6 %d %d 255\n'%(w,h)+cv.cvtColor(img,cv.COLOR_BGR2RGB).tobytes());self.thumb.config(image=self.pic,text='')
 def clip_ended(self,message):
  """Back to the first frame."""
  if self.frame_image is not None:self.schedule_image()
  if not self.running:self.status.config(text=message or '재생을 멈췄습니다.')
 def layout_split(self,event=None):
  free=max(2,self.split_area.winfo_height()-22)
  limit=min(80,free//2)
  top=max(limit,min(free-limit,round(free*self.split_ratio)))
  # 영상, 재생 단추와 위치 막대, 나누는 줄, 목록 순서
  y=max(1,top-32);self.thumb.place(x=0,y=0,relwidth=1,height=y);self.clip_btns.place(x=0,y=y+2);self.clip_seek.place(x=98,y=y+5,relwidth=1,width=-98,height=22)
  self.divider.place(x=0,y=top,relwidth=1,height=22)
  self.list.place(x=0,y=top+22,relwidth=1,height=free-top)
 def drag_split(self,e):
  free=max(2,self.split_area.winfo_height()-22)
  bound=min(80,free//2)/free
  self.split_ratio=max(bound,min(1-bound,(e.y_root-self.split_area.winfo_rooty()-getattr(self,'grip_y',11))/free))
  self.layout_split()
 def reset_split(self,e):
  self.split_ratio=.58;self.layout_split()
 def schedule_image(self,event=None):
  if self.redraw is not None:self.r.after_cancel(self.redraw)
  self.redraw=self.r.after(25,self.draw_image)
 def draw_image(self):
  self.redraw=None
  f=self.frame_image
  if f is None or self.clip.path:return
  h,w=f.shape[:2];r=min(self.thumb.winfo_width()/w,self.thumb.winfo_height()/h)
  img=cv.resize(f,(max(1,round(w*r)),max(1,round(h*r))),interpolation=cv.INTER_AREA if r<1 else cv.INTER_LINEAR)
  if self.mark['enabled']:
   try:
    w,h=dims(self.var['ratio'].get(),int(self.var['resolution'].get()))
    r=min(self.thumb.winfo_width()/w,self.thumb.winfo_height()/h)
    w,h=max(2,round(w*r)),max(2,round(h*r))
    img=fit(f,w,h,self.var['fit'].get())
    img=Mark(self.mark,w,h).apply(img.copy(),0)
   except (OSError,ValueError):self.info.set('워터마크 파일을 확인하세요.')
  self.pic=tk.PhotoImage(data=base64.b64encode(cv.imencode('.png',img)[1]).decode())
  self.thumb.config(image=self.pic,text='')
 def preview(self,*_):
  if not self.list.curselection():return
  self.clip.stop();p=self.shown=self.files[self.list.curselection()[0]];v=cv.VideoCapture(p);ok,f=v.read();v.release()
  if not ok:self.frame_image=None;self.thumb.config(image='',text='열 수 없는 영상입니다.');return
  self.frame_image=f;h,w=f.shape[:2];self.schedule_image()
  if not self.running:self.status.config(text=f'{len(self.files)}개 영상 · 선택한 원본 {w} × {h}')
 def move(self,d):
  if not self.list.curselection():return
  i=self.list.curselection()[0];j=i+d
  if 0<=j<len(self.files):
   self.pins=[j if n==i else i if n==j else n for n in self.pins]
   self.zones[i],self.zones[j]=self.zones[j],self.zones[i]
   self.fx_rows[i],self.fx_rows[j]=self.fx_rows[j],self.fx_rows[i]
   self.weights[i],self.weights[j]=self.weights[j],self.weights[i]
   self.files[j],self.files[i]=self.files[i],self.files[j];self.refresh(j)
 def sort_files(self,rows):
  """목록을 새 순서로 바꿉니다. 위로·아래로 옮길 때처럼 영상별 설정과 첫·끝 장면 고정도 함께 따라갑니다."""
  rows=[int(n) for n in rows]
  if len(rows)!=len(self.files) or not rows:return False
  now=(self.list.curselection() or (0,))[0];self.pins=[None if n is None else rows.index(n) for n in self.pins]
  for name in ('zones','fx_rows','weights','files'):old=getattr(self,name);setattr(self,name,[old[n] for n in rows])
  self.refresh(rows.index(now));return True
 def remove(self):
  if self.list.curselection():
   i=self.list.curselection()[0]
   self.pins=[None if n is None or n==i else n-int(n>i) for n in self.pins]
   self.zones.pop(i);self.fx_rows.pop(i);self.weights.pop(i);self.files.pop(i);self.refresh(min(i,len(self.files)-1))
 def song(self):
  s=fd.askopenfilename(parent=self.r,filetypes=[('음악','*.mp3 *.wav *.flac *.m4a *.ogg *.aac *.mp4'),('전체','*.*')])
  if s:self.var['music'].set(s);self.var['mode'].set(MODES[1])
 def folder(self):
  p=self.var['out'].get()
  if Path(p).is_dir():os.startfile(str(Path(p).resolve()))
  else:mb.showinfo('저장 위치','첫 출력 시 폴더가 만들어집니다.',parent=self.r)
 def play(self):
  if self.result and self.result.exists():os.startfile(str(self.result))
 def open_timeline(self):
  if self.busy or self.running:self.status.config(text='현재 작업이 끝나면 다시 눌러 주세요.');return
  if not self.timeline:self.start('plan');return
  try:self.job()
  except ValueError:mb.showerror('설정 확인','길이와 BPM은 정수로 입력하세요.',parent=self.r);return
  self.hush();soundmeter.stop()
  from timeline_ui import Timeline
  return Timeline(self)
 def autopilot(self):
  if self.busy or self.running:self.status.config(text='현재 작업이 끝나면 다시 눌러 주세요.');return
  if not self.files:mb.showinfo('AI 자동 완성','영상을 먼저 추가하세요.',parent=self.r);return
  self.hush()
  from auto_ui import Auto
  return Auto(self)
 def job(self):
  """Settings shared by the preview and the export. Raises ValueError on bad numbers."""
  o={k:v.get() for k,v in self.var.items()};o['files']=self.files.copy();o.update(volume=self.vol.get(),breakend=self.end.get(),extra=self.request())
  for k in ['duration','fps','bpm','amount','resolution']:o[k]=int(o[k])
  o['step']=0 if o['step']=='컷 없이' else int(o['step'][0])
  o['song']=effective(self.vocals);o['tune']=self.tune();o['eq']=copy.deepcopy(self.eq)
  o.update(self.order_config());o['watermark']=self.mark.copy()
  return o
 def moved(self):
  """배치한 뒤에 노래의 시작 위치나 지연을 바꿨으면 알림 문구를, 아니면 빈 글을 돌려줍니다."""
  if not self.timeline:return ''
  tl=self.timeline;own=self.var['mode'].get()==MODES[1]==tl['mode'];was=tl.get('begin',0) if own else 0,tl.get('wait',0);now=self.begin() if own else 0,WAITS.get(self.var['wait'].get(),0)
  if all(abs(a-b)<.05 for a,b in zip(was,now)):return ''
  name=lambda q:(f'노래 {clock(q[0])}.{round(q[0]*10)%10}초부터' if q[0] else '노래 처음부터')+(f', {q[1]:g}초 지연' if q[1] else ', 지연 없음')
  return f'노래 시작 설정이 아직 들어가지 않았습니다.\n지금 타임라인: {name(was)}\n새로 고른 설정: {name(now)}\n\n'
 def start(self,kind='auto',wish=None):
  if self.busy:self.status.config(text="분석 또는 음원 준비가 끝나면 다시 눌러 주세요.");return
  self.hush();soundmeter.stop()
  if self.running:self.stop.set();self.status.config(text='취소 중…');return
  late=self.moved()   # 시작 위치를 바꾸고 예전 배치로 출력하는 실수를 막습니다
  if kind=='timeline' and late and not mb.askyesno('영상 만들기',late+'예전 설정 그대로 출력할까요?\n새 설정을 넣으려면 아니요를 누르고, 다시 자동 배치 또는 AI 자동 완성을 하세요.',parent=self.r):return
  if kind=='auto' and self.timeline:
   answer=mb.askyesnocancel('영상 만들기',late+'편집한 타임라인 그대로 출력할까요?\n\n예: 타임라인대로 출력합니다.\n아니요: 음악과 장면을 새로 배치합니다. 지금 타임라인은 새 배치로 바뀝니다.',parent=self.r)
   if answer is None:return
   if answer:kind='timeline'
  try:o=self.job()
  except ValueError:mb.showerror('설정 확인','길이와 BPM은 정수로 입력하세요.',parent=self.r);return
  if self.session:
   try:self.session.save()
   except Exception as ex:mb.showerror('프로젝트 저장 실패',str(ex),parent=self.r);return
  if kind=='timeline':o['timeline']=copy.deepcopy(self.timeline);self.launch(kind,o);return
  if not o['files']:mb.showinfo('영상 선택','영상을 먼저 추가하세요.',parent=self.r);return
  if any(not Path(f).is_file() for f in o['files']):mb.showerror('영상 누락','원본 파일을 복구하거나 누락된 영상을 제외하세요.',parent=self.r);return
  if not o['step'] and None not in self.pins and self.pins[0]!=self.pins[1]:
   mb.showinfo('장면 고정','첫 장면과 끝 장면이 다르면 컷 간격을 1~8박으로 선택하세요.',parent=self.r);return
  if kind=='ai':o['plates']={k:copy.deepcopy(self.timeline[k]) for k in ('plate','plate_at') if self.timeline and self.timeline.get(k)};o['wish']=wish;self.launch(kind,o);return   # never uses paid music
  if self.local_first():self.local_song('먼저 노래를 만들고 들어 본 뒤, 영상에 쓰기를 누르세요.');return   # nothing is paid before listening
  if o['mode']==MODES[3]:
   s=o['song']
   if not (s['enabled'] and s['arrangement']=='기존 반주 + 보컬 파일' and not s.get('voice_id')) and not vault().exists() and not DB.is_file():mb.showerror('계정 설정','기존 yt_automation 키 저장소를 찾지 못했습니다.',parent=self.r);return
   if not self.paid_check(o,self.r):return
  self.launch(kind,o)
 def launch(self,kind,o):
  o['music_dir']=str(MUSIC)   # music of all projects is kept together
  o['track_dir']=str((self.session.file.parent if self.session and self.session.file else Path(o['out']))/'Timeline')
  self.stop.clear();self.running=True;self.eta=None;self.began=time.monotonic();self.show_clock();self.create.config(text='작업 취소');self.edit.config(state='disabled');self.ai.config(state='disabled');self.open.config(state='disabled');self.bar['value']=0
  def ask(path):
   """박자를 못 찾은 음악의 BPM. 창은 화면 쪽(pump)에서 열고, 여기서는 답을 기다립니다."""
   reply=queue.Queue();self.q.put(('bpm',(str(path),reply)))
   while not self.stop.is_set():
    try:v=reply.get(timeout=.2)
    except queue.Empty:continue
    if v is None:break
    return v
   raise InterruptedError('취소했습니다.')
  def work():
   log=lambda x:self.q.put(('msg',x));pct=lambda x:self.q.put(('pct',x));keep=lambda tl:self.q.put(('timeline',tl))
   try:
    if kind=='plan':keep(plan(o,log,pct,self.stop.is_set,ask=ask)[0]);self.q.put(('planned',None))
    elif kind=='ai':
     # Plan everything, show it in the window, then export that timeline.
     track=self.eta=eta.Track(o,o['wish'],o['wish'].get('found'))
     used,tl,report,note=autopilot.run(o,o['wish'],log,pct,self.stop.is_set,lambda p:self.q.put(('bought',str(p))),track.stage,ask);self.q.put(('auto',(used,copy.deepcopy(tl),report,note)))
     track.stage('export')
     def drawn(x):track.export(x);pct(60+.4*x)
     made=run(dict(used,timeline=tl),log,drawn,self.stop.is_set);track.finish(tl);self.q.put(('done',made))   # 걸린 시간을 남겨 다음 예상에 씁니다
    else:self.q.put(('done',run(o,log,pct,self.stop.is_set,keep,ask)))
   except InterruptedError:self.q.put(('cancel',None))
   except Exception as e:self.q.put(('error',str(e)[:440]))
  threading.Thread(target=work,daemon=True).start()
 def show_clock(self,done=False):
  """작업을 시작한 뒤 지난 시간. AI 자동 완성 중에는 남은 시간도 보여 줍니다. done = 끝났을 때 걸린 시간으로 남깁니다."""
  text=('걸린 시간 ' if done else '경과 ')+clock(time.monotonic()-self.began)
  if self.eta and not done:text+=' · '+self.eta.text()
  if self.clock['text']!=text:self.clock.config(text=text,padx=8)
 def pump(self):
  if self.running:self.show_clock()
  self.show_spot()
  while not self.q.empty():
   k,x=self.q.get()
   if k=='suggest':
    self.busy=False;files,res=x
    if self.files!=files:
     if self.auto.get() and self.files:self.suggest()
     else:self.info.set('목록 변경 · 다시 분석하세요')
    elif res:
     picks,why,show_choices=res
     # 늘 가장 비슷한 하나만 쓰면 어두운 자동차 영상은 모두 사이버펑크가 되어, 어울리는 장르 안에서 바꿔 가며 고릅니다
     style=autopilot.vary(picks,autopilot.random,self.var['style'].get());bpm=PRESETS[style][0]
     if show_choices:
      chime.ring()   # 직접 누른 분석만 알립니다. 영상을 넣을 때의 자동 분석은 조용히 끝납니다
      picks=autopilot.widen(picks,autopilot.random)
      self.genre_choices(picks,why);self.info.set('추천 · '+' / '.join(picks))
     elif self.manual_style:
      self.info.set(f"추천 {style} · 선택한 {self.var['style'].get()} 유지")
     else:
      self.var['style'].set(style);self.apply_style()
      self.info.set(f'{why} / {style} {bpm} BPM')
    else:self.info.set('분석 실패 · 수동 설정 가능')
   elif k=='listen':
    self.busy=False
    if x is None:self.info.set('음원 또는 API 설정 확인');continue
    data,path=x
    if path:chime.ring()   # 새 노래를 만들었을 때만. 있는 음악의 미리듣기는 알리지 않습니다
    if path:self.var['music'].set(str(path));self.var['mode'].set(MODES[1])
    try:
     # The listening button of the main window stops this song too.
     self.hush();self.playing=threading.Event();self.play_dir=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
     self.seeker.span=None;f=Path(self.play_dir.name)/'preview.wav';soundmeter.play(f,data*self.vol.get()/100)
     self.hear.config(text='■ 정지');self.play_job=self.r.after(round(len(data)/RATE*1000)+200,self.hush)
     self.info.set('생성곡 선택 완료' if path else '미리듣기')
     if path:self.status.config(text='노래를 완성해 내 음악으로 선택했습니다. 지금 재생 중입니다.')
    except Exception:self.hush();self.info.set('오디오 출력 장치 확인')
   elif k=='listen_error':
    # Without this the window stayed busy after a failed song.
    self.busy=False;self.info.set('음원을 만들지 못했습니다.');self.status.config(text='음원을 만들지 못했습니다.');mb.showerror('음원 오류',x,parent=self.r)
   elif k=='msg':self.status.config(text=x)
   elif k=='pct':self.bar['value']=x
   elif k=='bpm':
    path,reply=x;since=time.monotonic();v=AskBpm(self,path,self.asked.get(path) or self.var['bpm'].get()).value
    if v:self.asked[path]=v
    gone=time.monotonic()-since;self.began+=gone   # 답을 기다린 시간은 걸린 시간과 남은 시간 계산에서 뺍니다
    if self.eta:self.eta.since+=gone
    reply.put(v)
   elif k=='timeline':self.keep_timeline(x)
   elif k=='auto':self.keep_auto(*x)
   elif k=='bought':self.var['music'].set(x);self.var['mode'].set(MODES[1])   # a paid song stays chosen, whatever happens next
   else:
    self.running=False;self.show_clock(True);self.create.config(text='영상 만들기');self.edit.config(state='normal');self.ai.config(state='normal')
    if k in ('planned','done'):chime.ring()   # 타임라인, 영상 저장, AI 자동 완성이 끝났을 때
    if k=='planned':
     self.bar['value']=0;self.status.config(text='타임라인 준비 완료');self.r.after_idle(self.open_timeline)
    elif k=='done':
     self.result=x;self.open.config(state='normal');note,self.auto_note=self.auto_note,''
     if note:mb.showwarning('AI 자동 완성',note,parent=self.r)   # say what was left out and why
    else:
     self.status.config(text='취소됨' if k=='cancel' else '작업 중단')
     if k=='error':mb.showerror('편집 오류',x,parent=self.r)
  self.r.after(120,self.pump)
 def keep_auto(self,o,tl,report,note):
  """Show the choices of the AI in the window, so that the timeline can be edited and exported like any other."""
  if o['wish']['music']!=autopilot.OWN:
   if o['wish']['music']==autopilot.AI:self.var['mode'].set(MODES[0]);self.tunes[o['style']]=tuning.clean(o['tune'])
   self.var['style'].set(o['style']);self.apply_style();self.var['amount'].set(str(o['amount']));self.var['shake'].set(o['shake'])   # 비트 줌과 흔들림은 사용자가 고른 값을 지킵니다
  elif o['step']:self.var['step'].set(f"{o['step']}박")
  self.keep_timeline(tl,True);self.info.set(report);self.auto_note=note
 def keep_timeline(self,tl,fresh=False):
  # 직전 음원까지만 남기고 사용하지 않는 타임라인 음원을 정리
  old=self.timeline['audio'] if self.timeline else ''
  if not fresh:layers.carry(self.timeline,tl);titles.carry(self.timeline,tl);sfx.carry(self.timeline,tl);hyper.carry(self.timeline,tl)
  # 계기판 위치와 번호판 문구는 다시 배치해도 유지
  for k in ('gauge','plate','plate_at'):
   if self.timeline and self.timeline.get(k):tl[k]=self.timeline[k]
  used={r['dir'] for t in (tl,self.timeline) if t for r in t.get('films',())};self.timeline=tl
  # 쓰지 않는 추가 장면 폴더 정리 (직전 것까지는 남김)
  for f in Path(tl['audio']).parent.glob('film_*'):
   if str(f) not in used:shutil.rmtree(f,ignore_errors=True)
  for f in Path(tl['audio']).parent.glob('track_*.wav'):
   if str(f) not in (tl['audio'],old):
    try:f.unlink()
    except OSError:pass
 def close(self):
  if self.running:self.stop.set();self.status.config(text='작업 취소 후 창을 닫아 주세요.');return
  if self.busy:self.status.config(text='분석 또는 음원 준비 후 닫아 주세요.');return
  self.hush();soundmeter.stop()
  if self.tmp:self.tmp.cleanup();self.tmp=None
  if self.session:
   try:self.session.close()
   except Exception as ex:
    if not mb.askyesno('저장 실패',str(ex)+'\n저장하지 않고 닫으시겠습니까?',parent=self.r):return
  self.r.destroy()
if __name__=='__main__':
 import sys
 if len(sys.argv)==4 and sys.argv[1]=='--local-lyrics-test':
  target=Path(sys.argv[3])/'local-result.json'
  try:
   root=tk.Tk();root.withdraw();app=UI(root,remember=False);app.files=[sys.argv[2]];app.refresh(0)
   import lyric_archive;lyric_archive.STORE=target.parent/'test-lyrics'
   from local_song_ui import LocalSong
   app.kind.set(FIELDS['kind'][0]);window=LocalSong(app);editor=window.words;editor.run(False)   # 가사 칸은 노래 만들기 창 안에 있습니다
   def finish():
    if editor.busy:root.after(120,finish);return
    if not editor.results:target.write_text(editor.status.get(),encoding='utf8')
    else:
     window.close()
     assert app.vocals['lyrics'] and app.vocals['enabled']
     target.write_text(json.dumps(editor.results,ensure_ascii=False),encoding='utf8')
    root.destroy()
   root.after(200,finish);root.mainloop()
  except Exception:target.write_text(traceback.format_exc(),encoding='utf8')
 elif len(sys.argv)==4 and sys.argv[1]=='--self-test':
  report=Path(sys.argv[3])/'test.txt'
  try:
   import tracks;tracks.INDEX=Path(sys.argv[3])/'check-folders.json'
   root=tk.Tk();root.withdraw();app=UI(root,remember=False);root.update_idletasks()
   o=defaults();o.update(files=[sys.argv[2]],duration=5,resolution=720,out=sys.argv[3],flash=True)
   for genre,values in PRESETS.items():
    app.genre_box.set(genre);app.genre_box.event_generate('<<ComboboxSelected>>');root.update()
    assert [app.var[k].get() for k in ('bpm','step','amount','shake','flash')]==[str(values[0]),str(values[1])+'박',str(values[2]),*values[3:5]]
   app.files=o['files'];app.refresh(0)
   o['fx']=dict(effects.clean({}),names=list(effects.NAMES),car=['바퀴','앞뒤 유리','범퍼','헤드라이트','후미등'])
   app.sequencing();root.update_idletasks()
   root.grab_current().destroy()
   o.update(order='AI 자동',opening=0,closing=0,avoid=True)
   library=app.library(root);root.update_idletasks();library.close()
   editor=Editor(app);editor.vars['enabled'].set(True);editor.vars['text'].set('©2026 머스탱');editor.vars['motion'].set('원형 이동');editor.save()
   o['watermark']=app.mark.copy()
   from voice_ui import Voices
   window=app.local_song();root.update_idletasks();bank=Voices(window.words);root.update_idletasks();bank.close();window.close()
   probe='offline-test-1234'
   assert protect(protect(probe,True),False)==probe
   app.options();root.update_idletasks()
   o['style'],o['bpm'],why=recommend(o['files']);o['breakend']=True
   report.write_text(why+' '+str(run(o)),encoding='utf8');root.destroy()
  except Exception:report.write_text(traceback.format_exc(),encoding='utf8')
 else:
  root=tk.Tk();root.withdraw();app=UI(root)   # 화면을 만드는 동안 숨겨서 왼쪽 위에 작은 창이 먼저 보이지 않게 합니다
  root.update_idletasks();root.deiconify();root.mainloop()   # 크기와 자리가 정해진 뒤에 보여 줍니다
