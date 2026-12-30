"""지금 들리는 소리를 재는 곳. 모든 듣기 단추가 여기서 소리를 틀어서, 어느 창에서 틀어도 메인 화면의 LED와 편집 창의 L · R 막대가 함께 움직입니다.

Windows는 한 번에 한 소리만 내므로(winsound) 재는 소리도 하나(NOW)만 기억합니다."""
import time,wave,winsound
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

def play(path,x=None):
    """소리를 틀고 재기 시작합니다. x가 있으면 path에 먼저 저장하고, 없으면 이미 있는 wav를 틉니다."""
    global NOW
    NOW=None;rate=RATE
    if x is not None:writeaudio(path,x)
    else:
        with wave.open(str(path),'rb') as w:rate=w.getframerate();x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,w.getnchannels())
    winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
    NOW=x,rate,time.perf_counter()
def stop():
    """소리와 표시를 함께 멈춥니다. 언제 불러도 됩니다."""
    global NOW
    NOW=None;winsound.PlaySound(None,0)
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

class Rows(Leds):
    """위아래로 놓인 줄이 오른쪽으로 늘어납니다. 폭이 바뀌면 LED 수도 바뀝니다."""
    LINE,LEFT=14,22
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

def spectrum(parent,**k):
    """메인 화면의 10단 LED."""
    return Columns(parent,[f'{b//1000}k' if b>=1000 else str(b) for b in BANDS],bands,RANGE,**k)
def stereo(parent,**k):
    """편집 창의 L · R 막대."""
    return Rows(parent,['L','R'],sides,WHOLE,**k)
