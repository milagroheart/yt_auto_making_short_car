"""Timeline window. One lane per source video, one clip per cut, music and beats below."""
import copy,queue,threading,wave
from bisect import bisect_right
import tkinter as tk
from tkinter import ttk,messagebox as mb
from pathlib import Path
import cv2 as cv,numpy as np
from PIL import Image,ImageTk
import aefx,angel,carjump,carzoom,cube,drive,effects,hyper,negative,orbit,part_ui,partcut,plate,preview_copy,quality,relation,scenes,sfx,soundmeter,spin,spot_ui,steps,timeline,titles,warps,wheels
from effect_picker import Board,Slider
from range_ui import RangeBox
from strip_ui import Strip
from music_ui import MusicLanes
from eq_ui import Equalizer
from grade_ui import GradeBox
from title_ui import TitleBox,TitleLane
from plate_ui import PlateBox
from sfx_ui import Picker,SoundLane,Speaker
from main_ui import SideBar
from library_ui import place
from ends_ui import Ends
from timeline_player import Player,Store,FPS,pack,photo
from engine import GRAIN,Composer,read_info,dims,finish_audio,load_audio
from music import RATE

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e'
F='맑은 고딕'
LANES=['#3d6f8f','#7a5a94','#8a6a3b','#3f7d62','#94566a','#5a68a0','#7b7b45','#3c7c82']
RULER=26;GUTTER=150;DIVIDER=6;FRAME=16,16
PLAY_H=1080   # playback is drawn up to this height and enlarged to fit
RIGHT=880   # smallest width for the settings and tracks
LANE_MIN,LANE_BIG,LANE_MAX=27,72,100;THUMB=LANE_MAX-14
HEAD=dict(width=GUTTER,bg=P,highlightthickness=0)

KEPT=('layers','base','titles','sounds','gauge','plate','plate_at','films','marks','beats','duration','audio')   # what the timeline holds besides the clips

