import tkinter as tk
from tkinter import filedialog as fd,messagebox as mb,ttk
import equalizer,soundmeter,threading,queue,tempfile,os,sys,time
from music import LONGEST,MODES,RATE,decode,Path
from tracks import catalog,remember,seconds,clock,users,trash,BASE
from concurrent.futures import ThreadPoolExecutor
from main_ui import Sorter

def screen_area(w):
    """w가 있는 모니터에서 작업 표시줄을 뺀 영역 (x, y, 너비, 높이)."""
    if sys.platform=='win32':
        try:
            import ctypes
            from ctypes import wintypes as wt
            class Info(ctypes.Structure):_fields_=[('size',wt.DWORD),('all',wt.RECT),('work',wt.RECT),('flags',wt.DWORD)]
            u=ctypes.WinDLL('user32')   # 다른 코드의 ctypes 설정과 섞이지 않게 따로 엽니다
            u.MonitorFromWindow.argtypes=[wt.HWND,wt.DWORD];u.MonitorFromWindow.restype=wt.HMONITOR
            u.GetMonitorInfoW.argtypes=[wt.HMONITOR,ctypes.POINTER(Info)]
            i=Info();i.size=ctypes.sizeof(i)
            if u.GetMonitorInfoW(u.MonitorFromWindow(w.winfo_id(),2),ctypes.byref(i)):   # 2 = 가장 가까운 모니터
                r=i.work;return r.left,r.top,r.right-r.left,r.bottom-r.top
        except (OSError,AttributeError):pass
    return 0,0,w.winfo_screenwidth(),w.winfo_screenheight()

def frame_size(w):
    """창 테두리와 제목 줄이 더하는 너비와 높이."""
    if sys.platform!='win32':return 0,0
    import ctypes
    m=ctypes.windll.user32.GetSystemMetrics;edge=m(32)+m(92);return 2*edge,2*edge+m(4)

