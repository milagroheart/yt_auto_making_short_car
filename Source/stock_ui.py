from library_ui import center
import tkinter as tk,threading,queue,webbrowser,base64,tempfile
from tkinter import ttk,messagebox as mb
from stock import *
BG='#101317';PANEL='#1b2027';T='#f3f5f7';A='#a6f4a1';F=('맑은 고딕',11)
class Browser:
 def __init__(self,app):
    self.app=app
    self.w=w=tk.Toplevel(app.r);w.title('BeatCut   /   무료 영상 검색');w.configure(bg=BG,padx=16,pady=12);w.geometry('980x665');w.transient(app.r);w.grab_set()
    self.box=queue.Queue();self.job=False;self.cap=None;self.timer=None;self.items=[];self.seen=set();self.page=1
    self.tmp=None
    def row():
        bar=tk.Frame(w,bg=BG);bar.pack(fill='x',pady=4);return bar
    def label(p,s):return tk.Label(p,text=s,font=F,bg=BG,fg=T).pack(side='left',padx=3)
    def button(p,s,f,hi=False):
        tk.Button(p,text=s,command=f,font=F,bg=A if hi else '#303946',fg=BG if hi else T,relief='flat',padx=9,pady=4).pack(side='left',padx=3)
    def combo(p,opts,n):
        v=tk.StringVar(value=opts[0]);ttk.Combobox(p,textvariable=v,values=opts,state='readonly',width=n,font=F).pack(side='left',padx=4);return v
    bar=row();label(bar,'무료 영상 검색');self.provider=combo(bar,['전체',P,X],9)
    self.term=tk.Entry(bar,font=F,width=24);self.term.pack(side='left',padx=6);self.term.insert(0,'sports car');self.term.bind('<Return>',lambda e:self.query(1))
    button(bar,'검색',lambda:self.query(1),True);button(bar,'이전',lambda:self.query(max(1,self.page-1)));button(bar,'다음',lambda:self.query(self.page+1))
    button(bar,'API 키 설정',self.keys)
    bar=row();label(bar,'화면');self.shape=combo(bar,['전체','세로','가로'],6);label(bar,'최소 해상도');self.size=combo(bar,['전체','720p','1080p','2160p'],8)
    label(bar,'길이');self.length=combo(bar,['전체','5~15초','10~60초','30~90초'],10);label(bar,'조건 변경 후 검색 · 다운로드는 최고 화질')
    bar=row();button(bar,'Videos by Pexels',lambda:webbrowser.open('https://www.pexels.com/'));button(bar,'Pixabay',lambda:webbrowser.open('https://pixabay.com/'));button(bar,'선택한 영상 원문 / 작가',self.source)
    self.auto=tk.BooleanVar(value=True)
    self.query_text=tk.StringVar(value=app.search_prefs.get('term','sports car'))
    self.term.configure(textvariable=self.query_text)
    for k,v in [('term',self.query_text),('provider',self.provider),('size',self.size),('shape',self.shape),('length',self.length),('auto',self.auto)]:
        if k in app.search_prefs:v.set(app.search_prefs[k])
        v.trace_add('write',lambda *args,key=k,var=v:app.search_prefs.update({key:var.get()}))
    tk.Checkbutton(bar,variable=self.auto,text='다운로드 후 자동 편집',font=F,bg=BG,fg=A,selectcolor=PANEL,activebackground=BG,activeforeground=T).pack(side='right')
    self.msg=tk.StringVar(value='API 키를 등록한 뒤 검색하세요. 영어 검색어를 권장합니다.')
    tk.Label(w,textvariable=self.msg,bg=BG,fg=A,font=F,wraplength=915,anchor='w').pack(fill='x',side='bottom',pady=7)
    bar=tk.Frame(w,bg=BG);bar.pack(fill='x',side='bottom',pady=6)
    button(bar,'▶ 미리보기',self.preview);button(bar,'정지',self.stop);button(bar,'선택 다운로드',self.take,True);button(bar,'닫기',self.close)
    label(bar,'한 번에 한 편씩 현재 영상 목록에 추가합니다.')
    body=tk.Frame(w,bg=BG);body.pack(fill='both',expand=True)
    self.screen=tk.Label(body,text='영상을 더블클릭해 미리 보세요',font=F,bg='#050709',fg=T,width=1,height=1)
    self.screen.place(relx=.56,rely=0,relwidth=.44,relheight=1)
    self.list=tk.Listbox(body,font=F,bg=PANEL,fg=T,selectbackground='#385444',selectforeground=T,bd=0,highlightthickness=0,exportselection=False)
    self.list.place(x=0,y=0,relwidth=.53,relheight=1)
    scroll=ttk.Scrollbar(body,command=self.list.yview);scroll.place(relx=.53,rely=0,relheight=1);self.list.config(yscrollcommand=scroll.set)
    self.list.bind('<Double-1>',lambda _:self.preview());self.list.bind('<<ListboxSelect>>',lambda _:self.stop())
    center(w,app.r)
    w.protocol('WM_DELETE_WINDOW',self.close);w.after(70,self.poll)
 def keys(self):
    if self.job:return
    d=tk.Toplevel(self.w);d.title('검색 API 키 · Windows 암호화');d.configure(bg=BG,padx=16,pady=14);d.transient(self.w);d.grab_set()
    def section(site):
        line=tk.Frame(d,bg=BG);line.pack(fill='x',pady=7)
        status=tk.StringVar()
        def show():
            try:
                s=readkey(site);status.set(site+'  '+('••••'+s[-4:] if len(s)>=12 else '미등록'))
            except Exception:status.set(site+'  읽기 실패')
        show()
        tk.Label(line,textvariable=status,bg=BG,fg=A,width=17,font=F).pack(side='left')
        e=tk.Entry(line,show='●',width=24,font=F);e.pack(side='left',padx=5)
        def save():
            try:savekey(site,e.get().strip());show()
            except Exception:mb.showerror('저장 실패','키 형식과 현재 Windows 계정을 확인하세요.',parent=d)
            finally:e.delete(0,'end')
        def clear():
            if mb.askyesno(site,'저장한 키를 삭제할까요?',parent=d):keypath(site).unlink(missing_ok=True);show()
        for t,f in [('저장',save),('삭제',clear),('키 발급',lambda:webbrowser.open(sites[site]))]:tk.Button(line,text=t,font=F,command=f).pack(side='left',padx=3)
    for site in sites:section(site)
    tk.Label(d,text='키는 PC에 암호화해 저장합니다. 검색할 때 해당 서비스로 전송됩니다.',bg=BG,fg=T,font=F).pack()
    center(d,self.w)
    d.protocol('WM_DELETE_WINDOW',lambda:(d.destroy(),self.w.grab_set()))
 def work(self,fn,done):
    if self.job:return
    self.job=True;self.done=done
    def thread():
        try:self.box.put(('ok',fn()))
        except Problem as e:self.box.put(('error',str(e)))
        except Exception:self.box.put(('error','작업 실패 · 네트워크, 키 또는 저장 경로를 확인하세요.'))
    threading.Thread(target=thread,daemon=True).start()
 def poll(self):
    self.w.after(70,self.poll)
    while not self.box.empty():
        k,v=self.box.get()
        if k=='progress':self.msg.set(v);continue
        self.job=False
        if k=='error':self.msg.set(v)
        else:self.done(v)
        break
 def query(self,page):
    if self.job:return
    q=self.term.get().strip()
    if not 1<=len(q)<=100:self.msg.set('검색어는 1~100자로 입력하세요.');return
    self.stop();self.page=page;self.msg.set('검색 중…')
    providers=list(sites) if self.provider.get()=='전체' else [self.provider.get()]
    shape=self.shape.get();size=int(self.size.get()[:-1]) if self.size.get()!='전체' else 0
    lo,hi=(0,99999) if self.length.get()=='전체' else map(int,self.length.get()[:-1].split('~'))
    def find():
        items=[];errors=[]
        for s in providers:
            try:
                for item in search(s,q,page):
                    variant=pick(item,shape,size,lo,hi)
                    if variant:items.append((item,variant))
            except Problem as e:errors.append(s+' '+str(e))
            except Exception:errors.append(s+' 연결 또는 응답 오류')
        return items,errors
    def show(res):
        self.items,errors=res;self.list.delete(0,'end')
        for a,(w,h,_) in self.items:self.list.insert('end',f"  {a['site']}   {a['duration']}초   {w}×{h}   {a['author']}")
        self.msg.set(f'{page}페이지 · {len(self.items)}개   '+'  '.join(errors))
    self.work(find,show)
 def selected(self):
    if self.job:return
    ix=self.list.curselection()
    if ix:return self.items[ix[0]]
    self.msg.set('먼저 목록에서 영상을 선택하세요.')
 def source(self):
    item=self.selected()
    if item and valid(item[0]['page'],item[0]['site']):webbrowser.open(item[0]['page'])
 def progress(self,s):self.box.put(('progress',s))
 def preview(self):
    item=self.selected()
    if not item:return
    self.stop();a=item[0];self.msg.set('미리보기 준비 중…')
    def load():
        if not self.tmp:
            cache.mkdir(parents=True,exist_ok=True);self.tmp=tempfile.TemporaryDirectory(dir=cache)
        return download(a,a['opts'][0],Path(self.tmp.name),True,self.progress)
    def play(path):
        self.cap=cv.VideoCapture(str(path));self.interval=round(1000/max(1,self.cap.get(5)))
        self.playing=(a['site'],a['id']);self.msg.set(a['author']+' · '+a['site']+' · 무음 미리보기');self.frame()
    self.work(load,play)
 def frame(self):
    self.timer=None
    ok,img=self.cap.read()
    if not ok:self.stop();return
    self.seen.add(self.playing)
    h,w=img.shape[:2];r=min(self.screen.winfo_width()/w,self.screen.winfo_height()/h)
    img=cv.resize(img,(max(1,int(w*r)),max(1,int(h*r))))
    self.pic=tk.PhotoImage(data=base64.b64encode(cv.imencode('.png',img)[1]).decode());self.screen.config(image=self.pic)
    self.timer=self.w.after(max(10,self.interval),self.frame)
 def stop(self):
    if self.timer:self.w.after_cancel(self.timer);self.timer=None
    if self.cap is not None:self.cap.release();self.cap=None
    self.screen.config(image='')
 def take(self):
    item=self.selected()
    if not item:return
    a,v=item
    if (a['site'],a['id']) not in self.seen:self.msg.set('선택한 영상을 먼저 미리보기로 확인하세요.');return
    self.stop();out=Path(self.app.var['out'].get())/'Stock';auto=self.auto.get()
    self.msg.set('원본 다운로드 중…')
    def add(path):
        app=self.app;self.close()
        if str(path) not in app.files:app.files.append(str(path))
        app.refresh(app.files.index(str(path)))
        if app.auto.get():app.after_stock=auto;app.suggest()
        elif auto:app.start()
    self.work(lambda:download(a,v,out,False,self.progress),add)
 def close(self):
    if self.job:self.msg.set('진행 중인 작업이 끝나면 닫을 수 있습니다.');return
    self.stop()
    if self.tmp:self.tmp.cleanup()
    self.w.destroy()
