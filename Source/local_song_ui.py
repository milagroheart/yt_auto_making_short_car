"""노래 만들기 창. 곡 설정, 가사와 목소리, 추가 요청, 만들기와 듣기, 이퀄라이저, ElevenLabs로 넘기기를 한 곳에서 합니다.

왼쪽은 무엇을 만들지 정하는 곳(01~03), 가운데는 만들고 듣는 곳(04, 05), 오른쪽은 구간별 박자와 소리, 녹음된 소리 얹기(06, 07)입니다.
가사와 목소리 칸은 song_ui.py, 06과 07은 segment_ui.py에 있습니다.
장르, BPM, 길이는 노래에만 쓰고 메인 화면의 영상 설정은 바꾸지 않습니다."""
import tkinter as tk
from tkinter import ttk,simpledialog,messagebox as mb
import queue,tempfile,threading,time
from pathlib import Path
import ai_voices,equalizer,local_song,overlay,segments,phrases,soundmeter,sounds,translate
from song import FIELDS,background,chop_voice,sound_name,effective,normalize_song
import chime   # 작업이 끝나면 울리는 알림음
from eq_ui import Equalizer
from song_ui import Lyrics
from music import RATE,SHORTEST,LONGEST,APP,DB,MODES,PRESETS,STYLES,decode,vault
from engine import new_label
from tracks import MUSIC,seconds,clock
from library_ui import center,discard,screen_area,Library
from segment_ui import Sections,Overlays
from main_ui import Sorter,Choice,small
from mix_voice import soundtrack
BG='#101317';P='#1b2027';T='#f3f5f7';M='#b5c0cd';A='#a6f4a1';B='#303946'
F=('맑은 고딕',11)

