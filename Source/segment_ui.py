"""노래 만들기 창 오른쪽의 두 칸: 06 구간별 박자와 소리(segments.py), 07 녹음된 소리 얹기(overlay.py).

두 칸은 따로 켜고 끕니다. 바꾼 값은 바로 app.vocals의 parts와 lays에 들어가고 프로젝트와 함께 저장됩니다."""
import tkinter as tk
from tkinter import ttk,filedialog as fd
from pathlib import Path
import overlay,segments,sfx
from main_ui import SideBar,small
from song import background
BG='#101317';P='#1b2027';T='#f3f5f7';M='#b5c0cd';A='#a6f4a1';B='#303946';LINE='#242b34'
F=('맑은 고딕',11)

def number(s,low,high,whole=False):
    """칸에 적은 숫자. 숫자가 아니거나 범위를 벗어나면 None."""
    try:x=int(s) if whole else round(float(s),2)
    except ValueError:return None
    return x if low<=x<=high else None
def plain(x):return f'{x:g}'

class Rows(tk.Frame):
    """줄이 많아지면 안에서 위아래로 움직이는 자리. 줄을 더해도 창 크기는 그대로입니다."""
    def __init__(self,parent,width,height):
        super().__init__(parent,bg=P);c=self.canvas=tk.Canvas(self,width=width,height=height,bg=P,highlightthickness=0);self.body=tk.Frame(c,bg=P)
        self.side=SideBar(self,c.yview,14);self.side.pack(side='right',fill='y');c.pack(side='left',fill='both',expand=True);c.configure(yscrollcommand=self.side.set)
        i=c.create_window(0,0,window=self.body,anchor='nw');c.bind('<Configure>',lambda e:c.itemconfig(i,width=e.width));self.body.bind('<Configure>',lambda e:c.configure(scrollregion=(0,0,e.width,max(e.height,1))))
    def wheel(self):
        """줄 위에서도 휠로 움직입니다. 목록 상자 위의 휠이 값을 바꾸지 않게 막습니다."""
        def turn(e):
            if self.body.winfo_height()>self.canvas.winfo_height():self.canvas.yview_scroll(-1 if e.delta>0 else 1,'units')
            return 'break'
        def bind(w):
            w.bind('<MouseWheel>',turn)
            for x in w.winfo_children():bind(x)
        bind(self.canvas)

class Panel:
    """두 칸이 함께 쓰는 틀. KEY = app.vocals에 저장하는 이름, MOST = 줄의 최대 수."""
    def __init__(self,host,parent,title,height):
        self.host=host;self.app=host.app;d=self.app.vocals[self.KEY];self.rows=[dict(r) for r in d['rows']];self.busy=False
        p=self.frame=tk.Frame(parent,bg=P,padx=12,pady=8);p.pack(fill='both',expand=True,pady=(0,8))
        tk.Label(p,text=title,font=('맑은 고딕',12,'bold'),bg=P,fg=A,anchor='w').pack(fill='x',pady=(0,3))
        bar=self.bar=tk.Frame(p,bg=P);bar.pack(fill='x',pady=3);self.on=tk.BooleanVar(p,value=d['on'])
        tk.Checkbutton(bar,text='사용',variable=self.on,command=self.switch,font=F,bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0).pack(side='left',padx=(0,6))
        self.note=tk.StringVar(p);tk.Label(p,textvariable=self.note,font=F,bg=P,fg=M,anchor='nw',justify='left',wraplength=425,height=2).pack(fill='x',padx=4)
        self.area=Rows(p,432,height);self.area.pack(fill='both',expand=True,pady=(3,0))
    def button(self,text,cmd,color=T):b=small(self.bar,text,cmd,color,11,pady=3);b.pack(side='left',padx=3);return b
    def switch(self):
        if self.on.get() and not self.rows:self.start()
        self.save();self.draw()
    def save(self):
        """화면의 값을 작업 설정에 넣습니다. 새 dict로 바꿔야 자동 저장이 바뀐 것을 알아챕니다."""
        self.app.vocals=dict(self.app.vocals,**{self.KEY:dict(on=self.on.get(),rows=[dict(r) for r in self.rows])});self.tell()
    def draw(self):
        """줄을 다시 그립니다."""
        for x in self.area.body.winfo_children():x.destroy()
        for n,r in enumerate(self.rows):
            box=tk.Frame(self.area.body,bg=LINE,padx=6,pady=4);box.pack(fill='x',pady=(0,5),padx=(0,4))
            for line in self.line(n,r):line(self.strip(box))
        self.area.wheel();self.tell()
    def strip(self,box):a=tk.Frame(box,bg=LINE);a.pack(fill='x',pady=2);return a
    def label(self,p,s,color=M):tk.Label(p,text=s,font=F,bg=LINE,fg=color).pack(side='left',padx=(0,4))
    def entry(self,p,r,k,low,high,whole=False,empty=None,width=5):
        """숫자 칸. 잘못된 값은 빨갛게 보여 주고 저장하지 않습니다. empty = 빈칸일 때의 뜻(글자). 그때 값은 None입니다."""
        v=tk.StringVar(p,value='' if r[k] is None else plain(r[k]));e=tk.Entry(p,textvariable=v,font=F,width=width,justify='center',bg=BG,fg=T,insertbackground=T,bd=0);e.pack(side='left',ipady=4,padx=(0,4))
        def typed(*_):
            s=v.get().strip();x=None if empty and not s else number(s,low,high,whole);good=x is not None or bool(empty) and not s;e.config(fg=T if good else '#ff8f80');self.wrong.discard((id(r),k)) if good else self.wrong.add((id(r),k))
            if good:r[k]=x
            self.save()
        v.trace_add('write',typed);e.var=v;return e
    def pick(self,p,values,now,on,width,state='readonly',font=F):
        c=ttk.Combobox(p,font=font,values=values,state=state,width=width,height=18);c.set(now);c.pack(side='left',padx=(0,2));c.bind('<<ComboboxSelected>>',lambda e:on(c.get()));return c
    def cross(self,p,r):
        b=small(p,'✕',lambda:self.remove(r),M,10,pady=1);b.pack(side='right')
    def remove(self,r):
        self.rows=[q for q in self.rows if q is not r];self.wrong={w for w in self.wrong if w[0]!=id(r)}
        if not self.rows:self.on.set(False)
        self.save();self.draw()

