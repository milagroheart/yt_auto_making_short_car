"""Music lanes of the timeline: one row per music, and the controls of the selected one."""
import tkinter as tk
from tkinter import filedialog as fd,ttk
from pathlib import Path
import numpy as np
import layers,timeline
from tracks import MUSIC
from effect_picker import Slider

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'
COLORS=['#4f9f74','#4f86b0','#a8794a','#8d6bb0','#b0607a','#8a8a48','#4a9a9a']
FULL,BASE,ROW=62,42,30   # height of the only music, of the first of several, and of an added one

class MusicLanes:
 def __init__(self,win,area,bar):
  self.win=win;self.n=0;self.drag=None;self.back={}   # last part switched on again per row, so a double-click can undo it
  self.cache={};self.waves={};self.songs={};self.moving=None   # moving: row being dragged and the frame where its song begins
  self.names=tk.Canvas(area,width=150,height=FULL,bg=P,highlightthickness=0);self.names.grid(row=3,column=0,sticky='nsew')
  c=self.lanes=win.music=tk.Canvas(area,height=FULL,bg='#151a20',highlightthickness=0,cursor='crosshair');c.grid(row=3,column=1,sticky='ew')
  self.names.bind('<ButtonPress-1>',lambda e:self.pick(self.row_at(e.y)));self.names.bind('<Double-Button-1>',lambda e:self.flip_all(self.row_at(e.y)))
  c.bind('<ButtonPress-1>',self.press);c.bind('<B1-Motion>',self.motion);c.bind('<ButtonRelease-1>',self.release);c.bind('<Double-Button-1>',self.flip)
  c.bind('<Motion>',lambda e:c.config(cursor='crosshair' if self.row_at(e.y)==0 or e.state&1 else 'fleur'))
  # Controls of the selected music.
  self.button(bar,'+ 음악 추가',self.add,True).pack(side='left')
  q=self.button(bar,'+ 효과음',win.add_sounds,True);q.config(bg='#ff9f6b');q.pack(side='left',padx=(4,0))
  self.title=tk.StringVar();tk.Label(bar,textvariable=self.title,font=(F,11,'bold'),bg=BG,fg=A).pack(side='left',padx=8)
  self.gain=tk.IntVar(value=100);self.on=tk.BooleanVar(value=True)
  tk.Label(bar,text='음량',font=(F,10),bg=BG,fg=M).pack(side='left')
  Slider(bar,self.gain,self.on,self.volume,win.drop_music,BG,low=0,high=200).pack(side='left',fill='x',expand=True,padx=3)
  tk.Label(bar,textvariable=self.gain,font=(F,10),width=3,bg=BG,fg=M).pack(side='left',padx=(0,6))
  self.here=self.button(bar,'',self.clip);self.here.pack(side='left')
  self.all=self.button(bar,'전체 켜기',lambda:self.change(on=None));self.all.pack(side='left',padx=4)
  tk.Label(bar,text='페이드',font=(F,10),bg=BG,fg=M).pack(side='left')
  self.fade=ttk.Combobox(bar,values=[f'{v:g}초' if v else '없음' for v in layers.FADES],state='readonly',width=4,font=(F,10));self.fade.pack(side='left',padx=(2,4))
  self.fade.bind('<<ComboboxSelected>>',lambda e:self.change(fade=layers.FADES[self.fade.current()]))
  self.again=tk.BooleanVar();self.loop=tk.BooleanVar();self.extra=[]
  for text,key,v in (('켤 때 처음부터','again',self.again),('반복','loop',self.loop)):
   q=tk.Checkbutton(bar,text=text,variable=v,command=lambda k=key,v=v:self.change(**{k:v.get()}),font=(F,10),bg=BG,fg=T,selectcolor=P,activebackground=BG,activeforeground=A,disabledforeground='#66717c',bd=0,takefocus=0)
   q.pack(side='left',padx=2);self.extra.append(q)
  q=self.button(bar,'음악 삭제',self.delete);q.pack(side='left',padx=(4,0));self.extra.append(q)
 def button(self,p,t,fn,bright=False):
  return tk.Button(p,text=t,command=fn,font=(F,10,'bold' if bright else 'normal'),bg=A if bright else B,fg=BG if bright else T,activebackground='#c6fac4',activeforeground=BG,disabledforeground='#66717c',relief='flat',bd=0,padx=8,pady=2,takefocus=0)

 # ---- data. Row 0 is the first music, which sets the beats.
 @property
 def rows(self):return [self.win.tl.get('base') or dict(layers.PLAIN)]+self.win.tl.get('layers',[])
 @property
 def height(self):n=len(self.rows)-1;return BASE+n*ROW if n else FULL
 def span(self,k):
  """Top and bottom of a row."""
  if len(self.rows)==1:return 0,FULL
  return (0,BASE) if k==0 else (BASE+(k-1)*ROW,BASE+k*ROW)
 def row_at(self,y):return max(0,min(len(self.rows)-1,0 if y<BASE else 1+int((y-BASE)//ROW)))
 def put(self,k,new):
  """Store new values of row k."""
  tl=self.win.tl;row=dict(self.rows[k],**new)
  if k:tl['layers'][k-1]=row
  elif row==layers.PLAIN:tl.pop('base',None)
  else:tl['base']=row
 def change(self,**new):self.win.edit(lambda:self.put(self.n,new))
 def pick(self,k):self.n=k;self.fill();self.draw()
 def fill(self):
  rows=self.rows;self.n=min(self.n,len(rows)-1);r=rows[self.n];first=self.n==0
  name='기본 음악' if first else Path(r['file']).name;self.title.set(name if len(name)<17 else name[:15]+'…')
  self.gain.set(r['gain']);self.fade.current(layers.FADES.index(r.get('fade',0)));self.again.set(not first and r['again']);self.loop.set(not first and r['loop'])
  for q in self.extra:q.config(state='disabled' if first else 'normal')
  self.all.config(state='disabled' if r['on'] is None else 'normal')
  a,b=self.clip_span();self.here.config(text='이 클립 끄기' if layers.mask(r['on'],self.win.total)[a:b].any() else '이 클립 켜기')
 def clip_span(self):return timeline.cuts(self.win.tl)[self.win.i:self.win.i+2]
 def clip(self):
  a,b=self.clip_span();r=self.rows[self.n];on=layers.mask(r['on'],self.win.total)[a:b].any()
  self.change(on=layers.paint(r['on'],a,b,not on,self.win.total))
 def add(self):
  w=self.win
  files=fd.askopenfilenames(parent=w.w,title='추가할 음악 선택 · 여러 개 선택 가능',initialdir=str(MUSIC),filetypes=[('음악','*.mp3 *.wav *.flac *.m4a *.ogg *.aac *.mp4'),('전체','*.*')])
  self.add_files(files)
 def add_files(self,files):
  w=self.win;have=len(self.rows)-1;good=[];bad=''
  for f in files[:layers.MOST-have]:
   try:layers.load(str(f),w.tl['duration'],self.cache);good.append(layers.new(f))
   except ValueError as ex:bad=Path(f).name+' · '+str(ex)
  if good:
   self.n=have+len(good);w.edit(lambda:w.tl.update(layers=w.tl.get('layers',[])+good))
   w.msg.set('음악 줄을 끌면 나오는 시간이 바뀝니다. Shift를 누르고 끌면 그 구간이 꺼집니다.')
  if len(files)>layers.MOST-have:w.msg.set(f'음악은 {layers.MOST}개까지 추가할 수 있습니다.')
  elif bad:w.msg.set(bad[:120])
 def delete(self):
  def fn():
   rows=self.win.tl['layers'];del rows[self.n-1]
   if not rows:self.win.tl.pop('layers')
  if self.n:self.win.edit(fn)
 def volume(self,first):
  if first:self.win.stop();self.win.remember()
  else:self.put(self.n,dict(gain=self.gain.get()))

 # ---- drawing
 def wave(self,r):
  """Loudness along the video, 0 to 1. None when the file cannot be read."""
  key=repr({k:v for k,v in r.items() if k!='gain'})
  if key not in self.waves:
   try:
    x=layers.signal(r,layers.source(r,self.win.tl,self.cache),self.win.tl)
    v=np.array([np.abs(q[::4]).max() for q in np.array_split(x[:,0],900)]);self.waves[key]=v/max(.001,v.max())
   except (ValueError,OSError):return None
  return self.waves[key]
 def song(self,r):
  """Loudness of the whole file, or None when it cannot be read."""
  f=r['file']
  if f not in self.songs:
   try:self.songs[f]=layers.overview(f)
   except (ValueError,OSError):return None
  return self.songs[f]
 def moved(self,n,start,mid,half,color):
  """The song under the pointer while it is dragged. Parts outside the video are not heard."""
  w=self.win;px=w.px;v=self.song(self.rows[n]);step=w.tl['fps']/20;a=max(0,int(-start/step));b=min(len(v),int((w.total-start)/step)+1);v=v[a:b]
  x=[(start+(a+i)*step)*px for i in range(len(v))]
  self.lanes.create_rectangle(x[0],mid-half*1.25,x[-1],mid+half*1.25,fill='#24303a',outline='#ffe27a',width=2)
  self.lanes.create_polygon(*[p for i,u in zip(x,v) for p in (i,mid-u*half)],*[p for i,u in zip(x[::-1],v[::-1]) for p in (i,mid+u*half)],fill=color,outline='')
 def draw(self):
  w=self.win;c=self.lanes;px=w.px;total=w.total;width=total*px;rows=self.rows;h=self.height
  for q in (c,self.names):
   q.delete('all')
   if int(q.cget('height'))!=h:q.config(height=h)
  c.configure(scrollregion=(0,0,width,h))
  for n,k in enumerate(timeline.beat_grid(w.tl['beats'],w.tl['fps'],total)):c.create_line(k*px,0,k*px,h if n%4==0 else 12,fill='#6f8f78' if n%4==0 else '#46535f')
  for n,r in enumerate(rows):
   top,bottom=self.span(n);mid=(top+bottom)/2+(2 if n==0 else 0);half=(bottom-top)*.36;v=w.levels if n==0 else self.wave(r);color=COLORS[n%len(COLORS)]
   if self.moving and self.moving[0]==n:self.moved(n,self.moving[1],mid,half,color)
   elif v is not None:
    size=width/len(v);k=half*min(1,r['gain']/100);up=[(i*size,mid-u*k) for i,u in enumerate(v)];down=[(i*size,mid+u*k) for i,u in enumerate(v)][::-1]
    c.create_polygon(*[p for q in up+down for p in q],fill=color,outline='')
   for a,b in layers.runs(~layers.mask(r['on'],total)) or ([[0,total]] if r['on']==[] else []):
    c.create_rectangle(a*px,top+2,b*px,bottom-2,fill='#0b0e11',outline='#3a444f')
    if (b-a)*px>34:c.create_text((a+b)*px/2,mid,text='꺼짐  ·  더블클릭하면 켜짐' if (b-a)*px>170 else '꺼짐',font=(F,9),fill='#8693a0')
   if n:c.create_line(0,top,width,top,fill='#2c343e')
   at=(self.moving[1] if self.moving and self.moving[0]==n else r.get('start',0)) if n else 0
   if at:
    label=c.create_text(max(0,at)*px+5,top+3,anchor='nw',text=f"{at/w.tl['fps']:.1f}초에 시작" if at>0 else '노래 '+self.clock(-at)+'부터',font=(F,8,'bold'),fill='#ffe27a');c.create_rectangle(c.bbox(label),fill='#11161b',width=0);c.tag_raise(label)   # dark backing keeps it readable
   lost=n and v is None;name='♪ 음악 · 박자' if n==0 else ('[누락] ' if lost else '')+Path(r['file']).name
   self.names.create_rectangle(0,top+3,5,bottom-3,fill=color,width=0)
   quiet=not layers.mask(r['on'],total).any();most=12 if quiet else 19
   self.names.create_text(12,mid,anchor='w',text=(name if len(name)<most else name[:most-2]+'…')+('  꺼짐' if quiet else ''),font=(F,10,'bold' if n==0 else 'normal'),fill='#ff9d8a' if lost else '#8693a0' if quiet else A if n==self.n else T)
  if len(rows)>1:
   top,bottom=self.span(self.n);self.names.create_rectangle(1,top+1,149,bottom-1,outline=A)

 # ---- mouse: drag an added song to move it. Shift, or the first music: drag to switch that part off or on
 def clock(self,k):s=int(k/self.win.tl['fps']);return f'{s//60}:{s%60:02d}'
 def place(self,r):
  """Frame where the song begins as it is heard now, and the frame of its first part."""
  at=r.get('start',0)
  if r['again'] and r['on']:a=max(r['on'][0][0],at);return a+min(0,at),a
  return at,0
 def slide(self,e):
  """Move the song. At least one second of it stays in the video."""
  d=self.drag;w=self.win;fps=w.tl['fps'];size=round(len(self.song(self.rows[d['row']]))/20*fps);keep=min(fps,size)
  at=round(d['start']+(self.lanes.canvasx(e.x)-d['from'])/w.px);near=min(w.tl['marks'],key=lambda m:abs(m-at))
  if abs(near-at)*w.px<9:at=near
  low=keep-size if not self.rows[d['row']]['loop'] else -size+1;at=max(low,min(w.total-keep,at));self.moving=d['row'],at;self.draw()
  end=min(w.total,at+size);w.msg.set(f"영상 {max(0,at)/fps:.2f}초부터 노래의 {self.clock(max(0,-at))}~{self.clock(end-at)} 부분이 나옵니다.")
 def drop(self,k,at):
  """Keep the new place. A song that starts over at one part only simply plays on from here."""
  r=self.rows[k]
  if r['again'] and r['on'] and len(r['on'])>1:new=dict(start=min(0,at-self.place(r)[1]))
  elif r['again'] and r['on']:new=dict(start=at,again=False)
  else:new=dict(start=at)
  text=self.win.msg.get();self.n=k;self.change(**new);self.win.msg.set(text)
 def frame(self,e):
  """Frame under the pointer, pulled to a beat close by."""
  px=self.win.px;k=max(0,min(self.win.total,round(self.lanes.canvasx(e.x)/px)));near=min(self.win.tl['marks'],key=lambda m:abs(m-k))
  return near if abs(near-k)*px<9 else k
 def flip(self,e):
  """Double-click: a silent part sounds again. The same place switches off again, elsewhere the clip there does."""
  w=self.win;k=self.n=self.row_at(e.y);self.drag=None;at=w.frame_at(e.x);r=self.rows[k];m=layers.mask(r['on'],w.total)
  if not m[at]:
   # The whole silent part around the pointer.
   on=np.flatnonzero(m);a=int(on[on<at].max())+1 if (on<at).any() else 0;b=int(on[on>at].min()) if (on>at).any() else w.total;self.back[k]=a,b
  else:
   a,b=self.back.get(k,(0,0))
   if not (a<=at<b<=w.total and m[a:b].all()):n=timeline.at(w.tl,at);a,b=timeline.cuts(w.tl)[n:n+2]
  self.change(on=layers.paint(r['on'],a,b,not m[at],w.total));fps=w.tl['fps'];w.msg.set(f"{a/fps:.2f}~{b/fps:.2f}초를 {'껐습니다' if m[at] else '켰습니다'}. 다시 더블클릭하면 반대로 바뀝니다.")
 def flip_all(self,k):
  """Double-click on the name: the whole music off, or on again."""
  self.n=k;off=layers.mask(self.rows[k]['on'],self.win.total).any();self.change(on=[] if off else None)
  self.win.msg.set('이 음악을 모두 껐습니다. 이름을 다시 더블클릭하면 켜집니다.' if off else '이 음악을 모두 켰습니다.')
 def press(self,e):
  w=self.win;w.w.focus_set();k=self.row_at(e.y);at=w.frame_at(e.x);on=bool(layers.mask(self.rows[k]['on'],w.total)[at])
  self.drag=dict(row=k,x=e.x,at=self.frame(e),clip=timeline.at(w.tl,at),on=on,span=None)
  r=self.rows[k]
  if k and not e.state&1:self.drag.update(start=self.place(r)[0],**{'from':self.lanes.canvasx(e.x)})
 def motion(self,e):
  d=self.drag
  if not d or not d['span'] and abs(e.x-d['x'])<7:return
  if 'start' in d:
   if self.rows[d['row']]['on']==[]:self.win.msg.set('꺼진 음악입니다. 이름을 더블클릭해 켠 뒤 옮기세요.');return
   if self.song(self.rows[d['row']]) is None:self.win.msg.set('음악 파일을 읽을 수 없어 옮기지 못합니다.');return
   if not self.moving:self.win.stop()
   self.slide(e);return
  a,b=sorted((d['at'],self.frame(e)));d['span']=a,b;px=self.win.px;top,bottom=self.span(d['row']);self.lanes.delete('paint')
  self.lanes.create_rectangle(a*px,top+2,b*px,bottom-2,fill='#0b0e11' if d['on'] else A,stipple='gray75' if d['on'] else 'gray50',outline='#ffe27a',width=2,tags='paint')
  fps=self.win.tl['fps'];self.win.msg.set(f"{a/fps:.2f}~{b/fps:.2f}초 {'끄기' if d['on'] else '켜기'}")
 def release(self,e):
  d=self.drag;self.drag=None
  if not d:return
  self.n=d['row'];moving=self.moving;self.moving=None
  if moving:self.drop(*moving);return
  if not d['span']:self.win.peek=None;self.win.select(d['clip']);return
  a,b=d['span']
  if a<b:self.change(on=layers.paint(self.rows[self.n]['on'],a,b,not d['on'],self.win.total))
  else:self.pick(self.n)
