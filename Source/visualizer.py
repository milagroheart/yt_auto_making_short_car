"""음악에 맞춰 움직이는 프랙탈 비주얼라이저 (추가 장면의 한 종류 'visual').

타임라인의 음악을 듣고 그림을 미리 그려 film_* 폴더에 WebP로 저장합니다. 그 뒤는 다른 추가 장면과 똑같이 hyper.draw가 영상 위에 겹칩니다.
저음에는 문양이 부풀고, 중음에는 둥근 물결이, 고음에는 금가루가 밝아집니다. 번쩍임을 막으려고 소리를 천천히 내려오게 따라갑니다(follow).
줄리아 집합을 만화경처럼 접어 그리며 numpy와 OpenCV만 씁니다. 내려받는 것이 없습니다.
"""
import os,shutil,uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2 as cv
import numpy as np
from music import RATE

KIND='visual'
SHORT,LONG=2,30                               # 넣을 수 있는 길이(초). 추가 장면 하나는 그림 1200장까지입니다
COVER=dict(dark=1.,over=.4)                   # dark = 어두운 배경으로 덮기, over = 영상이 비치게 겹치기
GOLD=np.array([.20,.68,1.45],np.float32)      # 파랑, 초록, 빨강 순서의 금빛
BANDS=48;FFT=4096

# ---- 소리
def follow(x,up,down):
    """빠르게 따라 올라가고 천천히 내려옵니다."""
    out=np.zeros_like(x);v=x[0]*0
    for i,a in enumerate(x):v=v+(a-v)*np.where(a>v,up,down);out[i]=v
    return out

