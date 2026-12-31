import tkinter as tk
from tkinter import filedialog as fd,messagebox as mb,ttk
import equalizer,soundmeter,threading,queue,tempfile,os,sys,time
from music import LONGEST,MODES,RATE,decode,Path
from tracks import catalog,remember,seconds,clock,users,trash,split,rename,relink,swap,kind_of,BASE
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
    """확인한 뒤 음원을 휴지통으로 보냅니다. 음원 보관함과 노래 만들기 창이 함께 씁니다. path = 파일 하나 또는 목록.
    보낸 파일의 목록을 돌려줍니다. 취소하면 빈 목록, 하나도 보내지 못하면 OSError."""
    paths=[Path(p).resolve() for p in (path if isinstance(path,list) else [path])];tl=app.timeline or {};same=lambda f:bool(f) and Path(f).resolve() in paths
    now=same(app.var['music'].get());where=[f"'{n}' 프로젝트" for n in users(*paths)]
    if now or any(map(same,(tl.get('audio'),*(r['file'] for r in tl.get('layers',[]))))):where.insert(0,'지금 작업')
    warn='\n\n사용 중: '+', '.join(where[:5])+(f' 외 {len(where)-5}곳' if len(where)>5 else '')+'\n삭제하면 그 작업에서 이 음악을 쓸 수 없습니다.' if where else ''
    names='\n'.join(p.name for p in paths[:8])+(f'\n외 {len(paths)-8}곡' if len(paths)>8 else '');what='이 음원을' if len(paths)==1 else f'음원 {len(paths)}곡을'
    if not mb.askyesno('음원 삭제',f'{names}\n\n{what} 휴지통으로 보낼까요?'+warn,icon='warning' if where else 'question',default='no',parent=parent):return []
    sent=[]
    for p in paths:
        try:trash(p);sent.append(p)
        except OSError:
            if len(paths)==1:raise
    if not sent:raise OSError('휴지통으로 보내지 못했습니다.')
    if now and not Path(app.var['music'].get()).exists():app.var['music'].set('');app.info.set('선택했던 음원을 삭제했습니다. 음악을 다시 골라 주세요.')
    return sent

def reconnect(app,old,new):
    """이름을 바꾼 음원을 쓰는 곳을 모두 새 경로로 잇습니다. 지금 작업은 화면의 값을 바꾸고(자동 저장됨), 다른 프로젝트는 파일을 고칩니다. 고치지 못한 프로젝트 이름을 돌려줍니다."""
    def change(s):
        try:return str(new) if s.lower().endswith(old.name.lower()) and Path(s).resolve()==old else s
        except (OSError,ValueError):return s
    music=app.var['music'].get();begin=app.var['begin'].get()
    if change(music)!=music:app.var['music'].set(change(music));app.var['begin'].set(begin)   # 음악 칸을 바꾸면 시작 위치가 0이 되므로 되돌립니다
    app.vocals.update({k:swap(app.vocals[k],change) for k in ('backing','stem','lays') if k in app.vocals})
    if app.timeline:app.timeline.update({k:swap(app.timeline[k],change) for k in ('audio','layers','sounds') if k in app.timeline})
    app.asked={change(k):v for k,v in app.asked.items()}
    return relink(old,new,getattr(getattr(app,'session',None),'file',None))