def place(w,parent=None,size=None):
    """창을 화면 한가운데에 놓습니다. parent가 있으면 그 창이 있는 모니터를 씁니다. size = 정해 둔 너비와 높이."""
    w.update_idletasks()
    width,height=size or (max(w.winfo_width(),w.winfo_reqwidth(),w.minsize()[0]),max(w.winfo_height(),w.winfo_reqheight(),w.minsize()[1]))
    X,Y,W,H=screen_area(parent or w);a,b=frame_size(w)
    x=X+max(0,(W-width-a)//2);y=Y+max(0,(H-height-b)//2)   # 화면보다 큰 창은 제목 줄이 보이게 위에 맞춥니다
    w.geometry((f'{width}x{height}' if size else '')+f'+{x}+{y}')

def center(w,parent):
    """완성된 창을 화면 한가운데에 보여 줍니다. 자리를 정하는 동안 숨겨서 왼쪽 위에 잠깐 나타나지 않게 합니다."""
    if not w.winfo_viewable():w.withdraw()
    place(w,parent)
    if w.state()=='withdrawn':w.deiconify();w.update_idletasks()

def discard(app,path,parent):
    """확인한 뒤 음원을 휴지통으로 보냅니다. 음원 보관함과 노래 만들기 창이 함께 씁니다. True = 보냄, False = 취소, 실패하면 OSError."""
    path=Path(path).resolve();tl=app.timeline or {};same=lambda f:bool(f) and Path(f).resolve()==path
    now=same(app.var['music'].get());where=[f"'{n}' 프로젝트" for n in users(path)]
    if now or any(map(same,(tl.get('audio'),*(r['file'] for r in tl.get('layers',[]))))):where.insert(0,'지금 작업')
    warn='\n\n사용 중: '+', '.join(where[:5])+(f' 외 {len(where)-5}곳' if len(where)>5 else '')+'\n삭제하면 그 작업에서 이 음악을 쓸 수 없습니다.' if where else ''
    if not mb.askyesno('음원 삭제',f'{path.name}\n\n이 음원을 휴지통으로 보낼까요?'+warn,icon='warning' if where else 'question',default='no',parent=parent):return False
    trash(path)
    if now:app.var['music'].set('');app.info.set('선택했던 음원을 삭제했습니다. 음악을 다시 골라 주세요.')
    return True

class Library:
 LENGTHS={}   # 한 번 읽은 음원 길이. (경로, 수정 시각) → 초 또는 None. 창을 다시 열 때 또 읽지 않습니다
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
    a=row();btn(a,'▶ 미리듣기',self.play);btn(a,'■ 정지',self.stop);btn(a,'이 음원 선택',self.choose,True);btn(a,'삭제',self.delete);btn(a,'폴더 열기',self.open);btn(a,'닫기',self.close)
    self.time=tk.StringVar();tk.Label(a,textvariable=self.time,bg=bg,fg=accent,font=('맑은 고딕',14,'bold')).pack(side='right')   # 재생 중인 시간
    # 재생 위치 막대. 누르거나 끌어서 듣고 싶은 곳으로 옮깁니다
    self.seeker=soundmeter.Seeker(w,lambda at,all:self.time.set(f'{clock(at)} / {clock(all)}'),lambda:(self.stop(),self.msg.set('재생 위치를 옮기지 못했습니다. 다시 들어 주세요.')));self.seeker.pack(fill='x',pady=(4,2))
    self.msg=tk.StringVar();self.where=tk.StringVar()
    for v,col in [(self.msg,accent),(self.where,fg)]:
        tk.Label(w,textvariable=v,bg=bg,fg=col,anchor='w',justify='left',wraplength=745,font=('맑은 고딕',10)).pack(fill='x',pady=2)
    style=ttk.Style(w);style.configure('Tracks.Treeview',font=font,rowheight=34,background='#1b2027',fieldbackground='#1b2027',foreground=fg)
    style.configure('Tracks.Treeview.Heading',font=('맑은 고딕',11,'bold'))
    box=tk.Frame(w);box.pack(fill='both',expand=True,pady=6)
    self.tree=t=ttk.Treeview(box,columns=('type','title','length','date'),show='headings',height=10,style='Tracks.Treeview',selectmode='browse')
    for key,title,width in [('type','종류',137),('title','음원 파일',432),('length','길이',84),('date','수정 일시',176)]:
        t.heading(key,text=title);t.column(key,width=width,stretch=key=='title',anchor='e' if key=='length' else 'w')
    sb=ttk.Scrollbar(box,command=t.yview);sb.pack(side='right',fill='y');t.configure(yscrollcommand=sb.set);t.pack(side='left',fill='both',expand=True)
    self.lengths=queue.Queue();self.asked=set();self.pool=ThreadPoolExecutor(3)   # 길이는 뒤에서 읽어 창이 바로 열리게 합니다
    self.sorter=Sorter(t,dict(length=lambda i:self.length(int(i)) or 0));t.bind('<Delete>',lambda e:self.delete());t.bind('<<TreeviewSelect>>',self.selected);t.bind('<Double-1>',lambda e:self.play());t.bind('<Return>',lambda e:self.choose())
    self.kind.trace_add('write',self.filter);self.term.trace_add('write',self.filter)
    w.protocol('WM_DELETE_WINDOW',self.close);w.bind('<Escape>',lambda e:self.close())
    self.scan();center(w,parent);w.grab_set();w.after(70,self.poll)
 def scan(self):
    self.rows=catalog(self.app.var['out'].get());self.filter()
    for stamp,_,p in self.rows:
        if (p,stamp) not in self.LENGTHS and (p,stamp) not in self.asked:self.asked.add((p,stamp));self.pool.submit(lambda k=(p,stamp):self.lengths.put((k,seconds(k[0]))))
 def length(self,i):
    stamp,_,p=self.rows[i];return self.LENGTHS.get((p,stamp))
 def show_lengths(self):
    """다 읽은 길이를 목록에 채웁니다."""
    new=set()
    while not self.lengths.empty():
        k,s=self.lengths.get();self.LENGTHS[k]=s;new.add(k)
    if not new:return
    for i in self.tree.get_children():
        stamp,_,p=self.rows[int(i)]
        if (p,stamp) in new:self.tree.set(i,'length',self.length_text(int(i)))
    if self.sorter.col=='length':self.sorter.again()   # 길이로 정렬해 두었으면 순서도 맞춥니다
 def length_text(self,i):
    s=self.length(i);return '-' if s is None else clock(s)
 def filter(self,*_):
    self.stop();self.tree.delete(*self.tree.get_children());self.path=None;self.where.set('')
    for i,(stamp,k,p) in enumerate(self.rows):
        if self.kind.get() not in ('전체',k) or self.term.get().lower() not in p.name.lower():continue
        self.tree.insert('',tk.END,iid=str(i),values=(k,p.name,self.length_text(i),time.strftime('%Y-%m-%d %H:%M',time.localtime(stamp))))
    self.sorter.again();ids=self.tree.get_children()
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
 def delete(self):
    """고른 음원을 확인한 뒤 휴지통으로 보냅니다."""
    self.selected();path=self.path
    if not path or not self.tree.selection():self.msg.set('삭제할 음원을 선택하세요.');return
    self.stop()
    try:
        if not discard(self.app,path,self.window):return
    except OSError:self.msg.set('삭제하지 못했습니다. 다른 프로그램에서 쓰고 있는지 확인하세요.');return
    ids=self.tree.get_children();n=ids.index(self.tree.selection()[0]);near=ids[n+1] if n+1<len(ids) else ids[n-1] if n else None
    keep=self.rows[int(near)][2] if near else None;self.scan()
    for i in self.tree.get_children():   # 지운 자리의 다음 곡을 이어서 고릅니다
        if self.rows[int(i)][2]==keep:self.tree.selection_set(i);self.tree.focus(i);self.tree.see(i);self.selected()
    self.msg.set('휴지통으로 보냈습니다 · '+path.name)
 def open(self):
    if self.path and self.path.parent.exists():os.startfile(str(self.path.parent))
 def stop(self):
    self.token+=1
    try:soundmeter.stop()
    except RuntimeError:pass
    if self.tmp:self.tmp.cleanup();self.tmp=None
    self.seeker.show(None);self.time.set('');self.msg.set('재생 준비')
 def play(self):
    self.selected()
    if not self.path:return
    self.stop();token=self.token;path=self.path;volume=self.app.vol.get()/100;eq=equalizer.clean(self.app.eq)
    self.msg.set('음원 준비 중…')
    def load():
        try:self.queue.put((token,equalizer.apply(decode(path,LONGEST),eq)*volume))
        except Exception:self.queue.put((token,None))
    threading.Thread(target=load,daemon=True).start()
 def poll(self):
    self.window.after(70,self.poll);self.show_lengths()
    if self.tmp:   # 재생 중이면 시간을 보여 주고, 끝나면 정지한 모습으로 돌립니다
        at=soundmeter.spot()
        if at:self.seeker.show(at)
        else:self.stop()
    while not self.queue.empty():
        token,x=self.queue.get()
        if token!=self.token:continue
        if x is None:self.msg.set('음원을 열지 못했습니다. 파일을 확인하세요.');continue
        try:
            folder=BASE/'.cache'/'codex'/'listen';folder.mkdir(parents=True,exist_ok=True)
            self.tmp=tempfile.TemporaryDirectory(dir=folder);p=Path(self.tmp.name)/'preview.wav'
            soundmeter.play(p,x)
            long=len(x)>LONGEST*RATE   # 10분이 넘는 파일만 앞부분을 들려줍니다
            self.msg.set('재생 중 · '+('앞 10분만 · ' if long else '')+('이퀄라이저 적용 · ' if equalizer.active(self.app.eq) else '')+self.path.name)
        except Exception:self.msg.set('오디오 장치 또는 임시 폴더를 확인하세요.')
 def choose(self):
    self.selected()
    if not self.path or not self.path.exists():self.msg.set('재생할 파일을 선택하세요.');return
    self.app.var['music'].set(str(self.path));self.app.var['mode'].set(MODES[1])
    self.app.info.set('선택한 음원 · '+self.path.name);self.close()
 def close(self):
    self.stop();self.pool.shutdown(wait=False,cancel_futures=True);self.window.destroy()
    if self.parent!=self.app.r and self.parent.winfo_exists():self.parent.grab_set()


