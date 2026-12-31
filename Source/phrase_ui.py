"""추가 요청에 쓸 영어 문구 설명서. 노래 만들기 창의 03에서 엽니다. 내용은 phrases.py에 있습니다."""
import tkinter as tk
from tkinter import ttk
from library_ui import center
from main_ui import BG,P,T,M,A,Sorter,SideBar,small
from phrases import EXAMPLES,WORDS,TIPS,LIMIT
F=('맑은 고딕',11)
ALL='전체'

class Guide:
 def __init__(self,examples,parent):
  self.examples=examples;self.app=app=examples.app;self.parent=parent
  # (분류, 뜻, 영어). 짧은 표현이 먼저, 묶은 문장이 뒤에 나옵니다
  self.items=[(t,ko,en) for t,rows in WORDS for ko,en in rows]+[('문장 · '+t,ko,en) for t,rows in EXAMPLES for ko,en in rows]
  w=self.win=tk.Toplevel(parent);w.title('BeatCut   /   영어 문구 설명서');w.transient(parent);w.configure(bg=P,padx=16,pady=12)
  def row():
   p=tk.Frame(w,bg=P);p.pack(fill='x',pady=4);return p
  tk.Label(w,text='추가 요청에 넣을 수 있는 영어 단어와 문장',font=(F[0],14,'bold'),bg=P,fg=T,anchor='w').pack(fill='x')
  tk.Label(w,text='\n'.join('·  '+t for t in TIPS),font=F,bg=P,fg=M,justify='left',anchor='w').pack(fill='x',pady=(4,6))
  bar=row();self.group=tk.StringVar(w,value=ALL);self.term=tk.StringVar(w)
  tk.Label(bar,text='분류',font=F,bg=P,fg=M).pack(side='left',padx=4);ttk.Combobox(bar,font=F,textvariable=self.group,values=[ALL,*dict.fromkeys(i[0] for i in self.items)],state='readonly',width=20).pack(side='left',padx=3)
  tk.Label(bar,text='찾기 (한국어, 영어)',font=F,bg=P,fg=M).pack(side='left',padx=(12,4));tk.Entry(bar,font=F,textvariable=self.term,width=22,bg=BG,fg=T,insertbackground=T,bd=0).pack(side='left',ipady=5)
  body=tk.Frame(w,bg=P);body.pack(fill='both',expand=True,pady=4)
  self.table=t=ttk.Treeview(body,style='Compare.Treeview',columns=('group','ko','en'),show='headings',height=13,selectmode='browse')
  for k,text,size in (('group','분류',150),('ko','뜻',300),('en','영어',480)):t.heading(k,text=text);t.column(k,width=size,anchor='w',stretch=k=='en')
  side=SideBar(body,t.yview);side.pack(side='right',fill='y');t.configure(yscrollcommand=side.set);t.pack(side='left',fill='both',expand=True)
  self.sorter=Sorter(t);t.bind('<<TreeviewSelect>>',self.show);t.bind('<Double-1>',lambda e:self.add());t.bind('<Return>',lambda e:self.add())
  # 긴 문장은 표에서 잘리므로 고른 문구 전체를 아래에 보여 줍니다
  self.full=tk.StringVar(w);tk.Label(w,textvariable=self.full,font=(F[0],12),bg=P,fg=T,justify='left',anchor='nw',wraplength=930,height=2).pack(fill='x')
  bar=row();small(bar,'추가 요청에 넣기',self.add,A,12,True).pack(side='left');small(bar,'추가 요청 지우기',examples.clear,size=12).pack(side='left',padx=8);small(bar,'닫기',self.close,size=12).pack(side='right')
  self.say=tk.StringVar(w,value='줄을 두 번 클릭해도 들어갑니다. 여러 개를 이어서 넣을 수 있습니다.');tk.Label(bar,textvariable=self.say,font=F,bg=P,fg=A,anchor='w').pack(side='left',padx=6)
  self.now=tk.StringVar(w);tk.Label(w,textvariable=self.now,font=F,bg=P,fg=M,justify='left',anchor='nw',wraplength=930,height=3).pack(fill='x')
  self.watch=[(v,v.trace_add('write',lambda *_:self.tell())) for v in (app.extra,app.extra_en)]   # 지금 추가 요청이 바뀌면 아래 줄도 바뀝니다
  for v in (self.group,self.term):v.trace_add('write',lambda *_:self.fill())
  self.fill();self.tell();w.bind('<Escape>',lambda e:self.close());w.protocol('WM_DELETE_WINDOW',self.close);center(w,parent);w.grab_set()
 def fill(self):
  """분류와 찾는 말에 맞는 줄만 보여 줍니다."""
  t=self.table;t.delete(*t.get_children());term=self.term.get().strip().casefold()
  for n,i in enumerate(self.items):
   if self.group.get() in (ALL,i[0]) and term in ' '.join(i).casefold():t.insert('','end',iid=str(n),values=i)
  self.sorter.again();rows=t.get_children()
  if rows:t.selection_set(rows[0]);t.see(rows[0])
  self.show()
 def show(self,*_):
  pick=self.table.selection();self.full.set(self.items[int(pick[0])][2] if pick else '맞는 문구가 없습니다.')
 def tell(self):
  text=self.app.request();self.now.set(f'지금 보낼 요청 ({len(text)}/{LIMIT}자): '+(text or '없음'))
 def add(self):
  pick=self.table.selection()
  if pick:self.say.set(self.examples.add(self.items[int(pick[0])][1:]))
 def close(self):
  for v,name in self.watch:v.trace_remove('write',name)
  self.win.destroy();self.parent.grab_set();self.parent.focus_set()
