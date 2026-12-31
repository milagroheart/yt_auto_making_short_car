from pathlib import Path
import time,json,uuid,tkinter as tk
from tkinter import ttk,filedialog as fd,messagebox as mb
from tracks import BASE,MUSIC,folders
from library_ui import center
from main_ui import Sorter

STORE=BASE/'BeatCut-Private'/'Lyrics'
def record(text,model,kind,settings,stats=None):
    text=text.strip()
    if not text:return
    STORE.mkdir(parents=True,exist_ok=True)
    item=dict(text=text,model=model,kind=kind,stamp=time.time(),language=settings.get('language',''),topic=settings.get('topic',''),stats=stats or {})
    path=STORE/(time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:12]+'.json')
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(item,ensure_ascii=False,indent=2),'utf8');tmp.replace(path)
    return path
def entries(out):
    items=[]
    for p in STORE.glob('*.json'):
        try:
            a=json.loads(p.read_text('utf8'))
            if all(isinstance(a[k],str) for k in ('text','kind','model','language','topic')) and isinstance(a['stamp'],(int,float)):items.append(a)
        except (OSError,ValueError,TypeError,KeyError):pass
    for folder in dict.fromkeys([MUSIC,Path(out),BASE/'dist/Exports',BASE/'Exports',*folders()]):
        try:
            for p in folder.glob('*.lyrics.txt'):
                if p.stat().st_size>1000000:continue
                items.append(dict(text=p.read_text('utf-8-sig'),model='기존 TXT',kind='음원',language='',topic=p.stem,stamp=p.stat().st_mtime))
        except (OSError,ValueError):continue
    return sorted(items,key=lambda x:x['stamp'],reverse=True)

class Archive:
 def __init__(self,editor):
    self.editor=editor;self.items=entries(editor.app.var['out'].get())
    self.win=w=tk.Toplevel(editor.win);w.title('BeatCut  /  가사 보관함');w.transient(editor.win);w.configure(bg='#101317',padx=14,pady=12)
    f=('맑은 고딕',11)
    bar=tk.Frame(w,bg='#101317');bar.pack(fill='x',pady=5)
    self.model=tk.StringVar(value='전체');self.term=tk.StringVar()
    ttk.Combobox(bar,textvariable=self.model,values=['전체','4B','8B','14B','직접 입력','기존 TXT'],state='readonly',width=11,font=f).pack(side='left')
    tk.Label(bar,text='가사 / 주제 검색',font=f,bg='#101317',fg='white').pack(side='left',padx=8)
    tk.Entry(bar,font=f,textvariable=self.term,width=24).pack(side='left',padx=4)
    self.note=tk.StringVar()
    tk.Label(bar,textvariable=self.note,font=f,bg='#101317',fg='#a6f4a1').pack(side='right')
    body=tk.Frame(w);body.pack(fill='both',expand=True)
    self.tree=t=ttk.Treeview(body,columns=('time','model','kind','title'),style='Compare.Treeview',show='headings',height=7,selectmode='browse')
    for k,title,width in zip(t['columns'],['저장 시간','모델','구분','첫 줄'],[178,100,86,408]):
        t.heading(k,text=title);t.column(k,width=width,stretch=k=='title')
    scroll=ttk.Scrollbar(body,command=t.yview);scroll.pack(side='right',fill='y');t.config(yscrollcommand=scroll.set);t.pack(fill='both',expand=True)
    self.box=tk.Text(w,height=8,width=68,bg='#1b2027',fg='white',font=f,insertbackground='white',wrap='word',padx=8,pady=6,undo=True)
    self.box.pack(fill='both',expand=True,pady=8)
    bar=tk.Frame(w,bg='#101317');bar.pack(fill='x')
    for name,fn in [('불러오기',self.load),('수정본 새로 저장',self.save),('TXT 가져오기',self.import_txt),('TXT 내보내기',self.export),('닫기',self.close)]:
        tk.Button(bar,text=name,command=fn,font=f,bg='#303946',fg='white',bd=0,padx=10,pady=6).pack(side='left',padx=4)
    self.sorter=Sorter(t);t.bind('<<TreeviewSelect>>',self.show);t.bind('<Double-1>',lambda _:self.load())
    for v in (self.model,self.term):v.trace_add('write',self.filter)
    w.protocol('WM_DELETE_WINDOW',self.close);self.filter();center(w,editor.win);w.grab_set()
 def filter(self,*_):
    self.tree.delete(*self.tree.get_children())
    for i,a in enumerate(self.items):
        if self.model.get() not in ('전체',a['model']) or self.term.get().casefold() not in (a['text']+' '+a['topic']).casefold():continue
        self.tree.insert('',tk.END,iid=str(i),values=(time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(a['stamp'])),a['model'],a['kind'],a['text'].split('\n')[0]))
    self.sorter.again();ids=self.tree.get_children();self.note.set(f'{len(ids)}개 · 원본 유지')
    if ids:self.tree.selection_set(ids[0])
    self.show()
 def show(self,*_):
    ix=self.tree.selection();self.current=self.items[int(ix[0])] if ix else None
    self.box.delete('1.0',tk.END)
    if self.current:self.box.insert('1.0',self.current['text'])
 def value(self):return self.box.get('1.0','end-1c').strip()
 def save(self):
    if not self.current or not self.value():return
    try:record(self.value(),self.current['model'],'수정',self.current)
    except OSError:mb.showerror('저장 실패','가사 폴더 권한을 확인하세요.',parent=self.win);return
    self.items=entries(self.editor.app.var['out'].get());self.term.set('');self.filter();self.note.set('수정본 저장 완료')
 def load(self):
    if not self.current or not self.value():return
    a=self.current;editor=self.editor
    editor.origin=a['model'];editor.saved_text=a['text']
    if a['model'] in ('4B','8B','14B'):editor.v['model'].set(a['model'])
    if a['language']:editor.v['language'].set(a['language'])
    editor.replace(self.value());editor.status.set('가사를 불러왔습니다. 고친 가사는 창을 닫을 때 따로 저장됩니다.');self.close()
 def import_txt(self):
    path=fd.askopenfilename(parent=self.win,filetypes=[('가사','*.txt')])
    if not path:return
    try:
        if Path(path).stat().st_size>100000:raise ValueError()
        text=Path(path).read_text(encoding='utf-8-sig').strip()
        if not text:raise ValueError()
        record(text,'기존 TXT','가져옴',dict(topic=Path(path).stem))
        self.items=entries(self.editor.app.var['out'].get());self.model.set('전체');self.term.set('');self.filter()
    except (OSError,ValueError):mb.showerror('가사','UTF-8 형식의 텍스트 파일을 선택하세요. 최대 100KB입니다.',parent=self.win)
 def export(self):
    if not self.value():return
    f=fd.asksaveasfilename(parent=self.win,initialdir=str(STORE.parent),defaultextension='.txt',filetypes=[('텍스트','*.txt')])
    if f:
        try:Path(f).write_text(self.value(),encoding='utf-8-sig')
        except OSError:mb.showerror('저장 실패','다른 경로를 선택하세요.',parent=self.win)
 def close(self):self.win.destroy();self.editor.win.grab_set()