def listen(x,a,n,rate):
    """x = 전체 음악. a초부터 그림 n장의 저음, 중음, 고음(0~1.2)과 BANDS칸 스펙트럼."""
    x=np.asarray(x,np.float32);x=x.mean(1) if x.ndim==2 else x;x=np.pad(x,(FFT//2,FFT));win=np.hanning(FFT);f=np.fft.rfftfreq(FFT,1/RATE)
    def sound(at):
        rows=[x[max(0,min(len(x)-FFT,int(t*RATE))):][:FFT] for t in at];return np.abs(np.fft.rfft(np.array(rows)*win,axis=1)).astype(np.float32)
    edge=np.geomspace(60,9000,BANDS+1);cuts=[(25,130),(250,2500),(4000,14000)]+[(p,max(q,p+22)) for p,q in zip(edge,edge[1:])]
    def split(S):return np.stack([S[:,(f>=p)&(f<q)].mean(1) for p,q in cuts],1)
    part=split(sound(a+np.arange(n)/rate));whole=split(sound(np.arange(0,max(1,(len(x)-FFT*3//2)/RATE),.25)))
    # 조용한 부분의 잡음이 크게 부풀지 않도록 노래 전체의 크기도 함께 봅니다.
    top=np.maximum(np.maximum(np.percentile(part,95,axis=0),.5*np.percentile(whole,95,axis=0)),.05);v=np.clip(part/top,0,1.2)
    return (*follow(v[:,:3],.6,.14).T,follow(np.sqrt(v[:,3:]),.5,.18))

def ramp(t,a,b):t=min(1.,max(0.,(t-a)/(b-a)));return t*t*(3-2*t)

# ---- 그림
class Painter:
    """한 장면의 모든 그림. draw(i)는 서로 독립이라 여러 코어에서 함께 부를 수 있습니다."""
    def __init__(self,sound,size,rate,front,cover):
        self.W,self.H=W,H=size;self.rate=rate;self.front=front;self.cover=cover;self.low,self.mid,self.high,self.spec=sound;self.n=len(self.low)
        self.R=min(W,H)/2;self.cx=W/2;self.cy=H*(.40 if H>W else .5)
        y,x=np.mgrid[:H,:W//2].astype(np.float32);x=(x+.5)/self.R;y=(y-self.cy)/self.R   # 좌우 대칭이라 오른쪽 반만 계산합니다
        self.r=np.hypot(x,y);a=np.arctan2(x,-y);s=np.float32(np.pi/6);self.a=np.abs((a+s/2)%s-s/2)   # 열두 갈래로 접은 각도
        self.turn=np.cumsum(.35+1.5*self.low+.6*self.mid)/rate   # 음악이 셀수록 모양이 빨리 바뀝니다
        rng=np.random.default_rng(3);self.dust=rng.random((5,max(60,W*H//4900)))
    def fold(self,rot,zoom):a=self.a+np.float32(rot);r=self.r*np.float32(zoom);return r*np.cos(a),r*np.sin(a)
    def rosette(self,cx,cy,rot,zoom,turns=26):
        """줄리아 집합으로 만든 장미창 문양. 멀리 달아난 점은 계산에서 빼서 빨리 그립니다."""
        u,v=(k.ravel() for k in self.fold(rot,zoom));t=np.full(u.size,9,np.float32);t2=t.copy();count=np.zeros(u.size,np.float32);at=np.arange(u.size)
        for i in range(turns):
            uu=u*u;vv=v*v;v=2*u*v+cy;u=uu-vv+cx;m=u*u+v*v;ok=m<60
            if not ok.all():u,v,m,at=u[ok],v[ok],m[ok],at[ok]
            if not at.size:break
            t[at]=np.minimum(t[at],np.abs(np.sqrt(m)-.5)+.02*i);t2[at]=np.minimum(t2[at],np.minimum(np.abs(u),np.abs(v))+.0012*i);count[at]+=1
        return (.016/(t+.011)+.0075/(t2+.0065)+.1*count/turns).reshape(self.r.shape)
    def web(self,cx,cy,rot,zoom):
        """뒤에 옅게 까는 그물 무늬."""
        u,v=self.fold(rot,zoom);g=np.zeros_like(u);last=0
        for i in range(5):
            m=u*u+v*v+1e-3;u=np.abs(u)/m-cx;v=np.abs(v)/m-cy;d=np.sqrt(u*u+v*v);g+=.012/(np.abs(d-last)+.012)*.72**i;last=d
        return g
    def waves(self,i,grow):
        """둥근 파형. 조금 전의 소리가 바깥으로 퍼져 나갑니다."""
        line=np.zeros((self.H,self.W),np.uint8);th=np.linspace(0,2*np.pi,721);place=np.abs((th/np.pi)%2-1)*(BANDS-1);k0=self.R/540
        for k in range(4,-1,-1):
            j=i-round(k*self.rate/6)
            if j<0:continue
            q=np.interp(place,np.arange(BANDS),self.spec[j]);r=self.R*(.8+.17*k)*grow+(q*np.sin(th*60)*34+self.low[j]*16)*k0*min(1,grow)
            pts=np.stack([self.cx+r*np.sin(th),self.cy-r*np.cos(th)],1);cv.polylines(line,[np.round(pts*16).astype(np.int32)],True,int(242*.6**k),max(1,round((2 if k else 3)*k0)),cv.LINE_AA,4)
        return line.astype(np.float32)/255
    def draw(self,i):
        """i번째 그림. 투명도가 있는 BGRA입니다."""
        W,H=self.W,self.H;t=i/self.rate;end=self.n/self.rate;p=float(self.turn[i]);low,mid,high=(float(v[i]) for v in (self.low,self.mid,self.high));soft=min(.8,end/3)
        # 앞에서는 문양이 화면 밖으로 퍼지며 영상이 열리고, 뒤에서는 영상 위로 피어났다가 한 점으로 모입니다.
        if self.front:fin=0.;out=ramp(t,end-soft,end);grow=ramp(t,-.5,1.1)*(1+1.6*out);light=ramp(t,-.1,.3)*(1-out);cover=1-out
        else:fin=ramp(t,end-min(1.6,end/2),end-.1);grow=(.15+.85*ramp(t,0,1.5))*(1-.93*fin);light=ramp(t,0,.5)*(1-ramp(t,end-.35,end));cover=ramp(t,0,soft)
        full=min(1.,grow);zoom=(1.22-.14*low)/(grow+.02)
        half=self.rosette(-.44+.10*float(np.cos(p*.55)),.585+.045*float(np.sin(p*.8)),.30+.16*float(np.sin(p*.35)),zoom)*np.exp(-np.maximum(self.r/(grow+.05)-1.15,0)*1.6)*(.72+.28*low)*(.45+.55*full)
        half+=self.web(.82+.07*float(np.sin(p*.3)),.50+.07*float(np.cos(p*.23)),.2+p*.03,1-.05*low)*np.exp(-self.r*.35)*((.055+.10*mid)*full*(1-fin))
        b=np.hstack([half[:,::-1],half])+self.waves(i,grow)*((.35+.65*mid)*full*(1-fin))
        q=self.dust;s=self.R/540;x=((q[0]*W+np.sin(t*.8+q[3]*6)*40*s)%W).astype(int);y=((q[1]*H-(t*40+p*45)*s*(.4+q[2]))%H).astype(int)
        b+=cv.GaussianBlur(np.bincount(np.minimum(y,H-1)*W+np.minimum(x,W-1),(.3+q[4])*(.5+1.3*high),H*W).reshape(H,W).astype(np.float32),(0,0),2.2*s)*(26*s*s*(1-fin))
        small=cv.resize(np.minimum(b,2.5),(W//4,H//4),interpolation=cv.INTER_AREA);b+=cv.resize(cv.GaussianBlur(small,(0,0),5*s)+cv.GaussianBlur(small,(0,0),24*s),(W,H))*.3
        b=(b*1.1+b*b*.28)*light;glow=1-np.exp(-b[...,None]*GOLD)
        # 빛이 있는 곳과 배경 가운데 더 진한 쪽이 투명도가 됩니다. 색은 나중에 투명도를 곱하므로 미리 나눕니다.
        a=np.maximum(glow.max(-1),self.cover*cover);x=np.empty((H,W,4),np.uint8);x[:,:,:3]=np.clip(glow/np.maximum(a,1/255)[...,None]*255+.5,0,255);x[:,:,3]=np.clip(a*255+.5,0,255);return x

# ---- 타임라인에 넣을 장면 만들기
def span(tl,secs,front):
    """장면의 첫 프레임과 길이."""
    total=tl['marks'][-1];n=min(total,round(secs*tl['fps']));return (0 if front else total-n),n

def make(tl,x,secs,front,look,size,folder,check=lambda:None,progress=lambda v:None):
    """x = 완성 영상에 들어갈 음악 전체. 새 추가 장면 한 줄을 돌려줍니다. 취소하거나 실패하면 만들던 폴더를 지웁니다."""
    fps=tl['fps'];a,n=span(tl,secs,front);rate=min(30,fps);count=max(2,round(n*rate/fps));art=Painter(listen(x,a/fps,count,rate),size,rate,front,COVER[look])
    home=Path(folder)/('film_'+uuid.uuid4().hex[:10]);home.mkdir(parents=True)
    def one(i):check();(home/f'{i:04}.webp').write_bytes(cv.imencode('.webp',art.draw(i),[cv.IMWRITE_WEBP_QUALITY,88])[1].tobytes())
    pool=ThreadPoolExecutor(max(1,min(6,(os.cpu_count() or 2)//2)))   # 화면이 멈추지 않게 코어의 절반만 씁니다
    try:
        for k,_ in enumerate(pool.map(one,range(count))):progress(100*(k+1)/count)
    except BaseException:pool.shutdown(cancel_futures=True);shutil.rmtree(home,ignore_errors=True);raise
    pool.shutdown();return dict(dir=str(home),a=a,n=n,count=count,kind=KIND,on=True)

def same(tl,row,front):
    """같은 자리(맨 앞이나 맨 뒤)에 이미 넣은 비주얼라이저인지."""
    return row['kind']==KIND and (row['a']==0)==front

def put(tl,row,front):
    """장면을 넣습니다. 같은 자리의 예전 비주얼라이저는 바꿔 넣습니다."""
    from hyper import MOST
    rows=[r for r in tl.get('films',()) if not same(tl,r,front)]
    if len(rows)>=MOST:raise ValueError(f'추가 장면은 {MOST}개까지 넣을 수 있습니다.')
    tl['films']=rows+[row]
