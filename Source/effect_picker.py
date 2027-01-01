"""Effect checkboxes in boxes by group, with a strength slider for each."""
import tkinter as tk
import effects

class Slider(tk.Canvas):
 """Thin horizontal bar, from low to high in steps of 5. Click or drag anywhere on it.
 최댓값이 100을 넘는 세기 조절은 mark=100으로 눈금을 보여 주고, 그 위는 주황색입니다 (v1.2.25)."""
 def __init__(self,parent,value,on,drag,drop,bg,low=5,high=100,mark=None):
  self.mark=mark;self.low=low;self.high=high;super().__init__(parent,height=18,width=50,bg=bg,highlightthickness=0,cursor='hand2');self.value=value;self.on=on;self.held=False
  self.bind('<Configure>',lambda e:self.draw())
  self.bind('<ButtonPress-1>',lambda e:self.pull(e,drag));self.bind('<B1-Motion>',lambda e:self.pull(e,drag))
  self.bind('<ButtonRelease-1>',lambda e:self.let_go(drop))
  for v in (value,on):v.trace_add('write',lambda *_:self.draw())
 def pull(self,e,drag):
  first=not self.held;self.held=True
  v=5*round(max(0,min(1,(e.x-6)/max(1,self.winfo_width()-12)))*(self.high-self.low)/5)+self.low
  if not first and v==self.value.get():return
  # Report the first press before anything changes, so it can be undone.
  if first:drag(True)
  self.on.set(True);self.value.set(v);drag(False)
 def let_go(self,drop):
  if self.held:self.held=False;drop()
 def draw(self):
  if not self.winfo_exists():return
  self.delete('all');w=self.winfo_width();x=6+(w-12)*max(0,min(1,(self.value.get()-self.low)/(self.high-self.low)));on=self.on.get()
  self.create_line(6,9,w-6,9,fill='#3a444f',width=4,capstyle='round')
  if self.mark and self.high>self.mark:m=6+(w-12)*(self.mark-self.low)/(self.high-self.low);self.create_line(m,3,m,15,fill='#5a6672')
  # Settings that go below zero fill from the middle.
  begin=w/2 if self.low<0 else 6
  self.create_line(begin,9,x,9,fill='#a6f4a1' if on else '#5a6672',width=4,capstyle='round')
  if self.mark and self.value.get()>self.mark and self.high>self.mark:self.create_line(m,9,x,9,fill='#ff9d5c' if on else '#5a6672',width=4,capstyle='round')
  self.create_oval(x-5,4,x+5,14,fill='#f3f5f7' if on else '#8693a0',outline='')

LIGHTS='차량 부위 점등'
# 상자를 가로로 놓는 방법. 안쪽 묶음은 위아래로 쌓습니다. 창 너비에서 가장 낮아지는 것을 고릅니다.
STACKS=((('비트',),('전환',),('워프',),('색감',),('레트로 · 그림',),(LIGHTS,)),
        (('비트',),('전환',),('워프',),('색감',),('레트로 · 그림',LIGHTS)),
        (('비트','레트로 · 그림'),('전환',LIGHTS),('워프',),('색감',)),
        (('비트','워프'),('전환','색감'),('레트로 · 그림',LIGHTS)),
        (('비트','워프'),('전환','레트로 · 그림'),('색감',LIGHTS)))
# 슬라이더의 최소 너비와 글자 크기. 72면 5% 단위를 모두 고를 수 있습니다. 뒤의 값은 좁은 창에서 상자가 14줄보다 높아질 때만 씁니다
SIZES=((72,10),(44,10),(26,10),(20,9))

