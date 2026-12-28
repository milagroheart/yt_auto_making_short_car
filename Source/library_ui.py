import tkinter as tk
from tkinter import filedialog as fd,ttk
import winsound,threading,queue,tempfile,os,time
from music import MODES,decode,writeaudio,Path
from tracks import catalog,remember,BASE

def center(w,parent):
    w.update_idletasks()
    width=max(w.winfo_width(),w.winfo_reqwidth())
    height=max(w.winfo_height(),w.winfo_reqheight())
    x=parent.winfo_rootx()+(parent.winfo_width()-width)//2
    y=parent.winfo_rooty()+(parent.winfo_height()-height)//2
    if not parent.winfo_viewable():
        x=(w.winfo_screenwidth()-width)//2;y=(w.winfo_screenheight()-height)//2
    if 0<=parent.winfo_rootx()<w.winfo_screenwidth():
        x=max(0,min(x,w.winfo_screenwidth()-width-12))
        y=max(32,min(y,w.winfo_screenheight()-height-45))
    x-=w.winfo_rootx()-w.winfo_x()
    y-=w.winfo_rooty()-w.winfo_y()
    w.geometry(f'+{x}+{y}')

class Library:
 def __init__(self,app,parent):
    self.app=app;self.parent=parent;self.token=0;self.path=None;self.queue=queue.Queue();self.tmp=None
    self.window=w=tk.Toplevel(parent);w.withdraw();w.title('BeatCut   /   음원 보관함');w.transient(parent)
    bg='#101317';fg='#f3f5f7';accent='#a6f4a1';font=('맑은 고딕',12)
    w.configure(bg=bg,padx=16,pady=14)
    w.minsize(680,370)
    def row():
        p=tk.Frame(w,bg=bg);p.pack(fill='x',pady=4);return p
    def btn(p,t,f,hi=False):
        tk.Button(p,text=t,command=f,font=font,relief='flat',bg=accent if hi else '#303946',fg=bg if hi else fg,padx=10,pady=5).pack(side='left',padx=3)
    a=row();self.kind=tk.StringVar(value='전체')
    ttk.Combobox(a,state='readonly',values=['전체','ElevenLabs','로컬 AI 노래','무료 작곡','이전 프로젝트','기타 음원'],textvariable=self.kind,font=font,width=13).pack(side='left')
    tk.Label(a,text='파일명 검색',bg=bg,fg=fg,font=font).pack(side='left',padx=8)
    self.term=tk.StringVar();tk.Entry(a,textvariable=self.term,font=font,width=19).pack(side='left')
    btn(a,'폴더 추가',self.add);btn(a,'새로고침',self.scan)
    a=row();btn(a,'▶ 미리듣기',self.play);btn(a,'■ 정지',self.stop);btn(a,'이 음원 선택',self.choose,True);btn(a,'폴더 열기',self.open);btn(a,'닫기',self.close)
    self.msg=tk.StringVar();self.where=tk.StringVar()
    for v,col in [(self.msg,accent),(self.where,fg)]:
        tk.Label(w,textvariable=v,bg=bg,fg=col,anchor='w',justify='left',wraplength=745,font=('맑은 고딕',10)).pack(fill='x',pady=2)
    style=ttk.Style(w);style.configure('Tracks.Treeview',font=font,rowheight=34,background='#1b2027',fieldbackground='#1b2027',foreground=fg)
    style.configure('Tracks.Treeview.Heading',font=('맑은 고딕',11,'bold'))
    box=tk.Frame(w);box.pack(fill='both',expand=True,pady=6)
    self.tree=t=ttk.Treeview(box,columns=('type','title','date'),show='headings',height=10,style='Tracks.Treeview',selectmode='browse')
    for key,title,width in [('type','종류',137),('title','음원 파일',432),('date','수정 일시',176)]:
        t.heading(key,text=title);t.column(key,width=width,stretch=key=='title')
    sb=ttk.Scrollbar(box,command=t.yview);sb.pack(side='right',fill='y');t.configure(yscrollcommand=sb.set);t.pack(side='left',fill='both',expand=True)
    t.bind('<<TreeviewSelect>>',self.selected);t.bind('<Double-1>',lambda e:self.play());t.bind('<Return>',lambda e:self.choose())
    self.kind.trace_add('write',self.filter);self.term.trace_add('write',self.filter)
    w.protocol('WM_DELETE_WINDOW',self.close);w.bind('<Escape>',lambda e:self.close())
    self.scan();w.deiconify();center(w,parent);w.grab_set();w.after(70,self.poll)
 def scan(self):
    self.rows=catalog(self.app.var['out'].get());self.filter()
 def filter(self,*_):
    self.stop();self.tree.delete(*self.tree.get_children());self.path=None;self.where.set('')
    for i,(stamp,k,p) in enumerate(self.rows):
        if self.kind.get() not in ('전체',k) or self.term.get().lower() not in p.name.lower():continue
        self.tree.insert('',tk.END,iid=str(i),values=(k,p.name,time.strftime('%Y-%m-%d %H:%M',time.localtime(stamp))))
    ids=self.tree.get_children()
    if ids:self.tree.selection_set(ids[0]);self.selected()
    self.msg.set(f'{len(ids)}곡 · 더블클릭으로 듣기 · Enter로 선택' if ids else '음원이 없습니다. 다른 폴더를 추가하거나 필터를 확인하세요.')
 def selected(self,*_):
    sel=self.tree.selection()
    if sel:
        path=self.rows[int(sel[0])][2]
        if self.path!=path:self.stop();self.path=path;self.where.set(str(path))
 def add(self):
    d=fd.askdirectory(parent=self.window,title='음원이 저장된 폴더 추가')
    if d:
        try:remember(d);self.kind.set('전체');self.term.set('');self.scan()
        except OSError:self.msg.set('폴더 정보를 저장하지 못했습니다.')
 def open(self):
    if self.path and self.path.parent.exists():os.startfile(str(self.path.parent))
 def stop(self):
    self.token+=1
    try:winsound.PlaySound(None,0)
    except RuntimeError:pass
    if self.tmp:self.tmp.cleanup();self.tmp=None
    self.msg.set('재생 준비')
 def play(self):
    self.selected()
    if not self.path:return
    self.stop();token=self.token;path=self.path;volume=self.app.vol.get()/100
    self.msg.set('음원 준비 중…')
    def load():
        try:self.queue.put((token,decode(path,90)*volume))
        except Exception:self.queue.put((token,None))
    threading.Thread(target=load,daemon=True).start()
 def poll(self):
    self.window.after(70,self.poll)
    while not self.queue.empty():
        token,x=self.queue.get()
        if token!=self.token:continue
        if x is None:self.msg.set('음원을 열지 못했습니다. 파일을 확인하세요.');continue
        try:
            folder=BASE/'.cache'/'codex'/'listen';folder.mkdir(parents=True,exist_ok=True)
            self.tmp=tempfile.TemporaryDirectory(dir=folder);p=Path(self.tmp.name)/'preview.wav'
            writeaudio(p,x);winsound.PlaySound(str(p),winsound.SND_FILENAME|winsound.SND_ASYNC)
            self.msg.set('미리듣기 · 최대 90초 · '+self.path.name)
        except Exception:self.msg.set('오디오 장치 또는 임시 폴더를 확인하세요.')
 def choose(self):
    self.selected()
    if not self.path or not self.path.exists():self.msg.set('재생할 파일을 선택하세요.');return
    self.app.var['music'].set(str(self.path));self.app.var['mode'].set(MODES[1])
    self.app.info.set('선택한 음원 · '+self.path.name);self.close()
 def close(self):
    self.stop();self.window.destroy()
    if self.parent!=self.app.r and self.parent.winfo_exists():self.parent.grab_set()


