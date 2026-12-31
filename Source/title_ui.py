"""Title editor: a lane with one bar per title, and a strip with the settings of the selected title."""
import tkinter as tk
from tkinter import ttk,colorchooser
import timeline,titles
from effect_picker import Slider

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'
LINE=24;COLORS=('#FFFFFF','#FFE14A','#FF4D4D','#4DE1FF','#A6F4A1','#FF6BD6')

class TitleBox(tk.Frame):
 """Settings strip. Changes go through the timeline window, so they can be undone."""
 def __init__(self,parent,win):
  super().__init__(parent,bg=P,highlightthickness=2,highlightbackground='#5a6672',padx=8,pady=4)
  self.win=win;self.n=None;self.filling=self.typing=False;self.pause=None;self.vars={k:tk.StringVar() for k in titles.CHOICES}
  self.on=tk.BooleanVar(value=True);self.size=tk.IntVar(value=13);self.slant=tk.BooleanVar();self.edge={k:tk.StringVar() for k in 'ab'}
  row=self.line();add=self.button(row,'+ 제목 추가',self.add);add.config(font=(F,11,'bold'),bg=A,fg=BG);add.pack(side='left')
  self.need=[self.button(row,'제목 삭제',self.delete)];self.need[0].pack(side='left',padx=6)
  # Enter starts a new line, Esc or Tab ends typing.
  e=self.entry=tk.Text(row,font=(F,13),bg=B,fg=T,insertbackground=T,relief='flat',bd=0,highlightthickness=0,width=10,height=1,wrap='none',padx=3,pady=4);e.pack(side='left',fill='x',expand=True);self.need.append(e)
  for k in ('<Return>','<KP_Enter>'):e.bind(k,self.new_line)
  for k in ('<Escape>','<Tab>'):e.bind(k,self.leave)
  e.bind('<<Modified>>',self.typed)
  self.combo(row,'글꼴','font',14);self.combo(row,'모양','look',12)
  row=self.line();self.swatches=[]
  tk.Label(row,text='색',font=(F,11),bg=P,fg=M).pack(side='left')
  for c in COLORS:
   b=tk.Button(row,bg=c,activebackground=c,width=2,relief='flat',bd=0,font=(F,8),command=lambda c=c:self.change(color=c),takefocus=0);b.pack(side='left',padx=2);self.need.append(b)
  b=self.button(row,'다른 색',self.pick_color);b.pack(side='left',padx=(2,8));self.need.append(b)
  tk.Label(row,text='크기',font=(F,11),bg=P,fg=M).pack(side='left')
  Slider(row,self.size,self.on,self.drag_size,win.drop_music,P,low=5,high=40).pack(side='left',fill='x',expand=True,padx=3)
  tk.Label(row,textvariable=self.size,font=(F,10),width=3,bg=P,fg=M).pack(side='left')
  q=tk.Checkbutton(row,text='기울임',variable=self.slant,command=lambda:self.change(slant=self.slant.get()),font=(F,11),bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0,takefocus=0);q.pack(side='left',padx=6);self.need.append(q)
  tk.Label(row,text='위치',font=(F,11),bg=P,fg=M).pack(side='left',padx=(4,2))
  for t,y in (('위',24),('가운데',45),('아래',68)):
   b=self.button(row,t,lambda y=y:self.change(x=50,y=y));b.pack(side='left',padx=(0,2));self.need.append(b)
  row=self.line()
  for k,t in (('a','시작'),('b','끝')):
   tk.Label(row,text=t,font=(F,11,'bold'),bg=P,fg=A).pack(side='left',padx=(0 if k=='a' else 10,3))
   for s,d in (('◀',-1),('▶',1)):
    b=self.button(row,s,lambda k=k,d=d:self.nudge(k,d));b.config(repeatdelay=400,repeatinterval=90);b.pack(side='left');self.need.append(b)
    if d<0:tk.Label(row,textvariable=self.edge[k],font=(F,11),width=7,bg=P,fg=T).pack(side='left')
  b=self.button(row,'클립에 맞춤',self.fit);b.pack(side='left',padx=(8,0));self.need.append(b)
  self.combo(row,'줄 모양','bend',11)   # straight, or along a curve
  row=self.line()   # the animations have their own line, because their names are long
  self.combo(row,'나타나기','enter',16);self.combo(row,'사라지기','leave',14);self.combo(row,'움직임','pulse',16)
 def line(self):row=tk.Frame(self,bg=P);row.pack(fill='x',pady=2);return row
 def button(self,p,t,fn):return tk.Button(p,text=t,command=fn,font=(F,10),bg=B,fg=T,activebackground=A,activeforeground=BG,disabledforeground='#66717c',relief='flat',bd=0,padx=7,pady=2,takefocus=0)
 def combo(self,row,text,key,width):
  tk.Label(row,text=text,font=(F,11),bg=P,fg=M).pack(side='left',padx=(8,3))
  c=ttk.Combobox(row,textvariable=self.vars[key],values=titles.CHOICES[key],state='readonly',width=width,font=(F,11));c.pack(side='left')
  c.bind('<<ComboboxSelected>>',lambda e:self.change(True,**{key:self.vars[key].get()}));self.need.append(c)

 # ---- data
 @property
 def rows(self):return self.win.tl.get('titles',[])
 @property
 def row(self):return self.rows[self.n] if self.n is not None and self.n<len(self.rows) else None
 def refresh(self):
  if self.row is None:self.follow(self.win.i)
  r=self.row;self.filling=True;self.typing=False
  for q in self.need:q.config(state=('readonly' if isinstance(q,ttk.Combobox) else 'normal') if r else 'disabled')
  d=r or titles.DEFAULT;fps=self.win.tl['fps']
  for k,v in self.vars.items():
   if v.get()!=d[k]:v.set(d[k])
  self.size.set(d['size']);self.slant.set(d['slant']);self.on.set(bool(r))
  for k,v in self.edge.items():v.set(f'{d[k]/fps:.2f}초' if r else '')
  self.fill(d['text'],bool(r));self.filling=False
 def written(self):return titles.trim(self.entry.get('1.0','end-1c'))
 def fill(self,text,on):
  """Put the text of the selected title into the box. The cursor stays where it is when nothing changed."""
  e=self.entry
  if self.written()!=text:e.config(state='normal');e.delete('1.0','end');e.insert('1.0',text)
  e.config(state='normal' if on else 'disabled',bg=B if on else P);self.fit_box()
 def fit_box(self):
  """The box shows up to three lines. More lines scroll."""
  e=self.entry;n=min(3,int(e.index('end-1c').split('.')[0]))
  if int(e.cget('height'))!=n:e.config(height=n);self.win.layout_later()
 def new_line(self,ev):
  e=self.entry
  if not self.row:return 'break'
  if int(e.index('end-1c').split('.')[0])>=titles.ROWS:self.win.msg.set(f'제목 하나에 {titles.ROWS}줄까지 넣을 수 있습니다.');return 'break'
  if e.tag_ranges('sel'):e.delete('sel.first','sel.last')
  e.insert('insert','\n');e.see('insert');return 'break'
 def leave(self,ev):self.win.w.focus_set();return 'break'
 def look_at(self):
  """Show the selected title in the preview, after it has fully appeared."""
  r=self.row
  if not r:return
  w=self.win;k=(r['a']+r['b'])//2;k=k if r['enter'] in titles.SLOW else min(k,r['a']+round(w.tl['fps']*titles.IN)+1);a,b=timeline.cuts(w.tl)[w.i:w.i+2]
  # A long title is shown over the selected clip, not over the clip where it begins.
  w.peek=max(a,min(b-1,k)) if r['a']<b and r['b']>a else k
 def follow(self,i):
  """Select the title of clip i: one that begins there, else one that is visible there, else none."""
  a,b=timeline.cuts(self.win.tl)[i:i+2];seen=[n for n,r in enumerate(self.rows) if r['a']<b and r['b']>a]
  self.n=next((n for n in seen if self.rows[n]['a']>=a),seen[0] if seen else None)
 def fit(self):
  """Show the title exactly as long as the selected clip. It then moves together with the clip."""
  a,b=timeline.cuts(self.win.tl)[self.win.i:self.win.i+2];self.change(a=a,b=b)
 def change(self,play=False,**new):
  if not self.row:return
  self.win.edit(lambda:self.row.update(new));self.look_at();self.win.still_soon()
  if play and self.win.auto.get():self.win.play((self.row['a'],self.row['b']))
 def add(self):
  w=self.win
  if len(self.rows)>=titles.MOST:w.msg.set(f'제목은 {titles.MOST}개까지 넣을 수 있습니다.');return
  # A new title fills the selected clip and looks like the last one.
  a,b=timeline.cuts(w.tl)[w.i:w.i+2];r=dict(self.row or (self.rows or [titles.DEFAULT])[-1],text='제목 입력',a=a,b=b)
  self.n=len(self.rows);w.edit(lambda:w.tl.update(titles=self.rows+[r]));w.layout_later();self.look_at();w.still_soon()
  self.entry.focus_set();self.entry.tag_add('sel','1.0','end-1c');self.entry.mark_set('insert','end-1c');w.msg.set(f'클립 {w.i+1}의 제목입니다. Enter로 줄을 바꿉니다. 다른 클립을 고르면 그 클립에 따로 넣을 수 있습니다.')
 def delete(self):
  def fn():
   left=self.rows[:self.n]+self.rows[self.n+1:]
   if left:self.win.tl['titles']=left
   else:self.win.tl.pop('titles')
   self.n=None
  if self.row:self.win.peek=None;self.win.edit(fn);self.win.layout_later()
 def typed(self,*_):
  """Typing without a long pause is one undo step."""
  if not self.entry.edit_modified():return
  self.entry.edit_modified(False)   # so that the next letter is reported again
  # Text put in by the program is the same as in the title and is not a change.
  if self.filling or not self.row or self.written()==self.row['text']:return
  w=self.win
  if not self.typing:w.stop();w.remember();self.typing=True
  if self.pause:self.after_cancel(self.pause)
  self.pause=self.after(1500,self.rest)
  self.row['text']=self.written();self.fit_box();self.look_at();w.bars.draw();w.still_soon();w.warm_soon()
 def rest(self):self.pause=None;self.typing=False
 def pick_color(self):
  c=colorchooser.askcolor(self.row['color'],parent=self.win.w,title='글자 색')[1]
  if c:self.change(color=c.upper())
 def drag_size(self,first):
  if not self.row:return
  if first:self.win.stop();self.win.remember()
  else:self.row['size']=self.size.get();self.look_at();self.win.still_soon()
 def place(self,k,at):
  """Move one end to a frame, keeping at least 0.2 seconds."""
  r=self.row;least=max(1,self.win.tl['fps']//5)
  if k=='a':r['a']=max(0,min(r['b']-least,at))
  else:r['b']=min(self.win.total,max(r['a']+least,at))
 def nudge(self,k,d):self.win.edit(lambda:self.place(k,self.row[k]+d));self.look_at();self.win.still_soon()

class TitleLane:
 """Bars between the video lanes and the music. Hidden while there are no titles."""
 def __init__(self,win,area):
  self.win=win;self.grab=None
  self.name=tk.Label(area,text='T  제목',font=(F,11,'bold'),bg=P,fg='#ffe27a',anchor='w',padx=8);self.name.grid(row=2,column=0,sticky='nsew')
  c=self.canvas=win.heads=tk.Canvas(area,height=LINE,bg='#171b16',highlightthickness=0);c.grid(row=2,column=1,sticky='ew')
  c.bind('<ButtonPress-1>',self.press);c.bind('<B1-Motion>',self.motion);c.bind('<ButtonRelease-1>',self.release)
  c.bind('<Double-Button-1>',lambda e:win.titled or win.open_titles());c.bind('<Motion>',lambda e:c.config(cursor={'a':'sb_h_double_arrow','b':'sb_h_double_arrow','move':'fleur'}.get(self.find(e)[1],'')))
 def lines(self):
  """Line of each title, so that titles shown together do not cover each other."""
  ends=[];out=[]
  for r in self.win.tl.get('titles',[]):
   k=next((n for n,e in enumerate(ends) if e<=r['a']),len(ends))
   if k==len(ends):ends.append(0)
   ends[k]=max(ends[k],r['b']);out.append(k)
  return out
 def draw(self):
  c=self.canvas;w=self.win;rows=w.tl.get('titles',[]);px=w.px;c.delete('all')
  if not rows:c.grid_remove();self.name.grid_remove();return
  c.grid();self.name.grid();lines=self.lines();h=LINE*(max(lines)+1)
  if int(c.cget('height'))!=h:c.config(height=h)
  c.configure(scrollregion=(0,0,w.total*px,h))
  for k in w.tl['marks']:c.create_line(k*px,0,k*px,h,fill='#262b22')
  for n,(r,k) in enumerate(zip(rows,lines)):
   on=n==w.words.n;a,b=r['a']*px,r['b']*px
   c.create_rectangle(a+1,k*LINE+2,b-1,(k+1)*LINE-2,fill='#6b5b1e' if on else '#4a4220',outline=A if on else '#8a7a3a',width=2 if on else 1)
   text=' '.join(r['text'].split());room=int((b-a-10)/11)
   if room>1:c.create_text(a+6,k*LINE+LINE/2,anchor='w',text=text if len(text)<=room else text[:room-1]+'…',font=(F,10,'bold'),fill=T)
 def find(self,e):
  x=self.canvas.canvasx(e.x);px=self.win.px
  for n,(r,k) in reversed(list(enumerate(zip(self.win.tl.get('titles',[]),self.lines())))):
   a,b=r['a']*px,r['b']*px
   if k==int(e.y//LINE) and a-3<=x<=b+3:near=min(9,(b-a)/3);return n,'a' if x-a<near else 'b' if b-x<near else 'move'
  return None,None
 def frame(self,x):
  """Frame at x, pulled to a beat close by."""
  px=self.win.px;k=round(x/px);near=min(self.win.tl['marks'],key=lambda m:abs(m-k));return near if abs(near-k)*px<9 else k
 def press(self,e):
  w=self.win;w.w.focus_set();n,part=self.find(e)
  if n is None:return
  w.select(timeline.at(w.tl,max(0,min(w.total-1,int(self.canvas.canvasx(e.x)/w.px)))));w.words.n=n;w.remember();r=w.words.row;self.grab=dict(part=part,x=self.canvas.canvasx(e.x),was=(r['a'],r['b']),moved=False)
  w.words.refresh();w.words.look_at();self.draw();w.still_soon()
 def motion(self,e):
  g=self.grab
  if not g:return
  x=self.canvas.canvasx(e.x);w=self.win;r=w.words.row
  if abs(x-g['x'])>4:g['moved']=True
  if not g['moved']:return
  a,b=g['was'];move=x-g['x']
  if g['part']=='move':s=max(0,min(w.total-(b-a),self.frame(a*w.px+move)));r.update(a=s,b=s+b-a)
  else:w.words.place(g['part'],self.frame((a if g['part']=='a' else b)*w.px+move))
  w.words.refresh();w.words.look_at();self.draw()
 def release(self,e):
  g=self.grab;self.grab=None
  if g:self.win.drop_music()
