import queue,threading,tkinter as tk
from tkinter import ttk,messagebox as mb,filedialog as fd
from pathlib import Path
from library_ui import center
from main_ui import Sorter
import voice_bank as bank
import chime   # 작업이 끝나면 울리는 알림음
BG='#101317';P='#1b2027';T='#f3f5f7';M='#c0c8d0';A='#a6f4a1';B='#303946';F=('맑은 고딕',11)
class Voices:
 def __init__(self,editor):
    self.editor=editor;self.busy=False;self.q=queue.Queue();self.cloud={};self.samples=()
    w=self.win=tk.Toplevel(editor.win);w.title('BeatCut  /  음색 보관함');w.configure(bg=BG,padx=16,pady=14);w.transient(editor.win)
    self.name=tk.StringVar(value=editor.v['voice_name'].get());self.vid=tk.StringVar(value=editor.v['voice_id'].get())
    self.msg=tk.StringVar(value='계정 목록에서 선택하거나 Voice ID를 입력하고 저장하세요.')
    self.sample_text=tk.StringVar(value='반주가 없는 깨끗한 보컬 파일을 선택하세요.')
    self.ok=tk.BooleanVar(value=False)
    def bar():
        a=tk.Frame(w,bg=BG);a.pack(fill='x',pady=5);return a
    def label(a,s):tk.Label(a,text=s,font=F,bg=BG,fg=M).pack(side='left',padx=4)
    def btn(a,t,cmd,hi=False):
        tk.Button(a,text=t,command=cmd,font=F,bg=A if hi else B,fg=BG if hi else T,relief='flat',padx=10,pady=5).pack(side='left',padx=4)
    a=bar();btn(a,'ElevenLabs 계정 목록 불러오기',lambda:self.job('list',bank.account));btn(a,'저장 목록에서 제외',self.remove)
    label(a,'목록에서 제외해도 서버의 음색은 유지됩니다.')
    a=bar();self.tree=t=ttk.Treeview(a,columns=['where','name','id'],show='headings',style='Compare.Treeview',height=6,selectmode='browse')
    for k,name,width in [('where','구분',105),('name','보컬 이름',280),('id','Voice ID',315)]:
        t.heading(k,text=name);t.column(k,width=width)
    scroll=ttk.Scrollbar(a,command=t.yview);scroll.pack(side='right',fill='y');t.configure(yscrollcommand=scroll.set);t.pack(fill='both',expand=True)
    self.sorter=Sorter(t);t.bind('<<TreeviewSelect>>',self.select)
    a=bar();label(a,'이름');tk.Entry(a,textvariable=self.name,font=F,width=20).pack(side='left',ipady=4)
    label(a,'Voice ID');tk.Entry(a,textvariable=self.vid,font=F,width=28).pack(side='left',ipady=4)
    btn(a,'저장 후 사용',self.use,True)
    ttk.Separator(w).pack(fill='x',pady=8)
    a=bar();label(a,'새 음색 등록 · Instant Voice Cloning');btn(a,'샘플 선택',self.browse);btn(a,'계정에 등록',self.register)
    tk.Label(w,textvariable=self.sample_text,font=F,fg=T,bg=BG,wraplength=750).pack(anchor='w')
    tk.Checkbutton(w,text='본인 음성이거나 음색 복제와 이용에 필요한 권리 및 동의를 확보했습니다.',variable=self.ok,bg=BG,fg=T,selectcolor=P,activebackground=BG,activeforeground=T,font=F).pack(anchor='w',pady=5)
    label(bar(),'등록 시 샘플이 ElevenLabs로 전송됩니다. 인증이 필요할 수 있습니다.')
    tk.Label(w,textvariable=self.msg,bg=BG,fg=A,font=F,wraplength=740,justify='left').pack(anchor='w',pady=5)
    a=bar();btn(a,'음색 변환 끄기',self.disable);btn(a,'닫기',self.close)
    self.refresh();w.protocol('WM_DELETE_WINDOW',self.close);center(w,editor.win);w.grab_set();w.after(100,self.poll)
 def refresh(self):
    try:self.local=bank.saved()
    except Exception:self.local={};self.msg.set('보관함 파일을 확인하세요.')
    self.tree.delete(*self.tree.get_children())
    for vid,name in {**self.cloud,**self.local}.items():
        self.tree.insert('',tk.END,iid=vid,values=('저장됨' if vid in self.local else '계정',name,vid))
    self.sorter.again()
 def select(self,*_):
    if self.tree.selection():
        vid=self.tree.selection()[0];self.vid.set(vid);self.name.set(self.local.get(vid) or self.cloud.get(vid,''))
 def job(self,kind,fn):
    if self.busy:return
    self.busy=True;self.msg.set('ElevenLabs 요청 중…')
    def work():
        try:self.q.put((kind,fn()))
        except Exception as e:self.q.put(('error',str(e)[:300]))
    threading.Thread(target=work,daemon=True).start()
 def poll(self):
    self.win.after(100,self.poll)
    if self.q.empty():return
    self.busy=False;kind,val=self.q.get()
    if kind=='error':self.msg.set(val);return
    chime.ring()
    if kind=='list':
        self.cloud=val;self.refresh();self.msg.set(f'계정 음색 {len(val)}개 · 원하는 항목을 선택한 후 저장하세요.');return
    self.name.set(self.pending);self.vid.set(val);self.ok.set(False)
    try:bank.update(val,self.pending);self.refresh();self.msg.set('등록과 저장 완료 · 저장 후 사용을 누르세요.')
    except Exception:self.msg.set('계정 등록 완료 · PC 저장 실패. 표시된 ID를 보관하세요.')
 def browse(self):
    if self.busy:return
    paths=fd.askopenfilenames(parent=self.win,title='본인 또는 사용 허가를 받은 음성 샘플',initialdir=self.editor.app.var['out'].get(),filetypes=[('음성','*.mp3 *.wav *.flac *.ogg *.m4a *.aac')])
    if paths:
        self.samples=paths;self.ok.set(False);self.sample_text.set(f'{len(paths)}개 · '+Path(paths[0]).name)
        self.name.set(Path(paths[0]).stem[:60]);self.vid.set('')
 def register(self):
    if self.busy:return
    name=self.name.get().strip();files=self.samples
    if not (files and name and self.ok.get()):self.msg.set('이름과 샘플을 선택하고 이용 동의를 확인하세요.');return
    if not mb.askyesno('음색 등록',f'{name} · 샘플 {len(files)}개를 ElevenLabs에 업로드하고 계정에 새 음색을 등록할까요? 플랜과 음성 슬롯 제한이 적용됩니다.',parent=self.win):return
    self.pending=name;self.job('new',lambda:bank.enroll(name,files))
 def remove(self):
    if self.busy:return
    vid=self.vid.get().strip()
    if vid not in self.local:return
    try:bank.update(vid,'')
    except Exception:self.msg.set('저장 목록을 변경하지 못했습니다.');return
    if self.editor.v['voice_id'].get()==vid:
        self.editor.v['voice_id'].set('');self.editor.v['voice_name'].set('')
    self.vid.set('');self.name.set('');self.refresh()
 def use(self):
    if self.busy:return
    vid=self.vid.get().strip();name=self.name.get().strip()[:80]
    if not name or not bank.valid(vid):self.msg.set('이름과 유효한 Voice ID를 입력하세요.');return
    try:bank.update(vid,name)
    except Exception:self.msg.set('PC에 저장하지 못했습니다.');return
    self.editor.v['voice_id'].set(vid);self.editor.v['voice_name'].set(name);self.editor.v['enabled'].set(True)
    self.editor.status.set('음색 선택 · '+name+'   /   ElevenLabs로 만들 때 변환합니다.');self.close()
 def disable(self):
    if self.busy:return
    self.editor.v['voice_id'].set('');self.editor.v['voice_name'].set('');self.editor.status.set('음색 변환 꺼짐');self.close()
 def close(self):
    if not self.busy:self.win.destroy();self.editor.win.grab_set()
