"""Editor for effects that cover only part of a clip. The bar strip shows one clip, frame by frame."""
import tkinter as tk
from tkinter import ttk
import effects,timeline
from effect_picker import Board,Slider
from library_ui import center

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'
TOP=16;PAD=8;LINE=18   # ruler height and side margin of the strip
GROUP={k:title for title,items in effects.GROUPS_UI.items() for k in items}

class RangeBox(tk.Frame):
 def __init__(self,parent,win):
  super().__init__(parent,bg=P,highlightthickness=2,highlightbackground='#5a6672',padx=8,pady=3)
  self.win=win;self.clip=None;self.at=0;self.n=0;self.skip=0;self.grab=None
  # Top row: add, delete and step through single frames.
  row=tk.Frame(self,bg=P);row.pack(fill='x')
  add=self.button(row,'+ 효과 추가',self.choose);add.config(font=(F,11,'bold'),bg=A,fg=BG);add.pack(side='left')
  self.remove=self.button(row,'구간 삭제',self.delete);self.remove.pack(side='left',padx=6)
  self.button(row,'▶',lambda:self.step(1),True).pack(side='right')
  self.now=tk.StringVar();tk.Label(row,textvariable=self.now,font=(F,11,'bold'),width=14,bg=P,fg=T).pack(side='right')
  self.button(row,'◀',lambda:self.step(-1),True).pack(side='right')
  # Copy the ranges to other clips, stretched to their length.
  self.copies=[self.button(row,t,lambda e=every:self.copy(e)) for t,every in (('같은 영상 클립에 복사',False),('모든 클립에 복사',True))]
  for b in self.copies:b.pack(side='left',padx=(0,6))
  self.hint=tk.StringVar();tk.Label(row,textvariable=self.hint,font=(F,10),bg=P,fg=M).pack(side='left',padx=6)
  # Bottom row: values of the selected range.
  row=self.values=tk.Frame(self,bg=P);row.pack(side='bottom',fill='x')
  self.name=ttk.Combobox(row,values=effects.RANGED,state='readonly',width=13,font=(F,11));self.name.pack(side='left')
  self.name.bind('<<ComboboxSelected>>',lambda e:self.rename())
  self.beat=tk.BooleanVar();self.beat_box=tk.Checkbutton(row,text='박자마다',variable=self.beat,command=lambda:self.edit(beat=self.beat.get()),font=(F,11),bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0,takefocus=0)
  self.beat_box.pack(side='right',padx=(8,0))
  self.edge={};self.level={};self.bars={};on=self.on=tk.BooleanVar(value=True)
  for side,title,key in (('a','시작','p'),('b','끝','q')):
   cell=tk.Frame(row,bg=P);cell.pack(side='left',fill='x',expand=True,padx=(12,0))
   self.edge[side]=tk.StringVar();v=self.level[key]=tk.IntVar(value=100)
   tk.Label(cell,text=title,font=(F,11,'bold'),bg=P,fg=A).pack(side='left')
   self.button(cell,'◀',lambda s=side:self.nudge(s,-1),True).pack(side='left',padx=(4,0))
   tk.Label(cell,textvariable=self.edge[side],font=(F,11),width=4,bg=P,fg=T).pack(side='left')
   self.button(cell,'▶',lambda s=side:self.nudge(s,1),True).pack(side='left')
   tk.Label(cell,text='강도',font=(F,10),bg=P,fg=M).pack(side='left',padx=(8,0))
   bar=self.bars[key]=Slider(cell,v,on,lambda first,k=key:self.pull(k,first),win.drop_power,P,low=0,high=effects.TOP,mark=100);bar.pack(side='left',fill='x',expand=True,padx=3)
   tk.Label(cell,textvariable=v,font=(F,10),width=3,bg=P,fg=M,anchor='e').pack(side='left')
  c=self.strip=tk.Canvas(self,bg='#12161b',height=TOP+2*LINE,highlightthickness=0);c.pack(fill='x',pady=(3,0))
  grip=self.grip=tk.Frame(self,bg='#303946',height=5,cursor='sb_v_double_arrow');grip.pack(fill='x',pady=(0,3))
  grip.bind('<Enter>',lambda e:grip.config(bg=A));grip.bind('<Leave>',lambda e:grip.config(bg='#303946'))
  grip.bind('<B1-Motion>',self.stretch);grip.bind('<Double-Button-1>',lambda e:(win.app.tl_view.pop('strip',None),self.refresh()))
  c.bind('<MouseWheel>',lambda e:self.scroll(-1 if e.delta>0 else 1))
  c.bind('<Configure>',lambda e:self.draw());c.bind('<ButtonPress-1>',self.press);c.bind('<B1-Motion>',self.motion);c.bind('<ButtonRelease-1>',self.release)
  c.bind('<Motion>',lambda e:c.config(cursor={'a':'sb_h_double_arrow','b':'sb_h_double_arrow','move':'fleur'}.get(self.find(e)[1],'')))
 def button(self,p,t,fn,hold=False):
  b=tk.Button(p,text=t,command=fn,font=(F,10),bg=B,fg=T,activebackground=A,activeforeground=BG,disabledforeground='#66717c',relief='flat',bd=0,padx=7,pady=2,takefocus=0)
  if hold:b.config(repeatdelay=400,repeatinterval=90)
  return b

 # ---- data. Frame numbers are counted from the start of the clip and shown from 1.
 @property
 def rows(self):return self.win.shot.get('ranges',[])
 @property
 def size(self):a,b=timeline.cuts(self.win.tl)[self.win.i:self.win.i+2];return b-a
 @property
 def row(self):return self.rows[self.n] if self.n<len(self.rows) else None
 def refresh(self):
  """Show the clip selected in the timeline."""
  if self.clip!=self.win.i:self.clip=self.win.i;self.at=self.n=self.skip=0
  self.at=min(self.at,self.size-1);self.n=max(0,min(self.n,len(self.rows)-1));self.fill()
  # The strip grows with the number of ranges, up to five lines, unless its height was set by dragging.
  own=self.win.app.tl_view.get('strip');h=TOP+LINE*(max(1,round(own*100)) if own else max(2,min(5,len(self.rows))))
  if int(self.strip.cget('height'))!=h:self.strip.config(height=h);self.win.layout_later()
  self.draw()
 def fill(self):
  r=self.row;self.now.set(f'프레임 {self.at+1} / {self.size}');[b.config(state='normal' if r else 'disabled') for b in (self.remove,*self.copies)]
  self.hint.set('' if r else '효과를 고르면 지금 프레임부터 넣습니다.')
  if not r:self.values.pack_forget();return
  self.values.pack(side='bottom',fill='x',before=self.strip)
  self.name.set(r['name']);self.beat.set(r['beat']);self.edge['a'].set(r['a']+1);self.edge['b'].set(effects.end(r,self.size))
  for k,v in self.level.items():self.bars[k].high=effects.limit(r['name']);v.set(r[k])   # 최댓값은 효과마다 다릅니다
  self.on.set(r['name'] not in effects.NO_POWER)
  # Constant looks have no beat version.
  self.beat_box.config(state='disabled' if r['name'] in effects.ALWAYS else 'normal')
 def edit(self,**new):
  self.win.edit(lambda:self.row.update(new))
 def choose(self):
  """Pick one or more effects to add at the current frame."""
  room=effects.MOST-len(self.rows)
  if room<1:self.win.msg.set(f'한 클립에 구간은 {effects.MOST}개까지 넣을 수 있습니다.');return
  self.win.stop();d=tk.Toplevel(self.win.w,bg=BG,padx=14,pady=12);d.title('구간에 넣을 효과 · 여러 개 선택');d.transient(self.win.w);d.resizable(False,False)
  on={}
  def close():d.destroy();self.win.w.grab_set();self.win.w.focus_set()
  def done():
   picked=[k for k,v in on.items() if v.get()];close()
   if picked:self.add(*picked[:room])
  grid=tk.Frame(d,bg=BG);grid.pack()
  for n,(title,items) in enumerate(effects.GROUPS_UI.items()):
   box=tk.Frame(grid,bg=P,highlightthickness=2,highlightbackground=Board.COLORS[title],padx=8,pady=5);box.grid(row=0,column=n,sticky='ns',padx=4)
   tk.Label(box,text=title,font=(F,12,'bold'),bg=P,fg=Board.COLORS[title]).pack(anchor='w')
   for k in items:
    if k in effects.RANGED:on[k]=tk.BooleanVar(d);tk.Checkbutton(box,text=effects.LABELS.get(k,k),variable=on[k],font=(F,12),bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0,takefocus=0).pack(anchor='w')
  row=tk.Frame(d,bg=BG);row.pack(fill='x',pady=(10,0));tk.Label(row,text='지금 프레임부터 클립 끝까지 강도 0에서 100으로 들어갑니다.',font=(F,11),bg=BG,fg=M).pack(side='left',padx=4)
  b=self.button(row,'넣기',done);b.config(font=(F,12,'bold'),bg=A,fg=BG,padx=16);b.pack(side='right')
  self.button(row,'취소',close).pack(side='right',padx=6)
  d.bind('<Return>',lambda e:done());d.bind('<Escape>',lambda e:close());d.protocol('WM_DELETE_WINDOW',close)
  center(d,self.win.w);d.grab_set();d.focus_set()
 def add(self,*names):
  a=self.at if self.at<self.size-1 else 0;self.n=len(self.rows)
  new=[dict(name=k,a=a,b=None,p=100 if k in effects.NO_POWER else 0,q=100,beat=False) for k in names]
  self.win.edit(lambda:self.win.shot.update(ranges=self.rows+new))
  if self.win.auto.get():self.win.play()
 def delete(self):
  def fn():
   left=self.rows[:self.n]+self.rows[self.n+1:]
   if left:self.win.shot['ranges']=left
   else:self.win.shot.pop('ranges')
  if self.row:self.win.edit(fn)
 def copy(self,every):
  """Replace the ranges of every clip, or only of clips cut from the same video."""
  w=self.win;c=timeline.cuts(w.tl);size=self.size;n=0
  def fn():
   nonlocal n
   for s,a,b in zip(w.tl['shots'],c,c[1:]):
    if s is w.shot or not every and s['file']!=w.shot['file']:continue
    s['ranges']=timeline.stretch_ranges(self.rows,size,b-a);n+=1
  w.edit(fn);w.msg.set(f'다른 클립 {n}개에 구간 효과를 복사했습니다.' if n else '같은 영상에서 나온 다른 클립이 없습니다.')
 def rename(self):
  k=self.name.get();new=dict(name=k)
  if k in effects.NO_POWER:new.update(p=100,q=100)
  else:new.update({q:min(self.row[q],effects.limit(k)) for q in 'pq'})
  self.edit(**new)
 def place(self,side,k):
  """Move one end of the selected range to frame k, keeping at least one frame."""
  r=self.row;n=self.size;e=effects.end(r,n)
  if side=='a':r['a']=max(0,min(e-1,k));self.at=r['a']
  else:
   k=max(r['a']+1,min(n,k));r['b']=None if k==n else k;self.at=k-1
 def nudge(self,side,d):
  r=self.row;self.win.edit(lambda:self.place(side,(r['a'] if side=='a' else effects.end(r,self.size))+d))
 def step(self,d):
  self.win.stop();self.at=max(0,min(self.size-1,self.at+d));self.fill();self.draw();self.win.still_soon()
 def pull(self,key,first):
  """Strength slider. The preview jumps to the end of the range it belongs to."""
  if first:self.win.stop();self.win.remember();return
  r=self.row
  if r['name'] in effects.NO_POWER:self.level[key].set(100);self.on.set(False);return
  r[key]=self.level[key].get();self.at=r['a'] if key=='p' else effects.end(r,self.size)-1
  self.now.set(f'프레임 {self.at+1} / {self.size}');self.draw();self.win.still_soon()

 # ---- strip
 def x(self,k):return PAD+k*(self.strip.winfo_width()-2*PAD)/self.size
 def frame(self,e):return max(0,min(self.size-1,int((e.x-PAD)/(self.x(1)-PAD))))
 def lines(self):return max(1,(self.strip.winfo_height()-TOP)//LINE)
 def scroll(self,d):self.skip=max(0,min(len(self.rows)-self.lines(),self.skip+d));self.draw()
 def stretch(self,e):
  """Drag the bar below the strip to show more or fewer lines."""
  n=max(1,min(14,round((e.y_root-self.strip.winfo_rooty()-TOP)/LINE)));self.win.app.tl_view['strip']=n/100
  if int(self.strip.cget('height'))!=TOP+n*LINE:self.strip.config(height=TOP+n*LINE);self.win.layout_later()
 def draw(self):
  c=self.strip;c.delete('all');n=self.size;h=c.winfo_height();H=LINE;one=self.x(1)-PAD
  if c.winfo_width()<60 or self.clip!=self.win.i:return
  gap=next((v for v in (1,2,5,10,15,30,60,120,300) if v*one>=38),600)
  for k in range(0,n,gap):c.create_line(self.x(k),12,self.x(k),h,fill='#252d36');c.create_text(self.x(k)+2,7,anchor='w',text=str(k+1),font=(F,8),fill=M)
  # Beats inside the clip, to line ranges up with the music.
  a=timeline.cuts(self.win.tl)[self.win.i]
  for k in timeline.beat_grid(self.win.tl['beats'],self.win.tl['fps'],self.win.total):
   if a<=k<a+n:c.create_line(self.x(k-a),12,self.x(k-a),h,fill='#4f9f74')
  shown=self.lines();self.skip=max(0,min(self.skip,len(self.rows)-shown))
  for i,r in enumerate(self.rows):
   if not self.skip<=i<self.skip+shown:continue
   y=TOP+(i-self.skip)*H;l,m=self.x(r['a']),self.x(effects.end(r,n));on=i==self.n;low=y+H-2;top=y+1
   # The slope of the filled part is the change in strength.
   c.create_rectangle(l,top,m,low,fill='#242b34',width=0)
   full=max(100,r['p'],r['q'])   # 100을 넘으면 가장 큰 쪽이 칸을 꽉 채웁니다
   c.create_polygon(l,low,l,low-(low-top)*r['p']/full,m,low-(low-top)*r['q']/full,m,low,fill=Board.COLORS[GROUP[r['name']]],stipple='' if on else 'gray50')
   c.create_rectangle(l,top,m,low,outline=A if on else '#5a6672',width=2 if on else 1)
   text=r['name'] if r['name'] in effects.NO_POWER else f"{r['name']}  {r['p']} → {r['q']}"
   right=l+190>c.winfo_width()
   c.create_text(m-6 if right else l+6,(top+low)/2,anchor='e' if right else 'w',text=text,font=(F,9,'bold'),fill='white')
  # Small bar at the right edge when some lines are hidden.
  if len(self.rows)>shown:
   w=c.winfo_width();k=(h-TOP)/len(self.rows);c.create_rectangle(w-5,TOP+self.skip*k,w-1,TOP+(self.skip+shown)*k,fill='#8693a0',width=0)
  self.mark(self.at)
 def mark(self,k):
  self.strip.delete('at');x=self.x(k+.5);h=self.strip.winfo_height()
  self.strip.create_line(x,0,x,h,fill='#ffffff',width=2,tags='at');self.strip.create_polygon(x-5,0,x+5,0,x,8,fill='#ffffff',tags='at')
 def find(self,e):
  """Range under the pointer and the part that is held: a (start), b (end) or move."""
  i=int((e.y-TOP)//LINE)+self.skip
  if e.y<TOP or not 0<=i<len(self.rows):return None,None
  r=self.rows[i];l,m=self.x(r['a']),self.x(effects.end(r,self.size));near=min(9,max(4,(m-l)/3))
  if abs(e.x-m)<near:return i,'b'
  if abs(e.x-l)<near:return i,'a'
  return (i,'move') if l<e.x<m else (None,None)
 def press(self,e):
  self.win.stop();i,part=self.find(e);self.grab=(part,self.frame(e),False)
  if i is not None:self.n=i;self.win.remember();self.start=dict(self.row)
  else:self.at=self.frame(e);self.win.still_soon()
  self.fill();self.draw()
 def motion(self,e):
  if not self.grab:return
  part,k0,_=self.grab;k=self.frame(e)
  if part is None:self.at=k
  elif part=='move':
   n=self.size;end=effects.end(self.start,n);d=max(-self.start['a'],min(n-end,k-k0))
   if not d and not self.grab[2]:return
   self.row.update(a=self.start['a']+d,b=None if end+d==n else end+d);self.at=k
  else:self.place(part,round((e.x-PAD)/(self.x(1)-PAD)))
  self.grab=(part,k0,True);self.fill();self.draw();self.win.still_soon()
 def release(self,e):
  g=self.grab;self.grab=None
  if not g or g[0] is None:return
  if g[2]:self.win.drop_power()
  else:self.win.forget()
