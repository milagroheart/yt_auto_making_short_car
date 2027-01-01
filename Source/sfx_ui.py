"""Sound effects on the timeline: a lane with one bar per sound, and the window to choose and listen to sounds."""
import tempfile,threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog as fd,ttk
import sfx,soundmeter,timeline
from effect_picker import Slider
from library_ui import center
from music import APP,RATE

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'
LINE=22;LINES=4   # height of one line, and how many lines are shown before bars overlap
HERE,ROW,CUTS='이 클립 시작에 함께','이 클립부터 차례로 이어서','이 클립부터 컷마다 하나씩'

class Speaker:
 """Plays one sound for listening."""
 def __init__(self):self.dir=None
 def stop(self):
  if self.dir:soundmeter.stop();self.dir.cleanup();self.dir=None
 def play(self,x):
  self.stop();self.dir=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
  f=Path(self.dir.name)/'sound.wav';soundmeter.play(f,x)

class SoundLane:
 """Bars below the music. Hidden while there are no sounds."""
 def __init__(self,win,area,cache):
  self.win=win;self.cache=cache;self.grab=None
  self.n=None;self.many=set()   # n = 마지막에 고른 효과음, many = 함께 고른 효과음 번호 모두
  self.name=tk.Label(area,text='효과음',font=(F,11,'bold'),bg=P,fg='#ff9f6b',anchor='w',padx=8);self.name.grid(row=4,column=0,sticky='nsew')
  c=self.canvas=win.noises=tk.Canvas(area,height=LINE,bg='#1b1613',highlightthickness=0);c.grid(row=4,column=1,sticky='ew')
  c.bind('<ButtonPress-1>',self.press);c.bind('<B1-Motion>',self.motion);c.bind('<ButtonRelease-1>',self.release)
  c.bind('<Button-3>',self.menu);c.bind('<Double-Button-1>',self.listen)
  for k in ('Control','Shift'):c.bind(f'<{k}-Double-Button-1>',self.press)   # 빠르게 이어서 눌러도 하나씩 고릅니다
  c.bind('<Motion>',lambda e:c.config(cursor={'b':'sb_h_double_arrow','move':'fleur'}.get(self.find(e)[1],'')))
 @property
 def rows(self):return self.win.tl.get('sounds',[])
 def only(self,n):
  """효과음 하나만 고릅니다. None이면 선택을 모두 풉니다."""
  self.n=n;self.many=set() if n is None else {n}
 def choose(self,rows):
  """효과음 여러 개를 고르고 다음에 할 일을 알려 줍니다."""
  self.many=set(rows)
  if self.n not in self.many:self.n=min(self.many,default=None)
  self.draw()
  if self.many:self.win.msg.set(f'효과음 {len(self.many)}개 선택  ·  막대를 오른쪽 클릭하면 음량을 한꺼번에 바꿉니다.')
 def size(self,r):
  """Length in frames. A missing file is shown one second long."""
  try:return max(1,sfx.frames(r,self.win.tl['fps'],self.cache))
  except (ValueError,OSError):return self.win.tl['fps']
 def lines(self):
  ends=[0]*LINES;out=[0]*len(self.rows)
  for n,r in sorted(enumerate(self.rows),key=lambda q:q[1]['at']):
   k=next((k for k,e in enumerate(ends) if e<=r['at']),ends.index(min(ends)));out[n]=k;ends[k]=max(ends[k],r['at']+self.size(r))
  return out
 def draw(self):
  c=self.canvas;w=self.win;rows=self.rows;px=w.px;c.delete('all')
  # 실행 취소 등으로 없어진 번호는 선택에서 뺍니다
  self.many={n for n in self.many if n<len(rows)}
  if self.n not in self.many:self.n=min(self.many,default=None)
  if not rows:c.grid_remove();self.name.grid_remove();return
  c.grid();self.name.grid();lines=self.lines();h=LINE*(max(lines)+1)
  if int(c.cget('height'))!=h:c.config(height=h);w.layout_later()
  c.configure(scrollregion=(0,0,w.total*px,h))
  for k in w.tl['marks']:c.create_line(k*px,0,k*px,h,fill='#2e2620')
  for n,(r,k) in enumerate(zip(rows,lines)):
   on=n in self.many;a=r['at']*px;b=min(w.total,r['at']+self.size(r))*px;b=max(b,a+6);lost=not r['sound'].startswith('*') and not Path(r['sound']).is_file()
   c.create_rectangle(a+1,k*LINE+2,b-1,(k+1)*LINE-2,fill='#7a2f2f' if lost else '#8a5230' if on else '#5e3a24',outline=A if n==self.n else '#ffffff' if on else '#b3764b',width=2 if on else 1)
   text=('[누락] ' if lost else '')+sfx.label(r['sound'])+(f"  {r['gain']}%" if r['gain']!=100 else '');room=int((b-a-8)/10)
   if room>1:c.create_text(a+5,k*LINE+LINE/2,anchor='w',text=text if len(text)<=room else text[:room-1]+'…',font=(F,9,'bold'),fill=T)
 def find(self,e):
  x=self.canvas.canvasx(e.x);px=self.win.px
  for n,(r,k) in reversed(list(enumerate(zip(self.rows,self.lines())))):
   a=r['at']*px;b=max(a+6,(r['at']+self.size(r))*px)
   if k==int(e.y//LINE) and a-2<=x<=b+3:return n,'b' if b-x<min(8,(b-a)/3) else 'move'
  return None,None
 def listen(self,e):
  """Double-click: hear the sound under the pointer, or add one on an empty place."""
  n,_=self.find(e)
  if n is None:self.win.add_sounds()
  else:self.only(n);self.draw();self.win.hear_sound(self.rows[n])
 def frame(self,x):
  """Frame at x, pulled to a beat close by."""
  px=self.win.px;k=round(x/px);near=min(self.win.tl['marks'],key=lambda m:abs(m-k));return near if abs(near-k)*px<8 else k
 def press(self,e):
  w=self.win;w.w.focus_set();n,part=self.find(e);c=self.canvas
  if e.state&1 and n is not None and self.n is not None:   # Shift: 마지막에 고른 것부터 이 효과음까지 시간 순서로 모두
   a,b=sorted((self.rows[self.n]['at'],self.rows[n]['at']));self.choose({k for k,r in enumerate(self.rows) if a<=r['at']<=b});return
  if n is None or e.state&4:   # Ctrl+클릭은 하나씩 더하거나 빼고, 빈 곳에서 끌면 상자로 고릅니다
   self.grab=dict(band=True,ctrl=bool(e.state&4),n=n,x=c.canvasx(e.x),y=e.y,moved=False);return
  self.only(n)
  w.stop();w.remember();r=self.rows[n];self.grab=dict(part=part,x=self.canvas.canvasx(e.x),at=r['at'],size=self.size(r),moved=False);self.draw()
  w.msg.set('더블클릭하면 들립니다. 끌면 이동하고, 오른쪽 끝을 끌면 길이가 줄어듭니다. 오른쪽 클릭으로 음량과 삭제를, Ctrl+클릭으로 여러 개를 고릅니다.')
 def motion(self,e):
  g=self.grab;w=self.win
  if not g:return
  if g.get('band'):self.band(e);return
  move=self.canvas.canvasx(e.x)-g['x']
  if abs(move)>3:g['moved']=True
  if not g['moved']:return
  r=self.rows[self.n]
  if g['part']=='move':r['at']=max(0,min(w.total-1,self.frame(g['at']*w.px+move)))
  else:
   r['size']=None;whole=self.size(r);size=max(2,self.frame((g['at']+g['size'])*w.px+move)-r['at']);r['size']=size if size<whole else None
  w.msg.set(f"{sfx.label(r['sound'])}  ·  {r['at']/w.tl['fps']:.2f}초부터 {self.size(r)/w.tl['fps']:.2f}초 동안");self.draw()
 def band(self,e):
  """끌어서 그린 상자에 닿은 효과음을 모읍니다."""
  g=self.grab;c=self.canvas;px=self.win.px;x=c.canvasx(e.x)
  if abs(x-g['x'])>6 or abs(e.y-g['y'])>6:g['moved']=True
  if not g['moved']:return
  a,b=sorted((g['x'],x));top,low=sorted((g['y'],e.y));c.delete('band');c.create_rectangle(a,top,b,low,outline=A,dash=(4,3),tags='band')
  g['hit']={n for n,(r,k) in enumerate(zip(self.rows,self.lines())) if r['at']*px<=b and max(r['at']*px+6,(r['at']+self.size(r))*px)>=a and k*LINE<=low and (k+1)*LINE>=top}
 def release(self,e):
  g=self.grab;self.grab=None
  if g and g.get('band'):
   if g['moved']:self.choose(g.get('hit',set())|(self.many if g['ctrl'] else set()))
   elif not g['ctrl']:self.only(None);self.draw()   # 빈 곳을 그냥 누르면 선택을 풉니다
   elif g['n'] is not None:
    n=g['n'];more=n not in self.many
    if more:self.n=n
    self.choose(self.many^{n})
   return
  if g:self.win.forget();self.draw();self.win.warm_soon()
 def menu(self,e):
  n,_=self.find(e)
  if n is None:return
  if n not in self.many:self.only(n)   # 선택한 막대 위에서 누르면 선택한 것 모두에 적용합니다
  self.draw();picks=sorted(self.many);many=len(picks)>1;rows=self.rows;gains={rows[k]['gain'] for k in picks}
  m=tk.Menu(self.canvas,tearoff=0,bg=B,fg=T,activebackground=A,activeforeground=BG,font=(F,11))
  m.add_command(label='▶ 듣기',command=lambda:self.win.hear_sound(rows[n]));m.add_separator()
  head=f'선택한 {len(picks)}개 ' if many else ''
  for v in (25,50,75,100,125,150,200):m.add_command(label=f"{'●' if gains=={v} else '    '} {head}음량 {v}%",command=lambda v=v:self.loud(picks,lambda g:v))
  m.add_separator()
  # 서로의 크기 차이를 지키면서 조금씩 바꿉니다
  for t,v in (('크게',10),('작게',-10)):m.add_command(label=f'     {head}지금보다 10% {t}',command=lambda v=v:self.loud(picks,lambda g:g+v))
  m.add_separator()
  if len(rows)>1:m.add_command(label=f'효과음 {len(rows)}개 모두 선택',command=lambda:self.choose(range(len(rows))))
  if not many:m.add_command(label='복사해서 뒤에 붙이기',command=lambda:self.again(n))
  m.add_command(label=f'{head}삭제',command=lambda:self.delete(picks));m.tk_popup(e.x_root,e.y_root);self.popup=m
 def loud(self,picks,change):
  """고른 효과음의 음량을 한 번에 바꿉니다. Ctrl+Z 한 번으로 모두 되돌립니다."""
  def fn():
   for k in picks:r=self.rows[k];r['gain']=max(0,min(200,change(r['gain'])))
  if self.win.edit(fn) is not False and len(picks)>1:self.win.msg.set(f'효과음 {len(picks)}개의 음량을 바꿨습니다. Ctrl+Z로 되돌릴 수 있습니다.')
 def again(self,n):
  r=self.rows[n];at=r['at']+self.size(r)
  if at<self.win.total:self.win.edit(lambda:self.rows.append(dict(r,at=at)))
 def delete(self,picks):
  def fn():
   self.only(None)
   for k in sorted(picks,reverse=True):del self.rows[k]
   if not self.rows:self.win.tl.pop('sounds')
  self.win.edit(fn);self.win.layout_later()

class Picker(tk.Toplevel):
 """List of sounds. Several can be chosen with Ctrl or Shift and are placed together."""
 def __init__(self,win):
  super().__init__(win.w);self.win=win;self.speaker=Speaker();self.items={};self.title('효과음 넣기');self.transient(win.w);self.configure(bg=P,padx=18,pady=14)
  tk.Label(self,text='넣을 소리를 고르세요. Ctrl이나 Shift로 여러 개를 고를 수 있고, 두 번 클릭하면 들려줍니다.',font=(F,12),bg=P,fg=T).pack(anchor='w',pady=(0,8))
  box=tk.Frame(self,bg=P);box.pack(fill='both',expand=True)
  style=ttk.Style(self);style.configure('Sounds.Treeview',background=BG,fieldbackground=BG,foreground=T,font=(F,12),rowheight=28);style.map('Sounds.Treeview',background=[('selected','#365244')],foreground=[('selected',T)])
  t=self.table=ttk.Treeview(box,columns=('time','use'),show='tree',height=16,selectmode='extended',style='Sounds.Treeview');t.column('#0',width=390);t.column('time',width=80,anchor='e');t.column('use',width=230)
  bar=ttk.Scrollbar(box,command=t.yview);t.configure(yscrollcommand=bar.set);bar.pack(side='right',fill='y');t.pack(side='left',fill='both',expand=True)
  t.tag_configure('group',foreground='#ff9f6b',font=(F,12,'bold'));t.bind('<Double-Button-1>',lambda e:self.hear());t.bind('<<TreeviewSelect>>',lambda e:self.chosen())
  self.info=tk.StringVar();tk.Label(self,textvariable=self.info,font=(F,10),bg=P,fg=A,anchor='w',justify='left',wraplength=720,height=2).pack(fill='x',pady=(6,4))
  row=tk.Frame(self,bg=P);row.pack(fill='x',pady=4)
  self.button(row,'▶ 듣기',self.hear).pack(side='left');self.button(row,'■ 정지',self.speaker.stop).pack(side='left',padx=4);self.button(row,'+ 내 소리 파일',self.files).pack(side='left',padx=(0,14))
  tk.Label(row,text='음량',font=(F,11),bg=P,fg=M).pack(side='left');self.gain=tk.IntVar(value=100);on=tk.BooleanVar(value=True)
  Slider(row,self.gain,on,lambda first:None,lambda:None,P,low=0,high=200).pack(side='left',fill='x',expand=True,padx=4);tk.Label(row,textvariable=self.gain,font=(F,10),width=3,bg=P,fg=M).pack(side='left')
  row=tk.Frame(self,bg=P);row.pack(fill='x',pady=(6,0));tk.Label(row,text='넣을 위치',font=(F,11),bg=P,fg=M).pack(side='left')
  self.where=ttk.Combobox(row,values=(HERE,ROW,CUTS),state='readonly',width=24,font=(F,12));self.where.current(0);self.where.pack(side='left',padx=8)
  self.button(row,'닫기',self.close).pack(side='right');self.go=self.button(row,'선택한 소리 넣기',self.place);self.go.config(bg=A,fg=BG,font=(F,12,'bold'));self.go.pack(side='right',padx=6)
  self.fill();self.chosen();self.protocol('WM_DELETE_WINDOW',self.close);center(self,win.w);self.grab_set()
 def button(self,p,t,fn):return tk.Button(p,text=t,command=fn,font=(F,12),bg=B,fg=T,activebackground='#c6fac4',activeforeground=BG,disabledforeground='#66717c',relief='flat',bd=0,padx=10,pady=4,takefocus=0)
 def fill(self,extra=()):
  t=self.table;t.delete(*t.get_children());self.items={};groups={}
  for name,(group,_) in sfx.BUILT.items():
   if not sfx.ready(name):continue   # 녹음 파일이 없는 PC
   g=groups.get(group) or groups.setdefault(group,t.insert('','end',text=group,open=True,tags=('group',)));self.items[t.insert(g,'end',text=name,values=('','출처 표시 필요 없음'))]='*'+name
  # Own files: those in the sound folder, chosen now, or already on the timeline.
  mine=dict.fromkeys([*sfx.own(),*extra,*(r['sound'] for r in self.win.tl.get('sounds',[]) if not r['sound'].startswith('*'))])
  if mine:
   g=t.insert('','end',text='내 소리 파일',open=True,tags=('group',))
   for f in mine:self.items[t.insert(g,'end',text=Path(f).name,values=('','사용 조건을 직접 확인'))]=f
  self.added=tuple(mine);return {v:k for k,v in self.items.items()}
 def picked(self):return [self.items[k] for k in self.table.selection() if k in self.items]
 def chosen(self):
  n=len(self.picked());self.go.config(text=f'선택한 {n}개 넣기' if n>1 else '선택한 소리 넣기',state='normal' if n else 'disabled')
  self.info.set((f'{n}개 선택  ·  ' if n>1 else '')+(sfx.FREE if all(s.startswith('*') for s in self.picked()) else '내 소리 파일은 그 파일을 받은 곳의 사용 조건을 따릅니다. 업로드하기 전에 상업적 사용이 되는지 확인하세요.'))
 def hear(self):
  rows=self.picked()
  if not rows:return
  try:self.speaker.play(sfx.load(rows[0],self.win.lines.cache)*(self.gain.get()/100))
  except Exception as ex:self.info.set(str(ex)[:140] or '소리를 재생할 수 없습니다.')
 def files(self):
  new=fd.askopenfilenames(parent=self,title='소리 파일 선택 · 여러 개 선택 가능',filetypes=[('소리',' '.join('*'+k for k in sfx.KINDS)),('전체','*.*')])
  if new:self.take([str(f) for f in new])
 def take(self,new):
  at=self.fill((*self.added,*new));self.table.selection_set([at[f] for f in new]);self.table.see(at[new[-1]])
 def place(self):
  w=self.win;tl=w.tl;fps=tl['fps'];cuts=timeline.cuts(tl);start=cuts[w.i];rows=[];how=self.where.get();picks=self.picked();problem=''
  good=[]
  for s in picks:
   try:sfx.load(s,w.lines.cache);good.append(s)
   except (ValueError,OSError) as ex:problem=str(ex)
  if not good:self.info.set(problem or '소리를 고르세요.');return
  gain=self.gain.get()
  if how==CUTS:rows=[sfx.new(good[n%len(good)],k,gain) for n,k in enumerate(cuts[w.i:-1])]
  else:
   for s in good:
    if start>=w.total:break
    rows.append(sfx.new(s,start,gain))
    if how==ROW:start+=sfx.frames(rows[-1],fps,w.lines.cache)
  room=sfx.MOST-len(tl.get('sounds',[]));rows=rows[:room]
  if not rows:self.info.set(f'효과음은 {sfx.MOST}개까지 넣을 수 있습니다.');return
  self.close();w.noise.only(len(tl.get('sounds',[])));w.edit(lambda:tl.update(sounds=tl.get('sounds',[])+rows));w.layout_later()
  w.msg.set(problem[:110] or f'효과음 {len(rows)}개를 넣었습니다. 끌면 이동하고, 오른쪽 클릭으로 음량과 삭제를 고릅니다.')
  if w.auto.get():w.play((cuts[w.i],min(w.total,cuts[w.i]+4*fps)))
 def close(self):self.speaker.stop();self.destroy();self.win.w.grab_set()