class Sections(Panel):
    """06 구간별 박자와 소리."""
    KEY='parts'
    def __init__(self,host,parent):
        self.wrong=set();super().__init__(host,parent,'06   구간별 박자와 소리',250)
        self.button('구간 추가',self.add,A);self.button('예시 넣기',self.sample);self.draw()
    def length(self):return number(self.host.asking()['duration'],5,600,True) or 20
    def bpm(self):return number(self.host.asking()['bpm'],70,200,True) or 120
    def start(self):self.rows=[segments.row(0,self.bpm())];self.append()
    def append(self):
        """남은 길이의 한가운데에 새 구간을 넣습니다."""
        last=self.rows[-1];self.rows.append(segments.row(round((last['at']+self.length())/2),last['bpm'],False,last['sounds']))
    def add(self):
        if len(self.rows)>=segments.MOST:self.host.status.set(f'구간은 {segments.MOST}개까지 넣을 수 있습니다.');return
        if self.rows:self.append()
        else:self.start()
        self.on.set(True);self.save();self.draw();self.area.update_idletasks();self.area.canvas.yview_moveto(1)
    def sample(self):self.rows=segments.example(self.bpm(),self.length());self.wrong.clear();self.on.set(True);self.save();self.draw()
    def line(self,n,r):
        def tempo(p):
            self.label(p,f'{n+1}',A);self.label(p,'시작')
            if n:self.entry(p,r,'at',0,600)
            else:self.label(p,'0',T)
            self.label(p,'초   BPM');self.entry(p,r,'bpm',70,200,True,width=4)
            if n:self.pick(p,['바로 바뀜','점점 바뀜'],'점점 바뀜' if r['glide'] else '바로 바뀜',lambda x:(r.update(glide=x=='점점 바뀜'),self.save()),8)
            if len(self.rows)>1 and n:self.cross(p,r)
        def names(p):
            on='readonly' if background(self.app.vocals) else 'disabled'
            for k in range(segments.TOGETHER):
                if k:tk.Label(p,text='+',font=F,bg=LINE,fg=M,padx=0,bd=0).pack(side='left',padx=(0,2))
                self.pick(p,segments.PICKS if k else [segments.BASE,*segments.PICKS],r['sounds'][k],lambda x,k=k:(r['sounds'].__setitem__(k,x),self.save()),10,on,('맑은 고딕',10))
        return tempo,names
    def problem(self):
        """만들 수 없는 까닭. 꺼져 있으면 항상 빈 글자."""
        if not self.on.get():return ''
        if self.wrong:return '06의 빨간 숫자를 고치세요. BPM은 70~200입니다.'
        at=[r['at'] for r in self.rows]
        return '06의 구간은 시작이 빠른 순서로 적으세요.' if at!=sorted(at) else segments.problem([dict(r,at=r['at'] if n else 0) for n,r in enumerate(self.rows)],self.length())
    def tell(self):
        if not self.on.get():self.note.set('구간마다 BPM과 소리를 다르게 정합니다. 한 구간에 소리를 3개까지 함께 넣습니다.' if background(self.app.vocals) else '구간마다 BPM을 다르게 정합니다. 소리는 배경음악만에서 고릅니다.');return
        why=self.problem()
        if why:self.note.set(why);return
        b=[r['bpm'] for r in self.rows];far=max(b)/min(b)>segments.WIDE
        self.note.set(segments.text(self.rows)+'  (01의 BPM 대신 사용)\n'+('빠르기 차이가 커서 소리가 어색할 수 있습니다.' if far else '소리가 바뀌는 때는 조금 어긋날 수 있습니다.' if background(self.app.vocals) else '가사 있는 노래에서는 박자만 바뀝니다.'))

