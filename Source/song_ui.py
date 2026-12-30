import tkinter as tk
from tkinter import ttk,messagebox as mb,filedialog as fd
from voice_ui import Voices
from lyric_archive import Archive,record
from pathlib import Path
import time,queue,threading
from song import FIELDS,MODELS,DEVICE,normalize_song,available,generate,lyric_prompt,intro
from music import SHORTEST,LONGEST,MODES,PRESETS
from tracks import BASE
from library_ui import center
from main_ui import Sorter
from recommend import recommend
BG='#101317';P='#1b2027';T='#f3f5f7';M='#b5c0cd';A='#a6f4a1';B='#303946'
F=('맑은 고딕',11)
class Lyrics:
 def __init__(self,app,song=None):
    self.song=song   # 노래 만들기 창에서 열면 그 창의 장르, BPM, 길이로 작사합니다. 없으면 메인 화면의 값
    self.app=app;self.busy=False;self.stop=threading.Event();self.q=queue.Queue();self.results={};self.started=None
    self.origin=app.vocals.get('origin','직접 입력');self.saved_text=app.vocals['lyrics']
    self.win=w=tk.Toplevel(app.r);w.title('BeatCut   /   가사 · 보컬 정하기');w.transient(app.r);w.configure(bg=BG,padx=16,pady=12)
    self.v=v={k:(tk.BooleanVar if type(x)==bool else tk.StringVar)(w,value=x) for k,x in app.vocals.items()}
    def row():
        p=tk.Frame(w,bg=BG);p.pack(fill='x',pady=4);return p
    def label(p,s,col=M):
        tk.Label(p,text=s,font=F,bg=BG,fg=col).pack(side='left',padx=4)
    def choice(p,k,name,width=11):
        label(p,name);ttk.Combobox(p,font=F,textvariable=v[k],values=FIELDS[k],state='readonly',width=width).pack(side='left',padx=3)
    def button(p,text,cmd,hi=False):
        tk.Button(p,text=text,command=cmd,font=F,bg=A if hi else B,fg=BG if hi else T,bd=0,padx=10,pady=5).pack(side='left',padx=3)
    bar=row();label(bar,'01   로컬 작사',A);choice(bar,'model','Qwen3',6);choice(bar,'device','실행',14);choice(bar,'method','가사')
    bar=row();choice(bar,'source','주제');self.topic=tk.Entry(bar,textvariable=v['topic'],font=F,bg=P,fg=T,insertbackground=T,bd=0);self.topic.pack(side='left',fill='x',expand=True,ipady=5,padx=6)
    label(row(),'영상 기반은 로컬 분석 결과에 위 주제를 더합니다. 직접 주제는 영상 없이도 테스트할 수 있습니다.')
    bar=row();tk.Checkbutton(bar,text='02   이 가사로 노래하기',variable=v['enabled'],bg=BG,fg=A,activebackground=BG,activeforeground=T,selectcolor=P,font=F).pack(side='left')
    choice(bar,'voice','목소리',7);choice(bar,'sing','창법',14);choice(bar,'language','언어',9);choice(bar,'start','시작',9)
    label(row(),'여기서 정한 가사와 목소리를 로컬 AI와 ElevenLabs가 함께 씁니다. 노래는 메인 화면의 노래 만들기 · 듣기에서 만듭니다.')   # the song window only shows these
    bar=row();button(bar,'가사 창작 / 재생성',lambda:self.run(False),True);button(bar,'3개 모델 비교',lambda:self.run(True));button(bar,'중지',self.stop.set)
    button(bar,'가사 보관함',self.history);button(bar,'가사 저장',lambda:self.keep(True))
    self.elapsed=tk.StringVar();tk.Label(bar,textvariable=self.elapsed,bg=BG,fg=A,font=F).pack(side='right')
    self.status=tk.StringVar(value='준비된 모델  '+', '.join(k for k in MODELS if available(k))+'   ·   가사 창작과 비교는 무료입니다.')
    tk.Label(w,textvariable=self.status,anchor='w',bg=BG,fg=A,font=F,wraplength=900).pack(fill='x',pady=4)
    cols=['model','device','gpu','elapsed','speed']
    sty=ttk.Style(w);sty.configure('Compare.Treeview',font=F,rowheight=28);sty.configure('Compare.Treeview.Heading',font=F)
    self.table=t=ttk.Treeview(w,style='Compare.Treeview',columns=cols,show='headings',height=3,selectmode='browse')
    for k,text,size in zip(cols,['모델','실제 처리','그래픽카드','로딩 포함','생성 토큰/초'],[85,178,270,125,133]):
        t.heading(k,text=text);t.column(k,width=size,anchor='center')
    self.sorter=Sorter(t);t.pack(fill='x');t.bind('<Double-1>',self.pick)
    label(row(),'비교 결과를 더블클릭하면 해당 가사를 불러옵니다. 아래에서 직접 입력하거나 수정하세요.')
    self.text=tk.Text(w,height=7,width=70,wrap='word',font=('맑은 고딕',12),bg=P,fg=T,insertbackground=T,undo=True,padx=10,pady=6)
    self.text.pack(fill='both',expand=True);self.text.insert('1.0',app.vocals['lyrics'])
    bar=row();button(bar,'음색 보관함',lambda:None if self.busy else Voices(self),True)
    label(bar,'변환 대상');tk.Label(bar,textvariable=v['voice_name'],bg=BG,fg=A,font=F,width=18,anchor='w').pack(side='left')
    label(bar,'선택 시 유료 음색 변환이 추가됩니다.')
    bar=row();button(bar,'적용',self.save,True);button(bar,'취소',self.close);button(bar,'가사 비우기',self.clear_text);button(bar,'반주 / 보컬 설정',self.mixing);tk.Label(bar,textvariable=v['arrangement'],bg=BG,fg=A,font=F).pack(side='left',padx=8)
    w.protocol('WM_DELETE_WINDOW',self.close);center(w,app.r);w.grab_set();w.after(120,self.poll)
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
        for k,value in v.items():self.v[k].set(value.get())
        self.v['enabled'].set(True);self.status.set('설정 · '+v['arrangement'].get()+'  /  아래 적용을 눌러 확정하세요.');close()
    a=row();btn(a,'설정 확인',apply);btn(a,'취소',close)
    d.protocol('WM_DELETE_WINDOW',close);center(d,self.win);d.grab_set()
 def values(self):
    d={k:v.get() for k,v in self.v.items()};d['lyrics']=self.text.get('1.0','end-1c').strip()
    d['origin']=self.origin;return normalize_song(d)
 def clear_text(self):
    self.origin='직접 입력';self.saved_text='';self.replace('');self.v['method'].set('직접 입력')
 def replace(self,s):
    self.text.delete('1.0','end');self.text.insert('1.0',s)
 def pick(self,*_):
    if self.table.selection():
        name=self.table.selection()[0];self.origin=name;self.saved_text=self.results[name]['text'];self.v['model'].set(name);self.replace(self.results[name]['text'])
 def run(self,compare):
    if self.busy:return
    s=self.values();files=self.app.files.copy();samples=self.app.samples.get()
    if s['source']=='영상 기반' and not files:
        self.status.set('먼저 영상을 추가하거나 직접 주제를 선택하세요.');return
    o=self.song or {k:self.app.var[k].get() for k in ('style','bpm','duration')}
    try:
        d=int(o['duration']);b=int(o['bpm'])
        if not (SHORTEST<=d<=LONGEST and 70<=b<=200):raise ValueError()
    except ValueError:self.status.set('노래 만들기 창의 길이와 BPM을 확인하세요.' if self.song else '메인 화면의 길이와 BPM을 확인하세요.');return
    style=PRESETS[o['style']][-1]
    self.v['method'].set('Qwen 작사');self.stop.clear();self.busy=True;self.started=time.perf_counter()
    self.results.clear();self.table.delete(*self.table.get_children());self.status.set('영상 분석 중…' if s['source']=='영상 기반' else '모델 준비 중…')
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
    self.win.after(120,self.poll)
    if self.busy:self.elapsed.set(f'경과 {time.perf_counter()-self.started:.1f}초')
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
            self.busy=False;self.elapsed.set(f'총 {time.perf_counter()-self.started:.2f}초')
            if self.results:
                name=a if a in self.results else next(iter(self.results))
                self.table.selection_set(name);self.pick()
            if any(t.get('save_error') for t in self.results.values()):mb.showwarning('자동 저장 실패','가사 저장 버튼으로 다시 시도하세요.',parent=self.win)
            if self.stop.is_set():self.status.set('중지했습니다.')
 def save(self):
    if self.busy:return
    s=self.values()
    if s['enabled'] and s['arrangement']!='새 노래':
        if not Path(s['backing']).is_file():self.status.set('반주 / 보컬 설정에서 기존 반주 파일을 고르세요.');return
        if s['arrangement']=='기존 반주 + 보컬 파일' and not Path(s['stem']).is_file():self.status.set('보컬 파일을 선택하세요.');return
    if s['enabled'] and s['arrangement']!='기존 반주 + 보컬 파일' and not s['lyrics']:
        if s['method']=='Qwen 작사':self.run(False)
        else:self.status.set('직접 부를 가사를 입력하세요.')
        return
    if not self.keep():return
    if s['enabled']:s['kind']=FIELDS['kind'][0]   # lyrics that were just applied are meant to be sung
    self.app.vocals=s
    if s['enabled']:self.app.var['mode'].set(MODES[3])
    self.app.mode();self.close()
 def close(self):
    if self.busy:self.stop.set();self.status.set('중지 중…');return
    self.win.destroy()
