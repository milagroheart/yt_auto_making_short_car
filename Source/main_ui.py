"""Building blocks of the main window: choice buttons, a folding section, sorting by column titles and the video list with its shares."""
import re
import tkinter as tk
from tkinter import ttk
from music import SHORTEST,LONGEST

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';ON='#24352b';F='맑은 고딕'
WEIGHTS=[.5,1,2,3,4]   # how often a video is used compared with the others
SHAPES={'9:16':9/16,'4:5':4/5,'3:4':3/4,'1:1':1,'4:3':4/3,'16:9':16/9}

def small(parent,text,command,color=T,size=13,bold=False,pady=5):
 return tk.Button(parent,text=text,command=command,font=(F,size,'bold' if bold else 'normal'),bg=B,fg=color,activebackground='#c6fac4',activeforeground=BG,disabledforeground='#66717c',relief='flat',bd=0,padx=11,pady=pady,cursor='hand2')

class Choice(tk.Frame):
 """One button per value. The chosen one is green. rows = (value, text) or (value, text, small text)."""
 def __init__(self,parent,var,rows,fill=False,size=14):
  super().__init__(parent,bg=parent['bg']);self.var=var;self.items={}
  for n,(value,text,*more) in enumerate(rows):
   b=self.items[str(value)]=tk.Button(self,text=text+''.join('\n'+m for m in more),command=lambda v=value:var.set(v),font=(F,size),relief='flat',bd=0,padx=13,pady=5,highlightthickness=2,activebackground=ON,activeforeground=A,cursor='hand2')
   b.grid(row=0,column=n,sticky='nsew',padx=(0,7 if n<len(rows)-1 else 0))
   if fill:self.columnconfigure(n,weight=1,uniform='choice')
  self.trace=var.trace_add('write',lambda *_:self.show());self.show()
 def show(self):
  now=str(self.var.get())
  for v,b in self.items.items():
   on=v==now;b.config(bg=ON if on else B,fg=A if on else T,highlightbackground=A if on else B,activebackground=ON if on else '#3a4450',activeforeground=A if on else T)   # 마우스만 올린 단추가 고른 것처럼 보이지 않게 합니다

class Length(tk.Frame):
 """Common lengths as buttons and a field for any other length."""
 def __init__(self,parent,var):
  super().__init__(parent,bg=parent['bg']);self.choice=Choice(self,var,[(v,f'{v}초') for v in (15,20,30,60)]);self.choice.pack(side='left')
  tk.Label(self,text='직접',font=(F,13),bg=self['bg'],fg=M).pack(side='left',padx=(14,6))
  self.entry=tk.Entry(self,textvariable=var,width=4,justify='center',font=(F,15),bg=B,fg=T,insertbackground=T,bd=0);self.entry.pack(side='left',ipady=6)
  tk.Label(self,text=f'초  ({SHORTEST}~{LONGEST})',font=(F,13),bg=self['bg'],fg=M).pack(side='left',padx=6)

class Fold:
 """A button that opens and closes a section below it."""
 def __init__(self,parent,title,hint,before=None):
  self.title=title;self.hint=hint;self.before=before;self.after=None;self.opened=False;self.box=tk.Frame(parent,bg=parent['bg'])
  self.button=small(parent,'',lambda:self.set(not self.opened),M);self.button.pack(anchor='w',pady=(10,0));self.text()
 def text(self):self.button.config(text=f"{'▾' if self.opened else '▸'}  {self.title}   ({self.hint})",fg=A if self.opened else M)
 def set(self,on):
  if on==self.opened:return
  self.opened=on;self.text()
  if on:
   self.box.pack(fill='x',pady=(8,0),after=self.button)
   if self.before:self.before()   # for example close another section, so that both fit
  else:
   self.box.pack_forget()
   if self.after:self.after()   # for example show again what was hidden for this section

def shape(size,ratio,crop):
 """Shape of a video, and what happens to it when the finished video has another shape. ratio = width / height."""
 w,h=size
 if not w or not h:return '확인 불가'
 name,value=min(SHAPES.items(),key=lambda kv:abs(kv[1]-w/h))
 text=name if abs(value/(w/h)-1)<.03 else f'{w}×{h}'
 return text if abs(ratio/(w/h)-1)<.03 else text+(' · 잘림' if crop else ' · 여백')

def shares(weights,pins,exclusive):
 """Expected part of the middle cuts for each video, 0 to 1. A video kept for the first or last cut has None."""
 fixed={i for i in pins if i is not None} if exclusive else set()
 pool=[i for i in range(len(weights)) if i not in fixed] or list(range(len(weights)))
 total=sum(weights[i] for i in pool) or 1
 return [weights[i]/total if i in pool else None for i in range(len(weights))]

class SideBar(tk.Canvas):
 """Wide scroll bar in the colours of the program. It replaces the thin grey one where long file lists are moved up and down."""
 def __init__(self,parent,command,width=16):
  super().__init__(parent,width=width,bg='#151a20',highlightthickness=0,cursor='hand2');self.command=command;self.part=(0.,1.);self.hold=None
  self.bind('<Configure>',lambda e:self.paint());self.bind('<ButtonPress-1>',self.press);self.bind('<B1-Motion>',self.drag);self.bind('<ButtonRelease-1>',lambda e:self.drop())
 def set(self,a,b):self.part=float(a),float(b);self.paint()
 def thumb(self):
  """Top and bottom of the handle. It never gets too small to grab."""
  h=max(1,self.winfo_height());a,b=self.part;size=max(36,(b-a)*h);top=a/max(1e-6,1-(b-a))*(h-size) if b-a<1 else 0;return top,min(h,top+size)
 def paint(self):
  self.delete('all');top,end=self.thumb()
  if self.part[1]-self.part[0]<1:self.create_rectangle(3,top+2,self.winfo_width()-3,end-2,fill=A if self.hold is not None else '#7fae80',width=0)
 def press(self,e):
  top,end=self.thumb()
  if top<=e.y<=end:self.hold=e.y-top;self.paint()
  else:self.command('scroll',-1 if e.y<top else 1,'pages')
 def drag(self,e):
  if self.hold is None:return
  top,end=self.thumb();a,b=self.part;room=max(1,self.winfo_height()-(end-top));self.command('moveto',max(0,min(1,(e.y-self.hold)/room))*(1-(b-a)))
 def drop(self):self.hold=None;self.paint()