class Overlays(Panel):
    """07 녹음된 소리 얹기."""
    KEY='lays';OWN='내 파일 고르기…'
    def __init__(self,host,parent):
        self.wrong=set();self.hidden=[];super().__init__(host,parent,'07   녹음된 소리 얹기',150)
        self.button('소리 추가',self.add,A);self.button('고른 노래에 얹기',host.lay);self.draw()
    def choices(self):
        """목록에 보일 이름 → 저장하는 값. BeatCut-Sounds 폴더의 내 소리가 맨 위에 옵니다."""
        out={'내 소리 · '+Path(f).stem:f for f in sfx.own()};out.update({n:'*'+n for n in sfx.BUILT if sfx.ready(n)});return out
    def start(self):self.rows=[overlay.row('')]
    def add(self):
        if len(self.rows)>=overlay.MOST:self.host.status.set(f'소리는 {overlay.MOST}개까지 얹을 수 있습니다.');return
        self.rows.append(overlay.row('',self.rows[-1]['at'] if self.rows else 0));self.on.set(True);self.save();self.draw();self.area.update_idletasks();self.area.canvas.yview_moveto(1)
    def line(self,n,r):
        def sound(p):
            have=self.choices();self.label(p,f'{n+1}',A);self.pick(p,[self.OWN,*have],sfx.label(r['sound']) if r['sound'] else '소리를 고르세요',lambda x:self.choose(r,have.get(x)),27);self.cross(p,r)
        def place(p):
            self.label(p,'시작');self.entry(p,r,'at',0,600);self.label(p,'초  길이');self.entry(p,r,'size',.1,600,empty='끝까지',width=4)
            self.label(p,'초  볼륨');self.entry(p,r,'gain',0,200,True,width=4);self.label(p,'%')
            v=tk.BooleanVar(p,value=r['loop']);c=tk.Checkbutton(p,text='반복',variable=v,command=lambda:(r.update(loop=v.get()),self.save()),font=F,bg=LINE,fg=T,selectcolor=BG,activebackground=LINE,activeforeground=A,bd=0);c.pack(side='left');c.var=v
        return sound,place
    def choose(self,r,sound):
        if not sound:sound=fd.askopenfilename(parent=self.host.win,title='얹을 소리 파일',filetypes=[('소리',' '.join('*'+k for k in sfx.KINDS))])
        if sound:r['sound']=sound
        self.save();self.draw()
    def problem(self):
        """얹을 수 없는 까닭. 괜찮으면 빈 글자."""
        if self.wrong:return '07의 빨간 숫자를 고치세요. 볼륨은 0~200입니다.'
        lost=overlay.missing([r for r in self.rows if r['sound']]);return '소리 파일을 찾을 수 없습니다 · '+lost if lost else ''
    def tell(self):
        why=self.problem() if self.on.get() else ''
        self.note.set(why or '시각과 볼륨 그대로 나옵니다. 길이를 비우면 끝까지 씁니다.\n'+('새로 만드는 노래에도 함께 얹습니다.' if self.on.get() else '사용을 켜면 새로 만드는 노래에도 얹습니다.'))
