"""지금 들리는 소리를 재는 곳. 모든 듣기 단추가 여기서 소리를 틀어서, 어느 창에서 틀어도 메인 화면의 LED와 편집 창의 L · R 막대가 함께 움직입니다.

Windows는 한 번에 한 소리만 내므로(winsound) 재는 소리도 하나(NOW)만 기억합니다."""
import ctypes,time,wave,winsound
from pathlib import Path
import tkinter as tk
import numpy as np
from music import RATE,writeaudio
from equalizer import BANDS

WINDOW=4096                # 한 번에 재는 길이. 31Hz까지 구분하려면 이 정도가 필요합니다
RANGE=-54,-6               # 주파수별 LED가 모두 꺼지는 크기와 모두 켜지는 크기 (dB)
WHOLE=-42,0                # L · R 막대는 전체 소리라서 더 크므로 따로 정합니다
QUIET=-60                  # 이보다 작으면 소리가 없는 것으로 봅니다
FALL=2.5                   # 막대가 한 번에 내려가는 크기 (dB). 갑자기 꺼지지 않고 부드럽게 내려옵니다
NOW=None                   # (소리, 1초의 표본 수, 시작한 시각)
FILE=PART=None             # 처음에 튼 wav와, 위치를 옮겨서 새로 만든 wav

LOUD=100                   # 듣는 음량 (0~100). 완성 영상의 음량과는 관계가 없습니다

def volume(v=None):
    """듣는 음량을 바꿉니다. 재생 중에도 바로 바뀝니다. Windows에서 BeatCut의 소리만 바뀌고 다른 프로그램은 그대로입니다."""
    global LOUD
    if v is not None:LOUD=max(0,min(100,int(v)))
    n=round((LOUD/100)**2*0xffff)   # 귀에는 제곱으로 줄여야 고르게 작아집니다
    try:
        mm=ctypes.windll.winmm
        for k in (-1,*range(mm.waveOutGetNumDevs())):mm.waveOutSetVolume(ctypes.c_void_p(k),ctypes.c_uint32(n|n<<16))   # -1: 지금 쓰는 스피커. 나머지는 스피커를 바꿔 쓸 때를 위한 것
    except (AttributeError,OSError):pass   # Windows가 아니거나 스피커가 없을 때

def play(path,x=None,at=0):
    """소리를 틀고 재기 시작합니다. x가 있으면 path에 먼저 저장하고, 없으면 이미 있는 wav를 틉니다. at = 시작할 자리(초)."""
    global NOW,FILE,PART
    NOW=PART=None;FILE=Path(path);rate=RATE;volume()   # 그사이 스피커가 바뀌었어도 고른 음량으로 들립니다
    if x is not None:writeaudio(path,x)
    else:
        with wave.open(str(path),'rb') as w:rate=w.getframerate();x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,w.getnchannels())
    if at:NOW=x,rate,time.perf_counter();seek(at);return
    winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
    NOW=x,rate,time.perf_counter()
def stop():
    """소리와 표시를 함께 멈춥니다. 언제 불러도 됩니다."""
    global NOW
    NOW=None;winsound.PlaySound(None,0)