def natural(value):
 """정렬 기준. 글자 속의 숫자는 크기로 비교해서 2가 10보다 앞에 옵니다."""
 return [(0,float(p),'') if p[0].isdigit() else (1,0,p) for p in re.split(r'(\d+(?:\.\d+)?)',str(value).casefold()) if p]

class Sorter:
 """목록의 제목을 누르면 그 칸으로 정렬하고, 다시 누르면 반대로 정렬합니다. ▲ 작은 것부터, ▼ 큰 것부터.
 keys = {칸: 줄 이름을 받아 비교할 값을 주는 함수}. 없으면 보이는 글자로 비교합니다.
 apply = 새 순서(줄 이름 목록)를 받는 함수. 줄의 순서가 자료의 순서인 목록에서 씁니다. 없으면 화면의 줄만 옮깁니다."""
 TAG='BeatCutHeading'
 def __init__(self,table,keys=None,apply=None):
  self.table=table;self.keys=keys or {};self.apply=apply;self.col=None;self.down=False
  cols=(['#0'] if 'tree' in str(table['show']) else [])+list(table['columns']);self.titles={c:table.heading(c,'text') for c in cols}
  for c in cols:table.heading(c,command=lambda c=c:self.press(c))
  # 제목을 빠르게 두 번 누르면 줄을 두 번 클릭한 동작(재생, 불러오기) 대신 정렬만 두 번 바뀝니다.
  table.bindtags((self.TAG,)+table.bindtags());table.bind_class(self.TAG,'<Double-Button-1>',self.twice)
 @staticmethod
 def twice(e):
  if e.widget.identify_region(e.x,e.y) in ('heading','separator'):e.widget.tk.call('ttk::treeview::Press',e.widget,e.x,e.y);return 'break'
 def press(self,col):
  down=not self.down if col==self.col else False
  if self.order(col,down):self.col=col;self.down=down;self.mark()
 def order(self,col,down):
  t=self.table;key=self.keys.get(col) or (lambda i:natural(t.item(i,'text') if col=='#0' else t.set(i,col)))
  rows=sorted(t.get_children(),key=key,reverse=down)
  if self.apply:return self.apply(rows)   # False = 지금은 바꿀 수 없음
  for n,i in enumerate(rows):t.move(i,'',n)
  pick=t.selection()
  if pick:t.see(pick[0])
  return True
 def again(self):
  """목록을 다시 채운 뒤 고른 정렬을 유지합니다."""
  if self.col is not None:self.order(self.col,self.down)
 def clear(self):
  """순서를 직접 바꾸었으므로 정렬 표시를 지웁니다."""
  if self.col is not None:self.col=None;self.down=False;self.mark()
 def mark(self):
  for c,text in self.titles.items():self.table.heading(c,text=text+('  ▼' if self.down else '  ▲') if c==self.col else text)

class ClipList(ttk.Treeview):
 """The videos with their shape and share. Rows are numbered from 0."""
 def __init__(self,parent):
  s=ttk.Style(parent);s.configure('Clips.Treeview',font=(F,14),rowheight=34,background=BG,fieldbackground=BG,foreground=T,borderwidth=0);s.configure('Clips.Treeview.Heading',font=(F,11),background=B,foreground=M,relief='flat')
  s.map('Clips.Treeview',background=[('selected','#385444')],foreground=[('selected',T)]);s.map('Clips.Treeview.Heading',background=[('active',B)])
  s.layout('Clips.Treeview',[('Treeview.treearea',{'sticky':'nswe'})])
  super().__init__(parent,style='Clips.Treeview',columns=('name','shape','share'),show='headings',selectmode='browse',height=4)
  self.side=SideBar(self,self.yview);self.configure(yscrollcommand=self.scrolled)   # shown only when the list is longer than its place
  for c,t,w,grow in (('name','영상',250,True),('shape','화면 비율',130,False),('share','사용 비중',130,False)):
   self.heading(c,text=t,anchor='w' if c=='name' else 'center');self.column(c,width=w,minwidth=60,stretch=grow,anchor='w' if c=='name' else 'center')
 def scrolled(self,a,b):
  self.side.set(a,b)
  if float(a)<=0 and float(b)>=1:self.side.place_forget()
  else:self.side.place(relx=1,y=26,anchor='ne',relheight=1,height=-26)
 def fill(self,rows,chosen):
  """rows = (name, shape, share). Rows are changed in place, so the list does not jump."""
  have=len(self.get_children())
  for n in range(len(rows),have):self.delete(str(n))
  for n,row in enumerate(rows):
   if n<have:self.item(str(n),values=row)
   else:self.insert('','end',iid=str(n),values=row)
  if rows:
   chosen=max(0,min(chosen,len(rows)-1))
   if self.curselection()!=(chosen,):self.selection_set(str(chosen))
   self.see(str(chosen))
 def curselection(self):return tuple(int(i) for i in self.selection())
