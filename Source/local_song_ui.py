"""Window that makes a sung song on this PC, plays it and hands it to ElevenLabs only when it is liked.

The words and the voice are only shown here. They are chosen in the window of song_ui.py."""
import tkinter as tk
from tkinter import ttk,messagebox as mb
import queue,tempfile,threading,time,winsound
from pathlib import Path
import equalizer,local_song
from song import FIELDS,background,chop_voice,sound_name,effective,normalize_song
from song_ui import Lyrics
from translate import korean
from music import SHORTEST,LONGEST,APP,DB,MODES,decode,vault,writeaudio
from engine import new_label
from tracks import MUSIC
from library_ui import center
from main_ui import Sorter
from mix_voice import soundtrack
BG='#101317';P='#1b2027';T='#f3f5f7';M='#b5c0cd';A='#a6f4a1';B='#303946'
F=('맑은 고딕',11)

class LocalSong:
 def __init__(self,app,note=''):
    self.app=app;self.busy='';self.stop=threading.Event();self.q=queue.Queue();self.rows={};self.temp=None;self.end=None;self.started=0
    self.win=w=tk.Toplevel(app.r);w.title('BeatCut   /   노래 만들기 · 듣기');w.transient(app.r);w.configure(bg=BG,padx=16,pady=12)
    self.v=v={k:tk.StringVar(w,value=app.vocals[k]) for k in ('hand',)}
    def row():
        p=tk.Frame(w,bg=BG);p.pack(fill='x',pady=4);return p
    def label(p,s,col=M):tk.Label(p,text=s,font=F,bg=BG,fg=col).pack(side='left',padx=4)
    def choice(p,k,name,width):
        label(p,name);ttk.Combobox(p,font=F,textvariable=v[k],values=FIELDS[k],state='readonly',width=width).pack(side='left',padx=3)
    def button(p,text,cmd,hi=False):
        b=tk.Button(p,text=text,command=cmd,font=F,bg=A if hi else B,fg=BG if hi else T,bd=0,padx=10,pady=5);b.pack(side='left',padx=3);return b
    bar=row();label(bar,'01   이 PC에서 노래 만들기 (무료)',A);label(bar,f"장르 {app.var['style'].get()}  ·  {app.var['bpm'].get()} BPM  ·  {app.var['duration'].get()}초")
    self.singer=tk.StringVar();bar=row();tk.Label(bar,textvariable=self.singer,font=F,bg=BG,fg=T).pack(side='left',padx=4)
    if not background(app.vocals):tk.Button(bar,text='가사 · 보컬 고치기',command=self.edit,font=F,bg=B,fg=T,bd=0,padx=10,pady=5).pack(side='right',padx=3)
    self.text=tk.Text(w,height=7,width=70,wrap='word',font=('맑은 고딕',12),bg=BG,fg=M,state='disabled',cursor='arrow',takefocus=0,padx=10,pady=6)   # only shows the words
    self.text.pack(fill='both',expand=True)
    bar=row();self.create=button(bar,'',self.make,True);button(bar,'중지',self.halt)
    self.clock=tk.StringVar();tk.Label(bar,textvariable=self.clock,bg=BG,fg=A,font=F).pack(side='right')
    label(row(),'02   들어 보고 고르기',A)
    sty=ttk.Style(w);sty.configure('Compare.Treeview',font=F,rowheight=28);sty.configure('Compare.Treeview.Heading',font=F)
    self.table=t=ttk.Treeview(w,style='Compare.Treeview',columns=('when','kind','style','words'),show='headings',height=6,selectmode='browse')
    for k,text,size in (('when','만든 때',120),('kind','종류',110),('style','장르',180),('words','가사',380)):t.heading(k,text=text);t.column(k,width=size,anchor='w')
    self.sorter=Sorter(t,dict(when=lambda i:self.rows[i][2].stat().st_mtime if self.rows[i][2].is_file() else 0))   # 화면에는 연도가 없어 파일 시각으로 비교
    t.pack(fill='x');t.bind('<Double-1>',lambda e:self.play())
    bar=row();self.hear=button(bar,'▶ 듣기',self.play);button(bar,'영상에 쓰기',self.use,True);label(bar,'고른 노래를 추가 비용 없이 그대로 씁니다.')
    label(row(),'03   마음에 드는 노래를 ElevenLabs로 넘기기 (유료)',A)
    bar=row();choice(bar,'hand','넘길 내용',18);button(bar,'ElevenLabs로 넘기기',self.hand,True);button(bar,'닫기',self.close)
    # What the chosen way sends, what comes back and what it costs.
    about={FIELDS['hand'][0]:'보내는 것: 들은 노래 파일, 가사, 장르 · BPM · 목소리\n결과: 들은 노래의 분위기와 흐름을 참고한 비슷한 느낌의 새 노래  ·  크레딧 약 2배 (업로드 + 생성)',
        FIELDS['hand'][1]:'보내는 것: 가사(배경음악이면 넣을 소리와 분위기), 장르 · BPM · 목소리 (들은 노래 파일은 보내지 않음)\n결과: 가사만 같고 멜로디와 반주는 다른 새 노래  ·  크레딧 1회분 (생성)'}
    self.about=tk.StringVar();tk.Label(row(),textvariable=self.about,font=F,bg=BG,fg=M,justify='left').pack(side='left',padx=4)
    tell=lambda *_:self.about.set(about[v['hand'].get()]);v['hand'].trace_add('write',tell);tell()
    self.status=tk.StringVar(value=note);tk.Label(w,textvariable=self.status,anchor='w',justify='left',bg=BG,fg=A,font=F,wraplength=820).pack(fill='x',pady=4)
    w.protocol('WM_DELETE_WINDOW',self.close);self.show();self.ready();self.fill();center(w,app.r);w.grab_set();self.job=w.after(120,self.poll)
 def ready(self):
    """The first press installs the AI, later ones make songs."""
    self.create.config(text='노래 만들기' if local_song.installed() else f'로컬 노래 AI 설치 ({local_song.need()/1e9:.1f}GB)')
 def show(self):
    """Show the words and the voice that were chosen in the lyrics window."""
    s=self.app.vocals;extra=self.app.request()
    if korean(extra):extra+='\n(한국어 그대로 씁니다. 설정 · API 키에서 영어로 번역하면 더 잘 반영됩니다.)'
    if background(s):
        who=chop_voice(dict(song=s,style=self.app.var['style'].get()));self.singer.set('배경음악만  ·  가사 없음  ·  넣을 소리 '+sound_name(dict(song=s,style=self.app.var['style'].get()))+('  ·  '+s['melody'] if who else '')+'  ·  분위기 '+s['mood'])
        words='장르, BPM, 길이, 분위기에 어울리는 배경음악을 만듭니다.\n추가 요청: '+(extra or '없음 (메인 화면의 설정 · API 키에서 적을 수 있습니다)')+'\n\n종류, 넣을 소리, 분위기는 메인 화면에서 바꿉니다.'
    else:words=s['lyrics'] or '아직 가사가 없습니다. 오른쪽 위의 가사 · 보컬 고치기에서 적거나 Qwen으로 만드세요.'
    if not background(s) and extra:words='추가 요청: '+extra+'\n\n'+words   # the request goes to the local AI as well
    if not background(s):self.singer.set('  ·  '.join((s['voice'],s['sing'],s['language'],s['start']))+(f"  ·  음색 변환 {s['voice_name']} (ElevenLabs로 넘길 때만)" if s['voice_id'] else ''))
    self.text.config(state='normal');self.text.delete('1.0','end');self.text.insert('1.0',words);self.text.config(state='disabled')
 def edit(self):
    """Open the lyrics window above this one and show the new choices when it closes."""
    if self.busy:self.status.set('노래를 만드는 동안에는 고칠 수 없습니다.');return
    self.quiet();self.keep();d=Lyrics(self.app);d.v['enabled'].set(True)
    d.win.bind('<Destroy>',lambda e:self.win.after(20,self.back) if e.widget is d.win and self.win.winfo_exists() else None);return d
 def back(self):
    if self.win.winfo_exists():self.show();self.win.grab_set();self.win.lift()
 def keep(self):
    self.app.vocals=normalize_song(dict(self.app.vocals,**{k:v.get() for k,v in self.v.items()}))
 def order(self):
    """Settings of the new song, or None after showing what is wrong."""
    a=self.app
    try:o=a.job()
    except ValueError:self.status.set('메인 화면의 길이와 BPM은 정수로 입력하세요.');return
    if not (SHORTEST<=o['duration']<=LONGEST and 70<=o['bpm']<=200):self.status.set(f'메인 화면에서 길이는 {SHORTEST}~{LONGEST}초, BPM은 70~200으로 설정하세요.');return
    o['song']=effective(dict(a.vocals,enabled=True,arrangement='새 노래'));return o

 # ---- work in the background
 def run(self,kind,job):
    self.quiet();self.stop.clear();self.busy=kind;self.started=time.monotonic()
    def check():
        if self.stop.is_set():raise InterruptedError('중지했습니다.')
    def work():
        try:self.q.put(('done',kind,job(lambda s:self.q.put(('say',s,None)),check)))
        except InterruptedError:self.q.put(('failed','중지했습니다.',None))
        except Exception as ex:self.q.put(('failed',str(ex)[:500] or type(ex).__name__,None))
    threading.Thread(target=work,daemon=True).start()
 def make(self):
    if self.busy:return
    self.keep()
    if not local_song.installed():
        if mb.askyesno('로컬 노래 AI 설치',f'ACE-Step 1.5(MIT 라이선스)를 한 번만 내려받습니다.\n모델은 huggingface.co, 실행 파일은 제작자 사이트 serveurperso.com에서 받습니다.\n{local_song.need()/1e9:.1f}GB이며 아래 폴더에 저장합니다. 계속할까요?\n{local_song.HOME}',parent=self.win):self.run('install',local_song.install)
        return
    now=effective(self.app.vocals)
    if background(now):pass   # music alone needs no lyrics
    elif not now['lyrics'].strip():self.status.set('가사 · 보컬 고치기에서 먼저 가사를 정하세요.');return
    elif now['enabled'] and now['arrangement']!='새 노래':self.status.set('가사 · 보컬에서 기존 반주에 합치는 방식을 골랐습니다. 여기서 만들려면 제작 방식을 새 노래로 바꾸세요.');return
    o=self.order()
    if not o:return
    self.run('make',lambda say,check:local_song.make(o,MUSIC,new_label(),say,check))
 def hand(self):
    """Send the chosen song. Its own lyrics and settings go with it, not what was typed later."""
    got=self.chosen()
    if self.busy or not got:return
    if not vault().exists() and not DB.is_file():self.status.set('ElevenLabs API 키가 없습니다. 메인 화면의 설정 · API 키에서 먼저 저장하세요.');return
    song,o,_=got;self.keep();now=self.app.vocals
    o=dict(o,loop=self.app.var['loop'].get(),song=effective(dict(o['song'],voice_id=now['voice_id'],voice_name=now['voice_name'],leadvol=now['leadvol'],backvol=now['backvol'],offset=now['offset'])))
    if self.v['hand'].get()==FIELDS['hand'][0]:o['guide']=str(song)
    if not self.app.paid_check(o,self.win):return
    self.run('hand',lambda say,check:(say('ElevenLabs가 노래를 만드는 중 (1~3분)'),soundtrack(MUSIC/f'{song.stem}_{time.strftime("%H%M%S")}_ElevenLabs.mp3',o))[1])
 def halt(self):
    # A paid request that was sent is charged anyway, so its result is always awaited.
    if self.busy=='hand':self.status.set('이미 보낸 유료 요청은 취소할 수 없습니다. 끝날 때까지 기다려 주세요.')
    elif self.busy:self.stop.set();self.status.set('중지 중…')
    else:self.quiet()

 # ---- list and listening
 def fill(self,pick=None):
    self.table.delete(*self.table.get_children());self.rows={}
    for song,o,paid in local_song.takes(MUSIC)[:30]:
        for path,kind in ((paid,'ElevenLabs'),(song,'로컬 AI')):
            if path:self.rows[self.table.insert('','end',values=(time.strftime('%m-%d %H:%M',time.localtime(path.stat().st_mtime)),kind,o['style'],('배경음악  ·  넣을 소리 '+sound_name(o)+'  ·  분위기 '+o['song']['mood'] if background(o['song']) else ' / '.join(o['song']['lyrics'].split('\n'))[:60])))]=(song,o,path)
    self.sorter.again()
    first=next((i for i,r in self.rows.items() if pick and r[2]==Path(pick)),next(iter(self.rows),None))
    if first:self.table.selection_set(first);self.table.see(first)
 def chosen(self):
    if self.table.selection():return self.rows[self.table.selection()[0]]
    self.status.set('먼저 노래를 만들고 목록에서 고르세요.')
 def quiet(self):
    if self.temp:winsound.PlaySound(None,0);self.temp.cleanup();self.temp=None
    self.end=None;self.hear.config(text='▶ 듣기')
 def play(self):
    if self.temp:self.quiet();return
    got=self.chosen()
    if self.busy or not got:return
    try:
        x=equalizer.apply(decode(got[2],got[1]['duration']),self.app.eq)*(self.app.vol.get()/100)
        self.temp=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
        f=Path(self.temp.name)/'song.wav';writeaudio(f,x);winsound.PlaySound(str(f),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
    except Exception as ex:self.quiet();self.status.set(str(ex)[:150]);return
    self.hear.config(text='■ 정지');self.end=time.monotonic()+got[1]['duration']+.3
 def use(self):
    """The song becomes the music file of the video, so nothing is paid again."""
    got=self.chosen()
    if self.busy or not got:return
    self.keep();self.app.var['music'].set(str(got[2]));self.app.var['mode'].set(MODES[1]);self.shut()
    self.app.info.set('고른 노래를 음악으로 선택했습니다.')
 def poll(self):
    self.job=self.win.after(120,self.poll)
    if self.busy:self.clock.set(f'경과 {time.monotonic()-self.started:.0f}초')
    if self.end and time.monotonic()>self.end:self.quiet()
    while not self.q.empty():
        event,a,b=self.q.get()
        if event=='say':self.status.set(a)
        else:
            self.busy='';self.ready()
            if event=='failed':self.status.set(a)
            elif a=='install':self.status.set('설치했습니다. 이제 노래 만들기를 누르세요.')
            else:self.fill(b);self.status.set('완성했습니다. ▶ 듣기로 들어 보세요.')
 def close(self):
    if self.busy:self.halt();return
    self.keep();self.shut()
 def shut(self):self.quiet();self.win.after_cancel(self.job);self.win.destroy()
