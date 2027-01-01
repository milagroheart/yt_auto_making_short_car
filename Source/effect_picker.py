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

class Board(tk.Frame):
 """All effect groups side by side, each in its own box, with a strength slider per effect."""
 COLORS={'비트':'#e8875a','전환':'#6fa8dc','워프':'#5fd0a0','색감':'#c38be0','레트로 · 그림':'#d9c36a'}
 def __init__(self,parent,names,powers,command,drag,drop,bg='#1b2027',fg='#f3f5f7'):
  super().__init__(parent,bg=bg);self.names=names;self.heads={};self.boxes={}
  for n,(title,items) in enumerate(effects.GROUPS_UI.items()):
   color=self.COLORS[title];self.columnconfigure(n,weight=(6,6,5,7,6)[n],uniform='group')
   box=tk.Frame(self,bg=bg,highlightthickness=2,highlightbackground=color,highlightcolor=color,padx=5,pady=3)
   self.boxes[title]=box;box.grid(row=0,column=n,rowspan=1 if title=='레트로 · 그림' else 2,sticky='nsew',padx=(0 if n==0 else 5,0));box.columnconfigure(1,weight=1)
   head=self.heads[title]=tk.Label(box,text=title,font=('맑은 고딕',11,'bold'),bg=bg,fg=color);head.grid(row=0,column=0,columnspan=3,sticky='w')
   for r,k in enumerate(items,1):
    tk.Checkbutton(box,text=effects.LABELS.get(k,k),variable=names[k],command=command,font=('맑은 고딕',10),bg=bg,fg=fg,selectcolor='#101317',activebackground=bg,activeforeground='#a6f4a1',bd=0,padx=0,pady=0,takefocus=0).grid(row=r,column=0,sticky='w')
    if k in effects.NO_POWER:continue
    Slider(box,powers[k],names[k],drag,drop,bg,high=effects.limit(k),mark=100).grid(row=r,column=1,sticky='ew',padx=2)
    tk.Label(box,textvariable=powers[k],font=('맑은 고딕',9),width=3,bg=bg,fg='#aab5c1',anchor='e').grid(row=r,column=2)
  # The last group is short, so the car lights share its column.
  self.spare=tk.Frame(self,bg=bg,highlightthickness=2,highlightbackground='#5fc9c0',highlightcolor='#5fc9c0',padx=5,pady=3)
  self.spare.grid(row=1,column=len(effects.GROUPS_UI)-1,sticky='nsew',padx=(5,0),pady=(5,0));self.rowconfigure(1,weight=1)
  for v in names.values():v.trace_add('write',lambda *_:self.count())
  self.count()
 def count(self):
  if not self.winfo_exists():return
  for title,items in effects.GROUPS_UI.items():
   n=sum(self.names[k].get() for k in items);self.heads[title].config(text=f'{title}  ·  {n}개 사용' if n else title)
