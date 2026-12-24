import parts
import effects
from mark_ui import Editor
from watermark import DEFAULT,Mark
from projects import Projects,asset
from song_ui import Lyrics
from voice_bank import confirm_text
from mix_voice import soundtrack
from song import normalize_song,payload
from library_ui import Library,center
from sequence import MODES_ORDER,estimate
from engine import *
from recommend import recommend
import winsound
# from stock_ui import Browser  # 모듈 없음
import tkinter as tk
from tkinter import ttk,filedialog as fd,messagebox as mb
import threading,queue,base64,traceback
BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e'
class UI:
 def __init__(self,root,remember=True):
  self.vocals=normalize_song({})
  self.search_prefs={};self.session=None
  self.r=root;root.title('BeatCut   /   리듬 영상 편집기');root.configure(bg=BG)
  root.geometry('1500x1050')
  root.minsize(1300,900)
  root.option_add('*Font',('맑은 고딕',20));root.option_add('*TCombobox*Listbox.font',('맑은 고딕',20))
  self.q=queue.Queue();self.files=[];self.running=False;self.result=None;self.stop=threading.Event()
  self.var={k:(tk.BooleanVar(value=v) if isinstance(v,bool) else tk.StringVar(value=str(v))) for k,v in defaults().items() if k!='files'}
  self.var['step'].set('2박');self.var['duration'].set('20')
  style=ttk.Style();style.theme_use('clam')
  style.configure('TCombobox',fieldbackground=B,background=B,foreground=T,arrowcolor=T,arrowsize=30,padding=5,borderwidth=0)
  style.map('TCombobox',fieldbackground=[('readonly',B)],foreground=[('readonly',T)],selectbackground=[('readonly',B)],selectforeground=[('readonly',T)])
  style.configure('Horizontal.TProgressbar',troughcolor=B,background=A,borderwidth=0,lightcolor=A,darkcolor=A)
  top=tk.Frame(root,bg=BG);top.pack(fill='x',padx=24,pady=(18,14))
  self.txt(top,'BEATCUT',21,A,'bold').pack(side='left')
  self.busy=False;self.auto=tk.BooleanVar(value=True);self.vol=tk.IntVar(value=100);self.end=tk.BooleanVar();self.samples=tk.IntVar(value=12);self.extra=tk.StringVar();self.info=tk.StringVar(value='영상 추가 시 음악 추천');self.tmp=None
  self.btn(top,'음악 설정 / API 키',self.options).pack(side='right',padx=8)
  self.mark=DEFAULT.copy();self.mark_label=tk.StringVar(value='워터마크  OFF')
  tk.Button(top,textvariable=self.mark_label,font=('맑은 고딕',14,'bold'),command=lambda:Editor(self),bg=B,fg=A,bd=0,padx=10,pady=10).pack(side='right',padx=8)
  self.manual_style=False
  self.after_stock=False
  # 무료 영상 검색 버튼 제거됨
  self.vocal_btn=tk.StringVar(value='가사 · 보컬')
  tk.Button(top,textvariable=self.vocal_btn,font=('맑은 고딕',14,'bold'),command=self.lyrics,bg=B,fg=A,bd=0,padx=10,pady=10).pack(side='right',padx=8)
  bot=tk.Frame(root,bg=BG);bot.pack(side='bottom',fill='x',padx=24,pady=(12,18))
  line=tk.Frame(bot,bg=BG);line.pack(fill='x')
  menu=tk.Menubutton(line,text='프로젝트 ▾',font=('맑은 고딕',16,'bold'),bg=A,fg=BG,padx=12,pady=8,relief='flat')
  items=tk.Menu(menu,tearoff=False,font=('맑은 고딕',14))
  menu.config(menu=items);menu.pack(side='left')
  for label,kind in [('새 프로젝트   Ctrl+N','new'),('프로젝트 열기   Ctrl+O','open'),('저장   Ctrl+S','save'),('프로젝트 폴더 열기','folder')]:
   items.add_command(label=label,command=lambda k=kind:self.project_action(k))
  for key,kind in [('n','new'),('o','open'),('s','save')]:
   root.bind('<Control-'+key+'>',lambda event,k=kind:self.project_action(k))
  outbox=self.ent(line,'out');outbox.config(state='readonly',readonlybackground=B,font=('맑은 고딕',13))
  outbox.pack(side='left',fill='x',expand=True,padx=10,ipady=6)
  self.btn(line,'폴더 열기',self.folder).pack(side='right')
  self.bar=ttk.Progressbar(bot,maximum=100);self.bar.pack(fill='x',pady=10)
  self.status=self.txt(bot,'영상 파일을 추가해 주세요.',10,M);self.status.pack(side='left')
  self.create=self.btn(bot,'  영상 만들기  ',self.start,True);self.create.pack(side='right')
  self.open=self.btn(bot,'결과 재생',self.play);self.open.pack(side='right',padx=8);self.open.config(state='disabled')
  mid=tk.Frame(root,bg=BG);mid.pack(fill='both',expand=True,padx=24)
  left=tk.Frame(mid,bg=P,padx=17,pady=13,width=500);left.pack(side='left',fill='both');left.pack_propagate(False)
  right=tk.Frame(mid,bg=P,padx=20,pady=13);right.pack(side='right',fill='both',expand=True,padx=(12,0))
  self.fx=effects.clean({});self.fx_rows=[];self.zones=[]
  self.pins=[None,None];self.order='순차';self.weights=[];self.avoid=False;self.exclusive=True
  head=tk.Frame(left,bg=P);head.pack(fill='x')
  self.txt(head,'01    영상 소스',12,T,'bold').pack(side='left')
  tk.Button(head,text='장면 배치 · 비중',command=self.sequencing,font=('맑은 고딕',13,'bold'),fg=BG,bg=A,relief='flat',padx=10,pady=4).pack(side='right')
  self.order_label=tk.StringVar()
  tk.Label(left,textvariable=self.order_label,font=('맑은 고딕',12),bg=P,fg=A).pack(anchor='w',pady=4)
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
  self.list=tk.Listbox(self.split_area,bg=BG,fg=T,selectbackground='#385444',selectforeground=T,height=4,bd=0,highlightthickness=0,exportselection=False)
  self.list.bind('<<ListboxSelect>>',self.preview)
  self.split_area.bind('<Configure>',self.layout_split)
  self.thumb.bind('<Configure>',self.schedule_image)
  actions=tk.Frame(left,bg=P);actions.pack(side='bottom',fill='x',pady=(9,5))
  for label,fun in [('+ 추가',self.add),('↑',lambda:self.move(-1)),('↓',lambda:self.move(1)),('제외',self.remove)]:self.btn(actions,label,fun).pack(side='left',padx=(0,6))
  tk.Label(left,textvariable=self.info,bg=P,fg=A,wraplength=450).pack(side='bottom',anchor='w',before=actions)
  self.split_area.pack(fill='both',expand=True,pady=(6,0))
  musicbar=tk.Frame(right,bg=P);musicbar.pack(fill='x')
  self.txt(musicbar,'02    사운드트랙',12,T,'bold').pack(side='left')
  tk.Button(musicbar,text='영상 분석 · 장르 추천 3개',command=lambda:self.suggest(True),font=('맑은 고딕',12,'bold'),fg=BG,bg=A,relief='flat',padx=10).pack(side='right')
  self.row(right,[('음악 소스','mode',MODES),('장르','style',STYLES)])
  ar=tk.Frame(right,bg=P);ar.pack(fill='x',pady=(7,1))
  self.btn(ar,'음원 보관함',lambda:self.library(self.r),True).pack(side='right')
  self.btn(ar,'파일 선택',self.song).pack(side='right',padx=5)
  self.ent(ar,'music').pack(side='left',fill='x',expand=True,ipady=6,padx=(0,8))
  self.note=self.txt(right,'',9,M);self.note.pack(anchor='w',pady=(4,9))
  self.var['mode'].trace_add('write',self.mode);self.mode()
  section=tk.Frame(right,bg=P);section.pack(fill='x')
  self.txt(section,'03    편집과 출력',12,T,'bold').pack(side='left')
  # 영상 효과 버튼 제거 - 메인화면에 임베드
  self.row(right,[('길이 (초)','duration',None),('기준 BPM','bpm',None),('컷 간격','step',['1박','2박','4박','8박','컷 없이'])])
  self.row(right,[('비율','ratio',list(SIZES)),('짧은 변 (px)','resolution',[720,1080]),('fps','fps',[24,30,60])])
  self.row(right,[('화면 맞춤','fit',['중앙 크롭','전체 보기']),('비트 줌 강도 (%)','amount',[0,20,35,55,75,100])])
  flags=tk.Frame(right,bg=P);flags.pack(fill='x',pady=(12,2))
  for label,k in [('흔들림','shake'),('엔딩 플래시','flash'),('반복 연결','loop')]:
   tk.Checkbutton(flags,text=label,variable=self.var[k],bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0).pack(side='left',padx=(0,12))
  self.txt(right,'길이 5–90초  ·  BPM 70–200  ·  전체 보기는 여백을 흐리게 채웁니다.',9,M).pack(anchor='w',pady=(8,0))
  # 영상효과 패널 임베드
  self.build_effects_panel(right)
  for key in ('ratio','fit','resolution'):self.var[key].trace_add('write',lambda *_:self.schedule_image())
  root.protocol('WM_DELETE_WINDOW',self.close);root.after(120,self.pump)
  if remember:self.session=Projects(self)
 def project_action(self,kind):
  if self.session and not self.r.grab_current():self.session.action(kind)
  return 'break'
 def build_effects_panel(self,parent):
  """영상 효과 패널을 메인 화면에 임베드 - effect_ui.py 기능 완전 통합"""
  import cv2 as cv
  import car_ai,parts,part_ui,pulse
  from engine import fit,dims
  from tkinter import filedialog
  from music import MODES

  i=(self.list.curselection() or (0,))[0]
  # 폰트 크기 확대 (메인 UI와 균형 맞춤)
  bg='#181e24';fg='#eef3ff';green='#97f7b3';font_main=('맑은 고딕',15);font_sub=('맑은 고딕',13)

  # 영상효과 섹션 (역삼각형 제거, 상태 텍스트를 제목 옆에 통합 표시)
  fx_section=tk.Frame(parent,bg='#2a3139');fx_section.pack(fill='x',pady=(10,0))
  fx_header=tk.Frame(fx_section,bg='#2a3139');fx_header.pack(fill='x',padx=10,pady=8)
  self.fx_header_var=tk.StringVar(value='영상 효과  ·  꺼짐')
  tk.Label(fx_header,textvariable=self.fx_header_var,bg='#2a3139',fg=A,font=('맑은 고딕',16,'bold')).pack(side='left')

  # 효과 내용 영역
  fx_content=tk.Frame(parent,bg=bg);fx_content.pack(fill='both',expand=True,padx=10,pady=10)

  # 왼쪽: 설정 (폰트 확대에 맞춰 폭 확장)
  left=tk.Frame(fx_content,bg=bg,width=440);left.pack(side='left',fill='y',padx=(0,18))
  left.pack_propagate(False)

  def label(p,t):
   tk.Label(p,text=t,font=font_main,bg=bg,fg=green).pack(anchor='w',pady=4)
  def btn(p,t,fn):
   return tk.Button(p,text=t,font=font_main,command=fn,bg='#33404c',fg=fg,relief='flat',padx=10,pady=6)

  # 적용 대상 (드롭다운: 전체 / 개별)
  label(left,'적용 대상')
  self.fx_target_cb=ttk.Combobox(left,values=['전체','개별'],state='readonly',font=font_main,width=32)
  self.fx_target_cb.pack(fill='x',pady=(0,8));self.fx_target_cb.current(0)
  target=self.fx_target_cb

  def selected_idx():
   # 왼쪽 영상 목록에서 현재 선택된 인덱스 반환
   return (self.list.curselection() or (0,))[0]

  self.list.bind('<<ListboxSelect>>',lambda e:(self.preview(e),load()),add='+')

  # 비트 효과
  names={k:tk.BooleanVar() for k in effects.NAMES}
  power=tk.IntVar(value=60);interval=tk.IntVar(value=1);mute=tk.BooleanVar()
  label(left,'비트 효과  ·  여러 개 선택 가능')
  box=tk.Frame(left,bg=bg);box.pack(anchor='w')

  groups=tk.StringVar();pattern=tk.StringVar()
  def selected():return groups.get().split(',') if groups.get() else []
  def config():
   return dict(car=selected(),pattern=pattern.get(),names=[k for k,v in names.items() if v.get()],
               power=power.get(),interval=interval.get(),mute=mute.get())

  frame=[None];zones=[parts.clean(z) for z in self.zones]

  def preview(*_):
   player.stop()
   if frame[0] is None:return
   g=effects.apply(frame[0],config(),0,0)
   pic=tk.PhotoImage(data=cv.imencode('.png',g)[1].tobytes())
   image.config(image=pic,text='');image.pic=pic
   active_count=len([k for k,v in names.items() if v.get()])
   status_text=f"{active_count}개 사용 중" if active_count>0 else '꺼짐'
   self.fx_header_var.set(f"영상 효과  ·  {status_text}")

  def check(p,k,v):
   return tk.Checkbutton(p,text=k,variable=v,font=font_main,bg=bg,fg=fg,selectcolor='#303944',
                         activebackground=bg,activeforeground=green,command=preview)

  for j,(k,v) in enumerate(names.items()):check(box,k,v).grid(row=j//2,column=j%2,sticky='w',padx=6)

  for title,var,vals in [('강도 (%)',power,[20,40,60,80,100]),('간격 (박)',interval,[1,2,4])]:
   row=tk.Frame(left,bg=bg);row.pack(fill='x',pady=3)
   cb=ttk.Combobox(row,textvariable=var,values=vals,state='readonly',width=6,font=font_main)
   cb.pack(side='right');cb.bind('<<ComboboxSelected>>',preview);label(row,title)

  check(left,'기본 비트 줌 · 흔들림 제외',mute).pack(anchor='w')

  # 오른쪽: 미리보기 (왼쪽 정렬로 설정 패널 바로 옆에 배치)
  right=tk.Frame(fx_content,bg=bg);right.pack(side='left',fill='both',expand=True)
  label(right,'선택 영상  ·  음악 비트 미리보기')
  image=tk.Label(right,text='영상 추가 후 미리보기',bg='#101419',fg=fg,font=font_main);image.pack(anchor='w')

  msg=tk.StringVar();player=pulse.Player(fx_content,image,msg)
  controls=tk.Frame(right,bg=bg);controls.pack(anchor='w',pady=5)

  def index():
   # 전체/개별 상관없이 미리보기 및 편집은 왼쪽 목록에서 선택된 영상 기준
   return selected_idx()
  def update_note():
   indicator.set(f'{len(selected())}종 · {pattern.get()}' if selected() else '꺼짐')
   if self.files:msg.set(f'{index()+1}번 영상 · 포인트 {len(zones[index()])}개 · 최대 6초')

  def draw():
   if not self.files:return
   player.stop();j=index()
   def accept(items):
    zones[j]=items;preview();update_note()
   part_ui.draw(self.r,self.files[j],zones[j],accept)

  def recognize():
   player.stop()
   dlg=tk.Toplevel(self.r);dlg.title('로컬 AI · 차량 부품');dlg.transient(self.r);dlg.configure(bg=bg,padx=18,pady=12)
   label(dlg,'영상 재생과 출력 중 자동 재인식 · CPU')
   found=[]
   if self.files:
    cap=cv.VideoCapture(str(self.files[index()]));ok,f=cap.read();cap.release()
    if ok:
     try:found=car_ai.detect(f,car_ai.GROUPS)
     except Exception as ex:msg.set(str(ex)[:130]);dlg.destroy();return
     h,b=f.shape[:2];r=min(500/b,220/h)
     g=cv.resize(f,(int(b*r),int(h*r)))
     for _,_,poly in found:cv.polylines(g,[(poly*[g.shape[1],len(g)]).astype('int32')],True,(78,255,170),2)
     pic=tk.PhotoImage(data=cv.imencode('.png',g)[1].tobytes())
     tk.Label(dlg,image=pic,bg=bg).pack();dlg.pic=pic
     tk.Label(dlg,text='첫 장면  ·  '+(' / '.join(dict.fromkeys(x[0] for x in found)) or '미검출 · 이후 장면도 검색합니다'),
              bg=bg,fg=fg,font=('맑은 고딕',11),wraplength=490).pack()
   box2=tk.Frame(dlg,bg=bg);box2.pack()
   opts={k:tk.BooleanVar(value=k in (selected() or list(car_ai.GROUPS)[:5])) for k in car_ai.GROUPS}
   for n,(k,v) in enumerate(opts.items()):
    tk.Checkbutton(box2,text=k,variable=v,font=font_main,bg=bg,fg=fg,selectcolor='#303944').grid(row=n//3,column=n%3,sticky='w')
   choice=ttk.Combobox(dlg,state='readonly',values=car_ai.MODES,font=font_main)
   choice.set(pattern.get());choice.pack(pady=6)
   actions=tk.Frame(dlg,bg=bg);actions.pack()
   def close():dlg.destroy()
   def accept(off=False,manual=False):
    keys=[] if off else [k for k,v in opts.items() if v.get()]
    if manual:
     items=car_ai.regions([item for item in found if item[0] in keys],choice.get())
     if not items:return
     zones[index()].extend(items);keys=[]
    groups.set(','.join(keys));pattern.set(choice.get());close();preview();update_note()
    if manual:draw()
   btn(actions,'자동 켜기',accept).pack(side='left',padx=3)
   btn(actions,'자동 끄기',lambda:accept(True)).pack(side='left',padx=3)
   if found:btn(actions,'첫 장면 수동 편집',lambda:accept(manual=True)).pack(side='left',padx=3)
   btn(actions,'취소',close).pack(side='left',padx=3)
   center(dlg,self.r);dlg.grab_set()

  cached=['']
  def play():
   if not self.files:return
   player.stop()
   o={k:v.get() for k,v in self.var.items()}
   if o['mode']==MODES[3]:
    if not cached[0]:
     cached[0]=filedialog.askopenfilename(parent=self.r,title='미리보기용 기존 음원 선택',
                                          initialdir=o['out'],filetypes=[('음악','*.mp3 *.wav *.m4a *.aac *.flac *.ogg')])
    if not cached[0]:return
    o['music']=cached[0]
   o.update(path=self.files[index()],original=self.files[0],volume=self.vol.get(),breakend=self.end.get(),amount=int(o['amount']))
   player.start(o,config(),zones[index()])

  btn(controls,'▶ 비트 재생',play).pack(side='left',padx=3)
  btn(controls,'정지',lambda:(preview(),update_note())).pack(side='left',padx=3)
  btn(controls,'부위 지정',draw).pack(side='left',padx=3)

  airow=tk.Frame(right,bg=bg);airow.pack(anchor='w',pady=4)
  btn(airow,'AI 부품 자동 인식',recognize).pack(side='left',padx=3)
  indicator=tk.StringVar()
  tk.Label(airow,textvariable=indicator,bg=bg,fg=green,font=('맑은 고딕',13)).pack(side='left')
  tk.Label(right,textvariable=msg,font=('맑은 고딕',13),bg=bg,fg=green,wraplength=500,justify='left').pack(anchor='w')

  status=tk.StringVar()
  tk.Label(left,textvariable=status,font=('맑은 고딕',13),bg=bg,fg=green).pack(anchor='w',pady=6)
  bar=tk.Frame(left,bg=bg);bar.pack(anchor='w')

  def load(*_):
   j=selected_idx() if target.current()==1 else -1
   if len(zones)<len(self.files):zones.extend([] for _ in range(len(self.files)-len(zones)))
   custom=j>=0 and j<len(self.fx_rows) and self.fx_rows[j] is not None
   c=self.fx_rows[j] if custom else self.fx
   for k,v in names.items():v.set(k in c['names'])
   groups.set(','.join(c['car']));pattern.set(c['pattern'])
   power.set(c['power']);interval.set(c['interval']);mute.set(c['mute'])
   status.set('전체 적용 시 개별 설정도 교체됩니다.' if j<0 else (f'{j+1}번 영상 · 개별 설정' if custom else f'{j+1}번 영상 · 전체 설정 사용 중'))
   reset_btn.config(state='normal' if j>=0 else 'disabled')
   if self.files:
    idx=index()
    cap=cv.VideoCapture(str(self.files[idx]));ok,f=cap.read();cap.release()
    x,y=dims(self.var['ratio'].get(),720);r=min(480/x,400/y)
    frame[0]=fit(f,int(x*r),int(y*r),self.var['fit'].get()) if ok else None
    if not ok:image.config(image='',text='읽기 실패')
   preview();update_note()

  def save(inherit=False):
   j=selected_idx() if target.current()==1 else -1
   if j<0:self.fx=config();self.fx_rows=[None]*len(self.files)
   elif j<len(self.fx_rows):self.fx_rows[j]=None if inherit else config()
   self.zones=zones
   self.refresh(selected_idx())

  btn(bar,'적용',save).pack(side='left',padx=3)
  btn(bar,'전체 설정으로 복귀',lambda:save(True)).pack(side='left',padx=3)
  reset_btn=bar.winfo_children()[-1]

  self.fx_load=load  # refresh 시 외부에서 미리보기 갱신용으로 보관
  target.bind('<<ComboboxSelected>>',load)
  load()
 def txt(self,p,t,size=10,color=T,weight='normal'):
    size = max(size, 15)
    return tk.Label(p,text=t,bg=p['bg'],fg=color,font=('맑은 고딕',size,weight),anchor='w')
 def btn(self,p,t,f,bright=False):
  return tk.Button(p,text=t,command=f,bg=A if bright else B,fg=BG if bright else T,activebackground='#c6fac4',activeforeground=BG,relief='flat',bd=0,padx=13,pady=6,cursor='hand2')
 def ent(self,p,k):
  return tk.Entry(p,textvariable=self.var[k],bg=B,fg=T,insertbackground=T,bd=0,width=9)
 def row(self,p,fields):
  row=tk.Frame(p,bg=P);row.pack(fill='x',pady=(5,0))
  for i,(title,k,opts) in enumerate(fields):
   row.columnconfigure(i,weight=1,uniform='fields')
   cell=tk.Frame(row,bg=P);cell.grid(row=0,column=i,sticky='ew',padx=(0,15))
   self.txt(cell,title,9,M).pack(anchor='w',pady=(0,3))
   if opts:
    box=ttk.Combobox(cell,textvariable=self.var[k],values=opts,state='readonly',width=20)
    box.pack(fill='x')
    if k=='style':
     self.genre_box=box
     box.bind('<<ComboboxSelected>>',lambda event:self.apply_style(True))
   else:self.ent(cell,k).pack(fill='x',ipady=7)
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
 def lyrics(self):
  if not self.busy and not self.running:Lyrics(self)
  else:self.info.set('현재 작업이 끝나면 열어 주세요.')
 def paid_check(self,o,parent):
  s=o['song']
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
  use=(s['voice']+' · '+s['sing']+' · '+s['language']+' · '+s['start']+'\n가사와 음악 설정을 ElevenLabs에 전송합니다.') if s['enabled'] else '반주만 생성합니다.'
  if s['enabled'] and s['arrangement']=='기존 반주 + 새 보컬':
   use+='\n기존 반주 '+Path(s['backing']).name+'은 PC에 유지합니다.\n노래 생성 후 새로 만든 곡을 업로드해 보컬을 분리합니다. 두 요청에 각각 비용이 들 수 있습니다.\n플랜에 따라 분리만 실패할 수 있으며 박자와 음정은 보장되지 않습니다.'
  if conversion:use=conversion
  return mb.askyesno('ElevenLabs 크레딧 사용',f"{o['duration']}초 · {use}\n크레딧이 차감될 수 있습니다. 계속할까요?",parent=parent)
 def mode(self,*_):
  enabled=self.vocals['enabled']
  self.vocal_btn.set('가사 · 보컬 ON' if enabled else '가사 · 보컬')
  self.note.config(text=['로컬에서 직접 작곡합니다. 별도 비용이 없습니다.','음원에서 박자를 찾습니다. BPM은 감지 실패 시 사용합니다.','첫 번째 영상의 소리로 전체 영상을 편집합니다.','작곡 설명만 전송합니다. 생성 시 계정 크레딧이 사용됩니다.'][MODES.index(self.var['mode'].get())])
  if enabled and self.var['mode'].get()==MODES[3]:
   self.note.config(text='보컬 · '+self.vocals['voice']+' / '+self.vocals['language']+' · 유료 생성 시 가사도 전송합니다.')
   if self.vocals['arrangement']=='기존 반주 + 보컬 파일':self.note.config(text='기존 반주와 보컬 파일을 PC에서 합칩니다. API 비용 없음')
   elif self.vocals['arrangement']=='기존 반주 + 새 보컬':self.note.config(text='기존 반주 유지 · 유료 노래 생성 + 보컬 분리')
   if self.vocals.get('voice_id'):self.note.config(text='유료 음색 변환 · '+self.vocals['voice_name']+' / '+self.vocals['arrangement'])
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
  return Library(self,parent)
 def options(self):
  w=tk.Toplevel(self.r);w.title('BeatCut   /   음악과 API 설정');w.configure(bg=P,padx=22,pady=15);w.transient(self.r);w.grab_set()
  def title(s):self.txt(w,s,11,A,'bold').pack(anchor='w',pady=(8,4))
  def row():
   bar=tk.Frame(w,bg=P);bar.pack(fill='x',pady=4);return bar
  def button(p,t,f):self.btn(p,t,f).pack(side='left',padx=(0,6))
  def check(p,t,v):tk.Checkbutton(p,text=t,variable=v,bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=T).pack(side='left')
  def field(v,mask=''):
   e=tk.Entry(w,textvariable=v,show=mask,bg=BG,fg=T,insertbackground=T,width=58,bd=0);e.pack(fill='x',ipady=6);return e
  title('01   로컬 영상 분석')
  a=row();check(a,'추가할 때 자동 추천',self.auto)
  ttk.Combobox(a,textvariable=self.samples,values=[6,12,24],width=4,state='readonly').pack(side='left',padx=6)
  self.txt(a,'표본 수',10,M).pack(side='left');button(a,'다시 분석',self.reanalyze)
  tk.Label(w,textvariable=self.info,bg=P,fg=T).pack(anchor='w')
  title('02   사운드트랙')
  a=row();self.txt(a,'음량 (%)',10,M).pack(side='left')
  ttk.Combobox(a,textvariable=self.vol,values=[25,50,75,90,100],width=5,state='readonly').pack(side='left',padx=6)
  check(a,'마지막 비트 뒤 음악 끊기',self.end)
  self.txt(w,'ElevenLabs 추가 요청 (최대 400자, 키나 개인 정보 입력 금지)',9,M).pack(anchor='w')
  field(self.extra)
  self.txt(w,'생성곡은 MP3, 기존 반주와 보컬을 합친 결과는 WAV로 저장합니다.',9,M).pack(anchor='w',pady=4)
  a=row();button(a,'생성 / 듣기',lambda:self.listen(w));button(a,'음원 보관함',lambda:self.library(w));button(a,'정지',lambda:winsound.PlaySound(None,0))
  title('03   ElevenLabs API 키')
  msg=tk.StringVar(value='등록 상태 확인 중…')
  tk.Label(w,textvariable=msg,bg=P,fg=T).pack(anchor='w')
  val=tk.StringVar();entry=field(val,'●')
  def refresh():
   try:msg.set(('BeatCut 전용' if vault().exists() else 'yt_automation')+'   ••••••••'+getkey()[-4:]+'   /   로컬 등록 확인')
   except Exception:msg.set('미등록 또는 읽기 실패')
  def save():
   try:setkey(val.get().strip());refresh()
   except Exception:msg.set('저장 실패 · 키와 Windows 계정을 확인하세요.')
   finally:val.set('')
  def reset():
   if vault().exists() and mb.askyesno('전용 키 삭제','BeatCut 전용 키를 지우고 기존 연동으로 돌아갈까요?',parent=w):
    vault().unlink();refresh()
  a=row();button(a,'암호화 저장',save);button(a,'기존 연동 복원',reset);button(a,'닫기',w.destroy)
  center(w,self.r);w.after(100,refresh)
 def listen(self,w):
  if self.busy or self.running:return
  o={k:v.get() for k,v in self.var.items()};mode=MODES.index(o['mode'])
  try:
   d=int(o['duration']);b=int(o['bpm']);assert 5<=d<=90 and 70<=b<=200
  except Exception:mb.showerror('설정','길이 5~90초와 BPM 70~200을 확인하세요.',parent=w);return
  o.update(song=self.vocals.copy(),duration=d)
  if mode==3 and not self.paid_check(o,w):return
  o.update(extra=self.extra.get(),bpm=b,duration=d);files=self.files.copy()
  self.busy=True;self.info.set('음원 준비 중…')
  def worker():
   try:
    out=Path(o['out']).resolve();out.mkdir(parents=True,exist_ok=True)
    path=None
    if mode==0:x=compose(d,b,o['style'])[0]
    else:
     if mode==3:
      path=soundtrack(out/('Music_'+uuid.uuid4().hex[:10]+'.mp3'),o)
     x=decode(path or (o['music'] if mode==1 else files[0]),d)
    self.q.put(('listen',(x,path)))
   except Exception as e:self.q.put(('listen_error',str(e)[:300]))
  threading.Thread(target=worker,daemon=True).start()

 def summary(self,*_):
  try:
   v=self.var;d=int(v['duration'].get());b=int(v['bpm'].get());f=int(v['fps'].get())
   if not (5<=d<=90 and 70<=b<=200):raise ValueError()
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
  w=tk.Toplevel(self.r);w.title('장면 배치와 영상별 비중');w.configure(bg=BG,padx=18,pady=14);w.transient(self.r);w.grab_set()
  font=('맑은 고딕',13)
  def row():
   p=tk.Frame(w,bg=BG);p.pack(fill='x',pady=5);return p
  def label(p,t):tk.Label(p,text=t,font=font,bg=BG,fg=T).pack(side='left',padx=4)
  def btn(p,t,fn):tk.Button(p,text=t,font=font,command=fn,bg=B,fg=T,relief='flat',padx=10).pack(side='left',padx=4)
  def combo(p,v,values,width):
   ttk.Combobox(p,textvariable=v,values=values,state='readonly',font=font,width=width).pack(side='left',padx=6)
  mode=tk.StringVar(value=self.order);avoid=tk.BooleanVar(value=self.avoid);exclusive=tk.BooleanVar(value=self.exclusive)
  p=row();label(p,'배치 방식');combo(p,mode,MODES_ORDER,10)
  for text,v in [('연속 중복 방지',avoid),('고정 영상은 양 끝에서만',exclusive)]:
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
  weights=self.weights.copy();p=row()
  box=tk.Listbox(p,bg=P,fg=T,font=font,width=60,height=6,selectbackground='#315953',exportselection=False)
  sb=ttk.Scrollbar(p,command=box.yview);box.configure(yscrollcommand=sb.set);box.pack(side='left',fill='x',expand=True);sb.pack(side='left',fill='y')
  def fill(i=0):
   box.delete(0,'end')
   for n,weight in enumerate(weights):box.insert('end',f' {weight:g}×    '+names[n+1])
   if weights:box.selection_set(i);box.see(i)
  fill()
  def change(value):
   if box.curselection():
    i=box.curselection()[0];weights[i]=value;fill(i)
  p=row();label(p,'사용 비중')
  for value in [.5,1,2,3,4]:btn(p,f'{value:g}×',lambda v=value:change(v))
  label(row(),'비중은 중간 컷의 상대 빈도입니다. 중복 방지가 우선합니다.')
  def save():
   indices=[names.index(v.get())-1 for v in pins]
   self.pins=[i if i>=0 else None for i in indices]
   self.weights=weights;self.order=mode.get();self.avoid=avoid.get();self.exclusive=exclusive.get()
   w.destroy();self.summary()
   if self.files:self.refresh((self.list.curselection() or [0])[0])
  p=row();btn(p,'적용',save);btn(p,'취소',w.destroy)
  center(w,self.r)
 def order_config(self):
  return dict(fx=self.fx,fx_rows=self.fx_rows.copy(),zones=self.zones.copy(),order=self.order,avoid=self.avoid,exclusive=self.exclusive,opening=self.pins[0],closing=self.pins[1],weights=self.weights.copy())
 def add(self):
  p=fd.askopenfilenames(parent=self.r,title='영상 추가',filetypes=[('영상','*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),('전체','*.*')])
  if p and self.session:
   try:
    if not self.session.file:raise ValueError('프로젝트를 먼저 선택하세요.')
    self.status.config(text='영상 파일을 프로젝트에 복사 중…');self.r.update_idletasks()
    p=[asset(self.session.file.parent,x) for x in p]
   except Exception as ex:mb.showerror('영상 가져오기',str(ex),parent=self.r);return
  if p:self.files.extend(p);self.refresh(len(self.files)-len(p))
  if p and self.auto.get():self.suggest()
 def refresh(self,i):
  self.list.delete(0,'end')
  self.zones.extend([] for _ in range(len(self.files)-len(self.zones)))
  self.fx_rows.extend([None]*(len(self.files)-len(self.fx_rows)))
  self.weights.extend([1.]*(len(self.files)-len(self.weights)));self.summary()
  for n,p in enumerate(self.files):
   mark=('첫 ' if n==self.pins[0] else '')+('끝 ' if n==self.pins[1] else '')
   if self.weights[n]!=1:mark+=f'{self.weights[n]:g}× '
   if not Path(p).is_file():mark+='[누락] '
   if self.zones[n]:mark+=f'[포인트 {len(self.zones[n])}] '
   c=self.fx_rows[n] or self.fx
   if c.get('car'):mark+='[AI] '
   if self.fx_rows[n] is not None or c['names'] or c['mute']:mark+=('[개별 ' if self.fx_rows[n] else '[전체 ')+str(len(c['names']))+'] '
   self.list.insert('end',f'{n+1:02}  '+mark+Path(p).name)
  if self.files:
   self.list.selection_set(i);self.list.see(i);self.preview()
   # 영상효과 미리보기 갱신
   if hasattr(self,'fx_load'):self.fx_load()
  else:self.frame_image=None;self.thumb.config(image='',text='영상을 추가해 주세요.')
 def layout_split(self,event=None):
  free=max(2,self.split_area.winfo_height()-22)
  limit=min(80,free//2)
  top=max(limit,min(free-limit,round(free*self.split_ratio)))
  self.thumb.place(x=0,y=0,relwidth=1,height=top)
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
  if f is None:return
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
  p=self.files[self.list.curselection()[0]];v=cv.VideoCapture(p);ok,f=v.read();v.release()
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
 def start(self):
  if self.busy:self.status.config(text="분석 또는 음원 준비가 끝나면 다시 눌러 주세요.");return
  winsound.PlaySound(None,0)
  if self.running:self.stop.set();self.status.config(text='취소 중…');return
  o={k:v.get() for k,v in self.var.items()};o['files']=self.files.copy();o.update(volume=self.vol.get(),breakend=self.end.get(),extra=self.extra.get())
  try:
   for k in ['duration','fps','bpm','amount','resolution']:o[k]=int(o[k])
   o['step']=0 if o['step']=='컷 없이' else int(o['step'][0])
  except ValueError:mb.showerror('설정 확인','길이와 BPM은 정수로 입력하세요.',parent=self.r);return
  if self.session:
   try:self.session.save()
   except Exception as ex:mb.showerror('프로젝트 저장 실패',str(ex),parent=self.r);return
  if not o['files']:mb.showinfo('영상 선택','영상을 먼저 추가하세요.',parent=self.r);return
  if any(not Path(f).is_file() for f in o['files']):mb.showerror('영상 누락','원본 파일을 복구하거나 누락된 영상을 제외하세요.',parent=self.r);return
  o['song']=self.vocals.copy()
  o.update(self.order_config());o['watermark']=self.mark.copy()
  if not o['step'] and None not in self.pins and self.pins[0]!=self.pins[1]:
   mb.showinfo('장면 고정','첫 장면과 끝 장면이 다르면 컷 간격을 1~8박으로 선택하세요.',parent=self.r);return
  if o['mode']==MODES[3]:
   if not (self.vocals['enabled'] and self.vocals['arrangement']=='기존 반주 + 보컬 파일' and not self.vocals.get('voice_id')) and not vault().exists() and not DB.is_file():mb.showerror('계정 설정','기존 yt_automation 키 저장소를 찾지 못했습니다.',parent=self.r);return
   if not self.paid_check(o,self.r):return
  self.stop.clear();self.running=True;self.create.config(text='작업 취소');self.open.config(state='disabled');self.bar['value']=0
  def work():
   try:self.q.put(('done',run(o,lambda x:self.q.put(('msg',x)),lambda x:self.q.put(('pct',x)),self.stop.is_set)))
   except InterruptedError:self.q.put(('cancel',None))
   except Exception as e:self.q.put(('error',str(e)[:440]))
  threading.Thread(target=work,daemon=True).start()
 def pump(self):
  while not self.q.empty():
   k,x=self.q.get()
   if k=='suggest':
    self.busy=False;files,res=x
    if self.files!=files:
     if self.auto.get() and self.files:self.suggest()
     else:self.info.set('목록 변경 · 다시 분석하세요')
    elif res:
     picks,why,show_choices=res
     style=picks[0];bpm=PRESETS[style][0]
     if show_choices:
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
    if path:self.var['music'].set(str(path));self.var['mode'].set(MODES[1])
    try:
     winsound.PlaySound(None,0)
     if self.tmp:self.tmp.cleanup()
     self.tmp=tempfile.TemporaryDirectory(dir=self.var['out'].get())
     f=Path(self.tmp.name)/'preview.wav';writeaudio(f,data*self.vol.get()/100)
     winsound.PlaySound(str(f),winsound.SND_FILENAME|winsound.SND_ASYNC)
     self.info.set('생성곡 선택 완료' if path else '미리듣기')
    except Exception:self.info.set('오디오 출력 장치 확인')
   elif k=='msg':self.status.config(text=x)
   elif k=='pct':self.bar['value']=x
   else:
    self.running=False;self.create.config(text='  영상 만들기  ')
    if k=='done':self.result=x;self.open.config(state='normal')
    else:
     self.status.config(text='취소됨' if k=='cancel' else '작업 중단')
     if k=='error':mb.showerror('편집 오류',x,parent=self.r)
  self.r.after(120,self.pump)
 def close(self):
  if self.running:self.stop.set();self.status.config(text='작업 취소 후 창을 닫아 주세요.');return
  if self.busy:self.status.config(text='분석 또는 음원 준비 후 닫아 주세요.');return
  winsound.PlaySound(None,0)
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
   editor=Lyrics(app);editor.v['enabled'].set(True);editor.run(False)
   def finish():
    if editor.busy:root.after(120,finish);return
    if not editor.results:target.write_text(editor.status.get(),encoding='utf8')
    else:
     editor.save()
     assert app.vocals['lyrics'] and app.var['mode'].get()==MODES[3]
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
   import effect_ui
   panel=effect_ui.show(app);root.update_idletasks();panel.destroy()
   o['fx']=dict(effects.clean({}),names=list(effects.NAMES),car=['바퀴','앞뒤 유리','범퍼','헤드라이트','후미등'])
   app.sequencing();root.update_idletasks()
   root.grab_current().destroy()
   o.update(order='AI 자동',opening=0,closing=0,avoid=True)
   library=app.library(root);root.update_idletasks();library.close()
   editor=Editor(app);editor.vars['enabled'].set(True);editor.vars['text'].set('©2026 머스탱');editor.vars['motion'].set('원형 이동');editor.save()
   o['watermark']=app.mark.copy()
   from voice_ui import Voices
   lyrics=Lyrics(app);root.update_idletasks();bank=Voices(lyrics);root.update_idletasks();bank.close();lyrics.close()
   probe='offline-test-1234'
   assert protect(protect(probe,True),False)==probe
   app.options();root.update_idletasks()
   o['style'],o['bpm'],why=recommend(o['files']);o['breakend']=True
   report.write_text(why+' '+str(run(o)),encoding='utf8');root.destroy()
  except Exception:report.write_text(traceback.format_exc(),encoding='utf8')
 else:
  root=tk.Tk();app=UI(root);root.mainloop()