class Timeline:
 def __init__(self,app):
  self.many={0}   # numbers of all selected clips. self.i is the main one, shown in the panel
  self.app=app;self.i=0;self.undo=[];self.redo=[];self.mark=None;self.info_cache={};self.thumbs={};self.thumb_pics={}
  self.cache=Store();self.copies=preview_copy.Maker(lambda:self.player.event is not None);self.sound=None;self.warm=None;self.warm_job=None;self.warm_sig=None;self.audio=self.levels=None;self.later=None;self.drag=None;self.scale_px=None;self.lane=52;self.refit=self.glow=None;self.closed=self.started=self.filling=False
  self.told='';self.peek=None   # frame of the title shown in the preview instead of the clip
  self.paused=self.at=None;self.reach=0   # Space로 멈춘 자리(초), 재생 중인 자리(초), 재생이 끝나는 프레임
  self.moving_gauge=None;self.speaker=Speaker();self.asked=None;self.results=queue.Queue();self.wanted=queue.Queue()
  w=self.w=tk.Toplevel(app.r);w.withdraw();w.title('BeatCut   /   타임라인 편집');w.configure(bg=BG,padx=14,pady=10)
  width=min(1480,w.winfo_screenwidth()-60);height=min(960,w.winfo_screenheight()-110)
  # 다른 창처럼 화면 한가운데에 둡니다. 아래에서 보통은 최대화합니다.
  place(w,app.r,(width,height));w.minsize(1100,700)
  self.head=tk.StringVar();self.msg=tk.StringVar(value='클립을 끌면 순서가, 오른쪽 끝을 끌면 길이가 바뀝니다. 여러 개는 Ctrl+클릭이나 빈 곳을 끌어 선택하세요. 왼쪽 영상 이름을 두 번 누르면 선택한 클립이 그 영상으로 바뀝니다.')
  main=self.main=tk.Frame(w,bg=BG);main.pack(fill='both',expand=True)
  self.build_preview(main)
  right=tk.Frame(main,bg=BG);right.pack(side='left',fill='both',expand=True)
  bar=tk.Frame(right,bg=BG);bar.pack(side='bottom',fill='x',pady=(8,0))
  self.maxi=self.btn(bar,'',self.toggle_max);self.maxi.pack(side='left',padx=(0,6))
  # The equalizer stands beside the summary, because the bar below is full in a narrow window.
  top=tk.Frame(right,bg=BG);top.pack(fill='x',pady=(0,4))
  q=self.btn(top,'',self.equalize);q.config(textvariable=app.eq_label,font=(F,10),pady=1);q.pack(side='right')
  tk.Label(top,textvariable=self.head,font=(F,11,'bold'),bg=BG,fg=A).pack(side='left')
  area=self.area=tk.Frame(right,bg=BG);area.pack(fill='both',expand=True)
  self.build_panel(area);self.build_tracks(area)
  self.grip=self.divider(area,'sb_v_double_arrow',self.drag_split,'panel')
  area.bind('<Configure>',lambda e:self.layout());main.bind('<Configure>',lambda e:self.layout_side())
  for text,fn in [('실행 취소  Ctrl+Z',self.undo_last),('앞뒤 붙이기 · 자르기',lambda:(self.stop(),Ends(self))),('다시 자동 배치',self.again)]:self.btn(bar,text,fn).pack(side='left',padx=(0,6))
  self.btn(bar,'이 타임라인으로 영상 만들기',self.export,True).pack(side='right')
  self.btn(bar,'닫기',self.close).pack(side='right',padx=6)
  w.bind('<F11>',lambda e:self.toggle_max());w.bind('<Configure>',self.sized)
  w.bind('<Control-z>',lambda e:self.undo_last());w.bind('<Control-y>',lambda e:self.redo_last());w.bind('<space>',self.toggle)
  w.bind('<Left>',lambda e:self.arrow(e,-1));w.bind('<Right>',lambda e:self.arrow(e,1));w.bind('<Delete>',lambda e:self.writing(e) or self.act('delete'))
  w.bind('<Control-a>',self.pick_all);w.bind('<Escape>',lambda e:self.writing(e) or self.only(self.i))
  w.protocol('WM_DELETE_WINDOW',self.close)
  threading.Thread(target=self.load_thumbs,daemon=True).start()
  w.deiconify()
  if app.tl_view.get('max',True):self.set_max(True)
  # Not transient, because Windows hides the maximize button on transient windows. Come forward when the main window is clicked.
  self.front=app.r.bind('<FocusIn>',lambda e:self.raise_up(),add='+')
  w.update();self.layout_side();self.layout();w.update_idletasks();self.fit_preview();self.started=True;self.sized()
  self.load_wave();self.select(0);self.poll();w.grab_set();w.focus_set()

 # ---- widgets
 def btn(self,p,t,fn,bright=False):
  return tk.Button(p,text=t,command=fn,font=(F,12,'bold' if bright else 'normal'),bg=A if bright else B,fg=BG if bright else T,activebackground='#c6fac4',activeforeground=BG,disabledforeground='#66717c',relief='flat',bd=0,padx=11,pady=5,takefocus=0)
 def label(self,p,t='',color=M,**k):
  return tk.Label(p,text=t,font=(F,11),bg=p['bg'],fg=color,**k)
 def build_preview(self,body):
  left=self.left=tk.Frame(body,bg=P,padx=FRAME[0]//2,pady=FRAME[1]//2,width=300);left.pack(side='left',fill='y');left.pack_propagate(False)
  soundmeter.stereo(left,self.app.loud,bg=P,width=240).pack(side='bottom',fill='x',pady=(8,0))   # 듣는 음량과, 지금 들리는 소리의 왼쪽 · 오른쪽 크기
  box=self.screen=tk.Frame(left,bg='#0b0e11',width=440);box.pack(fill='both',expand=True);box.pack_propagate(False)
  self.pic=None;self.image=tk.Label(box,bg='#0b0e11',fg=M,font=(F,11),bd=0,padx=0,pady=0);self.image.pack(expand=True)
  box.bind('<Configure>',self.screen_changed)
  self.image.bind('<ButtonPress-1>',self.grab_title);self.image.bind('<B1-Motion>',self.drag_title);self.image.bind('<ButtonRelease-1>',self.drop_title)
  self.image.bind('<MouseWheel>',self.wheel);self.image.bind('<Motion>',lambda e:self.image.config(cursor='fleur' if self.on_gauge(e) else ''))
  self.divider(body,'sb_h_double_arrow',self.drag_side,'wide').pack(side='left',fill='y',padx=3)
  self.player=Player(self.w,self.show,self.msg,self.moved,lambda:(self.stop(),self.still(),self.warm_soon()))
 def fit_preview(self):
  """view fills the box at the video's ratio. size is what playback draws, kept smaller so it starts quickly."""
  a,b=dims(self.app.var['ratio'].get(),720);r=min(max(90,self.screen.winfo_width())/a,max(90,self.screen.winfo_height())/b)
  fit=lambda r:(max(2,int(a*r)),max(2,int(b*r)))
  self.view=fit(r);self.size=fit(min(r,PLAY_H/b))
 def screen_changed(self,e):
  if self.refit:self.w.after_cancel(self.refit)
  self.refit=self.w.after(150,self.refresh_preview)
 def refresh_preview(self):
  self.refit=None
  if not self.started:return   # the window is still opening and fits the preview itself
  old=self.view;self.fit_preview()
  if self.view!=old and not self.player.event:self.still_soon()
  self.warm_soon()

 # ---- window size and split
 def is_max(self):
  if self.w.tk.call('tk','windowingsystem')=='x11':return bool(self.w.attributes('-zoomed'))
  return self.w.state()=='zoomed'
 def set_max(self,on):
  if self.w.tk.call('tk','windowingsystem')=='x11':self.w.attributes('-zoomed',on)
  else:self.w.state('zoomed' if on else 'normal')
 def toggle_max(self):self.set_max(not self.is_max())
 def sized(self,e=None):
  if e is not None and e.widget is not self.w:return
  if self.w.state()=='iconic':return
  on=self.is_max();self.maxi.config(text='이전 크기  F11' if on else '최대화  F11')
  if self.started:self.app.tl_view['max']=on
 def raise_up(self):
  if not self.closed and self.w.state()!='iconic' and self.w.grab_current() is self.w:self.w.lift();self.w.focus_set()
 def layout(self):
  """Clip settings above, tracks below. By default the settings get just the height they need."""
  free=self.area.winfo_height()-DIVIDER
  if free<100:return
  lowest=self.tracks.winfo_reqheight()-self.lanes.winfo_reqheight()+2*LANE_MIN;share=self.app.tl_view.get('panel')
  # 끌어 정한 높이가 설정에 필요한 높이보다 크면 빈 곳이 남으므로 필요한 만큼만 씁니다.
  need=self.panel.winfo_reqheight();above=min(need,share*free+self.strip_height()) if share else need
  above=round(max(min(170,max(60,free-lowest)),min(free-lowest,above)))
  self.panel.place(x=0,y=0,relwidth=1,height=above);self.grip.place(x=0,y=above,relwidth=1,height=DIVIDER)
  if (self.ranged or self.graded or self.titled or self.plating) and self.panel.winfo_reqheight()-above>40:self.msg.set('창이 작아 아래 설정이 가려집니다. F11로 최대화하세요.')
  self.tracks.place(x=0,y=above+DIVIDER,relwidth=1,height=free-above)
 def strip_height(self):return sum(b.winfo_reqheight()+6 for b,on in ((self.ranges,self.ranged),(self.grade,self.graded),(self.words,self.titled),(self.plates,self.plating)) if on)
 def divider(self,parent,cursor,drag,name):
  """Thin bar to drag. Double-click returns to the default size."""
  d=tk.Frame(parent,bg='#303946',cursor=cursor,width=DIVIDER,height=DIVIDER)
  d.bind('<Enter>',lambda e:d.config(bg=A));d.bind('<Leave>',lambda e:d.config(bg='#303946'))
  d.bind('<ButtonPress-1>',lambda e:setattr(self,'grip_at',(e.x,e.y)));d.bind('<B1-Motion>',drag)
  d.bind('<Double-Button-1>',lambda e:self.reset(name));return d
 def layout_side(self):
  """The preview uses the full window height, and its column is as wide as the picture."""
  a,b=dims(self.app.var['ratio'].get(),720);total=self.main.winfo_width();side=self.app.tl_view.get('wide')
  full=(self.main.winfo_height()-FRAME[1])*a/b+FRAME[0]
  self.left.config(width=round(max(180,min(full,total-RIGHT,side*total if side else full))))
 def drag_side(self,e):
  self.app.tl_view['wide']=float(max(.05,min(.95,(e.x_root-self.main.winfo_rootx()-self.grip_at[0]-3)/max(1,self.main.winfo_width()))));self.layout_side()
 def drag_split(self,e):
  self.app.tl_view['panel']=float(max(.05,min(.95,(e.y_root-self.area.winfo_rooty()-self.grip_at[1]-self.strip_height())/(self.area.winfo_height()-DIVIDER))));self.layout()
 def reset(self,name):self.app.tl_view.pop(name,None);self.layout();self.layout_side()
 def check(self,p,t,v,fn):
  return tk.Checkbutton(p,text=t,variable=v,command=fn,font=(F,12),bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0,takefocus=0)
 def build_panel(self,parent):
  p=self.panel=tk.Frame(parent,bg=P,padx=12,pady=8)
  row=tk.Frame(p,bg=P);row.pack(fill='x')
  self.title=tk.StringVar();tk.Label(row,textvariable=self.title,font=(F,13,'bold'),bg=P,fg=T).pack(side='left')
  self.source=ttk.Combobox(row,state='readonly',font=(F,12),width=34);self.source.pack(side='right')
  self.source.bind('<<ComboboxSelected>>',lambda e:self.swap());self.label(row,'영상').pack(side='right',padx=6)
  row=tk.Frame(p,bg=P);row.pack(fill='x',pady=6)
  for text,name in [('◀ 앞으로','left'),('뒤로 ▶','right'),('− 1박','shorter'),('+ 1박','longer'),('나누기','split'),('삭제','delete')]:
   self.btn(row,text,lambda n=name:self.act(n)).pack(side='left',padx=(0,4))
  self.pace_btn=self.btn(row,'클립 간격 ▼',self.pace_menu);self.pace_btn.pack(side='left',padx=(0,4))
  # Which video the clips made by 나누기 and 클립 간격 show.
  self.fresh_btn=self.btn(row,'',self.fresh_menu);self.fresh_btn.pack(side='left');self.name_fresh()
  row=tk.Frame(p,bg=P);row.pack(fill='x',pady=(0,6))
  self.where=tk.StringVar();tk.Label(row,textvariable=self.where,font=(F,11),bg=P,fg=M).pack(side='right')
  self.label(row,'사용할 구간').pack(side='left')
  self.strip=Strip(row,self);self.strip.canvas.pack(side='left',fill='x',expand=True,padx=8)   # pictures of the source video
  self.names={k:tk.BooleanVar() for k in effects.NAMES};self.powers={k:tk.IntVar(value=60) for k in effects.NAMES}
  self.power=60;self.interval=tk.IntVar();self.mute=tk.BooleanVar()
  # The range strip and the speed and colour strip open below the effect boxes.
  row=tk.Frame(p,bg=P);row.pack(fill='x');self.ranged=self.graded=self.titled=self.plating=False
  self.ranges_btn=self.btn(row,'구간별',lambda:self.page(not self.ranged));self.ranges_btn.config(font=(F,11,'bold'),pady=2);self.ranges_btn.pack(side='right')
  self.grade_btn=self.btn(row,'속도 · 색',self.open_grade);self.grade_btn.config(font=(F,11,'bold'),pady=2);self.grade_btn.pack(side='right',padx=4)
  self.title_btn=self.btn(row,'제목 글자',self.open_titles);self.title_btn.config(font=(F,11,'bold'),pady=2);self.title_btn.pack(side='right')
  self.plate_btn=self.btn(row,'번호판',self.open_plate);self.plate_btn.config(font=(F,11,'bold'),pady=2);self.plate_btn.pack(side='right',padx=4)
  self.film_btn=self.btn(row,'추가 장면 ▼',self.film_menu);self.film_btn.config(font=(F,11,'bold'),pady=2);self.film_btn.pack(side='right')
  # Turns can be chosen here for the selected clips.
  self.turn_btn=self.btn(row,'회전 ▼',self.turn_menu);self.turn_btn.config(font=(F,11,'bold'),pady=2);self.turn_btn.pack(side='right',padx=4)
  self.about=tk.StringVar();tk.Label(row,textvariable=self.about,font=(F,12,'bold'),bg=P,fg=A).pack(side='left',padx=8)
  board=self.board=Board(p,self.names,self.powers,self.changed,self.drag_power,self.drop_power,resized=self.layout_later);board.pack(fill='x',pady=(3,6));self.build_parts(board.spare);board.arrange()
  self.gauge_btn=tk.Button(board.boxes['비트'],text='위치',command=self.gauge_menu,font=(F,10),bg=B,fg=T,relief='flat',padx=8,pady=0)   # shown while the gauge is on
  # Shown only while a tail light or wheel transition is on.
  self.wheel_btn=tk.Button(board.boxes['비트'],text='바퀴 위치',command=self.place_wheel,font=(F,10),bg=B,fg=T,relief='flat',padx=8,pady=0)   # 바퀴 효과를 켰을 때만 보입니다
  self.spot_btn=tk.Button(board.boxes['전환'],text='위치 지정',command=self.place_part,font=(F,10),bg=B,fg=T,relief='flat',padx=8,pady=0)
  self.ranges=RangeBox(p,self);self.grade=GradeBox(p,self);self.words=TitleBox(p,self);self.plates=PlateBox(p,self)
  row=self.common=tk.Frame(p,bg=P);row.pack(fill='x')
  self.label(row,'간격 (0=항상)').pack(side='left')
  c=ttk.Combobox(row,textvariable=self.interval,values=[0,1,2,4],state='readonly',width=3,font=(F,12));c.pack(side='left',padx=(4,8));c.bind('<<ComboboxSelected>>',lambda e:self.changed())
  # Size of the basic zoom and shake. own holds the values set here, None follows the main window.
  self.own=dict(zoom=None,shake=None);self.moves={};self.moving=tk.BooleanVar(value=True)
  self.auto=tk.BooleanVar(value=True)
  self.btn(row,'모든 클립에 적용',self.everywhere).pack(side='right')
  # With several clips selected this button copies the main clip's settings to them, see select.
  self.same=self.btn(row,'이 영상에 적용',lambda:self.copy_to_many() if len(self.many)>1 else self.whole_video());self.same.pack(side='right',padx=(4,4))
  self.follow=self.btn(row,'기본 효과로',self.inherit);self.follow.pack(side='right')
  self.check(row,'끄기',self.mute,self.changed).pack(side='right',padx=(4,8))
  for k,text in (('zoom','기본 줌'),('shake','흔들림')):
   v=self.moves[k]=tk.IntVar(value=100);self.label(row,text).pack(side='left')
   Slider(row,v,self.moving,lambda first,k=k:self.drag_move(k,first),self.drop_power,P,low=0,high=effects.TOP,mark=100).pack(side='left',fill='x',expand=True,padx=2)
   tk.Label(row,textvariable=v,font=(F,10),width=3,bg=P,fg=M).pack(side='left',padx=(0,4))
 def page(self,on):
  """Open or close the strip for effects on some frames of the clip."""
  self.ranged=on
  if on:self.ranges.pack(fill='x',pady=(0,6),before=self.common)
  else:self.ranges.pack_forget()
  self.select(self.i);self.layout_later()
 def open_grade(self):
  """Open or close the speed and colour strip."""
  self.graded=not self.graded
  if self.graded:self.grade.pack(fill='x',pady=(0,6),after=self.board)
  else:self.grade.pack_forget()
  self.select(self.i);self.layout_later()
 def open_titles(self):
  """Open or close the title strip. While it is open, the text can be dragged in the preview."""
  self.titled=not self.titled
  if self.titled:self.words.pack(fill='x',pady=(0,6),after=self.board);self.words.follow(self.i);self.words.look_at()
  else:self.words.pack_forget();self.peek=None
  self.select(self.i);self.layout_later()
 def open_plate(self):
  """Open or close the strip for the text on the licence plate."""
  self.plating=not self.plating
  if self.plating:self.plates.pack(fill='x',pady=(0,6),after=self.board)
  else:self.plates.pack_forget()
  self.select(self.i);self.layout_later()
  if self.plating:self.plates.entry.focus_set()
 def turned(self):
  """Turn after the shown clip, or None."""
  return next((k for k in relation.TURNS if self.names[k].get()),None)
 def turn_menu(self):
  """Choose how the picture turns into the next clip."""
  m=self.popup=tk.Menu(self.w,tearoff=0,bg=B,fg=T,activebackground=A,activeforeground=BG,selectcolor=A,font=(F,11));self.turn_now=tk.StringVar(value=self.turned() or '')
  for k,text in (('','회전 없음'),(relation.TURNS[0],'회전 매치 컷  (한 바퀴)'),(relation.TURNS[1],'좌우 회전'),(relation.TURNS[2],'위아래 회전'),(relation.TURNS[3],'차 주위 돌기')):
   m.add_radiobutton(label=text,variable=self.turn_now,value=k,command=lambda k=k:self.set_turn(k,(self.shot,*self.others())))
  m.add_separator();m.add_command(label='모든 클립에서 회전 빼기',command=lambda:self.set_turn('',self.tl['shots']))
  m.tk_popup(self.turn_btn.winfo_rootx(),self.turn_btn.winfo_rooty()+self.turn_btn.winfo_height())
 def set_turn(self,name,shots):
  """Give clips this turn, or none. It takes the place of other transitions, because two at once would only be a muddle."""
  o=self.job();gone={*relation.TURNS,*(('휩 팬',carzoom.NAME,carjump.NAME,*partcut.NAMES,warps.JUMP,warps.FALL,negative.BURST,negative.MELT,negative.REPLAY,*angel.NAMES,*aefx.OUT) if name else ())};rows=[]
  for s in shots:
   c=timeline.config(o,s);names=[k for k in c['names'] if k not in gone]+([name] if name else [])
   if set(names)!=set(c['names']):rows.append((s,timeline.override({**c,'names':names,'powers':{**c['powers'],**({name:c['powers'].get(name,80)} if name else {})}})))
  if not rows:self.msg.set('바꿀 클립이 없습니다.');return
  def fn():
   for s,cfg in rows:s['effects']=cfg
  if not self.edit(fn):return
  alone=name and self.i==len(self.tl['shots'])-1 and len(shots)==1
  self.msg.set('마지막 클립 뒤에는 이어질 장면이 없어 회전이 보이지 않습니다.' if alone else f'클립 {len(rows)}개에 {name}을(를) 넣었습니다. 컷을 넘어갈 때 보입니다.' if name else f'클립 {len(rows)}개에서 회전을 뺐습니다.')
  # Play one second on each side of the cut.
  if name and not alone and self.auto.get() and self.i+1<len(self.tl['shots']):b=timeline.cuts(self.tl)[self.i+1];fps=self.tl['fps'];self.play((max(0,b-fps),min(self.total,b+fps)))
 def film_menu(self):
  """Switch the extra scenes on and off, add the visualizer, or remove them."""
  rows=self.tl.get('films',[])   # 장면이 없어도 비주얼라이저를 넣을 수 있게 메뉴를 엽니다
  m=self.popup=tk.Menu(self.w,tearoff=0,bg=B,fg=T,activebackground=A,activeforeground=BG,selectcolor=A,font=(F,11));fps=self.tl['fps'];self.film_on=[]
  def flip(n):self.edit(lambda:self.tl['films'][n].update(on=not self.tl['films'][n]['on']))
  for n,r in enumerate(rows):
   v=tk.BooleanVar(value=r['on']);self.film_on.append(v);m.add_checkbutton(label=f"{hyper.KINDS[r['kind']]}   {r['a']/fps:.1f}~{(r['a']+r['n'])/fps:.1f}초",variable=v,command=lambda n=n:flip(n))
  if rows:m.add_separator()
  m.add_command(label='비주얼라이저 넣기…',command=self.add_visual)
  if any(r['kind']=='intro' for r in rows):m.add_command(label='인트로의 차 · 배경색 바꾸기…',command=self.remake_intro)
  if rows:m.add_command(label='추가 장면 모두 빼기',command=lambda:self.edit(lambda:self.tl.pop('films') and None))
  m.tk_popup(self.film_btn.winfo_rootx(),self.film_btn.winfo_rooty()+self.film_btn.winfo_height())
 def add_visual(self):
  """음악에 맞춰 움직이는 프랙탈 장면을 맨 앞이나 맨 뒤에 넣습니다 (visual_ui.py)."""
  from visual_ui import Visual
  self.stop();return Visual(self)
 def remake_intro(self):
  """컷과 효과는 두고 인트로만 다른 차나 배경색으로 다시 만듭니다 (intro_ui.py)."""
  from intro_ui import Remake
  self.stop();return Remake(self)
 def name_plate(self):
  on=plate.active(self.tl,self.shot)
  self.plate_btn.config(text=f"번호판{' ●' if on else ''}  {'▲' if self.plating else '▼'}",bg=A if self.plating else B,fg=BG if self.plating else T)
 # ---- place of the rpm gauge
 def gauged(self):return self.names[drive.GAUGE].get() or any(r['name']==drive.GAUGE for r in self.shot.get('ranges',[]))
 def on_gauge(self,e):
  """True when the pointer is over the gauge in the preview."""
  if not self.gauged():return False
  x,y,n,_=drive.place(*self.view,self.tl.get('gauge'));return x<=e.x<=x+n and y<=e.y<=y+n
 def gauge_spot(self):
  """Place in use, also when it was never changed."""
  if self.tl.get('gauge'):return dict(self.tl['gauge'])
  w,h=self.view;x,y,n,_=drive.place(w,h);return dict(x=round((x+n/2)/w*100,1),y=round((y+n/2)/h*100,1),size=100)
 def show_gauge(self):
  if self.gauged():self.gauge_btn.place(relx=1,y=0,anchor='ne')
  else:self.gauge_btn.place_forget()
 def set_gauge(self,**new):
  d=drive.clean({**self.gauge_spot(),**new});self.edit(lambda:self.tl.update(gauge=d))
 def usual_gauge(self):
  if self.tl.get('gauge'):self.edit(lambda:self.tl.pop('gauge') and None)
 def gauge_menu(self):
  m=self.popup=tk.Menu(self.w,tearoff=0,bg=B,fg=T,activebackground=A,activeforeground=BG,font=(F,11));l,t,r,b=titles.SAFE;wide,high=self.view;half=drive.place(wide,high,self.gauge_spot())[2]/2
  # Keep the whole gauge inside the part that YouTube and TikTok buttons leave free.
  xs=(l*100+half/wide*100,50,r*100-half/wide*100);ys=(t*100+half/high*100,45,b*100-half/high*100)
  for i,row in enumerate(('위','가운데','아래')):
   for j,side in enumerate(('왼쪽','가운데','오른쪽')):m.add_command(label='한가운데' if i==j==1 else f'{side} {row}',command=lambda x=xs[j],y=ys[i]:self.set_gauge(x=x,y=y))
   m.add_separator()
  size=self.gauge_spot()['size']
  for v in (60,80,100,130,160,200):m.add_command(label=f"{'●' if v==size else '    '} 크기 {v}%",command=lambda v=v:self.set_gauge(size=v))
  m.add_separator();m.add_command(label='처음 위치와 크기로',command=self.usual_gauge)
  m.tk_popup(self.gauge_btn.winfo_rootx(),self.gauge_btn.winfo_rooty()+self.gauge_btn.winfo_height());self.msg.set('미리보기에서 계기판을 끌어 옮기고, 그 위에서 마우스 휠로 크기를 바꿀 수도 있습니다.')
 def wheel(self,e):
  if self.on_gauge(e):self.set_gauge(size=self.gauge_spot()['size']+(10 if e.delta>0 else -10))
 # ---- sound effects
 def add_sounds(self):self.stop();Picker(self)
 def hear_sound(self,r):
  self.stop()
  try:
   x=sfx.load(r['sound'],self.lines.cache);n=len(x) if r['size'] is None else min(len(x),r['size']*RATE//self.tl['fps']);self.speaker.play(x[:n]*(r['gain']/100))
  except Exception as ex:self.msg.set(str(ex)[:120])
 def grab_title(self,e):
  if self.on_gauge(e):
   self.stop();d=self.gauge_spot();self.remember();self.moving_gauge=e.x,e.y,d;return
  r=self.words.row
  if not self.titled or not r or self.peek is None:return
  self.stop();self.remember();self.held=e.x,e.y,r['x'],r['y']
 def drag_title(self,e):
  if self.moving_gauge:
   x,y,d=self.moving_gauge;w,h=self.view;self.tl['gauge']=drive.clean(dict(d,x=d['x']+100*(e.x-x)/w,y=d['y']+100*(e.y-y)/h))
   if not self.later:self.still_soon()
   return
  if not getattr(self,'held',None):return
  x,y,a,b=self.held;w,h=self.view;r=self.words.row
  r['x']=max(0,min(100,round(a+100*(e.x-x)/w)));r['y']=max(0,min(100,round(b+100*(e.y-y)/h)))
  # Snap to the middle.
  if abs(r['x']-50)<3:r['x']=50
  if not self.later:self.still_soon()
 def drop_title(self,e):
  if self.moving_gauge:
   moved=max(abs(e.x-self.moving_gauge[0]),abs(e.y-self.moving_gauge[1]))>2;self.moving_gauge=None
   if not moved and self.undo:self.restore(self.undo.pop())
   else:self.forget();self.select(self.i);return
  if getattr(self,'held',None):self.held=None;self.forget();self.select(self.i)
 def layout_later(self):self.w.after_idle(lambda:self.closed or (self.w.update_idletasks(),self.layout()))   # 높이 계산이 끝난 뒤에 나눕니다
 def build_parts(self,box):
  """Car lights. They belong to the source video, so every clip cut from it shares them."""
  color=box.cget('highlightbackground');small=(F,10)
  head=tk.Frame(box,bg=P);head.pack(fill='x')
  tk.Label(head,text='차량 부위 점등',font=(F,11,'bold'),bg=P,fg=color).pack(side='left')
  self.lit=tk.BooleanVar();self.light=tk.IntVar(value=60)
  tk.Label(head,textvariable=self.light,font=(F,9),width=3,bg=P,fg=M,anchor='e').pack(side='right')
  Slider(head,self.light,self.lit,self.drag_light,self.drop_power,P,high=effects.TOP,mark=100).pack(side='left',fill='x',expand=True,padx=(4,2))
  row=tk.Frame(box,bg=P);row.pack(fill='x',pady=2);self.part_btns=[]
  for n,(text,fn) in enumerate([('부위 지정',self.draw_parts),('AI 자동 인식',self.find_parts)]):
   b=self.btn(row,text,fn);b.config(font=small,padx=4,pady=2);b.pack(side='left',fill='x',expand=True,padx=(0 if n==0 else 4,0));self.part_btns.append(b)
  self.part_note=tk.StringVar();note=tk.Label(box,textvariable=self.part_note,font=(F,9),bg=P,fg=M,justify='left',anchor='nw',height=2);note.pack(fill='both',expand=True)
  box.bind('<Configure>',lambda e:note.config(wraplength=max(60,e.width-16)))
 def build_tracks(self,parent):
  box=self.tracks=tk.Frame(parent,bg=BG)
  tool=tk.Frame(box,bg=BG);tool.pack(fill='x',pady=(6,0))
  for text,k in [('+',1.4),('맞춤',0),('−',1/1.4)]:self.btn(tool,text,lambda v=k:self.zoom(v)).pack(side='right',padx=(4,0))
  self.label(tool,'확대').pack(side='right')
  self.tall_btn=self.btn(tool,'',self.toggle_tall);self.tall_btn.pack(side='right',padx=(4,12));self.name_tall()
  self.btn(tool,'▶ 전체',lambda:self.play('all'),True).pack(side='left')
  for text,fn in [('▶ 여기부터',lambda:self.play('onward')),('▶ 이 클립',self.play),('정지',self.stop)]:self.btn(tool,text,fn).pack(side='left',padx=(4,0))
  auto=self.check(tool,'바꾸면 바로 재생',self.auto,lambda:None);auto.config(bg=BG,activebackground=BG,font=(F,11));auto.pack(side='left',padx=(8,0))
  tk.Label(tool,textvariable=self.msg,font=(F,11),bg=BG,fg=A,anchor='w').pack(side='left',fill='x',expand=True,padx=12)
  bar=tk.Frame(box,bg=BG);bar.pack(side='bottom',fill='x',pady=(4,0))
  area=tk.Frame(box,bg=BG);area.pack(fill='both',expand=True,pady=(4,0));area.columnconfigure(1,weight=1);area.rowconfigure(1,weight=1)
  # The ruler and music stay in view while the lanes scroll.
  self.gutter=tk.Canvas(area,height=2*LANE_MIN,**HEAD);self.gutter.grid(row=1,column=0,sticky='ns')
  self.ruler=tk.Canvas(area,height=RULER,bg='#151a20',highlightthickness=0);self.ruler.grid(row=0,column=1,sticky='ew')
  self.lanes=tk.Canvas(area,height=2*LANE_MIN,bg='#12161b',highlightthickness=0);self.lanes.grid(row=1,column=1,sticky='nsew')
  self.bars=TitleLane(self,area)   # also creates self.heads
  self.lines=MusicLanes(self,area,bar)   # also creates self.music
  tk.Label(area,text='시간',font=(F,10),bg=P,fg=M,anchor='w',padx=8).grid(row=0,column=0,sticky='nsew')
  self.vbar=SideBar(area,self.yview);self.vbar.grid(row=1,column=2,sticky='ns')
  self.noise=SoundLane(self,area,self.lines.cache)   # also creates self.noises
  self.hbar=ttk.Scrollbar(area,orient='horizontal',command=self.xview);self.hbar.grid(row=5,column=1,sticky='ew')
  self.lanes.configure(yscrollcommand=lambda a,b:self.scrolled(self.vbar,a,b),xscrollcommand=lambda a,b:self.scrolled(self.hbar,a,b))
  self.lanes.bind('<Configure>',lambda e:self.draw())
  self.lanes.bind('<ButtonPress-1>',self.press);self.lanes.bind('<B1-Motion>',self.motion);self.lanes.bind('<ButtonRelease-1>',self.release)
  # A quick second Ctrl or Shift click selects like the first one instead of playing.
  for k in ('Control','Shift'):self.lanes.bind(f'<{k}-Double-Button-1>',self.press)
  self.lanes.bind('<Double-Button-1>',lambda e:self.play());self.lanes.bind('<Motion>',self.hover)
  self.ruler.bind('<ButtonPress-1>',lambda e:self.only(timeline.at(self.tl,self.frame_at(e.x))))
  self.gutter.bind('<Double-Button-1>',self.put_video)
  for c in (self.lanes,self.gutter):
   c.bind('<MouseWheel>',lambda e:self.yview('scroll',-1 if e.delta>0 else 1,'units'))
  for c in (self.lanes,self.ruler,self.music,self.heads,self.noises):c.bind('<Shift-MouseWheel>',lambda e:self.xview('scroll',-1 if e.delta>0 else 1,'units'))

 # ---- data
 @property
 def tl(self):return self.app.timeline
 @property
 def shot(self):return self.tl['shots'][self.i]
 @property
 def total(self):return self.tl['marks'][-1]
 def info(self,path):
  if path not in self.info_cache:self.info_cache[path]=read_info(path)
  return self.info_cache[path]
 def job(self):return self.app.job()
 def state(self):
  """Everything this window can change: clips, music, titles, equalizer, and the effects and car parts of each video.
  마지막 칸은 그때 선택한 클립입니다. 되돌릴 때 그 클립으로 돌아갑니다(steps.py)."""
  a=self.app;return copy.deepcopy((self.tl['shots'],a.fx,a.fx_rows,a.zones,{k:self.tl[k] for k in KEPT if k in self.tl},a.eq,(self.i,self.many)))
 def restore(self,state):
  a=self.app;self.tl['shots'],a.fx,a.fx_rows,a.zones,music,eq,_=copy.deepcopy(state);a.set_eq(eq)
  for k in KEPT:self.tl.pop(k,None)
  self.tl.update(music)
 def remember(self):self.undo.append(self.state());del self.undo[:-60]
 def forget(self):
  if self.undo and steps.same(self.undo[-1],self.state()):self.undo.pop()
 def edit(self,fn):
  """Run one change as a single undo step. A failed change leaves the timeline as it was."""
  self.stop();self.remember()
  try:ok=fn()
  except (ValueError,cv.error) as ex:
   self.restore(self.undo.pop());self.msg.set(str(ex)[:120]);return False
  if ok is False:self.undo.pop()
  self.select(min(self.i,len(self.tl['shots'])-1));return ok is not False
 def undo_last(self):
  if not self.undo:self.msg.set('되돌릴 작업이 없습니다.');return
  now=self.state()
  if not self.fresh_redo(now):self.redo.clear()   # 되돌린 뒤 새로 편집했으면 그 앞의 다시 실행은 버립니다
  old=self.undo.pop();picked=old[steps.SEL];self.redo.append((now,picked));self.step(old,now,picked,False)
 def redo_last(self):
  """Ctrl+Y: 마지막으로 실행 취소한 편집을 다시 합니다."""
  now=self.state()
  if not self.redo or not self.fresh_redo(now):self.redo.clear();self.msg.set('다시 실행할 작업이 없습니다.');return
  # 그 편집을 할 때의 선택을 함께 남겨서, 다시 Ctrl+Z를 눌러도 같은 클립으로 갑니다.
  new,picked=self.redo.pop();self.undo.append(now[:steps.SEL]+(picked,));del self.undo[:-60]
  self.step(new,now,picked,True)
 def fresh_redo(self,now):
  """마지막 실행 취소나 다시 실행 뒤로 편집한 것이 없는지. 클릭처럼 바뀐 것이 없으면 다시 실행을 남겨 둡니다."""
  return self.mark is not None and steps.same(now,self.mark)
 def step(self,new,old,picked,redo):
  """실행 취소와 다시 실행의 공통 부분. 내용을 바꾸고, 바뀐 클립을 선택해 화면을 그리로 옮깁니다."""
  song=self.tl['audio'];self.stop();self.restore(new);to=steps.spot(new,old,picked,redo)
  if new[0]!=old[0]:self.peek=None   # 제목 대신 바뀐 클립을 보여 줍니다
  i,self.many=to or (min(self.i,len(self.tl['shots'])-1),self.many)
  self.select(i);self.mark=self.state()
  more=f' 외 {len(self.many)-1}개' if len(self.many)>1 else '';where=f'클립 {self.i+1}{more} ' if to else ''
  self.msg.set(where+('다시 실행  ·  Ctrl+Z로 되돌립니다.' if redo else '실행 취소  ·  Ctrl+Y로 다시 실행합니다.'))
  if self.tl['audio']!=song:self.load_wave();self.draw()   # the length was changed back
 def load_wave(self):
  """Peak levels for the music lane."""
  self.levels=None
  try:
   with wave.open(self.tl['audio'],'rb') as f:x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)
   parts=np.array_split(np.abs(x[:,0].astype('i4')),1600);v=np.array([q.max() if len(q) else 0 for q in parts],'f')
   self.levels=v/max(1,v.max())
  except (OSError,EOFError,wave.Error,ValueError):self.msg.set('타임라인 음원을 찾을 수 없습니다. 다시 자동 배치를 눌러 주세요.')

 # ---- actions
 def act(self,name):
  tl=self.tl;i=self.i;last=len(tl['shots'])-1
  if name=='delete' and len(self.many)>1:self.delete_many();return
  if name in ('left','right'):
   j=i+(1 if name=='right' else -1)
   if 0<=j<=last and self.edit(lambda:timeline.move(tl,i,j,self.info)):self.only(j)
  elif name in ('shorter','longer'):
   if not self.edit(lambda:timeline.resize(tl,i,1 if name=='longer' else -1,self.info)):
    self.msg.set('1박보다 짧게 만들 수 없습니다.' if name=='shorter' or not last else '옆 클립이 1박이라 더 늘릴 수 없습니다. 옆 클립을 삭제하면 길어집니다.')
  elif name=='split':
   v=self.fresh_row();pool=self.pool() if v is not False else []
   if v is True:pool=[n for n in pool if str(self.app.files[n])!=tl['shots'][i]['file']]
   if self.edit(lambda:timeline.split_other(tl,i,self.app.files,pool,self.info,self.car_starts)):
    self.only(i)
    if v is not False:self.msg.set(f"뒤쪽 클립: {Path(tl['shots'][i+1]['file']).name}" if pool else '쓸 수 있는 다른 영상이 없어 같은 영상으로 나눴습니다.')
   else:self.msg.set('1박 클립은 나눌 수 없습니다.')
  elif name=='delete':
   self.words.n=None   # look again for the title of the selected clip
   if self.edit(lambda:timeline.delete(tl,i,self.info)):self.msg.set('삭제한 시간은 옆 클립이 채웁니다.')
   else:self.msg.set('마지막 남은 클립은 삭제할 수 없습니다.')
 # ---- how often the clips change
 def pace_menu(self):
  """Choose a part of the timeline, then after how many beats its clips change."""
  look=dict(tearoff=0,bg=B,fg=T,activebackground=A,activeforeground=BG,font=(F,11));m=self.popup=tk.Menu(self.w,**look);end=len(self.tl['shots'])-1
  parts=[(f'클립 {self.i+1}부터 끝까지',self.i,end),('처음부터 끝까지',0,end)]
  if len(self.many)>1:parts.insert(0,(f'선택한 구간 (클립 {min(self.many)+1}~{max(self.many)+1})',min(self.many),max(self.many)))
  for text,i,j in parts:
   q=tk.Menu(m,**look);m.add_cascade(label=text,menu=q)
   for n in (1,2,3,4,8):q.add_command(label=f'{n}박마다 바꾸기',command=lambda i=i,j=j,n=n:self.pace(i,j,n))
   q.add_separator();q.add_command(label='점점 빠르게 (4박 → 2박 → 1박)',command=lambda i=i,j=j:self.pace(i,j,'faster'))
   q.add_command(label='음악 세기에 맞춰 자동 (조용하면 4박, 강하면 1박)',command=lambda i=i,j=j:self.pace(i,j,'music'))
  m.tk_popup(self.pace_btn.winfo_rootx(),self.pace_btn.winfo_rooty()+self.pace_btn.winfo_height())
 def car_starts(self,file,span):
  """Parts of a video that show a car, if it was searched before."""
  info=self.info(file);return scenes.starts(scenes.known(file,info),info,span) if self.app.find_cars else []
 def fresh_row(self):
  """True = choose another video, False = go on with the same video, a number = row of the video the user chose."""
  v=self.app.tl_view.get('other',True)
  if isinstance(v,str):return next((n for n,f in enumerate(self.app.files) if str(f)==v and Path(f).is_file()),True)   # a removed video goes back to automatic
  return v
 def name_fresh(self):
  v=self.fresh_row();name='자동' if v is True else '이어서' if v is False else f'{v+1:02d} {Path(self.app.files[v]).stem}'
  self.fresh_btn.config(text='새 클립: '+(name if len(name)<13 else name[:12]+'…')+' ▼')
 def fresh_menu(self):
  """Choose the video for new clips."""
  m=self.popup=tk.Menu(self.w,tearoff=0,bg=B,fg=T,activebackground=A,activeforeground=BG,selectcolor=A,font=(F,11))
  now=self.fresh_row();self.fresh_now=tk.StringVar(value=repr(now))
  def add(text,key,value):m.add_radiobutton(label=text,variable=self.fresh_now,value=repr(key),command=lambda:(self.app.tl_view.__setitem__('other',value),self.name_fresh()))
  add('자동 (덜 쓰인 다른 영상)',True,True);add('같은 영상 이어서',False,False);m.add_separator()
  for n,f in enumerate(self.app.files):
   if Path(f).is_file():add(f'{n+1:02d}  {Path(f).name}',n,str(f))
  m.tk_popup(self.fresh_btn.winfo_rootx(),self.fresh_btn.winfo_rooty()+self.fresh_btn.winfo_height())
 def pool(self):
  """Rows of the videos that new clips can use. Videos fixed to the first or last scene are left out, like in the automatic arrangement."""
  v=self.fresh_row()
  if type(v)==int:return [v]
  o=self.job();rows=[n for n,f in enumerate(self.app.files) if Path(f).is_file()]
  return [n for n in rows if n not in (o.get('opening'),o.get('closing'))] or rows if o.get('exclusive',True) else rows
 def pace(self,i,j,how):
  """Cut clips i to j again. how = beats per clip, 'faster' or 'music'."""
  tl=self.tl;a=sum(s['slots'] for s in tl['shots'][:i]);size=sum(s['slots'] for s in tl['shots'][i:j+1]);o=self.job()
  try:sizes=timeline.faster(size) if how=='faster' else timeline.by_music(tl,a,a+size) if how=='music' else timeline.even(size,how)
  except (OSError,EOFError,wave.Error):self.msg.set('타임라인 음원을 읽을 수 없습니다.');return
  if sizes is None:self.msg.set('이 구간은 음악 세기가 거의 같습니다. 몇 박마다 바꿀지 직접 골라 주세요.');return
  files=self.app.files;pool=self.pool();other=self.fresh_row() is not False
  if not pool and other:self.msg.set('영상 목록에 쓸 수 있는 영상이 없습니다.');return
  before=j-i+1;self.words.n=None
  if not self.edit(lambda:timeline.recut(tl,i,j,sizes,files,pool,self.info,j==len(tl['shots'])-1 and o.get('closing') is not None,self.car_starts,other)):return
  # The new clips stay selected, so effects can be set for all of them at once.
  self.many=set(range(i,i+len(sizes)));self.select(i);self.msg.set(f'클립 {before}개를 {len(sizes)}개로 다시 나눴습니다. Ctrl+Z로 되돌릴 수 있습니다.')
  if self.auto.get():
   c=timeline.cuts(tl);k=c[i];self.play((max(0,k-tl['fps']),min(c[i+len(sizes)],k+8*tl['fps'])))
 # ---- several clips at once
 def only(self,i):
  """Select a single clip."""
  self.many={i};self.select(i)
 def pick_all(self,e):
  if self.writing(e):return
  self.many=set(range(len(self.tl['shots'])));self.select(self.i);return 'break'
 def others(self):
  """Selected clips besides the main one."""
  return [self.tl['shots'][n] for n in sorted(self.many) if n!=self.i]
 def share(self,force=()):
  """Give the other selected clips what was just changed on the main clip, and leave the rest of their settings alone.
  The last undo step holds the main clip as it was before. force = settings to copy even when the main clip already had them."""
  if len(self.many)<2 or not self.undo:return
  o=self.job();before=self.undo[-1][0][self.i];s=self.shot;old=timeline.config(o,before);new=timeline.config(o,s);rows=self.others()
  on=[k for k in new['names'] if k not in old['names']];off=[k for k in old['names'] if k not in new['names']]
  # An effect that was just switched on brings its strength along.
  power={k:effects.power(new,k) for k in effects.NAMES if k in on or effects.power(new,k)!=effects.power(old,k)}
  plain={k:new[k] for k in ('interval','mute','zoom','shake') if new[k]!=old[k]}
  curve=(new['curve'],new['points'])!=(old['curve'],old['points']) or 'curve' in force
  if curve:plain.update(curve=new['curve'],points=new['points'])
  color={k:new['color'].get(k,0) for k in effects.COLORS if 'color' in force or new['color'].get(k,0)!=old['color'].get(k,0)}
  if on or off or power or plain or color:
   for q in rows:
    c=timeline.config(o,q);names=[k for k in c['names'] if k not in off]+on
    q['effects']=copy.deepcopy(timeline.override({**c,'names':names,'powers':{**c['powers'],**power},'color':{**c['color'],**color},**plain}))
  # The points of an own curve only fit the average speed they were made with.
  speed=s.get('speed',100)
  if speed!=before.get('speed',100) or curve and new['curve']==effects.CUSTOM or 'speed' in force:timeline.set_speed(self.tl,rows,speed,self.info)
 def copy_to_many(self):
  """Copy all effect, speed and colour settings of the main clip to the other selected clips."""
  cfg=timeline.override(timeline.config(self.job(),self.shot));rows=self.others()
  def fn():
   for s in rows:s['effects']=copy.deepcopy(cfg)
   timeline.set_speed(self.tl,rows,self.shot.get('speed',100),self.info)
  if self.edit(fn):self.msg.set(f'클립 {self.i+1}의 설정을 선택한 {len(rows)}개에 복사했습니다.')
 def delete_many(self):
  gone=sorted(self.many,reverse=True)
  if len(gone)==len(self.tl['shots']):self.msg.set('모든 클립을 삭제할 수는 없습니다. 하나 이상 남겨 주세요.');return
  self.words.n=None
  def fn():
   for n in gone:timeline.delete(self.tl,n,self.info)
  if self.edit(fn):self.only(min(gone[-1],len(self.tl['shots'])-1));self.msg.set(f'{len(gone)}개를 삭제했습니다. 삭제한 시간은 옆 클립이 채웁니다.')
 def swap(self):
  n=self.source.current();files=self.app.files
  if n<len(files) and str(files[n])!=self.shot['file']:
   self.edit(lambda:timeline.replace(self.tl,self.i,files[n],n,self.info))
 def settings(self):
  names=[k for k,v in self.names.items() if v.get()]
  powers={k:v.get() for k,v in self.powers.items() if k in names or v.get()!=self.power}
  return timeline.override(dict(names=names,power=self.power,powers=powers,interval=self.interval.get(),mute=self.mute.get(),**self.own,**self.grade.values()))
 def drag_move(self,k,first):
  """Zoom or shake slider."""
  if not first:self.own[k]=self.moves[k].get();self.mute.set(False)
  self.drag_power(first)
 def drop_music(self):self.forget();self.select(self.i)
 def drag_power(self,first):
  if first:self.stop();self.remember();self.grade.lines.sel=None
  self.shot['effects']=self.settings();self.still_soon()
 def drop_power(self):
  try:self.share()
  except ValueError as ex:self.restore(self.undo[-1]);self.msg.set(str(ex)[:120])
  self.forget();self.select(self.i)
  if self.auto.get():self.play()
 def changed(self):
  cfg=self.settings();self.grade.lines.sel=None
  self.edit(lambda:(self.shot.update(effects=cfg),self.share())[0])
  if self.auto.get():self.play()
 def inherit(self):
  self.edit(lambda:[s.update(effects=None) for s in (self.shot,*self.others())])
  if self.auto.get():self.play()
 def video(self):
  """Row of this clip's video in the main list, or None if it was removed there."""
  return timeline.row_of(self.app.files,self.shot)
 def set_video(self,i,**new):
  a=self.app;base=effects.clean(a.fx_rows[i] or a.fx)
  # Lights without their own strength follow the shared one, so keep it when that changes.
  a.fx_rows[i]=effects.clean({**base,'light':base['light'] or base['power'],**new})
 def spread(self,shots,rows,main):
  """Make this clip's effects the default of the given videos, so a new arrangement keeps them."""
  full=timeline.config(self.job(),self.shot);cfg={k:full[k] for k in timeline.KEYS};a=self.app;speed=self.shot.get('speed',100)
  def fn():
   for i in rows:self.set_video(i,**copy.deepcopy(cfg))
   if main:a.fx=effects.clean({**a.fx,'light':a.fx.get('light') or a.fx['power'],**cfg})
   for s in shots:s['effects']=None if timeline.row_of(a.files,s) is not None or main else copy.deepcopy(cfg)
   if any(s.get('speed',100)!=speed for s in shots):timeline.set_speed(self.tl,shots,speed,self.info)
  if self.edit(fn):
   self.msg.set(f'{len(shots)}개 클립에 적용했습니다.')
 def everywhere(self):
  self.spread(self.tl['shots'],[i for i,c in enumerate(self.app.fx_rows) if c],True)
 def whole_video(self):
  i=self.video();self.spread([s for s in self.tl['shots'] if s['file']==self.shot['file']],[] if i is None else [i],False)

 # ---- tail light and wheel transitions
 def part_cut(self):
  """Transition of this clip that goes through a car part, and the clip after it."""
  name=next((k for k in partcut.NAMES if self.names[k].get()),None);n=self.i+1
  return (name,self.tl['shots'][n]) if name and n<len(self.tl['shots']) else (None,None)
 def place_part(self):
  name,shot=self.part_cut()
  if not name:return
  self.stop();self.msg.set('AI가 다음 장면에서 부품을 찾는 중…');self.w.update_idletasks()
  def accept(pts):
   spot={k:v for k,v in shot.get('spot',{}).items() if k!=name}
   if pts:spot[name]=dict(start=shot['start'],pts=pts)
   def fn():
    if spot:shot['spot']=spot
    else:shot.pop('spot',None)
   self.edit(fn)
   # Play one second on each side of the cut.
   if self.auto.get():
    b=timeline.cuts(self.tl)[self.i+1];fps=self.tl['fps'];self.play((max(0,b-fps),min(self.total,b+fps)))
  try:spot_ui.choose(self.w,shot,name,accept);self.msg.set('')
  except (ValueError,cv.error) as ex:self.msg.set(str(ex)[:120])
 # ---- 바퀴 리듬 회전, 앞바퀴 조향
 def wheel_names(self,shot=None):
  """이 클립 전체나 구간에 켜 둔 바퀴 효과."""
  shot=shot or self.shot;on=timeline.config(self.job(),shot)['names'];return [k for k in wheels.NAMES if k in on or any(r['name']==k for r in shot.get('ranges',[]))]
 def show_wheel(self):
  """비트 상자 오른쪽 위의 바퀴 위치 단추. 타코미터의 위치 단추가 있으면 그 왼쪽에 둡니다."""
  names=self.wheel_names()
  if not names:self.wheel_btn.place_forget();return
  self.wheel_btn.config(text='바퀴 위치 ●' if any(k in self.shot.get('spot',{}) for k in names) else '바퀴 위치');self.wheel_btn.place(relx=1,x=-self.gauge_btn.winfo_reqwidth()-4 if self.gauged() else 0,y=0,anchor='ne')
 def place_wheel(self):
  """움직일 바퀴를 직접 그립니다. 조향을 켰으면 앞바퀴를, 아니면 돌릴 바퀴를 정합니다."""
  shot=self.shot;name=next((k for k in reversed(wheels.NAMES) if k in self.wheel_names()),None)
  if not name:return
  self.stop()
  def accept(pts):
   spot={k:v for k,v in shot.get('spot',{}).items() if k!=name}
   if pts:spot[name]=dict(start=shot['start'],pts=pts)
   def fn():
    if spot:shot['spot']=spot
    else:shot.pop('spot',None)
   self.edit(fn)
  try:spot_ui.choose(self.w,shot,name,accept)
  except (ValueError,cv.error) as ex:self.msg.set(str(ex)[:120])
 def look_for_part(self):
  """Say in the background when the part is not found, so the user can mark it."""
  name,shot=self.part_cut()
  if not name:self.asked=None;self.spot_btn.place_forget();return
  ask=name,shot['file'],shot['start'],repr(shot.get('spot'))
  if ask==self.asked:return
  self.spot_btn.config(text='위치 지정 ●' if name in shot.get('spot',{}) else '위치 지정',bg=B,fg=T);self.spot_btn.place(relx=1,y=0,anchor='ne')
  self.asked=ask;copy_of=copy.deepcopy(shot)
  def work():
   try:how=partcut.outline(copy_of,name)[1]
   except Exception:return
   if not how:self.results.put(('part',ask))
  threading.Thread(target=work,daemon=True).start()

 # ---- car lights
 def draw_parts(self):
  i=self.video()
  if i is None:return
  self.stop()
  def accept(items):
   def fn():self.app.zones[i]=items
   self.edit(fn);self.after_parts()
  part_ui.draw(self.w,self.app.files[i],self.app.zones[i],accept)
 def find_parts(self):
  i=self.video()
  if i is None:return
  self.stop();self.msg.set('AI가 첫 장면에서 부품을 찾는 중…');self.w.update_idletasks();a=self.app
  def accept(car,pattern,every,items):
   def fn():
    if every:
     a.fx=effects.clean({**a.fx,'car':car,'pattern':pattern})
     for n,c in enumerate(a.fx_rows):
      if c:self.set_video(n,car=car,pattern=pattern)
    else:self.set_video(i,car=car,pattern=pattern)
    if items:a.zones[i]=a.zones[i]+items
   self.edit(fn)
   if items:self.draw_parts()
   else:self.after_parts()
  try:part_ui.recognize(self.w,a.files[i],timeline.config(self.job(),self.shot),accept);self.msg.set('')
  except Exception as ex:self.msg.set(str(ex)[:130])
 def after_parts(self):
  if self.auto.get() and self.lit.get():self.play()
 def drag_light(self,first):
  i=self.video()
  if first:self.stop();self.remember()
  elif i is not None:self.set_video(i,light=self.light.get());self.still_soon()
 def show_parts(self,cfg):
  i=self.video();count=sum(s['file']==self.shot['file'] for s in self.tl['shots']);n=len(self.app.zones[i]) if i is not None else 0
  self.light.set(cfg['light'] or cfg['power']);self.lit.set(bool(n or cfg['car']))
  for b in self.part_btns:b.config(state='disabled' if i is None else 'normal')
  on=([f'직접 지정 {n}곳'] if n else [])+([f"AI {len(cfg['car'])}종 {cfg['pattern']}"] if cfg['car'] else [])
  self.part_note.set('목록에서 제외된 영상입니다.' if i is None else (' + '.join(on) or '꺼짐')+f'\n이 영상의 클립 {count}개에 함께 적용')
 def again(self):
  if mb.askyesno('다시 자동 배치','현재 편집 내용을 버리고 음악과 장면을 새로 배치할까요?\n추가한 음악과 제목은 남습니다.\nElevenLabs 모드에서는 비용 확인 후 새 음악을 만듭니다.',parent=self.w):
   self.close();self.app.start('plan')
 def export(self):
  self.close();self.app.start('timeline')
 def close(self):
  self.closed=True;self.copies.close();self.strip.close();self.wanted.put(None);self.stop()
  self.cool()
  for job in (self.later,self.refit,self.warm_job):
   if job:self.w.after_cancel(job)
  self.app.r.unbind('<FocusIn>',self.front)
  self.w.after_cancel(self.polling);self.w.destroy();self.app.relabel();self.cache.close()
 def writing(self,e):
  """True while typing a title, when keys must not control the timeline."""
  return type(e.widget) in (tk.Entry,tk.Text)   # the title box has several lines
 def toggle(self,e):
  if self.writing(e):return
  # Space로 멈추면 커서와 화면을 그 자리에 두고, 다시 누르면 그 자리부터 이어서 재생합니다.
  if self.player.event:
   at=self.at;self.stop()
   if at is not None:self.paused=at;self.playhead(at);self.msg.set(f'{at:.1f}초에서 멈춤  ·  Space를 누르면 여기부터 이어서 재생합니다.')
  elif self.paused is not None:
   at=self.paused;k=int(at*FPS+1e-6)*self.tl['fps']//FPS;self.play((k,max(k+1,self.reach)))
   if self.player.event:self.at=at;self.playhead(at)   # 재생을 준비하는 동안에도 커서를 보여 줍니다
  else:self.play('all')
  return 'break'
 def arrow(self,e,d):
  if not isinstance(e.widget,ttk.Combobox) and not self.writing(e):self.only(max(0,min(len(self.tl['shots'])-1,self.i+d)))

 # ---- selection and preview
 def select(self,i):
  """Show a clip in the panel. The other selected clips stay selected as long as this one is among them."""
  self.many={n for n in self.many if n<len(self.tl['shots'])}
  if i not in self.many:self.many={i}
  other=i!=self.i;self.stop();self.i=i
  if other:
   self.peek=None;self.grade.lines.sel=None;self.words.follow(i)
   if self.titled:self.words.look_at()
  s=self.shot;o=self.job()
  self.head.set(f"{self.tl['duration']}초  ·  {len(self.tl['shots'])}개 클립  ·  {self.tl['fps']}fps   |   길이는 '앞뒤 붙이기 · 자르기'에서 바꿉니다.")
  self.filling=True
  files=self.app.files;self.source['values']=[f'{n+1:02}   {Path(f).name}' for n,f in enumerate(files)]
  row=timeline.row_of(files,s)
  self.source.set(self.source['values'][row] if row is not None else Path(s['file']).name+'  (목록에서 제외됨)')
  try:self.info(s['file'])
  except ValueError as ex:self.msg.set(str(ex)[:120])
  self.w.update_idletasks();self.filling=False
  cfg=timeline.config(o,s)
  for k,v in self.names.items():v.set(k in cfg['names'])
  self.power=cfg['power']
  for k,v in self.powers.items():v.set(effects.power(cfg,k))
  self.interval.set(cfg['interval']);self.mute.set(cfg['mute']);self.moving.set(not cfg['mute'])
  self.own={k:cfg[k] for k in self.moves};usual=dict(zoom=o['amount'],shake=o['amount'] if o['shake'] else 0)
  for k,v in self.moves.items():v.set(usual[k] if cfg[k] is None else cfg[k])
  self.about.set('효과  ·  이 클립만 따로 설정' if s['effects'] is not None else '효과  ·  영상의 기본 효과 사용 중')
  group=len(self.many)
  if group>1:self.about.set(f'효과  ·  바꾼 항목을 선택한 {group}개에 함께 적용')
  self.same.config(text=f'선택한 {group}개에 똑같이' if group>1 else '이 영상에 적용')
  self.show_parts(cfg)
  n=len(s.get('ranges',[]));self.ranges_btn.config(text=f"구간별{f' {n}' if n else ''}  {'▲' if self.ranged else '▼'}",bg=A if self.ranged else B,fg=BG if self.ranged else T)
  if self.ranged:self.ranges.refresh()
  self.grade.fill(cfg);self.grade_btn.config(text=f"속도 · 색{' ●' if self.grade.changed() else ''}  {'▲' if self.graded else '▼'}",bg=A if self.graded else B,fg=BG if self.graded else T)
  on=self.turned();self.turn_btn.config(text='회전 ● ▼' if on else '회전 ▼',bg=A if on else B,fg=BG if on else T)
  self.name_plate()
  if self.plating:self.plates.refresh()
  self.lines.fill();self.words.refresh();n=len(self.tl.get('titles',[]))
  self.title_btn.config(text=f"제목 글자{f' {n}' if n else ''}  {'▲' if self.titled else '▼'}",bg=A if self.titled else B,fg=BG if self.titled else T)
  self.follow.config(state='normal' if any(self.tl['shots'][n]['effects'] is not None for n in self.many) else 'disabled')
  self.look_for_part();self.show_gauge();self.show_wheel();self.times();self.draw();self.strip.look();self.strip.draw();self.show_selected();self.still_soon();self.warm_soon()
 def times(self):
  s=self.shot;a,b=timeline.cuts(self.tl)[self.i:self.i+2];fps=self.tl['fps']
  self.title.set(f"클립 {self.i+1}{f' 외 {len(self.many)-1}개' if len(self.many)>1 else ''}   ·   {s['slots']}박   ·   {a/fps:.2f}~{b/fps:.2f}초")
  try:
   rate,count=self.info(s['file']);self.where.set(f"{s['start']/rate:.1f}~{(s['start']+s['frames'])/rate:.1f} / {count/rate:.1f}초")
  except ValueError:self.where.set('읽을 수 없음')
 def stop(self):
  if self.player.event:
   self.msg.set('')
   if not self.closed:self.warm_soon()   # 재생을 멈춘 뒤에도 남은 화면을 이어서 미리 그립니다
  self.player.stop();self.speaker.stop();self.unlight();self.paused=self.at=None
  for c in (self.lanes,self.music,self.ruler,self.heads,self.noises):c.delete('play')
 def still_soon(self):
  self.unlight()
  if self.later:self.w.after_cancel(self.later)
  self.later=self.w.after(90,self.still)
 def unlight(self):
  if self.glow:self.glow.set();self.glow=None
 def light_up(self,o,spot,framed=False):
  """Draw the still again with car lights, in the background because finding the parts takes a while."""
  self.unlight();ev=self.glow=threading.Event();tl=copy.deepcopy(self.tl);size=self.view
  def check():
   if ev.is_set():raise InterruptedError()
  def work():
   try:check();out=next(Composer(o,tl,*size,spot,spot+1,check).frames([spot]))
   except InterruptedError:return
   except Exception as ex:out=str(ex)[:120] or type(ex).__name__
   if framed and not isinstance(out,str):out=self.guide(out)
   self.results.put((ev,out))
  threading.Thread(target=work,daemon=True).start()
 def hit(self,cfg,a,b):
  """First frame in the clip where its effect is on."""
  if not cfg['interval']:return a
  grid=timeline.pulses(self.tl,self.tl['fps'],self.total)
  return next((int(k) for n,k in enumerate(grid) if a<=k<b and n%cfg['interval']==0),None)
 def still(self):
  self.later=None;o=self.job();a,b=timeline.cuts(self.tl)[self.i:self.i+2];cfg=timeline.config(o,self.shot)
  k=self.hit(cfg,a,b);spot=a if k is None else min(b-1,k+round(effects.peek(cfg)*self.tl['fps']))
  if self.ranged:spot=a+min(self.ranges.at,b-a-1)
  # A chosen point of the speed graph shows its moment of the clip.
  dot=self.grade.lines.sel if self.graded else None
  if dot is not None:spot=a+round(self.grade.lines.points()[dot][0]*(b-a-1))
  look=dot is None and self.peek is not None and self.words.row
  if look:spot=min(self.total-1,self.peek)
  # Car lights need tracking or detection, which is too slow for every slider step. They follow in light_up.
  # The licence plate is also looked for in the background. Once it was found, the text is drawn at once.
  full=dict(o,strict=True);marked=plate.active(self.tl,self.tl['shots'][timeline.at(self.tl,spot)]);lit=cfg['car'] or timeline.zones(o,self.shot);o.update(quick=True,zones=[],fx=dict(o['fx'],car=[]),fx_rows=[c and dict(c,car=[]) for c in o['fx_rows']])
  try:
   art=Composer(o,self.tl,*self.view,spot,spot+1);g=next(art.frames([spot]))
  except (ValueError,OSError,cv.error) as ex:self.image.config(image='',text='미리보기를 만들 수 없습니다.');self.msg.set(str(ex)[:120]);return
  if marked:
   s=self.tl['shots'][timeline.at(self.tl,spot)];marked=plate.find(self.tl,s,wait=False) is None
  # 바퀴도 뒤에서 찾고, 찾은 다음에 그립니다.
  s=self.tl['shots'][timeline.at(self.tl,spot)];names=self.wheel_names(s);marked=marked or bool(names) and not wheels.ready(s,names)
  if look:
   self.show(self.guide(g) if self.titled else g)
   if marked:self.light_up(full,spot,self.titled)
   return
  self.show(g)
  if marked or lit and (k is not None or self.ranged):self.light_up(full,spot)
  if (lit or effects.on_beat(cfg['names'])) and k is None:self.msg.set(f"이 클립에는 {cfg['interval']}박 간격에 맞는 박자가 없어 효과가 나오지 않습니다. 간격을 줄이세요.")
  elif o.get('nograin') and GRAIN in (*cfg['names'],*(r['name'] for r in cfg.get('ranges',()))):self.msg.set("메인 화면의 '필름 그레인 빼기'가 켜져 있어 필름 그레인은 나오지 않습니다.")
 def guide(self,g):
  """Thin frame around the area that YouTube and TikTok buttons do not cover. Only in the preview."""
  if self.app.var['ratio'].get()!='9:16':return g
  h,w=g.shape[:2];l,t,r,b=titles.SAFE;g=g.copy();cv.rectangle(g,(round(l*w),round(t*h)),(round(r*w),round(b*h)),(122,226,255),max(1,w//400));return g
 def signatures(self,o,tl):
  """What each clip's picture depends on, so unchanged clips are not drawn again."""
  c=timeline.cuts(tl);shared=[self.size,[o[k] for k in ('fit','amount','shake','flash','bpm')],o['watermark'],o.get('quality'),o.get('nograin'),o.get('deepzoom')]
  sig=[repr((shared,quality.source(s['file'],o.get('quality'),min(self.size)),s['start'],s['frames'],a,b,timeline.config(o,s),timeline.zones(o,s))) for s,a,b in zip(tl['shots'],c,c[1:])]
  sig=[q+repr((s.get('spot'),plate.active(tl,s),plate.active(tl,s) and plate.anchors(tl,s))) for q,s in zip(sig,tl['shots'])]
  # The gear in the gauge counts the clips.
  sig=[q+(f"gear{n%drive.GEARS}{tl.get('gauge')}" if drive.GAUGE in timeline.config(o,s)['names'] or any(r['name']==drive.GAUGE for r in s.get('ranges',[])) else '') for n,(q,s) in enumerate(zip(sig,tl['shots']))]
  # Whip pans, car zooms and part transitions also change the clip after them, and the last clip has none. All but the whip pan show the next clip too.
  joins=[[effects.power(c,k) if k in c['names'] else 0 for k in ('휩 팬',carzoom.NAME,carjump.NAME,*partcut.NAMES,warps.JUMP,warps.FALL,negative.BURST,negative.MELT,negative.REPLAY,*angel.NAMES,spin.NAME,orbit.NAME,*cube.NAMES,*aefx.OUT)] for c in (timeline.config(o,s) for s in tl['shots'])]
  own=sig;sig=[q+(sig[n+1] if any(joins[n][1:]) and n+1<len(sig) else '') for n,q in enumerate(sig)]
  # Turns are finished in the clip after them, so that clip also depends on the one before and on the direction.
  setup=[timeline.config(o,s) for s in tl['shots']];turns=[cube.way(setup,n) or spin.NAME in c['names'] or orbit.NAME in c['names'] for n,c in enumerate(setup)]
  sig=[q+repr((turns[n],turns[n-1] if n else 0))+(own[n-1] if n and turns[n-1] else '') for n,q in enumerate(sig)]
  # Titles and extra scenes that can be seen during the clip.
  text=[[r for r in tl.get('titles',[]) if r['a']<b and r['b']>a]+hyper.active(tl.get('films'),a,b) for a,b in zip(c,c[1:])]
  sig=[q+repr((text[n],joins[n-1] if n else 0,n==len(sig)-1)) for n,q in enumerate(sig)]
  if tl['loop'] and not tl['closed']:sig[-1]+=sig[0]
  return sig
 def frames_for(self,what,warm=False):
  """Frames of a clip, onward (from this clip to the end) or all, and how to draw the missing ones.
  warm = 쉬는 동안 미리 그리기. 선택한 클립부터 그리고, 미리보기용 작은 사본이 다 만들어진 다음에 그 클립을 그립니다."""
  o=self.job()
  tl=copy.deepcopy(self.tl);fps=tl['fps'];a,b=timeline.cuts(tl)[self.i:self.i+2]
  if isinstance(what,tuple):a,b=what
  elif what!='clip':b=self.total
  if what=='all':a=0
  spot=lambda j:j*fps//FPS
  steps=[j for j in range(tl['duration']*FPS) if a<=spot(j)<b]
  sig=self.signatures(o,tl);cuts=timeline.cuts(tl);key={j:sig[max(0,min(len(sig)-1,bisect_right(cuts,spot(j))-1))] for j in steps};cache=self.cache
  def frame(j):
   hit=cache.get(j);return hit[1] if hit and hit[0]==key[j] else None
  todo=[j for j in steps if cache.key(j)!=key[j]]
  def sound():
   x=self.mixed(tl);made=self.audio[0]+repr([o.get(k) for k in ('eq','volume','breakend')]+[tl['beats'],tl['duration']]);now=self.sound
   if now is None or now[0]!=made:now=self.sound=made,finish_audio(o,tl,x)   # 소리 설정이 그대로면 다시 계산하지 않습니다
   return now[1][steps[0]*RATE//FPS:(steps[-1]+1)*RATE//FPS]
  clip=lambda j:max(0,min(len(sig)-1,bisect_right(cuts,spot(j))-1))
  size=self.size;small=dict(o,draft=preview_copy.need(size));here=next((n for n,j in enumerate(todo) if spot(j)>=cuts[self.i]),0) if warm else 0
  def render(check):
   def order(rows):
    last=None
    for j in rows:
     if warm and clip(j)!=last:last=clip(j);self.copies.wait(tl['shots'][last]['file'],check)
     yield spot(j)
   for rows in (todo[here:],todo[:here]):
    if not rows:continue
    art=Composer(small,tl,*size,spot(rows[0]),spot(rows[-1])+1,check,only={clip(j) for j in rows})
    for j,g in zip(rows,art.frames(order(rows))):cache[j]=(key[j],pack(g));yield
  return steps,frame,[j-steps[0] for j in todo],sound,render,sig
 def mixed(self,tl):
  """All music and sounds together, before the equalizer and volume. Mixed again only after the music changed."""
  music=repr([tl.get(k) for k in ('audio','layers','base','sounds')]);now=self.audio
  if now is None or now[0]!=music:now=self.audio=music,load_audio(tl,self.lines.cache)
  return now[1]
 def equalize(self):
  """Open the equalizer. Listening starts at the selected clip."""
  self.stop()
  def source():
   try:o=self.job()
   except ValueError:return '메인 화면의 길이와 BPM을 확인하세요.'
   tl=copy.deepcopy(self.tl);return lambda:self.mixed(tl),lambda x,eq:finish_audio(dict(o,eq=eq),tl,x),timeline.cuts(tl)[self.i]/tl['fps']
  Equalizer(self.w,self.app,source,lambda eq:self.edit(lambda:self.app.set_eq(eq)),self.undo_last,self.redo_last)
 def play(self,what='clip'):
  self.stop();self.cool();last=False
  try:
   long=next(((k,t) for k,t in ((warps.FALL,warps.FALL_INN),(negative.BURST,negative.INN),(negative.MELT,negative.MELT_INN),(negative.REPLAY,0),*((k,angel.INN) for k in angel.NAMES)) if what=='clip' and k in timeline.config(self.job(),self.shot)['names']),None)
   if long:
    # 블랙홀 전환, 빛 폭발 전환, 흐림 겹침 전환, 등장 반복, 다크엔젤 전환은 컷을 넘어가야 끝나므로, 다음 장면이 다 나올 때까지 이어서 보여 줍니다.
    c=timeline.cuts(self.tl);last=self.i+1==len(self.tl['shots'])
    if not last:what=(c[self.i],min(c[self.i+2],c[self.i+1]+round((long[1]+.3)*self.tl['fps'])))
   steps,frame,missing,sound,render,_=self.frames_for(what)
  except ValueError:self.msg.set('메인 화면의 길이와 BPM을 확인하세요.');return
  if steps:self.reach=steps[-1]*self.tl['fps']//FPS+1;self.player.start(steps,frame,missing,sound,render)
  if last:self.msg.set('마지막 클립 뒤에는 이어질 장면이 없어 '+long[0]+'이 보이지 않습니다. 앞 클립에 켜세요.')
 def cool(self):
  if self.warm:self.warm.set();self.warm=None
 def warm_soon(self):
  if self.warm_job:self.w.after_cancel(self.warm_job)
  self.warm_job=self.w.after(1200,self.warm_up)
 def warm_up(self):
  """Draw missing frames in the background while idle, so full playback starts sooner."""
  self.warm_job=None
  if self.player.event or self.drag:self.warm_soon();return
  # 긴 영상은 선택한 클립부터 90초만 미리 그립니다. 전체를 재생하면 나머지는 그때 그립니다.
  what='all';most=90*self.tl['fps']
  if self.total>most:a=max(0,min(timeline.cuts(self.tl)[self.i],self.total-most));what=(a,a+most)
  try:_,_,missing,_,render,sig=self.frames_for(what,True)
  except ValueError:return
  # 4K 원본은 읽는 데 오래 걸려 작은 사본을 만들어 둡니다. 선택한 클립의 영상부터 차례로 만듭니다.
  shots=self.tl['shots'];level=self.app.var['quality'].get()
  self.copies.want([f for f,ai in (quality.source(s['file'],level,min(self.size)) for s in shots[self.i:]+shots[:self.i]) if not ai],preview_copy.need(self.size))
  sig=what,sig
  if not missing or self.warm and sig==self.warm_sig:return
  self.cool();ev=self.warm=threading.Event();self.warm_sig=sig
  def check():
   if ev.is_set():raise InterruptedError()
  def work():
   # Playback reports any problem to the user, so a failed warm-up stays quiet.
   try:
    for _ in render(check):pass
   except Exception:pass
  threading.Thread(target=work,daemon=True).start()
 def show(self,img):
  # Reusing one picture is several times faster than making a new one for every frame.
  if img.shape[1::-1]!=self.view:img=cv.resize(img,self.view,interpolation=cv.INTER_LINEAR)
  if self.pic is None or (self.pic.width(),self.pic.height())!=self.view:self.pic=ImageTk.PhotoImage('RGB',self.view,master=self.w)
  self.pic.paste(Image.fromarray(cv.cvtColor(img,cv.COLOR_BGR2RGB)));self.image.config(image=self.pic,text='')
 def playhead(self,t):
  """재생 위치를 나타내는 수직선을 모든 줄에 그립니다."""
  x=t*self.tl['fps']*self.px
  for c,h in ((self.lanes,9999),(self.music,999),(self.heads,999),(self.noises,999),(self.ruler,RULER)):
   c.delete('play');c.create_line(x,0,x,h,fill='#ffffff',width=2,tags='play')
 def moved(self,t):
  self.at=t;x=t*self.tl['fps']*self.px;view=self.lanes.winfo_width();left=self.lanes.canvasx(0)
  if not left<=x<=left+view:self.xview('moveto',max(0,x-view*.1)/(self.total*self.px))
  self.playhead(t)
  a,b=timeline.cuts(self.tl)[self.i:self.i+2];k=int(t*self.tl['fps'])
  if self.ranged and a<=k<b:self.ranges.mark(k-a)

 # ---- drawing
 @property
 def px(self):
  fit=max(200,self.lanes.winfo_width()-4)/self.total
  return max(fit,self.scale_px or fit)
 def rows(self):
  """One lane for every video of the list, also for those without a clip, then videos that were taken off the list."""
  return list(dict.fromkeys([str(f) for f in self.app.files]+[s['file'] for s in self.tl['shots']]))
 @property
 def tall(self):return self.app.tl_view.get('tall',True)
 def name_tall(self):self.tall_btn.config(text='한눈에 보기' if self.tall else '크게 보기')   # what a click will do
 def toggle_tall(self):
  """Switch between tall lanes with a scroll bar and all lanes at once."""
  self.app.tl_view['tall']=not self.tall;self.name_tall();self.draw();self.w.update_idletasks();self.show_selected()
 def put_video(self,e):
  """Double-click on a name: the selected clip shows that video."""
  n=int(self.gutter.canvasy(e.y)//self.lane);rows=self.rows();i=self.i
  if not 0<=n<len(rows) or rows[n]==self.shot['file']:return
  row=next((k for k,f in enumerate(self.app.files) if str(f)==rows[n]),None)
  if row is not None and self.edit(lambda:timeline.replace(self.tl,i,rows[n],row,self.info)):self.msg.set(f'클립 {i+1}을 {Path(rows[n]).name}(으)로 바꿨습니다.')
 def draw(self,shift=None):
  """shift=(clip, dx) draws a clip while it is being dragged."""
  tl=self.tl;px=self.px;fps=tl['fps'];cuts=timeline.cuts(tl);rows=self.rows();c=self.lanes
  # Lanes grow to fill the space. The large view keeps them tall and scrolls, the other one shrinks them until all fit.
  room=c.winfo_height();LANE=max(LANE_BIG if self.tall else LANE_MIN,min(LANE_MAX,room//len(rows)))
  if LANE!=self.lane:self.lane=LANE;self.thumb_pics={}
  height=max(room,len(rows)*LANE);width=self.total*px;tight=LANE<48
  for q in (c,self.gutter,self.ruler):q.delete('all')
  for q,h in ((c,height),(self.gutter,height),(self.ruler,RULER)):q.configure(scrollregion=(0,0,GUTTER if q is self.gutter else width,h))
  for k in tl['marks']:c.create_line(k*px,0,k*px,height,fill='#1d242c')
  used={s['file'] for s in tl['shots']}
  for n,f in enumerate(rows):
   y=n*LANE;c.create_line(0,y+LANE,width,y+LANE,fill='#252d36')
   lost=not Path(f).is_file()
   name=Path(f).name;self.gutter.create_rectangle(0,y+6,5,y+LANE-6,fill=LANES[n%len(LANES)],width=0)
   self.gutter.create_text(12,y+LANE/2,anchor='w',width=GUTTER-18,font=(F,10),fill='#ff9d8a' if lost else T if f in used else '#74808d',text=('[누락] ' if lost else '')+(name if len(name)<30 else name[:27]+'…'))
  order=sorted(range(len(tl['shots'])),key=lambda n:(n==self.i,n in self.many))
  for n in order:
   s=tl['shots'][n];a,b=cuts[n]*px,cuts[n+1]*px
   if shift and shift[0]==n:a+=shift[1];b+=shift[1]
   row=rows.index(s['file']);y=row*LANE
   c.create_rectangle(a+1,y+4,b-1,y+LANE-4,fill=LANES[row%len(LANES)],outline=A if n==self.i else '#ffffff' if n in self.many else '#0c0f12',width=3 if n in self.many else 1)   # green = main, white = also selected
   pic=self.thumb(s)
   if pic and b-a>pic.width()+34:c.create_image(a+4,y+7,anchor='nw',image=pic)
   off=pic.width()+8 if pic and b-a>pic.width()+34 else 5
   if b-a>off+14:c.create_text(a+off,y+(LANE/2 if tight else 15),anchor='w',text=str(n+1),font=(F,10,'bold'),fill='white')
   # Yellow line: frames with their own effects.
   for r in s.get('ranges',[]):c.create_line(a+2+r['a']*px,y+LANE-7,max(a+5+r['a']*px,a-2+effects.end(r,cuts[n+1]-cuts[n])*px),y+LANE-7,fill='#ffe27a',width=3)
   if s['effects'] is not None and b-a>(off+44 if tight else 14):
    c.create_text(a+off+24 if tight else a+off if b-a>off+14 else a+4,y+(LANE/2 if tight else 34),anchor='w',text='★'+(str(len(s['effects']['names'])) if b-a>off+24 else ''),font=(F,10,'bold'),fill='#ffe27a')
  step=next((v for v in (.5,1,2,5,10,30,60) if v*fps*px>=46),60);t=0   # 60: 10분 영상의 눈금
  while t<=tl['duration']:
   x=t*fps*px;self.ruler.create_line(x,18,x,RULER,fill=M);self.ruler.create_text(x+3,10,anchor='w',text=f'{t:g}초',font=(F,9),fill=M);t+=step
  self.lines.draw();self.bars.draw();self.noise.draw()
  if self.paused is not None:self.playhead(self.paused)   # 확대하거나 다시 그려도 멈춘 커서는 남깁니다
 def thumb(self,s):
  key=(s['file'],s['start']//15)
  if key in self.thumb_pics:return self.thumb_pics[key]
  if key not in self.thumbs:self.thumbs[key]=None;self.wanted.put((key,s['start']))
  g=self.thumbs[key]
  if g is not None:
   k=self.lane-14;g=cv.resize(g,(max(1,g.shape[1]*k//len(g)),k),interpolation=cv.INTER_AREA)
   self.thumb_pics[key]=photo(g,self.w);return self.thumb_pics[key]
 def load_thumbs(self):
  cap=None;path=None
  while True:
   job=self.wanted.get()
   if job is None or self.closed:break
   key,start=job
   if key[0]!=path:
    if cap is not None:cap.release()
    path=key[0];cap=cv.VideoCapture(path)
   cap.set(cv.CAP_PROP_POS_FRAMES,start);ok,f=cap.read()
   if ok:
    h,w=f.shape[:2];self.results.put((key,cv.resize(f,(max(1,min(150,w*THUMB//h)),THUMB),interpolation=cv.INTER_AREA)))
  if cap is not None:cap.release()
 def poll(self):
  fresh=False
  while not self.results.empty():
   key,data=self.results.get()
   if isinstance(key,threading.Event):
    if key.is_set():continue
    if isinstance(data,str):self.msg.set(data)
    elif data.shape[1::-1]==self.view:self.show(data)
   elif key=='strip':self.strip.arrived(*data)
   elif key=='part':
    if data==self.asked:self.spot_btn.config(text='못 찾음 · 위치 지정',bg='#ffe27a',fg=BG)
   else:self.thumbs[key]=data;fresh=True
  if fresh and not self.drag:self.draw()
  # 작은 사본을 만드는 동안에는 몇 개 남았는지 알려 줍니다. 재생 중인 글은 가리지 않습니다.
  text=self.copies.text
  if not self.player.event and text!=self.told:
   if text or self.msg.get()==self.told:self.msg.set(text)
   self.told=text
  if self.plating:self.plates.tell()   # the plate may have been found by the player in the meantime
  self.polling=self.w.after(200,self.poll)
 def zoom(self,k):
  old=self.px;self.scale_px=min(40,old*k) if k else None
  self.draw();self.show_selected()
 def show_selected(self):
  a,b=timeline.cuts(self.tl)[self.i:self.i+2];lo,hi=self.lanes.xview();n=self.total
  if a/n<lo or b/n>hi:self.xview('moveto',max(0,a/n-.02))
  rows=self.rows();r=rows.index(self.shot['file']);top,bottom=self.lanes.yview();count=len(rows)
  if r/count<top-.001 or (r+1)/count>bottom+.001:self.yview('moveto',max(0,(r-(bottom-top>=2/count-.001))/count))   # 한 줄만 보일 때는 그 줄을 맨 위에 둡니다
 def scrolled(self,bar,a,b):
  bar.set(a,b)
  if float(a)<=0 and float(b)>=1:bar.grid_remove()
  else:bar.grid()
 def xview(self,*a):
  for c in (self.lanes,self.ruler,self.music,self.heads,self.noises):c.xview(*a)
 def yview(self,*a):
  for c in (self.lanes,self.gutter):c.yview(*a)

 # ---- mouse
 def frame_at(self,x):return max(0,min(self.total-1,int(self.lanes.canvasx(x)/self.px)))
 def pick(self,e):
  """Clip under the pointer and whether it is held by its right edge."""
  x=self.lanes.canvasx(e.x);y=self.lanes.canvasy(e.y);cuts=timeline.cuts(self.tl);rows=self.rows()
  for n,s in enumerate(self.tl['shots']):
   if rows.index(s['file'])!=int(y//self.lane):continue
   a,b=cuts[n]*self.px,cuts[n+1]*self.px
   if a<=x<=b:return n,b-x<min(9,(b-a)/3) and n<len(cuts)-2
  return None,False
 def hover(self,e):
  if not self.drag:self.lanes.config(cursor='sb_h_double_arrow' if self.pick(e)[1] else '')
 def press(self,e):
  self.w.focus_set();n,edge=self.pick(e);ctrl=bool(e.state&4)
  if e.state&1 and n is not None:   # Shift: everything from the main clip to this one
   self.many=set(range(min(n,self.i),max(n,self.i)+1));self.select(self.i);return
  if n is None or ctrl:   # Ctrl+click or a selection box, decided when the mouse moves
   self.drag=dict(x=self.lanes.canvasx(e.x),y=self.lanes.canvasy(e.y),band=True,ctrl=ctrl,clip=n,moved=False);return
  if n!=self.i or self.player.event or self.peek is not None:self.peek=None;self.select(n)
  self.drag=dict(x=self.lanes.canvasx(e.x),edge=edge,moved=False)
  self.remember()
 def motion(self,e):
  d=self.drag
  if not d:return
  if d.get('band'):self.band(e);return
  x=self.lanes.canvasx(e.x)
  if abs(x-d['x'])>6:d['moved']=True
  if not d['moved']:return
  if d['edge']:
   marks=self.tl['marks'];start=sum(s['slots'] for s in self.tl['shots'][:self.i])
   target=int(np.argmin([abs(k*self.px-x) for k in marks]))
   try:
    if timeline.boundary(self.tl,self.i,target-start-self.shot['slots'],self.info):self.times();self.draw()
   except ValueError as ex:self.msg.set(str(ex)[:120])
  else:self.draw((self.i,x-d['x']))
 def band(self,e):
  """Draw the selection box and mark the clips it touches."""
  d=self.drag;c=self.lanes
  if e.x<0 or e.x>c.winfo_width():self.xview('scroll',-1 if e.x<0 else 1,'units')   # follow the pointer past the edge
  x,y=c.canvasx(e.x),c.canvasy(e.y)
  if abs(x-d['x'])+abs(y-d['y'])>6:d['moved']=True
  if not d['moved']:return
  l,r=sorted((x,d['x']));t,b=sorted((y,d['y']));cuts=timeline.cuts(self.tl);rows=self.rows();d['hit']=set();c.delete('band')
  for n,s in enumerate(self.tl['shots']):
   p,q=cuts[n]*self.px,cuts[n+1]*self.px;top=rows.index(s['file'])*self.lane
   if p<r and q>l and top+4<b and top+self.lane-4>t:d['hit'].add(n);c.create_rectangle(p+1,top+4,q-1,top+self.lane-4,outline='#ffffff',width=3,tags='band')
  c.create_rectangle(l,t,r,b,outline=A,dash=(4,3),tags='band')
 def end_band(self,d):
  self.lanes.delete('band');self.peek=None
  if d['moved']:
   hit=d.get('hit',set())|(self.many if d['ctrl'] else set())
   self.many=hit or {self.i};self.select(self.i if self.i in self.many else min(self.many))
  elif d['clip'] is None:
   if not d['ctrl']:self.only(self.i)
  elif d['clip'] not in self.many:self.many.add(d['clip']);self.select(d['clip'])
  elif len(self.many)>1:   # a second Ctrl+click takes the clip out again
   self.many.remove(d['clip']);self.select(self.i if self.i in self.many else min(self.many,key=lambda n:abs(n-self.i)))
 def release(self,e):
  d=self.drag;self.drag=None
  if not d:return
  if d.get('band'):self.end_band(d);return
  if not d['moved'] or d['edge']:
   self.forget()
   if d['moved']:self.select(self.i)
   elif len(self.many)>1:self.only(self.i)   # a plain click leaves just this clip selected
   return
  j=timeline.at(self.tl,self.frame_at(e.x))
  if j!=self.i:
   try:timeline.move(self.tl,self.i,j,self.info)
   except ValueError as ex:self.restore(self.undo[-1]);self.msg.set(str(ex)[:120]);j=self.i
  self.forget();self.only(j)
