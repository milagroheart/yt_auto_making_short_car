"""가사와 목소리를 정하는 칸. 노래 만들기 창(local_song_ui.py) 안에 들어갑니다.

바꾼 내용은 바로 app.vocals에 들어가고 프로젝트와 함께 저장됩니다. 그래서 적용 단추가 없습니다."""
import tkinter as tk
from tkinter import ttk,messagebox as mb,filedialog as fd
import chime   # 작업이 끝나면 울리는 알림음
from voice_ui import Voices
from lyric_archive import Archive,record
from pathlib import Path
import time,queue,threading
from song import FIELDS,MODELS,normalize_song,generate,lyric_prompt,background
from music import SHORTEST,LONGEST,MODES,PRESETS
from tracks import BASE
from library_ui import center
from main_ui import Sorter,small
from recommend import recommend
BG='#101317';P='#1b2027';T='#f3f5f7';M='#b5c0cd';A='#a6f4a1';B='#303946'
F=('맑은 고딕',11)
class Lyrics:
 # 이 칸이 정하는 값. 나머지(종류, 분위기, 넣을 소리 등)는 메인 화면과 함께 쓰는 변수가 맡으므로 건드리지 않습니다
 OWN='model','device','language','voice','sing','start','source','method','topic','arrangement','backing','stem','leadvol','backvol','offset','voice_id','voice_name'
 def __init__(self,host,parent):
    """host = 노래 만들기 창, parent = 칸을 넣을 자리."""
    self.host=host;self.app=app=host.app;self.win=host.win;self.status=host.status
    self.busy=False;self.stop=threading.Event();self.q=queue.Queue();self.results={};self.started=None;self.summary=self.current=''
    self.origin=app.vocals.get('origin','직접 입력');self.saved_text=app.vocals['lyrics']
    self.v=v={k:tk.StringVar(parent,value=app.vocals[k]) for k in self.OWN};v['enabled']=tk.BooleanVar(parent)   # enabled: 음색 보관함이 켜는 값. 실제 값은 store가 정합니다
    def row():
        p=tk.Frame(parent,bg=P);p.pack(fill='x',pady=3);return p
    def label(p,s):tk.Label(p,text=s,font=F,bg=P,fg=M).pack(side='left',padx=4)
    def choice(p,k,name,width):
        label(p,name);ttk.Combobox(p,font=F,textvariable=v[k],values=FIELDS[k],state='readonly',width=width).pack(side='left',padx=3)
    def button(p,text,cmd,color=T):small(p,text,cmd,color,11).pack(side='left',padx=3)
    bar=row();choice(bar,'voice','목소리',5);choice(bar,'sing','창법',13);choice(bar,'language','언어',7);choice(bar,'start','시작',8)
    bar=row();choice(bar,'source','주제',9);tk.Entry(bar,textvariable=v['topic'],font=F,bg=BG,fg=T,insertbackground=T,bd=0).pack(side='left',fill='x',expand=True,ipady=5,padx=6)
    bar=row();choice(bar,'model','Qwen3',4);choice(bar,'device','실행',12);button(bar,'가사 창작',lambda:self.run(False),A);button(bar,'모델 비교',lambda:self.run(True));button(bar,'중지',host.halt)
    # 모델 비교 결과. 비교했을 때만 나타나서 평소에는 자리를 차지하지 않습니다
    cols=['model','device','gpu','elapsed','speed']
    self.table=t=ttk.Treeview(parent,style='Compare.Treeview',columns=cols,show='headings',height=3,selectmode='browse')
    for k,text,size in zip(cols,['모델','실제 처리','그래픽카드','로딩 포함','생성 토큰/초'],[60,120,200,95,115]):
        t.heading(k,text=text);t.column(k,width=size,anchor='center')
    self.sorter=Sorter(t);t.bind('<<TreeviewSelect>>',self.pick)
    self.foot=row();button(self.foot,'가사 보관함',self.history);button(self.foot,'가사 저장',lambda:self.keep(True));button(self.foot,'비우기',self.clear_text)
    button(self.foot,'음색 보관함',lambda:None if self.busy else Voices(self));button(self.foot,'반주 / 보컬 설정',self.mixing);self.foot.pack_configure(side='bottom')
    self.more=tk.StringVar();self.more_line=tk.Label(parent,textvariable=self.more,font=F,bg=P,fg=A,anchor='w',justify='left',wraplength=640)   # 기존 반주나 음색 변환을 쓸 때만 보이는 안내
    self.text=tk.Text(parent,height=6,width=60,wrap='word',font=('맑은 고딕',12),bg=BG,fg=T,insertbackground=T,undo=True,bd=0,padx=10,pady=6)
    self.text.pack(fill='both',expand=True,pady=3);self.text.insert('1.0',app.vocals['lyrics']);self.text.edit_modified(False);self.text.edit_reset()
    self.text.bind('<<Modified>>',self.typed)
    for x in v.values():x.trace_add('write',self.store)
    self.tell()
 def typed(self,e):
    if self.text.edit_modified():self.text.edit_modified(False);self.store()
 def store(self,*_):
    """지금 값을 작업 설정에 넣습니다. 가사가 있으면 노래하는 것으로 봅니다."""
    self.app.vocals=self.values();self.tell()
 def tell(self):
    s=self.app.vocals;rows=[]
    if s['arrangement']!=FIELDS['arrangement'][0]:rows.append(f"제작 방식: {s['arrangement']}  ·  이 창을 닫고 메인 화면의 합쳐서 듣기를 누르세요.")
    if s['voice_id']:rows.append(f"음색 변환: {s['voice_name']}  ·  ElevenLabs로 넘길 때만 쓰고 비용이 더 듭니다.")
    self.more.set('\n'.join(rows))
    if rows:self.more_line.pack(side='bottom',fill='x',before=self.foot)
    else:self.more_line.pack_forget()
 def history(self):
    if not self.busy:Archive(self)
 def keep(self,force=False):
    s=self.values()
    if self.busy:return False
    if not s['lyrics']:
        if force:self.status.set('먼저 가사를 입력하세요.')
        return True
    if not force and s['lyrics']==self.saved_text:return True
    try:
        record(s['lyrics'],self.origin,'직접 입력' if self.origin=='직접 입력' else '수정',s)
        self.saved_text=s['lyrics'];self.status.set('가사 보관함에 저장했습니다.');return True
    except OSError:
        mb.showerror('가사 보관함','저장에 실패했습니다. 폴더 권한을 확인하세요.',parent=self.win);return False
 def mixing(self):
    if self.busy:return
    d=tk.Toplevel(self.win);d.title('반주와 보컬 합치기');d.configure(bg=BG,padx=15,pady=12);d.transient(self.win)
    v={k:tk.StringVar(value=self.v[k].get()) for k in ('arrangement','backing','stem','leadvol','backvol','offset')}
    if not v['backing'].get():v['backing'].set(self.app.var['music'].get())
    def row():
        a=tk.Frame(d,bg=BG);a.pack(fill='x',pady=5);return a
    def label(a,s):tk.Label(a,text=s,font=F,bg=BG,fg=T).pack(side='left',padx=4)
    def btn(a,s,fn):tk.Button(a,text=s,command=fn,font=F,bg=B,fg=T,bd=0,padx=10,pady=6).pack(side='left',padx=4)
    a=row();label(a,'제작 방식');ttk.Combobox(a,textvariable=v['arrangement'],values=FIELDS['arrangement'],width=26,font=F,state='readonly').pack(side='left')
    def browse(k):
        f=fd.askopenfilename(parent=d,title='반주 선택' if k=='backing' else '보컬만 담긴 파일 선택',filetypes=[('음원','*.wav *.mp3 *.flac *.m4a *.ogg *.aac')])
        if f:v[k].set(f)
    for k,title in [('backing','기존 반주'),('stem','보컬 파일')]:
        a=row();label(a,title);tk.Entry(a,textvariable=v[k],width=45,font=F).pack(side='left',ipady=4);btn(a,'찾기',lambda k=k:browse(k))
    for k,title,lo,hi,step in [('backvol','반주 음량 (%)',0,120,5),('leadvol','보컬 음량 (%)',0,200,5),('offset','보컬 이동 (ms)',-3000,3000,25)]:
        a=row();label(a,title);tk.Scale(a,variable=v[k],from_=lo,to=hi,resolution=step,orient='horizontal',bg=BG,fg=A,highlightthickness=0,length=390).pack(side='right')
    label(row(),'새 보컬은 유료 생성과 분리 후 PC에서 합칩니다. 원래 반주는 전송하지 않습니다.')
    label(row(),'보컬 파일은 음색 변환을 끈 경우에만 무료입니다. 가사와 창법은 적용되지 않습니다.')
    label(row(),'원본 반주는 그대로 보존합니다. 박자와 음정이 어긋날 수 있으니 먼저 들어 보세요.')
    def close():d.destroy();self.win.grab_set()
    def apply():
        # 필요한 파일이 없으면 창을 닫지 않고 알려 줍니다
        way=v['arrangement'].get()
        if way!=FIELDS['arrangement'][0] and not Path(v['backing'].get()).is_file():mb.showinfo('반주 확인','기존 반주 파일을 고르세요.',parent=d);return
        if way==FIELDS['arrangement'][2] and not Path(v['stem'].get()).is_file():mb.showinfo('보컬 확인','보컬 파일을 고르세요.',parent=d);return
        for k,value in v.items():self.v[k].set(value.get())
        self.status.set('설정 · '+v['arrangement'].get())
        if v['arrangement'].get()!=FIELDS['arrangement'][0]:self.app.var['mode'].set(MODES[3])   # 합치기는 메인 화면의 ElevenLabs에서 합니다
        close()
    a=row();btn(a,'설정 확인',apply);btn(a,'취소',close)
    d.protocol('WM_DELETE_WINDOW',close);center(d,self.win);d.grab_set()
 def values(self):
    """이 칸의 값을 더한 작업 설정 전체."""
    s=normalize_song({**self.app.vocals,**{k:self.v[k].get() for k in self.OWN},'lyrics':self.text.get('1.0','end-1c').strip(),'origin':self.origin})
    if not background(s):s['enabled']=bool(s['lyrics']) or s['arrangement']==FIELDS['arrangement'][2]   # 보컬 파일을 합칠 때는 가사가 없어도 됩니다
    return s
 def clear_text(self):
    self.origin='직접 입력';self.saved_text='';self.replace('')
 def replace(self,s):
    self.text.delete('1.0','end');self.text.insert('1.0',s)
 def pick(self,*_):
    if self.table.selection():
        name=self.table.selection()[0];self.origin=name;self.saved_text=self.results[name]['text'];self.v['model'].set(name);self.replace(self.results[name]['text'])
 def run(self,compare):
    if self.busy:return
    if self.host.busy:self.status.set('노래 만들기가 끝난 뒤 다시 누르세요.');return
    s=self.values();files=self.app.files.copy();samples=self.app.samples.get()
    if s['source']=='영상 기반' and not files:
        self.status.set('먼저 영상을 추가하거나 직접 주제를 선택하세요.');return
    o=self.host.asking()   # 이 창에서 정한 장르, BPM, 길이로 작사합니다
    try:
        d=int(o['duration']);b=int(o['bpm'])
        if not (SHORTEST<=d<=LONGEST and 70<=b<=200):raise ValueError()
    except ValueError:self.status.set('곡 설정의 길이와 BPM을 확인하세요.');return
    style=PRESETS[o['style']][-1]
    self.v['method'].set('Qwen 작사');self.stop.clear();self.busy=True;self.started=time.perf_counter()
    self.results.clear();self.table.delete(*self.table.get_children())
    self.text.config(height=2 if compare else 6)   # 비교표가 나와도 창이 화면을 넘지 않게 합니다
    if compare:self.table.pack(fill='x',pady=3,before=self.text)
    else:self.table.pack_forget()
    self.status.set('영상 분석 중…' if s['source']=='영상 기반' else '모델 준비 중…')
    def work():
        try:
            t=time.perf_counter()
            summary=recommend(files,samples,describe=True) if s['source']=='영상 기반' else ''
            self.q.put(('summary',summary,round(time.perf_counter()-t,2)))
            prompt=lyric_prompt(s,summary,style,b,d)
            for n in (MODELS if compare else [s['model']]):
                if self.stop.is_set():break
                self.q.put(('begin',n))
                try:
                    result=generate(n,prompt,s['device'],BASE/'.cache/codex/lyrics',self.stop,lambda text:self.q.put(('stage',text)),42 if compare else None)
                    try:record(result['text'],n,'자동',s,{k:v for k,v in result.items() if k!='text'})
                    except OSError:result['save_error']=True
                    self.q.put(('result',result))
                except Exception as e:self.q.put(('error',str(e)))
        except Exception as e:self.q.put(('error',str(e)))
        finally:self.q.put(('end',s['model']))
    threading.Thread(target=work,daemon=True).start()
 def poll(self):
    """노래 만들기 창의 poll이 함께 부릅니다."""
    if self.busy:self.host.clock.set(f'경과 {time.perf_counter()-self.started:.1f}초')
    while not self.q.empty():
        event,*args=self.q.get();a=args[0]
        if event=='summary':self.summary=f'분석 {args[1]}초 · {a}' if a else '직접 주제'
        elif event=='begin':self.current=a;self.status.set(f'{a} 로딩 중 · {self.summary}')
        elif event=='stage':self.status.set(f'{self.current}  {a} · 작사 중')
        elif event=='error':self.status.set(a)
        elif event=='result':
            n=a['model'];self.results[n]=a
            self.table.insert('',tk.END,iid=n,values=(n,a['device'],a['gpu'] or '—',f"{a['seconds']:.2f}초",a['speed'] or '—'));self.sorter.again()
            self.status.set('완료 · '+self.summary)
        elif event=='end':
            if self.results and not self.stop.is_set():chime.ring()
            self.busy=False;self.host.clock.set(f'총 {time.perf_counter()-self.started:.2f}초')
            if self.results:
                name=a if a in self.results else next(iter(self.results))
                self.table.selection_set(name);self.pick()
            if any(t.get('save_error') for t in self.results.values()):mb.showwarning('자동 저장 실패','가사 저장 버튼으로 다시 시도하세요.',parent=self.win)
            if self.stop.is_set():self.status.set('중지했습니다.')