class Board(tk.Frame):
 """All effect groups, each in its own box, with a strength slider per effect.
 세로를 줄이려고 창 너비에 맞춰 한 상자를 여러 줄로 나눕니다. resized는 배치가 바뀌면 부릅니다."""
 COLORS={'비트':'#e8875a','전환':'#6fa8dc','워프':'#5fd0a0','색감':'#c38be0','레트로 · 그림':'#d9c36a',LIGHTS:'#5fc9c0'}
 def __init__(self,parent,names,powers,command,drag,drop,bg='#1b2027',fg='#f3f5f7',resized=None):
  super().__init__(parent,bg=bg);self.names=names;self.heads={};self.boxes={};self.cells={};self.stacks=[];self.plan=None;self.resized=resized;self.waiting=None
  for title,color in self.COLORS.items():
   box=self.boxes[title]=tk.Frame(self,bg=bg,highlightthickness=2,highlightbackground=color,highlightcolor=color,padx=5,pady=3)
   if title==LIGHTS:continue
   self.heads[title]=tk.Label(box,text=title,font=('맑은 고딕',11,'bold'),bg=bg,fg=color);self.cells[title]=[]
   for k in effects.GROUPS_UI[title]:
    cell=[tk.Checkbutton(box,text=effects.LABELS.get(k,k),variable=names[k],command=command,font=('맑은 고딕',10),bg=bg,fg=fg,selectcolor='#101317',activebackground=bg,activeforeground='#a6f4a1',bd=0,padx=0,pady=0,takefocus=0)]
    if k not in effects.NO_POWER:
     bar=Slider(box,powers[k],names[k],drag,drop,bg,high=effects.limit(k),mark=100);bar.config(width=SIZES[0][0])
     cell+=[bar,tk.Label(box,textvariable=powers[k],font=('맑은 고딕',9),width=3,bg=bg,fg='#aab5c1',anchor='e')]
    self.cells[title].append(cell)
  self.spare=self.boxes[LIGHTS]   # 차량 부위 점등은 편집 창이 채웁니다
  for v in names.values():v.trace_add('write',lambda *_:self.count())
  self.count();self.bind('<Configure>',self.later)
 def later(self,e):
  if self.waiting is None:self.waiting=self.after_idle(self.arrange)
 def measure(self,title,n,bar):
  """상자를 n줄로 나눴을 때 필요한 너비와 높이."""
  if title==LIGHTS:return max(170,self.spare.winfo_reqwidth()),self.spare.winfo_reqheight()
  cells=self.cells[title];rows=-(-len(cells)//n);value=cells[0][2].winfo_reqwidth()
  wide=sum(max(c[0].winfo_reqwidth() for c in cells[i:i+rows])+bar+4+value for i in range(0,len(cells),rows))+8*(n-1)+14
  return wide,self.heads[title].winfo_reqheight()+rows*max(18,cells[0][0].winfo_reqheight())+10
 def choose(self,width):
  """창 너비에 맞는 배치와 슬라이더의 최소 너비."""
  for bar,font in SIZES:
   for cells in self.cells.values():
    for c in cells:c[0].config(font=('맑은 고딕',font))
   (over,high,_),plan=self.lowest(width,bar)
   if not over and high<=14*self.cells['비트'][0][0].winfo_reqheight():break
  return *plan,bar   # 글자 크기는 마지막에 정한 값이 그대로 남습니다
 def lowest(self,width,bar):
  """너비 안에서 가장 낮은 배치. 높이가 같으면 줄 수가 적어 슬라이더가 긴 쪽을 씁니다."""
  best=None;sizes={}
  def size(stack,n):
   if (stack,n) not in sizes:
    m=[self.measure(t,min(n,len(self.cells.get(t,'1'))),bar) for t in stack];sizes[stack,n]=max(x[0] for x in m),sum(x[1] for x in m)+5*(len(m)-1)
   return sizes[stack,n]
  for stacks in STACKS:
   counts=[1]*len(stacks)
   while True:
    m=[size(s,n) for s,n in zip(stacks,counts)];over=sum(x[0] for x in m)+5*(len(m)-1)-width;high=max(x[1] for x in m)
    score=max(0,over),high,sum(counts)
    if best is None or score<best[0]:best=score,(stacks,tuple(counts))
    # 가장 높은 쪽을 한 줄 더 나눕니다. 더 나눠도 낮아지지 않으면 끝냅니다.
    i=max(range(len(m)),key=lambda i:m[i][1])
    if over>0 or counts[i]>=6 or stacks[i]==(LIGHTS,):break
    counts[i]+=1
  return best
 def arrange(self):
  self.waiting=None
  if not self.winfo_exists():return
  plan=self.choose(self.winfo_width() if self.winfo_width()>1 else 860)
  if plan==self.plan:return
  for f in self.stacks:f.destroy()
  for i in range(len(self.stacks)):self.columnconfigure(i,weight=0)
  self.plan=plan;*plan,bar=plan;self.stacks=[]
  for cells in self.cells.values():
   for c in cells:
    if len(c)>1:c[1].config(width=bar)
  self.rowconfigure(0,weight=1)
  for i,(stack,n) in enumerate(zip(*plan)):
   f=tk.Frame(self,bg=self['bg']);f.grid(row=0,column=i,sticky='nsew',padx=(0 if i==0 else 5,0));self.columnconfigure(i,weight=n);self.stacks.append(f)
   for j,title in enumerate(stack):
    box=self.boxes[title];box.pack(in_=f,fill='both',expand=j==len(stack)-1,pady=(0 if j==0 else 5,0));box.lift()
    if title!=LIGHTS:self.fill(title,min(n,len(self.cells[title])))
  if self.resized:self.resized()
 def fill(self,title,n):
  """상자 안의 효과를 위에서 아래로, n줄로 놓습니다."""
  box=self.boxes[title];cells=self.cells[title];rows=-(-len(cells)//n)
  for c in range(box.grid_size()[0]):box.columnconfigure(c,weight=0)
  self.heads[title].grid(row=0,column=0,columnspan=3*n,sticky='w')
  for i,cell in enumerate(cells):
   c,r=divmod(i,rows);box.columnconfigure(3*c+1,weight=1)
   for j,part in enumerate(cell):part.grid(row=r+1,column=3*c+j,sticky='ew' if j==1 else 'w',padx=2 if j==1 else (8 if j==0 and c else 0,0))
 def count(self):
  if not self.winfo_exists():return
  for title,items in effects.GROUPS_UI.items():
   n=sum(self.names[k].get() for k in items);self.heads[title].config(text=f'{title}  ·  {n}개 사용' if n else title)
