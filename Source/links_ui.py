"""메인 화면 위쪽의 유튜브 링크 줄: 이 프로젝트에서 올린 영상을 보여 주고, 누르면 브라우저로 엽니다. 저장은 youtube.py의 keep_link가 합니다."""
import tkinter as tk
import webbrowser
import youtube
from main_ui import BG,T,M,A,B,F,small

class Links(tk.Frame):
 def __init__(self,root,above):
  super().__init__(root,bg=BG);self.above=above;self.folder=None;self.rows=[]
  tk.Label(self,text='유튜브',font=(F,12),bg=BG,fg=M).pack(side='left')
  self.title=tk.Label(self,font=(F,12,'underline'),bg=BG,fg=A,cursor='hand2',anchor='w');self.title.pack(side='left',padx=(10,0));self.title.bind('<Button-1>',lambda e:self.open(0))
  self.state=tk.Label(self,font=(F,12),bg=BG,fg=M);self.state.pack(side='left',padx=10)
  self.copy=small(self,'링크 복사',self.take,size=11,pady=1);self.copy.pack(side='left')
  # 여러 번 올렸으면 모두 고를 수 있습니다. 새것이 위입니다.
  self.more=tk.Menubutton(self,font=(F,11),bg=B,fg=T,activebackground=B,activeforeground=A,padx=11,pady=3,relief='flat',cursor='hand2');self.menu=tk.Menu(self.more,tearoff=False,font=(F,13));self.more.config(menu=self.menu)
 def load(self,folder):self.folder=folder;self.show()
 def show(self):
  """저장된 링크를 다시 읽습니다. 링크가 없으면 줄을 숨깁니다."""
  self.rows=youtube.links(self.folder)
  if not self.rows:self.pack_forget();return
  short=lambda r,n:(lambda t:t if len(t)<=n else t[:n-1]+'…')(' '.join(str(r.get('title') or '').split()) or youtube.address(r['id']))
  self.title.config(text=short(self.rows[0],60));self.state.config(text=youtube.state(self.rows[0]))
  self.menu.delete(0,'end')
  for n,r in enumerate(self.rows):self.menu.add_command(label=f'{short(r,60)}   {youtube.state(r)}',command=lambda n=n:self.open(n))
  if len(self.rows)>1:self.more.config(text=f'올린 영상 모두 보기 ({len(self.rows)})  ▾');self.more.pack(side='left',padx=8)
  else:self.more.pack_forget()
  self.pack(fill='x',padx=24,pady=(0,8),after=self.above)
 def open(self,n):
  if n<len(self.rows):webbrowser.open(youtube.address(self.rows[n]['id']))
 def take(self):
  self.clipboard_clear();self.clipboard_append(youtube.address(self.rows[0]['id']));self.copy.config(text='복사됨',fg=A);self.after(1200,lambda:self.copy.winfo_exists() and self.copy.config(text='링크 복사',fg=T))
