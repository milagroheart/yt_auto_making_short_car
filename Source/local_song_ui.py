"""Window that makes a sung song on this PC, plays it and hands it to ElevenLabs only when it is liked.

The words and the voice are only shown here. They are chosen in the window of song_ui.py.
장르, BPM, 길이와 배경음악의 소리는 이 창에서 정합니다. 장르, BPM, 길이는 노래에만 쓰고 메인 화면의 영상 설정은 바꾸지 않습니다."""
import tkinter as tk
from tkinter import ttk,simpledialog,messagebox as mb
import queue,tempfile,threading,time
from pathlib import Path
import ai_voices,equalizer,local_song,soundmeter,sounds
from song import FIELDS,background,chop_voice,sound_name,effective,normalize_song
from song_ui import Lyrics
from translate import korean
from music import RATE,SHORTEST,LONGEST,APP,DB,MODES,PRESETS,STYLES,decode,vault
from engine import new_label
from tracks import MUSIC,seconds,clock
from library_ui import center,discard,Library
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
    bar=row();label(bar,'01   이 PC에서 노래 만들기 (무료)',A)
    # 만들 노래의 장르, BPM, 길이. 처음에는 메인 화면의 값이고, 여기서 바꾸면 프로젝트에 따로 기억합니다 (app.song_set)
    self.set={k:tk.StringVar(w,value=str(x)) for k,x in (app.song_set or self.main()).items()}
    bar=row();label(bar,'장르');box=ttk.Combobox(bar,font=F,textvariable=self.set['style'],values=STYLES,state='readonly',width=24);box.pack(side='left',padx=3)
    box.bind('<<ComboboxSelected>>',lambda e:self.set['bpm'].set(PRESETS[self.set['style'].get()][0]))   # 메인 화면처럼 장르에 맞는 BPM을 넣습니다
    for k,name,unit in (('bpm','BPM','(70~200)'),('duration','길이',f'초 ({SHORTEST}~{LONGEST})')):
        label(bar,name);tk.Entry(bar,textvariable=self.set[k],font=F,width=5,justify='center',bg=B,fg=T,insertbackground=T,bd=0).pack(side='left',ipady=5,padx=3);label(bar,unit)
    button(bar,'메인 화면과 같게',self.same)
    self.differ=tk.StringVar();tk.Label(row(),textvariable=self.differ,font=F,bg=BG,fg=M).pack(side='left',padx=4)
    if background(app.vocals):
        # 배경음악의 소리. 메인 화면의 값과 같은 변수라서 어느 쪽에서 바꿔도 함께 바뀝니다
        bar=row();self.sounds={}
        for k,name,width in (('mood','분위기',11),('chop','넣을 소리',13),('melody','노래 방식',17),('enter','소리 시작',9)):
            label(bar,name);box=self.sounds[k]=ttk.Combobox(bar,font=F,textvariable=getattr(app,k),values=FIELDS[k],state='readonly',width=width);box.pack(side='left',padx=3);box.bind('<<ComboboxSelected>>',lambda e:self.show())
        self.remix=button(bar,'다시 섞기',lambda:(app.mix_sound(),self.show()))
    self.singer=tk.StringVar();bar=row();tk.Label(bar,textvariable=self.singer,font=F,bg=BG,fg=T).pack(side='left',padx=4)
    if not background(app.vocals):tk.Button(bar,text='가사 · 보컬 고치기',command=self.edit,font=F,bg=B,fg=T,bd=0,padx=10,pady=5).pack(side='right',padx=3)
    # 저장한 목소리 고르기. 가사 없는 배경음악에서만 씁니다.
    self.voice=tk.StringVar();self.voices={}
    if background(app.vocals):
        bar=row();label(bar,'쓸 목소리');self.voice_box=ttk.Combobox(bar,font=F,textvariable=self.voice,state='readonly',width=26);self.voice_box.pack(side='left',padx=3)
        self.voice_box.bind('<<ComboboxSelected>>',lambda e:self.pick_voice());self.voice_hear=button(bar,'▶ 목소리 듣기',self.play_voice);button(bar,'이름 바꾸기',self.rename_voice);button(bar,'목소리 삭제',self.delete_voice)
    self.text=tk.Text(w,height=5 if background(app.vocals) else 7,width=70,wrap='word',font=('맑은 고딕',12),bg=BG,fg=M,state='disabled',cursor='arrow',takefocus=0,padx=10,pady=6)   # only shows the words
    self.text.pack(fill='both',expand=True)
    bar=row();self.create=button(bar,'',self.make,True);button(bar,'중지',self.halt)
    self.clock=tk.StringVar();tk.Label(bar,textvariable=self.clock,bg=BG,fg=A,font=F).pack(side='right')
    bar=row();label(bar,'02   들어 보고 고르기',A)
    self.heard=tk.StringVar();tk.Label(bar,textvariable=self.heard,bg=BG,fg=A,font=('맑은 고딕',13,'bold')).pack(side='right')   # 재생 중인 시간
    # 재생 위치 막대. 누르거나 끌어서 듣고 싶은 곳으로 옮깁니다
    self.seeker=soundmeter.Seeker(w,lambda at,all:self.heard.set(f'재생 중  {clock(at)} / {clock(all)}'),lambda:(self.quiet(),self.status.set('재생 위치를 옮기지 못했습니다. 다시 들어 주세요.')),lambda left:setattr(self,'end',time.monotonic()+left+.3));self.seeker.pack(fill='x')
    sty=ttk.Style(w);sty.configure('Compare.Treeview',font=F,rowheight=28);sty.configure('Compare.Treeview.Heading',font=F)
    self.table=t=ttk.Treeview(w,style='Compare.Treeview',columns=('when','kind','length','style','words'),show='headings',height=6,selectmode='browse')
    for k,text,size in (('when','만든 때',120),('kind','종류',110),('length','길이',70),('style','장르',180),('words','가사',310)):t.heading(k,text=text);t.column(k,width=size,anchor='e' if k=='length' else 'w')
    self.sorter=Sorter(t,dict(when=lambda i:self.rows[i][2].stat().st_mtime if self.rows[i][2].is_file() else 0,length=lambda i:self.length(i) or 0))   # 화면에는 연도가 없어 파일 시각으로 비교
    t.pack(fill='x');t.bind('<Double-1>',lambda e:self.play());t.bind('<Delete>',lambda e:self.delete())
    bar=row();self.hear=button(bar,'▶ 듣기',self.play);button(bar,'영상에 쓰기',self.use,True);button(bar,'삭제',self.delete)
    if background(app.vocals):button(bar,'목소리 저장',self.save_voice)   # 다음 노래에서 다시 쓰기
    label(bar,'고른 노래를 추가 비용 없이 그대로 씁니다.')
    label(row(),'03   마음에 드는 노래를 ElevenLabs로 넘기기 (유료)',A)
    bar=row();choice(bar,'hand','넘길 내용',18);button(bar,'ElevenLabs로 넘기기',self.hand,True);button(bar,'닫기',self.close)
    # What the chosen way sends, what comes back and what it costs.
    about={FIELDS['hand'][0]:'보내는 것: 들은 노래 파일, 가사, 장르 · BPM · 목소리\n결과: 들은 노래의 분위기와 흐름을 참고한 비슷한 느낌의 새 노래  ·  크레딧 약 2배 (업로드 + 생성)',
        FIELDS['hand'][1]:'보내는 것: 가사(배경음악이면 넣을 소리와 분위기), 장르 · BPM · 목소리 (들은 노래 파일은 보내지 않음)\n결과: 가사만 같고 멜로디와 반주는 다른 새 노래  ·  크레딧 1회분 (생성)'}
    self.about=tk.StringVar();tk.Label(row(),textvariable=self.about,font=F,bg=BG,fg=M,justify='left').pack(side='left',padx=4)
    tell=lambda *_:self.about.set(about[v['hand'].get()]);v['hand'].trace_add('write',tell);tell()
    self.status=tk.StringVar(value=note);tk.Label(w,textvariable=self.status,anchor='w',justify='left',bg=BG,fg=A,font=F,wraplength=820).pack(fill='x',pady=4)
    for x in self.set.values():x.trace_add('write',self.changed)
    self.changed();w.protocol('WM_DELETE_WINDOW',self.close);self.fill_voices();self.show();self.ready();self.fill();center(w,app.r);w.grab_set();self.job=w.after(120,self.poll)
 def main(self):return {k:self.app.var[k].get() for k in ('style','bpm','duration')}
 def asking(self):return {k:x.get().strip() for k,x in self.set.items()}
 def same(self):
    """장르, BPM, 길이를 메인 화면의 값으로 되돌립니다."""
    for k,x in self.main().items():self.set[k].set(x)
 def changed(self,*_):
    """바꾼 값을 기억합니다. 메인 화면과 같으면 비워서 계속 메인 화면을 따르고, 입력 중인 잘못된 값은 저장하지 않습니다."""
    now,main=self.asking(),self.main();good=local_song.own_set(now)
    if now==main:self.app.song_set={}
    elif good:self.app.song_set=good
    self.differ.set('메인 화면의 영상과 같은 설정입니다. 여기서 바꿔도 영상 설정은 바뀌지 않습니다.' if now==main else f"노래에만 쓰는 설정입니다. 메인 화면의 영상은 {main['style']}  ·  {main['bpm']} BPM  ·  {main['duration']}초 그대로입니다.")
    if hasattr(self,'status'):self.show()   # 넣을 소리가 장르를 따르면 이름도 바뀝니다
 def ready(self):
    """The first press installs the AI, later ones make songs."""
    self.create.config(text='노래 만들기' if local_song.installed() else f'로컬 노래 AI 설치 ({local_song.need()/1e9:.1f}GB)')
 def show(self):
    """Show the words and the voice that were chosen in the lyrics window."""
    s=self.app.vocals;extra=self.app.request()
    if korean(extra):extra+='\n(한국어 그대로 씁니다. 설정 · API 키에서 영어로 번역하면 더 잘 반영됩니다.)'
    if background(s):
        o=dict(song=s,style=self.set['style'].get());voice=ai_voices.get(s['ai_voice'])
        self.sounds['chop'].config(state='disabled' if voice else 'readonly');self.remix.config(state='normal' if s['chop']==sounds.NEW and not voice else 'disabled')   # 저장한 목소리를 쓰면 소리 종류는 그 목소리를 따릅니다
        if voice:o=ai_voices.apply(o,voice)   # 저장한 목소리가 넣을 소리보다 먼저입니다
        who=chop_voice(o);self.singer.set('배경음악만  ·  가사 없음  ·  넣을 소리 '+sound_name(o)+('  ·  '+s['melody']+'  ·  소리 시작 '+s['enter'] if who else '')+'  ·  분위기 '+s['mood'])
        words='장르, BPM, 길이, 분위기에 어울리는 배경음악을 만듭니다.\n추가 요청: '+(extra or '없음 (메인 화면의 설정 · API 키에서 적을 수 있습니다)')+(f"\n\n저장한 목소리 '{voice['name']}'의 음색을 참고합니다. 음색은 비슷해지지만 똑같지는 않습니다." if voice else '\n\n가사 있는 노래로 바꾸려면 메인 화면의 종류에서 고르세요.')
    else:words=s['lyrics'] or '아직 가사가 없습니다. 오른쪽 위의 가사 · 보컬 고치기에서 적거나 Qwen으로 만드세요.'
    if not background(s) and extra:words='추가 요청: '+extra+'\n\n'+words   # the request goes to the local AI as well
    if not background(s):self.singer.set('  ·  '.join((s['voice'],s['sing'],s['language'],s['start']))+(f"  ·  음색 변환 {s['voice_name']} (ElevenLabs로 넘길 때만)" if s['voice_id'] else ''))
    self.text.config(state='normal');self.text.delete('1.0','end');self.text.insert('1.0',words);self.text.config(state='disabled')
 def edit(self):
    """Open the lyrics window above this one and show the new choices when it closes."""
    if self.busy:self.status.set('노래를 만드는 동안에는 고칠 수 없습니다.');return
    self.quiet();self.keep();d=Lyrics(self.app,self.asking());d.v['enabled'].set(True)
    d.win.bind('<Destroy>',lambda e:self.win.after(20,self.back) if e.widget is d.win and self.win.winfo_exists() else None);return d
 def back(self):
    if self.win.winfo_exists():self.show();self.win.grab_set();self.win.lift()
 def keep(self):
    self.app.vocals=normalize_song(dict(self.app.vocals,**{k:v.get() for k,v in self.v.items()}))
 def order(self):
    """Settings of the new song, or None after showing what is wrong."""
    a=self.app
    o=local_song.own_set(self.asking())   # 메인 화면이 아니라 이 창에서 정한 값으로 만듭니다
    if not o:self.status.set(f'길이는 {SHORTEST}~{LONGEST}초, BPM은 70~200 사이의 정수로 입력하세요.');return
    return dict(o,extra=a.request(),song=effective(dict(a.vocals,enabled=True,arrangement='새 노래')))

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
    if self.v['hand'].get()==FIELDS['hand'][0]:
        if not song.is_file():self.status.set('로컬 AI 노래를 삭제해서 넘길 파일이 없습니다. 넘길 내용을 다른 것으로 바꾸거나 새로 만드세요.');return
        o['guide']=str(song)
    if not self.app.paid_check(o,self.win):return
    self.run('hand',lambda say,check:(say('ElevenLabs가 노래를 만드는 중 (1~3분)'),soundtrack(MUSIC/f'{song.stem}_{time.strftime("%H%M%S")}_ElevenLabs.mp3',o))[1])
 def halt(self):
    # A paid request that was sent is charged anyway, so its result is always awaited.
    if self.busy=='hand':self.status.set('이미 보낸 유료 요청은 취소할 수 없습니다. 끝날 때까지 기다려 주세요.')
    elif self.busy:self.stop.set();self.status.set('중지 중…')
    else:self.quiet()

 # ---- 저장한 AI 목소리 (ai_voices.py). ElevenLabs의 음색 보관함과는 다릅니다
 def fill_voices(self):
    """목록을 다시 채우고 고른 목소리를 보여 줍니다. 지워진 목소리면 새 목소리로 돌아갑니다."""
    if not background(self.app.vocals):return
    rows=ai_voices.saved();self.voices={d['name']:d for d in rows};self.voice_box.config(values=[ai_voices.NEW,*self.voices])
    now=next((d['name'] for d in rows if d['id']==self.app.vocals['ai_voice']),'')
    if not now:self.app.vocals['ai_voice']=''
    self.voice.set(now or ai_voices.NEW)
 def pick_voice(self,vid=None):
    """고른 목소리를 작업 설정에 넣습니다. 프로젝트와 함께 저장됩니다."""
    if vid is None:d=self.voices.get(self.voice.get());vid=d['id'] if d else ''
    self.quiet();self.app.vocals['ai_voice']=vid;self.fill_voices();self.show()
 def own_voice(self):
    d=self.voices.get(self.voice.get())
    if self.busy:self.status.set('작업이 끝난 뒤 다시 누르세요.');return
    if not d:self.status.set('먼저 쓸 목소리에서 저장한 목소리를 고르세요. 없으면 아래 목록에서 노래를 고르고 목소리 저장을 누르세요.')
    return d
 def save_voice(self):
    got=self.chosen()
    if self.busy or not got:return
    song,o,_=got   # ElevenLabs 줄을 골랐어도 원래의 로컬 노래에서 저장합니다
    if not background(o['song']) or not chop_voice(o):self.status.set('가사 없는 목소리가 들어간 배경음악을 고르세요. 이 노래에는 저장할 목소리가 없습니다.');return
    name=simpledialog.askstring('목소리 저장','이 노래의 목소리를 어떤 이름으로 저장할까요?',initialvalue=sound_name(o)[:20]+' 목소리',parent=self.win)
    if not name or not name.strip():return
    try:d=ai_voices.save(name,song,o)
    except (OSError,ValueError) as ex:self.status.set('목소리를 저장하지 못했습니다. '+str(ex)[:150]);return
    self.pick_voice(d['id']);self.status.set(f"'{d['name']}'을(를) 저장했습니다. 이제 노래 만들기를 누르면 이 목소리와 비슷하게 만듭니다.")
 def rename_voice(self):
    d=self.own_voice()
    if not d:return
    name=simpledialog.askstring('이름 바꾸기','목소리의 새 이름',initialvalue=d['name'],parent=self.win)
    if name and name.strip():
        try:ai_voices.rename(d['id'],name)
        except OSError:self.status.set('이름을 바꾸지 못했습니다.');return
        self.fill_voices();self.show()
 def delete_voice(self):
    d=self.own_voice()
    if not d or not mb.askyesno('목소리 삭제',f"'{d['name']}' 목소리를 휴지통으로 보낼까요?\n이 목소리로 이미 만든 노래는 그대로 남습니다.",default='no',parent=self.win):return
    self.quiet()
    try:ai_voices.delete(d['id'])
    except OSError:self.status.set('삭제하지 못했습니다. 다른 프로그램에서 쓰고 있는지 확인하세요.');self.fill_voices();return
    self.pick_voice('');self.status.set('휴지통으로 보냈습니다 · '+d['name'])
 def play_voice(self):
    if self.temp:self.quiet();return
    d=self.own_voice()
    if d:self.sound(ai_voices.wav(d['id']),ai_voices.PIECE*ai_voices.PIECES,self.voice_hear,'■ 정지')

 # ---- list and listening
 def fill(self,pick=None):
    self.table.delete(*self.table.get_children());self.rows={}
    for song,o,paid in local_song.takes(MUSIC)[:30]:
        for path,kind in ((paid,'ElevenLabs'),(song,'로컬 AI')):
            if path and path.is_file():self.rows[self.table.insert('','end',values=(time.strftime('%m-%d %H:%M',time.localtime(path.stat().st_mtime)),kind,'-',o['style'],('배경음악  ·  넣을 소리 '+sound_name(o)+'  ·  분위기 '+o['song']['mood'] if background(o['song']) else ' / '.join(o['song']['lyrics'].split('\n'))[:60])))]=(song,o,path)
    self.measure();self.sorter.again()
    first=next((i for i,r in self.rows.items() if pick and r[2]==Path(pick)),next(iter(self.rows),None))
    if first:self.table.selection_set(first);self.table.see(first)
 def stamp(self,i):
    """길이를 기억하는 이름표 (경로, 수정 시각). 음원 보관함과 같은 것을 써서 한 번 읽은 길이를 나눠 씁니다."""
    p=self.rows[i][2].resolve()
    try:return p,p.stat().st_mtime
    except OSError:return p,0
 def length(self,i):return Library.LENGTHS.get(self.stamp(i))
 def measure(self):
    """목록에 실제 길이를 넣습니다. 처음 보는 노래는 뒤에서 읽어 창이 멈추지 않습니다."""
    self.lengths();new=[k for k in dict.fromkeys(map(self.stamp,self.rows)) if k not in Library.LENGTHS]
    def work():
        for k in new:self.q.put(('length',k,seconds(k[0])))
    if new:threading.Thread(target=work,daemon=True).start()
 def lengths(self):
    for i in self.rows:
        s=self.length(i);self.table.set(i,'length','-' if s is None else clock(s))
 def delete(self):
    """고른 노래를 확인한 뒤 휴지통으로 보냅니다. 가사와 설정 파일은 남겨서, 휴지통에서 되돌리면 목록에 다시 나옵니다."""
    if self.busy:self.status.set('작업이 끝난 뒤 삭제하세요.');return
    if not self.table.selection():self.status.set('삭제할 노래를 목록에서 고르세요.');return
    pick=self.table.selection()[0];path=self.rows[pick][2];self.quiet()
    try:
        if not discard(self.app,path,self.win):return
    except OSError:self.status.set('삭제하지 못했습니다. 다른 프로그램에서 쓰고 있는지 확인하세요.');return
    ids=self.table.get_children();n=ids.index(pick);near=ids[n+1] if n+1<len(ids) else ids[n-1] if n else None
    self.fill(self.rows[near][2] if near else None);self.status.set('휴지통으로 보냈습니다 · '+path.name)   # 다음 노래를 이어서 고릅니다
 def chosen(self):
    if self.table.selection():return self.rows[self.table.selection()[0]]
    self.status.set('먼저 노래를 만들고 목록에서 고르세요.')
 def quiet(self):
    if self.temp:soundmeter.stop();self.temp.cleanup();self.temp=None
    self.end=None;self.seeker.show(None);self.heard.set('');self.hear.config(text='▶ 듣기')
    if self.voices:self.voice_hear.config(text='▶ 목소리 듣기')
 def play(self):
    if self.temp:self.quiet();return
    got=self.chosen()
    if self.busy or not got:return
    self.sound(got[2],got[1]['duration'],self.hear,'■ 정지')
 def sound(self,path,length,press,text):
    """파일을 이퀄라이저와 음량을 적용해 틀고, 누른 단추(press)를 정지로 바꿉니다."""
    try:
        x=equalizer.apply(decode(path,length),self.app.eq)*(self.app.vol.get()/100)
        self.temp=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
        f=Path(self.temp.name)/'song.wav';soundmeter.play(f,x)
    except Exception as ex:self.quiet();self.status.set(str(ex)[:150]);return
    press.config(text=text);self.end=time.monotonic()+len(x)/RATE+.3   # 설정한 길이가 아니라 실제 소리의 길이
 def use(self):
    """The song becomes the music file of the video, so nothing is paid again."""
    got=self.chosen()
    if self.busy or not got:return
    self.app.asked[str(got[2])]=got[1]['bpm']   # 박자를 못 찾아 BPM을 물을 때 이 노래의 BPM을 먼저 보여 줍니다
    self.keep();self.app.var['music'].set(str(got[2]));self.app.var['mode'].set(MODES[1]);self.shut()
    self.app.info.set('고른 노래를 음악으로 선택했습니다.')
 def poll(self):
    self.job=self.win.after(120,self.poll)
    if self.busy:self.clock.set(f'경과 {time.monotonic()-self.started:.0f}초')
    at=soundmeter.spot() if self.end else None
    if at:self.seeker.show(at)
    if self.end and time.monotonic()>self.end:self.quiet()
    while not self.q.empty():
        event,a,b=self.q.get()
        if event=='say':self.status.set(a)
        elif event=='length':
            Library.LENGTHS[a]=b;self.lengths()
            if self.sorter.col=='length':self.sorter.again()   # 길이로 정렬해 두었으면 순서도 맞춥니다
        else:
            self.busy='';self.ready()
            if event=='failed':self.status.set(a)
            elif a=='install':self.status.set('설치했습니다. 이제 노래 만들기를 누르세요.')
            else:self.fill(b);self.status.set('완성했습니다. ▶ 듣기로 들어 보세요.')
 def close(self):
    if self.busy:self.halt();return
    self.keep();self.shut()
 def shut(self):self.quiet();self.win.after_cancel(self.job);self.win.destroy()
