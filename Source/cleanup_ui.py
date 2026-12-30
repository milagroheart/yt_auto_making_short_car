"""안 쓰는 파일 정리 창. 파일과 용량을 먼저 보여 주고, 확인하면 휴지통으로 보냅니다. 찾는 규칙은 cleanup.py에 있습니다."""
import os,time
import tkinter as tk
from tkinter import ttk,messagebox as mb
import cleanup
from library_ui import center
from preferences import snapshot

BG='#101317';P='#1b2027';T='#f3f5f7';M='#aab5c1';A='#a6f4a1';B='#2c343e';F='맑은 고딕'

def amount(n):return f'{n/1e9:.2f}GB' if n>=1e9 else f'{n/1e6:.1f}MB' if n>=1e5 else f'{max(1,round(n/1e3))}KB'

class Cleanup:
 def __init__(self,app,file):
  self.app=app;self.file=file;self.on=set();self.rows=[]
  w=self.w=tk.Toplevel(app.r);w.withdraw();w.title('BeatCut   /   안 쓰는 파일 정리');w.configure(bg=P,padx=20,pady=16);w.transient(app.r);w.minsize(760,420)
  self.text(f"'{file.parent.name}' 프로젝트에서 지금 편집에 쓰지 않는 파일입니다.",14,T)
  self.text('눌러서 고르거나 빼세요. 완성 영상은 처음에 골라 두지 않습니다. 지운 파일은 휴지통에서 되돌릴 수 있습니다.',12,M)
  box=tk.Frame(w,bg=P);box.pack(fill='both',expand=True,pady=(10,6))
  s=ttk.Style(w);s.configure('Clean.Treeview',font=(F,12),rowheight=30,background=BG,fieldbackground=BG,foreground=T);s.configure('Clean.Treeview.Heading',font=(F,11))
  s.map('Clean.Treeview',background=[('selected','#24352b')],foreground=[('selected',T)])
  self.table=t=ttk.Treeview(box,columns=('size','date'),height=11,selectmode='browse',style='Clean.Treeview')
  for c,name,n in (('#0','파일',520),('size','용량',110),('date','수정 일시',170)):t.heading(c,text=name);t.column(c,width=n,anchor='e' if c=='size' else 'w',stretch=c=='#0')
  bar=ttk.Scrollbar(box,command=t.yview);bar.pack(side='right',fill='y');t.config(yscrollcommand=bar.set);t.pack(side='left',fill='both',expand=True)
  t.tag_configure('kind',foreground=A,font=(F,12,'bold'))
  t.bind('<ButtonRelease-1>',self.click);t.bind('<space>',lambda e:self.flip(t.focus()))
  self.note=tk.StringVar();tk.Label(w,textvariable=self.note,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=780).pack(fill='x')
  box=tk.Frame(w,bg=P);box.pack(fill='x',pady=(8,0))
  self.button(box,'닫기',w.destroy);self.go=self.button(box,'',self.send,True)
  self.button(box,'프로젝트 폴더 열기',lambda:os.startfile(str(file.parent)),side='left')
  w.bind('<Escape>',lambda e:w.destroy());self.scan(True);center(w,app.r);w.grab_set()
 def text(self,t,size,color):tk.Label(self.w,text=t,font=(F,size),bg=P,fg=color,justify='left',anchor='w').pack(fill='x')
 def button(self,box,t,fn,bright=False,side='right'):
  b=tk.Button(box,text=t,command=fn,font=(F,12,'bold' if bright else 'normal'),bg=A if bright else B,fg=BG if bright else T,disabledforeground='#66717c',activebackground=A,relief='flat',bd=0,padx=10,pady=5);b.pack(side=side,padx=(6,0) if side=='right' else 0);return b

 # ---- 목록
 def scan(self,first=False):
  """안 쓰는 파일을 다시 찾습니다. 처음에는 완성 영상만 빼고 모두 골라 둡니다."""
  self.rows=cleanup.find(self.file,snapshot(self.app))
  self.on={i for i,r in enumerate(self.rows) if first and r[0]!=cleanup.VIDEO}
  t=self.table;t.delete(*t.get_children())
  for kind in cleanup.KINDS:
   ids=self.group(kind)
   if not ids:continue
   t.insert('','end',iid=kind,open=True,tags='kind')
   for i in ids:_,paths,n,stamp=self.rows[i];t.insert(kind,'end',iid=str(i),values=(amount(n),time.strftime('%Y-%m-%d %H:%M',time.localtime(stamp))))
  self.show()
  if first:self.note.set('' if self.rows else '정리할 파일이 없습니다. 모두 쓰는 중입니다.')
 def group(self,kind):return [i for i,r in enumerate(self.rows) if r[0]==kind]
 def show(self):
  for kind in cleanup.KINDS:
   ids=self.group(kind)
   if not ids:continue
   got=self.on&set(ids);self.table.item(kind,text=f"{'☑' if len(got)==len(ids) else '☐'}  {kind}  ({len(got)}/{len(ids)}개)",values=(amount(sum(self.rows[i][2] for i in ids)),''))
   for i in ids:self.table.item(str(i),text=f"{'☑' if i in self.on else '☐'}  {self.rows[i][1][0].name}")
  self.go.config(text=f'{len(self.on)}개 휴지통으로  ·  {amount(self.total())}' if self.on else '고른 파일 없음',state='normal' if self.on else 'disabled')
 def total(self):return sum(self.rows[i][2] for i in self.on)
 def click(self,e):
  # 펼침 화살표와 제목 줄을 누를 때는 고르지 않습니다
  if self.table.identify_region(e.x,e.y) in ('tree','cell') and 'indicator' not in self.table.identify_element(e.x,e.y):self.flip(self.table.identify_row(e.y))
 def flip(self,iid):
  """한 줄을 고르거나 뺍니다. 묶음 제목이면 그 묶음 전체."""
  if not iid:return
  ids=set(self.group(iid)) if iid in cleanup.KINDS else {int(iid)}
  self.on=self.on-ids if ids<=self.on else self.on|ids;self.show()

 # ---- 휴지통
 def send(self):
  videos=sum(self.rows[i][0]==cleanup.VIDEO for i in self.on)
  warn=f'\n\n완성 영상 {videos}개가 들어 있습니다.' if videos else ''
  if not mb.askyesno('안 쓰는 파일 정리',f'{len(self.on)}개 ({amount(self.total())})를 휴지통으로 보낼까요?'+warn+'\n\n디스크 공간은 휴지통을 비워야 늘어납니다.',icon='warning' if videos else 'question',default='no',parent=self.w):return
  chosen=[self.rows[i][1][0] for i in sorted(self.on)]
  self.go.config(state='disabled');self.note.set('휴지통으로 보내는 중…');self.w.update_idletasks()
  try:
   done,failed=cleanup.remove(self.file,snapshot(self.app),chosen);self.scan()
  except (OSError,ValueError) as ex:self.note.set('정리하지 못했습니다. '+str(ex)[:150]);self.show();return
  a=self.app
  if a.result and not a.result.exists():a.result=None;a.open.config(state='disabled')   # 지운 영상을 여는 단추는 끔
  self.note.set(f'{len(chosen)-len(failed)}개 ({amount(done)})를 휴지통으로 보냈습니다.'+(f' {len(failed)}개는 보내지 못했습니다. 다른 프로그램에서 쓰고 있는지 확인하세요: '+', '.join(failed[:3]) if failed else ''))