def seek(at):
    """at초부터 이어서 틉니다. winsound는 중간부터 틀지 못해서, 그 뒤만 담은 wav를 옆에 새로 만들어 틉니다."""
    global NOW,PART
    if NOW is None:return
    x,rate,_=NOW;k=max(0,min(int(at*rate),len(x)-rate//10));stop();old=PART
    PART=FILE.with_name(f'part-{time.perf_counter_ns()}.wav')
    with wave.open(str(FILE),'rb') as a,wave.open(str(PART),'wb') as b:b.setparams(a.getparams());a.setpos(k);b.writeframes(a.readframes(len(x)-k))
    winsound.PlaySound(str(PART),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
    NOW=x,rate,time.perf_counter()-k/rate
    if old:
        try:old.unlink()
        except OSError:pass   # 아직 쓰는 중이면 창이 임시 폴더를 비울 때 지워집니다
def spot():
    """(지금 위치, 전체 길이) 초. 들리는 소리가 없으면 None."""
    if NOW is None:return None
    x,rate,began=NOW;t=time.perf_counter()-began
    return (t,len(x)/rate) if t<len(x)/rate else None

def piece(size):
    """지금 들리는 자리의 소리 size개와 1초의 표본 수. 들리는 소리가 없으면 None."""
    now=NOW;at=spot()
    if now is None or at is None:return None
    x,rate,_=now;k=int(at[0]*rate);y=x[max(0,k-size//2):k+size//2]
    if len(y)<64:return None
    return (y/32768. if y.dtype.kind=='i' else y),rate
def decibel(power):return 10*np.log10(np.maximum(power,1e-12))
def bands():
    """이퀄라이저와 같은 10개 주파수의 크기 (dB). 가장 큰 사인파가 0입니다."""
    got=piece(WINDOW)
    if got is None:return [QUIET]*len(BANDS)
    y,rate=got;w=np.hanning(len(y));p=(np.abs(np.fft.rfft(y*w[:,None],axis=0))**2).mean(1)*4/(len(y)*(w*w).sum())
    f=np.fft.rfftfreq(len(y),1/rate);return [float(decibel(p[(f>=b/2**.5)&(f<b*2**.5)].sum())) for b in BANDS]
def sides():
    """왼쪽과 오른쪽의 크기 (dB)."""
    got=piece(WINDOW)
    if got is None:return [QUIET]*2
    y=got[0];p=2*(y*y).mean(0);return [float(v) for v in decibel(p[[0,-1]])]   # 소리가 하나뿐이면 양쪽이 같습니다

class Leds(tk.Canvas):
    """LED 막대 여러 개. measure()가 막대마다 dB를 돌려줍니다. 놓는 방법(spots)은 아래의 두 모양이 정합니다."""
    def __init__(self,parent,names,measure,span,**k):
        super().__init__(parent,highlightthickness=0,bd=0,**k)
        self.names=names;self.measure=measure;self.span=span
        self.level=[QUIET]*len(names);self.lit=[0]*len(names);self.cells=[];self.job=None
        self.bind('<Configure>',lambda e:self.build());self.bind('<Destroy>',self.end);self.build();self.tick()
    def build(self):
        """LED를 꺼진 모습으로 다시 놓습니다."""
        self.delete('all');self.cells=[];self.lit=[0]*len(self.names)
        for r,name in enumerate(self.names):
            boxes=self.spots(r,name);n=len(boxes)
            self.cells.append([self.create_rectangle(*b,outline='',fill=self.color(k,n,False)) for k,b in enumerate(boxes)])
    def name(self,x,y,text,anchor,size):self.create_text(x,y,text=text,anchor=anchor,font=('맑은 고딕',size),fill='#aab5c1')
    def color(self,k,n,on):
        """작은 소리는 초록, 큰 소리는 노랑과 빨강."""
        part=(k+1)/n;pair=('#a6f4a1','#1f2a26') if part<=.7 else ('#ffd75e','#2d2a1f') if part<=.9 else ('#ff6b5e','#2f2022');return pair[0 if on else 1]
    def tick(self):
        low,top=self.span
        self.job=self.after(50,self.tick)
        if NOW is None and not any(self.lit):return   # 조용할 때는 아무 일도 하지 않습니다
        for r,v in enumerate(self.measure()):
            v=self.level[r]=max(QUIET,v,self.level[r]-FALL);row=self.cells[r];n=len(row)
            new=max(0,min(n,round(n*(v-low)/(top-low))));old=self.lit[r];self.lit[r]=new
            for k in range(min(old,new),max(old,new)):self.itemconfig(row[k],fill=self.color(k,n,k<new))   # 바뀐 LED만 다시 칠합니다
    def end(self,e):
        if e.widget is self and self.job:self.after_cancel(self.job);self.job=None

class Volume(tk.Canvas):
    """세로 볼륨 막대. 누르거나 끌고, 마우스 휠로도 바꿉니다. 듣는 소리만 바뀝니다. var를 함께 쓰는 막대는 같이 움직입니다."""
    EDGE=8
    def __init__(self,parent,var,height,**k):
        super().__init__(parent,width=30,height=height,highlightthickness=0,bd=0,cursor='sb_v_double_arrow',**k);self.var=var
        for e in ('<ButtonPress-1>','<B1-Motion>'):self.bind(e,self.drag)
        self.bind('<MouseWheel>',self.wheel);self.bind('<Configure>',lambda e:self.draw());self.bind('<Destroy>',self.end);self.trace=var.trace_add('write',lambda *_:self.draw())
    def low(self):return max(self.EDGE+1,self.winfo_height()-14-self.EDGE)   # 막대의 아래 끝. 그 밑에 숫자를 씁니다
    def drag(self,e):self.var.set(round(100*max(0,min(1,(self.low()-e.y)/(self.low()-self.EDGE)))))
    def wheel(self,e):self.var.set(max(0,min(100,self.var.get()+(5 if e.delta>0 else -5))));return 'break'
    def end(self,e):
        if self.trace:self.var.trace_remove('write',self.trace);self.trace=None
    def draw(self):
        self.delete('all');v=self.var.get();x=15;low=self.low();y=low-(low-self.EDGE)*v/100;color='#a6f4a1' if v else '#ff6b5e'
        self.create_line(x,self.EDGE,x,low,fill='#303946',width=6,capstyle='round')
        if v:self.create_line(x,y,x,low,fill=color,width=6,capstyle='round')
        self.create_oval(x-7,y-7,x+7,y+7,fill='#f3f5f7' if v else color,outline='');self.create_text(x,self.winfo_height()-6,text=str(v),font=('맑은 고딕',8),fill='#aab5c1' if v else color)

class Rows(Leds):
    """위아래로 놓인 줄이 오른쪽으로 늘어납니다. 폭이 바뀌면 LED 수도 바뀝니다."""
    LINE,LEFT=26,22   # 옆의 볼륨 막대와 키를 맞춥니다
    def __init__(self,parent,names,*a,**k):super().__init__(parent,names,*a,height=self.LINE*len(names),**k)
    def spots(self,r,name):
        y=r*self.LINE;self.name(self.LEFT-6,y+self.LINE/2,name,'e',10)
        return [(self.LEFT+9*k,y+2,self.LEFT+9*k+7,y+self.LINE-2) for k in range(max(8,(self.winfo_width()-self.LEFT)//9))]
class Columns(Leds):
    """그래픽 이퀄라이저 모양. 주파수가 왼쪽에서 오른쪽으로 놓이고, 가로로 납작한 LED가 위로 쌓입니다."""
    WIDE,CELL,COUNT=19,6,14
    def __init__(self,parent,names,*a,**k):super().__init__(parent,names,*a,width=self.WIDE*len(names),height=self.CELL*self.COUNT+14,**k)
    def spots(self,r,name):
        x=r*self.WIDE;low=self.CELL*self.COUNT;self.name(x+self.WIDE/2,low+8,name,'center',7)
        return [(x+1,low-self.CELL*(k+1)+1,x+self.WIDE-2,low-self.CELL*k-1) for k in range(self.COUNT)]

class Seeker(tk.Canvas):
    """재생 위치 막대. 누르거나 끌어서 놓으면 그 자리부터 들립니다.
    say(지금 초, 전체 초)는 시간 글씨를 바꾸고, moved(남은 초)는 자리를 옮긴 뒤, failed()는 옮기지 못했을 때 부릅니다.
    소리가 아닌 것(메인 화면의 원본 영상)은 옮기는 일(jump)과 지금 자리(where)를 따로 줍니다."""
    EDGE=9   # 손잡이가 잘리지 않게 양 끝을 비워 둡니다
    def __init__(self,parent,say,failed,moved=lambda left:None,jump=None,where=None):
        super().__init__(parent,height=22,bg=parent['bg'],highlightthickness=0,bd=0)
        self.say=say;self.failed=failed;self.moved=moved;self.jump=jump or seek;self.where=where or spot;self.at=None;self.span=None;self.held=None   # span: 영상에 쓰는 구간 (시작 초, 끝 초). held: 끄는 동안의 위치 (초)
        self.bind('<ButtonPress-1>',self.drag);self.bind('<B1-Motion>',self.drag);self.bind('<ButtonRelease-1>',self.drop);self.bind('<Configure>',lambda e:self.draw())
    def show(self,at):
        """soundmeter.spot()의 값을 보여 줍니다. None이면 멈춘 모습입니다."""
        self.at=at
        if at is None:self.held=None
        else:self.say(at[0] if self.held is None else self.held,at[1])
        self.draw()
    def drag(self,e):
        if self.at is None:return   # 재생 중일 때만 옮길 수 있습니다
        if e.type==tk.EventType.Motion and self.held is None:return   # 끄는 동안 곡이 끝났습니다
        self.held=self.at[1]*max(0,min(1,(e.x-self.EDGE)/max(1,self.winfo_width()-2*self.EDGE)));self.show(self.at)
    def drop(self,e):
        if self.held is None:return
        at,self.held=self.held,None
        try:self.jump(at)
        except Exception:self.failed();return
        now=self.where();self.show(now)
        if now:self.moved(now[1]-now[0])
    def draw(self):
        self.delete('all');a=self.EDGE;b=max(a+1,self.winfo_width()-a);on=self.at is not None;self.config(cursor='hand2' if on else '')
        self.create_line(a,11,b,11,fill='#303946',width=6,capstyle='round')
        if on and self.span:   # 영상에 쓰는 구간을 막대 아래에 표시합니다
            p,q=(a+(b-a)*min(1,v/self.at[1]) for v in self.span);self.create_line(p,19,max(p+2,q),19,fill='#ffd75e',width=3)
        if on:
            x=a+(b-a)*(self.at[0] if self.held is None else self.held)/self.at[1]
            self.create_line(a,11,x,11,fill='#a6f4a1',width=6,capstyle='round');self.create_oval(x-8,3,x+8,19,fill='#f3f5f7',outline='')

def spectrum(parent,**k):
    """메인 화면의 10단 LED."""
    return Columns(parent,[f'{b//1000}k' if b>=1000 else str(b) for b in BANDS],bands,RANGE,**k)
def stereo(parent,var,**k):
    """편집 창의 L · R 막대와 그 왼쪽의 볼륨 막대."""
    box=tk.Frame(parent,bg=k['bg']);Volume(box,var,64,bg=k['bg']).pack(side='left',padx=(0,4));box.leds=Rows(box,['L','R'],sides,WHOLE,**k);box.leds.pack(side='left',fill='x',expand=True);return box