class Library:
 LENGTHS={}   # 한 번 읽은 음원 길이. (경로, 수정 시각) → 초 또는 None. 창을 다시 열 때 또 읽지 않습니다
 def __init__(self,app,parent):
    self.app=app;self.parent=parent;self.token=0;self.path=None;self.queue=queue.Queue();self.tmp=None;self.entry=self.anchor=None;self.playing=''   # entry: 이름을 고치는 칸, anchor: 끌어서 고르기 시작한 줄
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
    a=row();btn(a,'▶ 미리듣기',self.play);btn(a,'■ 정지',self.stop);btn(a,'이 음원 선택',self.choose,True);btn(a,'이름 변경',self.edit);btn(a,'삭제',self.delete);btn(a,'폴더 열기',self.open);btn(a,'닫기',self.close)
    self.time=tk.StringVar();tk.Label(a,textvariable=self.time,bg=bg,fg=accent,font=('맑은 고딕',14,'bold')).pack(side='right')   # 재생 중인 시간
    # 재생 위치 막대. 누르거나 끌어서 듣고 싶은 곳으로 옮깁니다
    self.seeker=soundmeter.Seeker(w,lambda at,all:self.time.set(f'{clock(at)} / {clock(all)}'),lambda:(self.stop(),self.msg.set('재생 위치를 옮기지 못했습니다. 다시 들어 주세요.')));self.seeker.pack(fill='x',pady=(4,2))
    # 듣는 볼륨. 메인 화면의 볼륨과 같은 값이고 듣는 중에도 바로 바뀝니다. 완성 영상의 음량은 바뀌지 않습니다
    a=row();tk.Label(a,text='듣는 볼륨',bg=bg,fg=fg,font=font).pack(side='left',padx=(3,8));soundmeter.stereo(a,self.app.loud,bg=bg,width=240).pack(side='left',fill='x',expand=True)
    self.msg=tk.StringVar();self.where=tk.StringVar()
    for v,col in [(self.msg,accent),(self.where,fg)]:
        tk.Label(w,textvariable=v,bg=bg,fg=col,anchor='w',justify='left',wraplength=745,font=('맑은 고딕',10)).pack(fill='x',pady=2)
    style=ttk.Style(w);style.configure('Tracks.Treeview',font=font,rowheight=34,background='#1b2027',fieldbackground='#1b2027',foreground=fg)
    style.configure('Tracks.Treeview.Heading',font=('맑은 고딕',11,'bold'))
    box=tk.Frame(w);box.pack(fill='both',expand=True,pady=6)
    self.tree=t=ttk.Treeview(box,columns=('type','title','length','date'),show='headings',height=10,style='Tracks.Treeview',selectmode='extended')   # Ctrl, Shift, 끌기, Ctrl+A로 여러 곡 선택
    for key,title,width in [('type','종류',137),('title','음원 파일',432),('length','길이',84),('date','수정 일시',176)]:
        t.heading(key,text=title);t.column(key,width=width,stretch=key=='title',anchor='e' if key=='length' else 'w')
    sb=ttk.Scrollbar(box,command=t.yview);sb.pack(side='right',fill='y');t.configure(yscrollcommand=sb.set);t.pack(side='left',fill='both',expand=True)
    self.lengths=queue.Queue();self.asked=set();self.pool=ThreadPoolExecutor(3)   # 길이는 뒤에서 읽어 창이 바로 열리게 합니다
    self.sorter=Sorter(t,dict(length=lambda i:self.length(int(i)) or 0));t.bind('<Delete>',lambda e:self.delete());t.bind('<<TreeviewSelect>>',self.selected);t.bind('<Double-1>',lambda e:None if e.state&5 else self.play());t.bind('<Return>',lambda e:self.choose())
    t.bind('<F2>',lambda e:self.edit());t.bind('<Control-a>',self.every);t.bind('<ButtonPress-1>',self.press);t.bind('<B1-Motion>',self.drag)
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
    self.finish(False);self.stop();self.tree.delete(*self.tree.get_children());self.path=None;self.where.set('')
    for i,(stamp,k,p) in enumerate(self.rows):
        if self.kind.get() not in ('전체',k) or self.term.get().lower() not in p.name.lower():continue
        self.tree.insert('',tk.END,iid=str(i),values=(k,p.name,self.length_text(i),time.strftime('%Y-%m-%d %H:%M',time.localtime(stamp))))
    self.sorter.again();ids=self.tree.get_children()
    if ids:self.tree.selection_set(ids[0]);self.selected()
    self.msg.set(f'{len(ids)}곡 · 더블클릭으로 듣기 · Enter로 선택 · F2로 이름 변경 · Ctrl, Shift, 끌기로 여러 곡 선택' if ids else '음원이 없습니다. 다른 폴더를 추가하거나 필터를 확인하세요.')
 def selected(self,*_):
    """고른 곡을 기억합니다. 여러 곡이면 마지막에 누른 곡을 듣고, 고르는 동안 재생은 멈추지 않습니다."""
    sel=self.tree.selection();now=self.tree.focus()
    path=self.rows[int(now if now in sel else sel[0])][2] if sel else None
    if len(sel)==1 and self.path!=path:self.stop()
    self.path=path;self.where.set((f'{len(sel)}곡 선택 · ' if len(sel)>1 else '')+str(path) if path else '');self.finish()
 def every(self,*_):self.tree.selection_set(self.tree.get_children());return 'break'
 def press(self,e):self.anchor=None if e.state&5 or self.tree.identify_region(e.x,e.y)!='cell' else self.tree.identify_row(e.y)
 def drag(self,e):
    """누른 줄부터 지금 줄까지 고릅니다."""
    i=self.tree.identify_row(e.y);ids=self.tree.get_children()
    if not i or self.anchor not in ids:return
    a,b=sorted((ids.index(self.anchor),ids.index(i)));pick=ids[a:b+1]
    if pick!=self.tree.selection():self.tree.focus(i);self.tree.selection_set(pick);self.tree.see(i)
 def edit(self):
    """목록 안에서 이름을 고칩니다. Enter나 다른 곳을 누르면 저장, Esc는 취소."""
    self.selected();sel=self.tree.selection()
    if len(sel)!=1:self.msg.set('이름은 한 곡씩 바꿀 수 있습니다. 한 곡만 선택하세요.' if sel else '이름을 바꿀 음원을 선택하세요.');return
    if self.app.running or self.app.busy:self.msg.set('진행 중인 작업이 끝난 뒤 이름을 바꾸세요.');return
    self.tree.see(sel[0]);self.tree.update_idletasks();name,tail=split(self.path)
    self.entry=e=tk.Entry(self.tree,font=('맑은 고딕',12),bg='#f3f5f7',fg='#101317',insertbackground='#101317',relief='flat',highlightthickness=2,highlightcolor='#a6f4a1');e.row=sel[0]
    e.insert(0,name);e.select_range(0,'end');e.icursor('end');self.follow();e.focus_set()
    e.bind('<Return>',lambda _:self.finish(stay=True) or 'break');e.bind('<KP_Enter>',lambda _:self.finish(stay=True) or 'break');e.bind('<Escape>',lambda _:self.finish(False) or 'break');e.bind('<FocusOut>',lambda _:self.finish())
    self.msg.set('Enter로 저장 · Esc로 취소'+(f' · 종류를 알리는 끝의 {tail}{self.path.suffix}는 그대로 남습니다' if tail else ''))
 def follow(self):
    """목록을 움직이거나 정렬해도 고치는 칸이 그 줄을 따라갑니다."""
    box=self.tree.bbox(self.entry.row,'title')
    if box:self.entry.place(x=box[0],y=box[1],width=box[2],height=box[3])
    else:self.entry.place(x=-9999,y=0)   # 화면 밖의 줄
 def finish(self,save=True,stay=False):
    """이름 고치기를 끝냅니다. stay = 저장하지 못하면 칸을 열어 두고 다시 고치게 합니다."""
    e=self.entry
    if not e:return
    self.entry=None;i=int(e.row);stamp,_,old=self.rows[i];failed=[]
    try:new=rename(old,e.get()) if save else old
    except (ValueError,OSError) as ex:
        self.msg.set(str(ex) if isinstance(ex,ValueError) else '이름을 바꾸지 못했습니다. 다른 프로그램에서 쓰고 있는지 확인하세요.')
        if stay:self.entry=e;return
        new=old
    else:self.msg.set('이름을 바꾸지 않았습니다.')
    inside=self.window.focus_get() is e;e.destroy()
    if inside:self.tree.focus_set()
    if new==old:return
    self.rows[i]=(stamp,kind_of(new),new)
    if self.path==old:self.path=new;self.where.set(str(new))
    if (old,stamp) in self.LENGTHS:self.LENGTHS[new,stamp]=self.LENGTHS[old,stamp]
    else:self.pool.submit(lambda k=(new,stamp):self.lengths.put((k,seconds(k[0]))))
    self.tree.set(e.row,'title',new.name);self.tree.set(e.row,'type',kind_of(new))
    if self.sorter.col in ('title','type'):self.sorter.again()
    failed=reconnect(self.app,old,new)
    self.msg.set('이름을 바꿨습니다 · '+new.name+(' · 음악을 다시 골라야 하는 프로젝트: '+', '.join(failed) if failed else ''))
 def add(self):
    d=fd.askdirectory(parent=self.window,title='음원이 저장된 폴더 추가')
    if d:
        try:remember(d);self.kind.set('전체');self.term.set('');self.scan()
        except OSError:self.msg.set('폴더 정보를 저장하지 못했습니다.')
 def delete(self):
    """고른 음원을 확인한 뒤 휴지통으로 보냅니다."""
    self.selected();sel=self.tree.selection();paths=[self.rows[int(i)][2] for i in sel]
    if not paths:self.msg.set('삭제할 음원을 선택하세요.');return
    self.stop()
    try:
        sent=discard(self.app,paths,self.window)
        if not sent:return
    except OSError:self.msg.set('삭제하지 못했습니다. 다른 프로그램에서 쓰고 있는지 확인하세요.');return
    ids=self.tree.get_children();n=ids.index(sel[-1]);near=next((i for i in (*ids[n+1:],*reversed(ids[:n])) if i not in sel),None)
    keep=self.rows[int(near)][2] if near else None;self.scan()
    for i in self.tree.get_children():   # 지운 자리의 다음 곡을 이어서 고릅니다
        if self.rows[int(i)][2]==keep:self.tree.selection_set(i);self.tree.focus(i);self.tree.see(i);self.selected()
    self.msg.set('휴지통으로 보냈습니다 · '+(sent[0].name if len(sent)==1 else f'{len(sent)}곡')+(f' · {len(paths)-len(sent)}곡은 다른 프로그램에서 쓰고 있어 남겼습니다' if len(sent)<len(paths) else ''))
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
    self.stop();token=self.token;path=self.path;self.playing=path.name;volume=self.app.vol.get()/100;eq=equalizer.clean(self.app.eq)
    self.msg.set('음원 준비 중…')
    def load():
        try:self.queue.put((token,equalizer.apply(decode(path,LONGEST),eq)*volume))
        except Exception:self.queue.put((token,None))
    threading.Thread(target=load,daemon=True).start()
 def poll(self):
    self.window.after(70,self.poll);self.show_lengths()
    if self.entry:self.follow()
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
            self.msg.set('재생 중 · '+('앞 10분만 · ' if long else '')+('이퀄라이저 적용 · ' if equalizer.active(self.app.eq) else '')+self.playing)
        except Exception:self.msg.set('오디오 장치 또는 임시 폴더를 확인하세요.')
 def choose(self):
    self.selected()
    if len(self.tree.selection())>1:self.msg.set('영상에 쓸 음원은 한 곡만 선택하세요.');return
    if not self.path or not self.path.exists():self.msg.set('재생할 파일을 선택하세요.');return
    self.app.var['music'].set(str(self.path));self.app.var['mode'].set(MODES[1])
    self.app.info.set('선택한 음원 · '+self.path.name);self.close()
 def close(self):
    self.finish();self.stop();self.pool.shutdown(wait=False,cancel_futures=True);self.window.destroy()
    if self.parent!=self.app.r and self.parent.winfo_exists():self.parent.grab_set()