class LocalSong:
 def __init__(self,app,note=''):
    self.app=app;self.busy='';self.built=False;self.stop=threading.Event();self.q=queue.Queue();self.rows={};self.temp=None;self.end=None;self.on=None;self.started=0
    self.win=w=tk.Toplevel(app.r);w.withdraw();w.title('BeatCut   /   노래 만들기')   # 다 만든 뒤 center가 가운데에 보여 줍니다. 숨기지 않으면 왼쪽 위에 먼저 나타납니다
    w.transient(app.r);w.configure(bg=BG,padx=12,pady=10)
    self.status=tk.StringVar(w,value=note);self.clock=tk.StringVar(w)
    self.v=v={k:tk.StringVar(w,value=app.vocals[k]) for k in ('hand',)}
    sty=ttk.Style(w);sty.configure('Compare.Treeview',font=F,rowheight=28);sty.configure('Compare.Treeview.Heading',font=F)
    foot=tk.Frame(w,bg=BG);foot.pack(side='bottom',fill='x',pady=(8,0));small(foot,'닫기',self.close,size=12).pack(side='right')
    tk.Label(foot,textvariable=self.status,anchor='w',justify='left',bg=BG,fg=A,font=F,wraplength=1200).pack(side='left',fill='x',expand=True)
    sides=self.sides=[tk.Frame(w,bg=BG) for _ in range(3)]
    for n,side in enumerate(sides):side.pack(side='left',fill='both',expand=n<2,padx=(0,10 if n<2 else 0))
    def card(side,title,grow=False):
        """제목이 있는 묶음 한 칸."""
        p=tk.Frame(sides[side],bg=P,padx=12,pady=8);p.pack(fill='both' if grow else 'x',expand=grow,pady=(0,8));tk.Label(p,text=title,font=('맑은 고딕',12,'bold'),bg=P,fg=A,anchor='w').pack(fill='x',pady=(0,3));return p
    def row(p):
        a=tk.Frame(p,bg=P);a.pack(fill='x',pady=3);return a
    def label(p,s,col=M):tk.Label(p,text=s,font=F,bg=P,fg=col).pack(side='left',padx=4)
    def button(p,text,cmd,hi=False):
        b=tk.Button(p,text=text,command=cmd,font=F,bg=A if hi else B,fg=BG if hi else T,bd=0,padx=10,pady=5,cursor='hand2');b.pack(side='left',padx=3);return b

    # ---- 01 곡 설정. 장르, BPM, 길이는 처음에는 메인 화면의 값이고, 여기서 바꾸면 프로젝트에 따로 기억합니다 (app.song_set)
    p=card(0,'01   곡 설정');bar=row(p);label(bar,'종류')
    self.kind=Choice(bar,app.kind,[(x,x) for x in FIELDS['kind']],size=11);self.kind.pack(side='left',padx=3)
    for x,b in self.kind.items.items():b.config(command=lambda x=x:self.pick_kind(x))
    button(bar,'메인 화면과 같게',self.same).pack_configure(side='right')
    self.set={k:tk.StringVar(w,value=str(x)) for k,x in (app.song_set or self.main()).items()}
    bar=row(p);label(bar,'장르');box=ttk.Combobox(bar,font=F,textvariable=self.set['style'],values=STYLES,state='readonly',width=21);box.pack(side='left',padx=3)
    box.bind('<<ComboboxSelected>>',lambda e:self.set['bpm'].set(PRESETS[self.set['style'].get()][0]))   # 메인 화면처럼 장르에 맞는 BPM을 넣습니다
    for k,name,unit in (('bpm','BPM','70~200'),('duration','길이',f'초 ({SHORTEST}~{LONGEST})')):
        label(bar,name);tk.Entry(bar,textvariable=self.set[k],font=F,width=5,justify='center',bg=BG,fg=T,insertbackground=T,bd=0).pack(side='left',ipady=5,padx=3);label(bar,unit)
    self.differ=tk.StringVar(w);tk.Label(p,textvariable=self.differ,font=F,bg=P,fg=M,anchor='w',justify='left',wraplength=640).pack(fill='x',padx=4)

    # ---- 02 가사와 목소리, 또는 배경음악의 소리. 종류에 따라 하나만 보입니다 (show_kind)
    self.middle=tk.Frame(sides[0],bg=P,padx=12,pady=8);self.middle.pack(fill='both',expand=True,pady=(0,8));self.middle.columnconfigure(0,weight=1);self.middle.rowconfigure(1,weight=1)
    self.head=tk.StringVar(w);tk.Label(self.middle,textvariable=self.head,font=('맑은 고딕',12,'bold'),bg=P,fg=A,anchor='w').grid(row=0,column=0,sticky='ew',pady=(0,3))
    self.sung,self.plain=[tk.Frame(self.middle,bg=P) for _ in range(2)]
    self.words=Lyrics(self,self.sung)
    # 배경음악의 소리. 메인 화면의 값과 같은 변수라서 어느 쪽에서 바꿔도 함께 바뀝니다
    self.sounds={}
    # 넣을 소리. 메인 화면처럼 먼저 종류를 누르고, 목소리와 동물은 옆에서 하나를 고릅니다
    bar=row(self.plain);label(bar,'넣을 소리');self.groups=Choice(bar,app.sound,[(g,'없음' if g==sounds.NONE else g) for g in sounds.GROUPS],size=11);self.groups.pack(side='left',padx=3)
    for g,b in self.groups.items.items():b.config(padx=7,command=lambda g=g:(app.sound.set(g),self.show()))   # 종류가 많아 단추를 좁게 합니다
    # 소리 크기는 새로 만들 노래에 부탁하는 값입니다 (song.SIZES). 만든 노래에서는 소리만 따로 줄일 수 없습니다
    bar=row(self.plain);label(bar,'소리 크기');v['size']=tk.StringVar(w,value=app.vocals['size']);self.size=ttk.Combobox(bar,font=F,textvariable=v['size'],values=FIELDS['size'],state='readonly',width=6);self.size.pack(side='left',padx=3)
    self.size.bind('<<ComboboxSelected>>',lambda e:(self.keep(),self.show()))
    self.which=tk.Label(bar,text='고를 소리',font=F,bg=P,fg=M);self.sounds['chop']=ttk.Combobox(bar,font=F,textvariable=app.chop,state='readonly',width=14);self.sounds['chop'].bind('<<ComboboxSelected>>',lambda e:self.show())
    self.remix=button(bar,'다시 섞기',lambda:(app.mix_sound(),self.show()))
    for part in ((('melody','노래 방식',17),('enter','소리 시작',9)),(('mood','분위기',11),)):
        bar=row(self.plain)
        for k,name,width in part:
            label(bar,name);box=self.sounds[k]=ttk.Combobox(bar,font=F,textvariable=getattr(app,k),values=FIELDS[k],state='readonly',width=width);box.pack(side='left',padx=3);box.bind('<<ComboboxSelected>>',lambda e:self.show())
    # 저장한 목소리 고르기. 가사 없는 배경음악에서만 씁니다.
    self.voice=tk.StringVar(w);self.voices={};bar=row(self.plain);label(bar,'쓸 목소리')
    self.voice_box=ttk.Combobox(bar,font=F,textvariable=self.voice,state='readonly',width=22);self.voice_box.pack(side='left',padx=3);self.voice_box.bind('<<ComboboxSelected>>',lambda e:self.pick_voice())
    self.voice_hear=button(bar,'▶ 목소리 듣기',self.play_voice);button(bar,'이름 바꾸기',self.rename_voice);button(bar,'삭제',self.delete_voice)
    self.singer=tk.StringVar(w);tk.Label(self.plain,textvariable=self.singer,font=F,bg=P,fg=T,anchor='nw',justify='left',wraplength=640).pack(fill='x',padx=4,pady=6)

    # ---- 03 추가 요청. 메인 화면의 설정 창에 있던 것을 옮겼습니다. 값은 전과 같은 app.extra와 app.extra_en입니다
    p=card(0,'03   추가 요청');bar=row(p);label(bar,'예: 피아노를 넣어 줘. 비워 두어도 됩니다 (최대 400자)')
    def field(x):tk.Entry(p,textvariable=x,font=F,bg=BG,fg=T,insertbackground=T,bd=0).pack(fill='x',ipady=5,padx=4,pady=2)
    phrases.Examples(app,bar,w)   # 영어 문구 설명서
    field(app.extra);self.english=translate.Panel(app,p,row(p),field)

    # ---- 04 만들기, 듣기, 고르기
    p=card(1,'04   만들고 들어 보기 (무료)',True);bar=row(p);self.create=button(bar,'',self.make,True);self.cancel=button(bar,'작업 중지',self.halt)   # 만들기, 가사 창작 등 진행 중인 작업을 멈춥니다. 듣던 노래는 아래의 ■ 정지
    tk.Label(bar,textvariable=self.clock,bg=P,fg=A,font=F).pack(side='right')
    self.heard=tk.StringVar(w)
    # 재생 위치 막대. 누르거나 끌어서 듣고 싶은 곳으로 옮깁니다
    self.seeker=soundmeter.Seeker(p,lambda at,all:self.heard.set(f'재생 중  {clock(at)} / {clock(all)}'),lambda:(self.quiet(),self.status.set('재생 위치를 옮기지 못했습니다. 다시 들어 주세요.')),lambda left:setattr(self,'end',time.monotonic()+left+.3));self.seeker.pack(fill='x')
    self.table=t=ttk.Treeview(p,style='Compare.Treeview',columns=('when','kind','length','style','words'),show='headings',height=7,selectmode='browse')
    for k,text,size in (('when','만든 때',105),('kind','종류',95),('length','길이',55),('style','장르',150),('words','가사',200)):t.heading(k,text=text);t.column(k,width=size,anchor='e' if k=='length' else 'w')
    self.sorter=Sorter(t,dict(when=lambda i:self.rows[i][2].stat().st_mtime if self.rows[i][2].is_file() else 0,length=lambda i:self.length(i) or 0))   # 화면에는 연도가 없어 파일 시각으로 비교
    t.pack(fill='both',expand=True,pady=3);t.bind('<Double-1>',self.play_row);t.bind('<Triple-1>',lambda e:'break');t.bind('<Delete>',lambda e:self.delete())
    bar=row(p);button(bar,'▶ 듣기',self.play);self.mute=button(bar,'■ 정지',self.quiet);button(bar,'영상에 쓰기',self.use,True);button(bar,'삭제',self.delete);button(bar,'목소리 저장',self.save_voice)   # 목소리 저장: 다음 노래에서 다시 쓰기
    tk.Label(bar,textvariable=self.heard,bg=P,fg=A,font=('맑은 고딕',12,'bold')).pack(side='right')   # 재생 중인 시간
    # 볼륨. 왼쪽 막대는 메인 화면과 같은 듣는 음량(loud)이고 듣는 중에도 바뀝니다. 오른쪽은 완성 영상에 들어가는 음악의 음량(vol)입니다
    bar=row(p);label(bar,'듣는 볼륨');bar2=tk.Frame(bar,bg=P);bar2.pack(side='right');label(bar2,'영상에 넣을 음량 (%)');box=ttk.Combobox(bar2,font=F,textvariable=app.vol,values=[25,50,75,90,100],state='readonly',width=5);box.pack(side='left',padx=3);box.bind('<<ComboboxSelected>>',lambda e:self.status.set('영상에 넣을 음량을 바꿨습니다. 듣기는 다시 누를 때부터 이 음량으로 들립니다.'))
    soundmeter.stereo(bar,app.loud,bg=P,width=200).pack(side='left',fill='x',expand=True,padx=4)
    # 이퀄라이저 창. 고른 노래를 들으면서 조절합니다. 설정은 메인 화면, 편집 창과 같은 app.eq입니다
    bar=row(p);button(bar,'EQ 설정',self.equalize);tk.Label(bar,textvariable=app.eq_label,font=F,bg=P,fg=A).pack(side='left',padx=4);label(bar,'듣기와 완성 영상에 함께 적용됩니다.')
    # 느리게 (Slowed): 고른 노래를 음과 함께 늦춘 새 노래를 목록에 더합니다 (local_song.slowed)
    bar=row(p);self.slow=tk.StringVar(w,value='75%');button(bar,'느리게 (Slowed)',self.slower);label(bar,'원래 빠르기의')
    ttk.Combobox(bar,font=F,textvariable=self.slow,values=local_song.SLOW,state='readonly',width=5).pack(side='left',padx=3)
    self.slow_note=tk.StringVar(w);tk.Label(p,textvariable=self.slow_note,font=F,bg=P,fg=M,anchor='w').pack(fill='x',padx=4)
    self.slow.trace_add('write',self.tell_slow);t.bind('<<TreeviewSelect>>',self.tell_slow)

    # 비슷하게 다시: 고른 노래의 소리를 AI에 넘겨 비슷한 새 노래를 만듭니다 (local_song.make의 near)
    bar=row(p);self.near=tk.StringVar(w,value=local_song.ALIKE[0]);button(bar,'비슷하게 다시',self.again)
    ttk.Combobox(bar,font=F,textvariable=self.near,values=local_song.ALIKE,state='readonly',width=10).pack(side='left',padx=3);label(bar,'고른 노래와 닮은 새 노래를 만듭니다. 똑같지는 않습니다.')
    near_note=tk.StringVar(w);tk.Label(p,textvariable=near_note,font=F,bg=P,fg=M,anchor='w').pack(fill='x',padx=4)
    # 방식마다 무엇이 닮고 무엇이 바뀌는지. 길이 · BPM은 뒤의 두 방식에서만 고른 노래를 따릅니다
    ways=dict(zip(local_song.ALIKE,('음색과 음 높이를 참고합니다. 멜로디는 새로 나오고, 길이 · BPM · 가사는 왼쪽 값입니다.','길이 · BPM은 고른 노래 그대로입니다. 더 닮지만 바꾼 가사가 일부 뭉개질 수 있습니다.','길이 · BPM은 고른 노래 그대로입니다. 가장 닮지만 가사는 알아듣기 어려울 수 있습니다.')))
    explain=lambda *_:near_note.set(ways[self.near.get()])
    self.near.trace_add('write',explain);explain()

    # ---- 05 ElevenLabs
    p=card(1,'05   마음에 드는 노래를 ElevenLabs로 넘기기 (유료)');bar=row(p);label(bar,'넘길 내용')
    ttk.Combobox(bar,font=F,textvariable=v['hand'],values=FIELDS['hand'],state='readonly',width=18).pack(side='left',padx=3);button(bar,'ElevenLabs로 넘기기',self.hand,True)
    # What the chosen way sends, what comes back and what it costs.
    about={FIELDS['hand'][0]:'보내는 것: 들은 노래 파일, 가사, 장르 · BPM · 목소리\n결과: 들은 노래의 분위기와 흐름을 참고한 비슷한 느낌의 새 노래\n비용: 크레딧 약 2배 (업로드 + 생성)',
        FIELDS['hand'][1]:'보내는 것: 가사(배경음악이면 넣을 소리와 분위기), 장르 · BPM · 목소리\n결과: 가사만 같고 멜로디와 반주는 다른 새 노래\n비용: 크레딧 1회분 (들은 노래 파일은 보내지 않음)'}
    self.about=tk.StringVar(w);tk.Label(p,textvariable=self.about,font=F,bg=P,fg=M,justify='left',anchor='w').pack(fill='x',padx=4)
    tell=lambda *_:self.about.set(about[v['hand'].get()]);v['hand'].trace_add('write',tell);tell()

    # ---- 06 구간별 박자와 소리, 07 녹음된 소리 얹기 (segment_ui.py)
    self.parts=Sections(self,sides[2]);self.lays=Overlays(self,sides[2])

    for x in self.set.values():x.trace_add('write',self.changed)
    self.built=True;self.changed();w.protocol('WM_DELETE_WINDOW',self.close);self.fill_voices();self.show_kind();self.ready();self.fill()
    w.update_idletasks();self.middle.rowconfigure(1,minsize=max(self.sung.winfo_reqheight(),self.plain.winfo_reqheight()))   # 종류를 바꿔도 창 크기가 그대로입니다
    self.middle.columnconfigure(0,minsize=max(self.sung.winfo_reqwidth(),self.plain.winfo_reqwidth()))
    w.update_idletasks()
    if w.winfo_reqwidth()+20>screen_area(app.r)[2]:   # 좁은 화면에서는 04 · 05와 06 · 07을 단추로 바꿔 가며 봅니다
        sides[2].pack_forget();self.swap=small(foot,'구간 · 소리 얹기  ▸',self.turn,A,12);self.swap.pack(side='right',padx=8)
    center(w,app.r);w.grab_set();self.job=w.after(120,self.poll)
 def turn(self):
    """좁은 화면에서 만들기 칸과 구간 칸을 서로 바꿉니다."""
    a,b=self.sides[1:];now=bool(b.winfo_manager());(b if now else a).pack_forget();(a if now else b).pack(side='left',fill='both',expand=True);self.swap.config(text='구간 · 소리 얹기  ▸' if now else '◂  만들고 들어 보기')
 def pick_kind(self,x):
    """보컬 있는 노래와 배경음악을 바꿉니다. 적어 둔 가사는 그대로 남습니다."""
    self.quiet();self.app.kind.set(x);self.words.store();self.show_kind()
 def show_kind(self):
    alone=background(self.app.vocals);self.head.set('02   배경음악의 소리' if alone else '02   가사 · 목소리      (동물 등 넣을 소리는 종류를 배경음악만으로 바꾸면 나옵니다)')
    (self.sung if alone else self.plain).grid_remove();(self.plain if alone else self.sung).grid(row=1,column=0,sticky='nsew');self.parts.draw();self.show()   # 가사 있는 노래에서는 구간의 소리를 고르지 않습니다
 def equalize(self):
    """이퀄라이저 창을 엽니다. 듣던 소리는 끊지 않고 그 창으로 이어 주고, 닫아도 계속 들립니다. 듣던 것이 없으면 그 창의 듣기는 목록에서 고른 노래를 틉니다."""
    temp=self.temp if self.end and soundmeter.spot() else None
    if not temp:self.quiet()
    on=self.on if temp else None
    def live(left):
        """이퀄라이저 창이 이어받은 소리의 폴더. 그사이 여기서 멈췄으면 None. left: 남은 초, 0은 확인만, None은 멈추기."""
        if self.temp is not temp:return None
        if left is None:self.quiet();return None
        if left:self.end=time.monotonic()+left+.3
        return Path(temp.name)
    def source():
        if on:volume=self.app.vol.get()/100;return lambda:decode(*on),lambda x,eq:equalizer.apply(x,eq)*volume,0   # 듣던 소리
        pick=self.table.selection()
        if not pick:return '들으면서 조절하려면 먼저 노래를 만드세요. 설정은 지금도 저장됩니다.'
        _,o,path=self.rows[pick[0]];length=self.length(pick[0]) or o['duration'];volume=self.app.vol.get()/100
        return lambda:decode(path,length),lambda x,eq:equalizer.apply(x,eq)*volume,0
    return Equalizer(self.win,self.app,source,self.app.set_eq,live=live if temp else None)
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
    if self.built:self.parts.tell()   # 길이가 바뀌면 구간 안내도 바뀝니다
    if self.built:self.show()   # 넣을 소리가 장르를 따르면 이름도 바뀝니다
 def ready(self):
    """The first press installs the AI, later ones make songs."""
    self.create.config(text='노래 만들기' if local_song.installed() else f'로컬 노래 AI 설치 ({local_song.need()/1e9:.1f}GB)')
 def show(self):
    """배경음악 칸의 안내와 단추를 지금 설정에 맞춥니다."""
    s=self.app.vocals;o=dict(song=s,style=self.set['style'].get());voice=ai_voices.get(s['ai_voice'])
    group=sounds.group(s['chop']);many=len(sounds.GROUPS[group])>1
    for part in (self.which,self.sounds['chop'],self.remix):part.pack_forget()
    if group==sounds.NEW:self.remix.pack(side='left',padx=10)
    elif many:self.sounds['chop'].config(values=sounds.GROUPS[group]);self.which.pack(side='left',padx=(14,4));self.sounds['chop'].pack(side='left',padx=3)
    self.sounds['chop'].config(state='disabled' if voice else 'readonly')
    for b in (self.remix,*self.groups.items.values()):b.config(state='disabled' if voice else 'normal')   # 저장한 목소리를 쓰면 소리 종류는 그 목소리를 따릅니다
    if voice:o=ai_voices.apply(o,voice)   # 저장한 목소리가 넣을 소리보다 먼저입니다
    who=chop_voice(o);self.size.config(state='readonly' if who else 'disabled');text='가사 없는 배경음악  ·  넣을 소리 '+sound_name(o)+('  ·  '+s['melody']+'  ·  소리 시작 '+s['enter']+'  ·  소리 크기 '+s['size'] if who else '')+'  ·  분위기 '+s['mood']
    if voice:text+=f"\n저장한 목소리 '{voice['name']}'의 음색을 참고합니다. 비슷해지지만 똑같지는 않습니다."
    self.singer.set(text)
 def keep(self):
    self.words.store();self.app.vocals=normalize_song(dict(self.app.vocals,**{k:v.get() for k,v in self.v.items()}))
 def order(self):
    """Settings of the new song, or None after showing what is wrong."""
    a=self.app
    o=local_song.own_set(self.asking())   # 메인 화면이 아니라 이 창에서 정한 값으로 만듭니다
    why=self.parts.problem() or (self.lays.problem() if self.lays.on.get() else '')   # 06, 07에 잘못 적은 값
    if o and why:self.status.set(why);return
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
 def again(self):
    """고른 노래와 비슷한 새 노래를 만듭니다. 원래 노래는 그대로 둡니다."""
    got=self.chosen()
    if got:self.make((got[2],got[1] if got[2]==got[0] else dict(got[1],key=''),self.near.get()))   # ElevenLabs 노래는 조가 다를 수 있어 소리에서 새로 찾습니다
 def make(self,near=None):
    """새 노래를 만듭니다. near: 비슷하게 만들 노래 (경로, 설정, 방식)."""
    if self.busy:return
    if self.words.busy:self.status.set('가사 창작이 끝난 뒤 다시 누르세요.');return
    self.keep()
    if not local_song.installed():
        if mb.askyesno('로컬 노래 AI 설치',f'ACE-Step 1.5(MIT 라이선스)를 한 번만 내려받습니다.\n모델은 huggingface.co, 실행 파일은 제작자 사이트 serveurperso.com에서 받습니다.\n{local_song.need()/1e9:.1f}GB이며 아래 폴더에 저장합니다. 계속할까요?\n{local_song.HOME}',parent=self.win):self.run('install',local_song.install)
        return
    now=effective(self.app.vocals)
    if background(now):pass   # music alone needs no lyrics
    elif not now['lyrics'].strip():self.status.set('먼저 왼쪽 02에 가사를 적거나 가사 창작을 누르세요.');return
    elif now['enabled'] and now['arrangement']!='새 노래':self.status.set('기존 반주에 합치는 방식을 골랐습니다. 여기서 만들려면 반주 / 보컬 설정에서 제작 방식을 새 노래로 바꾸세요.');return
    o=self.order()
    if not o:return
    self.run('make',lambda say,check:local_song.make(o,MUSIC,new_label(),say,check,near))
 def hand(self):
    """Send the chosen song. Its own lyrics and settings go with it, not what was typed later."""
    got=self.chosen()
    if self.busy or self.words.busy or not got:return
    if not vault().exists() and not DB.is_file():self.status.set('ElevenLabs API 키가 없습니다. 메인 화면의 설정 · API 키에서 먼저 저장하세요.');return
    song,o,_=got;self.keep();now=self.app.vocals
    if o.get('laid'):self.status.set('소리를 얹기 전의 노래를 골라 주세요. 얹은 소리는 ElevenLabs의 새 노래에 남지 않습니다.');return
    if o['song']['parts']['on']:self.status.set('구간을 나눈 노래는 넘길 수 없습니다. ElevenLabs에는 BPM과 소리를 하나씩만 보낼 수 있어 구간이 사라집니다.');return
    o=dict(o,loop=self.app.var['loop'].get(),song=effective(dict(o['song'],voice_id=now['voice_id'],voice_name=now['voice_name'],leadvol=now['leadvol'],backvol=now['backvol'],offset=now['offset'])))
    if self.v['hand'].get()==FIELDS['hand'][0]:
        if not song.is_file():self.status.set('로컬 AI 노래를 삭제해서 넘길 파일이 없습니다. 넘길 내용을 다른 것으로 바꾸거나 새로 만드세요.');return
        o['guide']=str(song)
    if not self.app.paid_check(o,self.win):return
    self.run('hand',lambda say,check:(say('ElevenLabs가 노래를 만드는 중 (1~3분)'),soundtrack(MUSIC/f'{song.stem}_{time.strftime("%H%M%S")}_ElevenLabs.mp3',o))[1])
 def tell_slow(self,*_):
    """고른 노래를 늦추면 몇 BPM이 되는지 단추 옆에 보여 줍니다."""
    pick=self.table.selection();o=self.rows[pick[0]][1] if pick and pick[0] in self.rows else None
    self.slow_note.set('' if not o else f"이미 늦춘 노래입니다  ·  {o['bpm']} BPM" if o.get('slowed') else f"{o['bpm']} → {local_song.slow_bpm(o,self.slow.get())} BPM  ·  음도 함께 낮아집니다. 원래 노래는 그대로 둡니다.")
 def slower(self):
    """고른 노래의 느린 판을 만듭니다. 무료이고 몇 초면 끝납니다."""
    got=self.chosen()
    if self.busy or not got:return
    percent=self.slow.get();self.status.set('노래를 늦추는 중…')
    self.run('slow',lambda say,check:local_song.slowed(got[2],got[1],percent,check))
 def lay(self):
    """07의 소리를 고른 노래에 얹습니다. 노래를 다시 만들지 않으므로 몇 초면 끝나고 무료입니다."""
    got=self.chosen()
    if self.busy or not got:return
    rows=[dict(r) for r in self.lays.rows if r['sound'] and r['gain']];why=self.lays.problem() or ('' if rows else '07에서 얹을 소리를 먼저 고르세요.')
    if why:self.status.set(why);return
    self.status.set('소리를 얹는 중…');self.run('lay',lambda say,check:local_song.laid(got[2],got[1],rows,check))
 def about_song(self,o):
    """목록의 마지막 칸에 보일 글."""
    s=o['song'];part='' if not s['parts']['on'] or o.get('slowed') else segments.text(s['parts']['rows'])+'  ·  '
    return part+('배경음악  ·  넣을 소리 '+(' → '.join('+'.join(sound_name(o) if n==segments.BASE else n for n in r['sounds'] if n!=segments.NONE) or '없음' for r in s['parts']['rows']) if part else sound_name(o))+'  ·  분위기 '+s['mood'] if background(s) else ' / '.join(s['lyrics'].split('\n'))[:60])
 def halt(self):
    # A paid request that was sent is charged anyway, so its result is always awaited.
    if self.words.busy:self.words.stop.set();self.status.set('가사 창작을 중지하는 중…')
    elif self.busy=='hand':self.status.set('이미 보낸 유료 요청은 취소할 수 없습니다. 끝날 때까지 기다려 주세요.')
    elif self.busy:self.stop.set();self.status.set('중지 중…')
 def lamps(self):
    """누를 수 있는 단추만 밝게 둡니다. ■ 정지는 듣는 중에만, 작업 중지는 작업 중에만 눌립니다."""
    for b,on in ((self.mute,self.temp),(self.cancel,self.busy or self.words.busy)):
        s='normal' if on else 'disabled'
        if str(b['state'])!=s:b.config(state=s)

 # ---- 저장한 AI 목소리 (ai_voices.py). ElevenLabs의 음색 보관함과는 다릅니다
 def fill_voices(self):
    """목록을 다시 채우고 고른 목소리를 보여 줍니다. 지워진 목소리면 새 목소리로 돌아갑니다."""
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
    if not d:self.status.set('먼저 쓸 목소리에서 저장한 목소리를 고르세요. 없으면 오른쪽 목록에서 노래를 고르고 목소리 저장을 누르세요.')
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
    if d:self.sound(ai_voices.wav(d['id']),ai_voices.PIECE*ai_voices.PIECES,self.voice_hear)

 # ---- list and listening
 def fill(self,pick=None):
    self.table.delete(*self.table.get_children());self.rows={}
    for song,o,paid in local_song.takes(MUSIC)[:30]:
        for path,kind in ((paid,'ElevenLabs'),(song,'소리 얹음' if o.get('laid') else '느리게 '+o['slowed'] if o.get('slowed') else '비슷하게' if o.get('near') else '로컬 AI')):
            if path and path.is_file():self.rows[self.table.insert('','end',values=(time.strftime('%m-%d %H:%M',time.localtime(path.stat().st_mtime)),kind,'-',o['style'],self.about_song(o)))]=(song,o,path)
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
    self.end=None;self.seeker.show(None);self.heard.set('')
    if self.voices:self.voice_hear.config(text='▶ 목소리 듣기')
 def play_row(self,e):
    """목록에서 더블클릭한 노래를 처음부터 틉니다. 다른 노래를 듣던 중이면 그 노래를 멈추고 바꿔 틉니다."""
    i=self.table.identify_row(e.y)
    if not i or self.table.identify_region(e.x,e.y)!='cell':return   # 제목 줄과 빈 곳은 재생하지 않습니다
    self.table.selection_set(i);self.play()
 def play(self):
    """고른 노래를 처음부터 틉니다. 듣던 소리는 멈추고 바꿔 틀며, 멈추기는 ■ 정지입니다. 새 노래를 만드는 중에도 이미 만든 노래를 들을 수 있습니다."""
    got=self.chosen()
    if not got:return
    self.quiet();self.sound(got[2],got[1]['duration'])
 def sound(self,path,length,press=None):
    """파일을 이퀄라이저와 음량을 적용해 틉니다. press: 정지로 바꿔 둘 단추(목소리 듣기)."""
    try:
        x=equalizer.apply(decode(path,length),self.app.eq)*(self.app.vol.get()/100)
        self.temp=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
        f=Path(self.temp.name)/'song.wav';soundmeter.play(f,x)
    except Exception as ex:self.quiet();self.status.set(str(ex)[:150]);return
    self.on=(path,length);press and press.config(text='■ 정지');self.end=time.monotonic()+len(x)/RATE+.3   # 설정한 길이가 아니라 실제 소리의 길이
 def use(self):
    """The song becomes the music file of the video, so nothing is paid again."""
    got=self.chosen()
    if self.busy or self.words.busy or not got:return
    self.app.asked[str(got[2])]=got[1]['bpm']   # 박자를 못 찾아 BPM을 물을 때 이 노래의 BPM을 먼저 보여 줍니다
    self.keep();self.app.var['music'].set(str(got[2]));self.app.var['mode'].set(MODES[1]);self.shut()
    self.app.info.set('고른 노래를 음악으로 선택했습니다.')
 def poll(self):
    self.job=self.win.after(120,self.poll);self.words.poll();self.lamps()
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
            if event=='done':chime.ring()   # 노래 만들기, 느리게, 소리 얹기, ElevenLabs, 설치
            if event=='failed':self.status.set(a)
            elif a=='install':self.status.set('설치했습니다. 이제 노래 만들기를 누르세요.')
            else:self.fill(b);self.status.set('늦춘 노래를 목록에 넣었습니다. ▶ 듣기로 들어 보세요.' if a=='slow' else '소리를 얹은 노래를 목록에 넣었습니다. ▶ 듣기로 들어 보세요.' if a=='lay' else '완성했습니다. ▶ 듣기로 들어 보세요.')
 def close(self):
    if self.busy or self.words.busy:self.halt();return
    self.keep();self.shut()
 def shut(self):
    self.words.keep();self.quiet()   # 고친 가사는 가사 보관함에도 남깁니다
    self.app.kind.trace_remove('write',self.kind.trace);self.app.sound.trace_remove('write',self.groups.trace);self.win.after_cancel(self.job);self.win.destroy();self.app.mode()
