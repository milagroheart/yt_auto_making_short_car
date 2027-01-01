"""'바퀴 리듬 회전', '휠 계속 회전', '앞바퀴 조향': 서 있는 차의 바퀴만 움직입니다 (v1.2.5, 계속 회전은 v1.2.6).

바퀴 리듬 회전 = 휠이 시계 방향과 반시계 방향으로 번갈아 돌아갑니다. 앞바퀴 조향 = 핸들을 꺾듯 앞바퀴가 왼쪽과 오른쪽을 번갈아 봅니다.
휠 클로즈업(2027-01-01) = 클립 첫머리에 휠을 정면으로 크게 보여 주며 좌우로 뒤집고 돌리다가, 그 휠이 달린 차로 빠져나옵니다.
바퀴는 차량 부품 모델(car_ai.py)로 찾고 클립이 끝날 때까지 따라갑니다. 직접 그린 위치(shot['spot'])가 있으면 그 바퀴만 움직입니다.
바퀴 하나는 가운데 c와 2x2 행렬 S로 나타냅니다. 원을 비스듬히 본 타원이고, S = A·Aᵀ (A는 반지름 1인 원을 화면으로 옮기는 행렬)입니다.
"""
import math,threading
from collections import OrderedDict,deque
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
import car_ai,plate

SPIN,ROLL,STEER,CLOSE='바퀴 리듬 회전','휠 계속 회전','앞바퀴 조향','휠 클로즈업'
NAMES=(CLOSE,SPIN,ROLL,STEER)   # 위치 지정 단추는 뒤에 있는 것부터 씁니다
SPEED=900    # 휠 계속 회전: 세기 100일 때 1초에 도는 각도
TURN=100     # 세기 100일 때 한쪽으로 도는 각도
TIRE=1.24     # 휠 반지름에 견준 타이어 반지름
LOCK=34      # 세기 100일 때 핸들을 꺾는 각도. 실제 차도 이 정도입니다
SMALL=.035   # 화면의 짧은 변에 견준 바퀴 반지름이 이보다 작으면 움직이지 않습니다
LEAST=.24  # 살 무늬가 이만큼 고르지 않으면 부품 모델이 찾은 모양을 그대로 씁니다
SIDE=640     # 바퀴를 따라갈 때 쓰는 작은 그림의 긴 변
_tracks=OrderedDict();_work=threading.Lock()   # 끝난 추적. 세기만 바꾸면 다시 찾지 않습니다

def used(cfg):return any(k in cfg['names'] for k in NAMES)

# ---- 한 장면에서 바퀴 찾기
def ellipse(pts):
    """점들을 감싸는 타원의 가운데와 S."""
    hull=cv.convexHull(np.asarray(pts,np.float32)).reshape(-1,2)
    (x,y),(a,b),t=cv.fitEllipse(hull) if len(hull)>=5 else cv.minAreaRect(hull);t=math.radians(t)
    r=np.array([[math.cos(t),-math.sin(t)],[math.sin(t),math.cos(t)]]);return np.array([x,y]),r@np.diag([a*a/4,b*b/4])@r.T

def outline(c,S,n=48):
    t=np.linspace(0,2*np.pi,n,endpoint=False);return (c+np.stack([np.cos(t),np.sin(t)],1)@np.linalg.cholesky(S).T).astype(np.float32)

def boxed(img,groups=('바퀴',)):
    """car_ai.detect와 같지만 멀리 있는 작은 차는 그 부분만 크게 다시 봅니다. 점은 픽셀 단위입니다."""
    h,w=img.shape[:2];size=np.array([w,h]);every=[p for _,_,p in car_ai.detect(img,list(car_ai.GROUPS))]
    if not every:return []
    p=np.concatenate(every);a,b=p.min(0),p.max(0);pad=.18*(b-a).max()*size.max()/size;u,v=(np.clip(a-pad,0,1)*size).astype(int);U,V=(np.clip(b+pad,0,1)*size).astype(int)
    if max(U-u,V-v)>.8*max(w,h):u=v=0;U,V=w,h
    crop=img[v:V,u:U];return [(p*[U-u,V-v]+[u,v]).astype(np.float32) for _,_,p in car_ai.detect(crop,list(groups))]

@lru_cache(1)
def rays():
    """휠 살이 있는 곳을 반지름 여러 개로 훑는 점들 (반지름, 각도, xy)."""
    r=np.linspace(.2,.92,15)[:,None];t=np.arange(180)*2*np.pi/180;return np.stack([r*np.cos(t),r*np.sin(t)],-1).astype(np.float32),(1-r)[...,None].astype(np.float32)

def even(gray,c,A,e,folds):
    """이 모양으로 펴 보았을 때 살 무늬가 얼마나 고르게 되풀이되는지 (-1~1)와 되풀이 수. gray의 두 번째 채널은 쓸 수 있는 곳(1)입니다."""
    p,deep=rays();q=(p@A.T+c+deep*e).astype(np.float32);f=cv.remap(gray,q,None,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT,borderValue=0)
    ok=(f[...,1]>.98).astype(np.float32);f=f[...,0];f=(f-(f*ok).sum(1,keepdims=True)/np.maximum(1,ok.sum(1,keepdims=True)))*ok;best=(-1.,5)
    if ok.mean()<.3:return best
    for k in folds:
        # 한 칸과 두 칸 떨어진 곳이 모두 닮아야 진짜 되풀이입니다.
        s=[]
        for j in (1,2):
            n=round(180/k*j);g=np.roll(f,n,1);o=np.roll(ok,n,1);s.append(float((f*g).sum()/(math.sqrt(float((f*f*o).sum()*(g*g*ok).sum()))+1e-3)))
        v=.5*min(s)+.25*sum(s)
        if v>best[0]+.03:best=v,k
    return best

def refine(img,c,S):
    """대강 찾은 타원을 휠 살 무늬에 맞춥니다. 살 무늬가 고르게 되풀이되는 모양이 정면에서 본 원입니다.
    돌려주는 값: c, S, e(안으로 들어간 휠 가운데가 옆으로 밀려 보이는 만큼), 믿을 만한 정도(0~1), 살의 되풀이 수."""
    top=math.sqrt(S[1,1]);r=70/max(top,1);h,w=img.shape[:2];u,v=np.floor(c-top*1.5).astype(int);U,V=np.ceil(c+top*1.5).astype(int);none=np.zeros(2)
    a,b,A,B=max(0,u),max(0,v),min(w,U),min(h,V)
    if A-a<8 or B-b<8:return c,S*.7,none,.05,5
    crop=cv.resize(img[b:B,a:A],None,fx=r,fy=r,interpolation=cv.INTER_AREA if r<1 else cv.INTER_LINEAR);hsv=cv.cvtColor(crop,cv.COLOR_BGR2HSV)
    # 어두운 휠의 무늬도 보이게 하고, 빛의 큰 얼룩은 뺍니다. 색이 진한 캘리퍼와 차체는 비교하지 않습니다.
    g=np.log1p(cv.GaussianBlur(cv.cvtColor(crop,cv.COLOR_BGR2GRAY),(0,0),1.1).astype(np.float32));g-=cv.GaussianBlur(g,(0,0),13)
    vivid=((hsv[...,1]>130)&(hsv[...,2]>70)).astype(np.uint8);gray=np.dstack([g,1-cv.dilate(vivid,np.ones((3,3),np.uint8)).astype(np.float32)])
    # 살이 10개, 12개인 휠도 5, 6으로 되풀이됩니다.
    c0=(c-[a,b])*r;L=np.linalg.cholesky(S*r*r);x0=np.array([0,0,L[0,0]*.78,L[1,1]*.8,L[1,0]*.78,0,0]);lim=np.array([16,12,16,12,12,18,6.])
    def score(x,folds):
        if x[2]<8 or x[3]<20 or x[2]>x[3]*1.1:return -1.,5
        s,k=even(gray,c0+x[:2],np.array([[x[2],0],[x[4],x[3]]]),x[5:],folds);return s-.1*float((((x-x0)/lim)**2).mean())+.35*min(0.,math.log(x[3]/x0[3])),k   # 휠 안쪽만 고르는 것을 막습니다
    rng=np.random.default_rng(3);folds=(5,6,7,8);tops=sorted(((score(y,folds),tuple(y)) for y in x0+rng.uniform(-1,1,(1300,7))*lim*.8),key=lambda q:-q[0][0])[:7];best=(-1.,5);x=x0
    # 좋은 후보 몇 개의 둘레를 좁혀 가며 찾습니다.
    for s,y in tops:
        y=np.array(y);k=s[1]
        for n,far in ((50,.3),(50,.15),(40,.07),(30,.03)):
            base=y
            for d in rng.normal(0,far,(n,7))*lim:
                z=np.clip(base+d,x0-lim,x0+lim);t=score(z,(k,))
                if t[0]>s[0]:s=t;y=z
        if s[0]>best[0]:best=s;x=y
    s,k=best
    if s<LEAST:return c,S*.68,none,.05+max(0.,s)*.1,k
    A=np.array([[x[2],0],[x[4],x[3]]])/r;return c0/r+x[:2]/r+[a,b],A@A.T,x[5:]/r,s,k

# ---- 클립이 끝날 때까지 따라가기
GRID=96;WIDE=1.45   # 바퀴를 정면으로 편 작은 지도의 크기와, 반지름의 몇 배까지 담는지
class Wheel:
    """바퀴 하나. seen = 잰 결과들, moves = 프레임마다 앞 프레임에서 옮겨 온 행렬."""
    def __init__(self):self.seen=[];self.moves={};self.first=self.last=0;self.front=None
    def settle(self,fps):
        """잰 값들을 하나로 모읍니다. 살의 수는 다수결이고, 다른 수로 맞춰진 값은 버립니다."""
        whole={self.first:np.eye(3)}
        for k in range(self.first+1,self.last+1):whole[k]=self.moves[k]@whole[k-1]
        votes={}
        for r in self.seen:
            if r['sure']>=LEAST:votes[r['folds']]=votes.get(r['folds'],0)+r['sure']**2
        self.folds=max(votes,key=votes.get) if votes else 0
        good=[r for r in self.seen if self.folds and r['folds']==self.folds and r['sure']>=LEAST];self.good=good or self.seen
        if good:
            # 무늬를 맞추지 못한 순간은 부품 모델의 윤곽에 다른 순간의 비율을 곱해 씁니다. 차를 보는 각도가 변해도 따라갑니다.
            rough=[(r,np.linalg.cholesky(ellipse(r['pts'])[1])) for r in self.seen];fit=[np.linalg.cholesky(r['S'])/np.where(np.eye(2)>0,L,1) for r,L in rough if any(r is g for g in good)];fx,fy=(float(np.median([m[n,n] for m in fit])) for n in (0,1))
            for r,L in rough:
                if any(r is g for g in good):continue
                g=min(good,key=lambda g:abs(g['k']-r['k']));m=whole[r['k']]@np.linalg.inv(whole[g['k']]);t=m[:2,:2];A=np.linalg.cholesky(t@g['S']@t.T)
                go=L[0,0]*fx/A[0,0]
                if abs(L[1,1]*fy/A[1,1]-1)>=.15:go=min(1,go)   # 바퀴 일부만 찾은 윤곽은 좁아진 것만 믿습니다
                if .35<go<1.6:B=np.array([[A[0,0]*go,0],[A[1,0],A[1,1]]]);self.good=self.good+[dict(r,c=t@g['c']+m[:2,2],S=B@B.T,e=t@g['e']*go,sure=.2)]
        self.rows={};reach=max(1,fps*.5)
        for k in range(self.first,self.last+1):
            w=np.array([r['sure']**3*(math.exp(-((r['k']-k)/reach)**2/2)+1e-6) for r in self.good]);w/=w.sum();c=np.zeros(2);A=np.zeros((2,2));e=np.zeros(2)
            for a,r in zip(w,self.good):
                m=whole[k]@np.linalg.inv(whole[r['k']]);t=m[:2,:2];c+=a*(t@r['c']+m[:2,2]);A+=a*np.linalg.cholesky(t@r['S']@t.T);e+=a*(t@r['e'])
            self.rows[k]=c,A,e
        # 차체나 화면 끝에 가려지지 않은 곳. 부품 모델의 윤곽을 정면으로 펴서 평균을 냅니다.
        self.maps=[]
        for r in self.seen:
            c,A,_=self.rows[r['k']];q=(r['pts']-c)@np.linalg.inv(A).T;m=np.zeros((GRID,GRID),np.uint8);cv.fillPoly(m,[np.rint((q/WIDE+1)*GRID/2*16).astype(np.int32)],255,cv.LINE_AA,4);self.maps.append(m.astype(np.float32)/255)
        self.reach=reach
    def show(self,k):
        """프레임 k에서 차체에 가려지지 않은 곳의 지도."""
        w=np.array([math.exp(-((r['k']-k)/self.reach)**2/2)+.02 for r in self.seen]);w/=w.sum()
        return np.clip((cv.GaussianBlur(sum(float(a)*m for a,m in zip(w,self.maps)),(0,0),1.6)-.35)/.3,0,1).astype(np.float32)

class Track:
    """원본 프레임 start부터 end까지 보이는 바퀴들."""
    def __init__(self,path,start,end,hand=None,check=lambda:None):
        car_ai.session();self.wheels=[];cap=cv.VideoCapture(str(path));old=deque(maxlen=90);prev=None
        try:
            cap.set(cv.CAP_PROP_POS_FRAMES,start);fps=cap.get(cv.CAP_PROP_FPS) or 30;n=end-start+1;gap=max(1,round(max(fps*.3,min(fps*1.2,n/6))));live=[]
            for k in range(n):
                check();ok,f=cap.read()
                if not ok:break
                h,w=f.shape[:2];r=min(1,SIDE/max(h,w));small=cv.cvtColor(cv.resize(f,(round(w*r),round(h*r)),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY);lost=False
                for q in list(live):
                    m=self.move(prev,small,q,r)
                    if m is None:live.remove(q);lost=True
                    else:q.moves[k]=m;q.last=k;q.poly=cv.transform(q.poly[None],m[:2])[0].astype(np.float32)
                if k%gap==0 or lost or k==n-1:
                    if hand:found=[cv.transform((np.asarray(hand,np.float32)*[w,h]).astype(np.float32)[None],np.eye(3)[:2])[0]] if k==0 else [q.poly for q in live]
                    else:found=boxed(f)
                    found=sorted(found,key=lambda p:-cv.contourArea(p));mine=[]
                    for pts in found:
                        if any(cv.pointPolygonTest(m,tuple(float(v) for v in pts.mean(0)),False)>=0 for m in mine):continue   # 같은 바퀴를 두 번 찾은 것
                        mine.append(pts)
                        c,S=ellipse(pts)
                        if S[1,1]**.5<SMALL*min(w,h) or S[0,0]<.04*S[1,1]:continue   # 너무 작거나 거의 옆으로 선 바퀴
                        c1,S1,e,sure,folds=refine(f,c,S);row=dict(k=k,c=c1,S=S1,e=e,sure=sure,folds=folds,pts=pts)
                        q=min(live,key=lambda q:np.linalg.norm(q.poly.mean(0)-pts.mean(0)),default=None)
                        if q is None or np.linalg.norm(q.poly.mean(0)-pts.mean(0))>S[1,1]**.5:
                            q=Wheel();q.first=q.last=k;q.poly=pts;self.back(q,k,old,small,r);live.append(q);self.wheels.append(q)
                        q.seen.append(row)
                        if not hand:q.poly=pts
                old.append(small);prev=small
        finally:cap.release()
        for q in self.wheels:q.settle(fps)
        self.start=start;self.hand=hand
    def move(self,a,b,q,r):
        m=plate.shift(a,b,q.poly*r)
        if m is not None:m=m.copy();m[:2,2]/=r
        return m
    def back(self,q,k,old,now,r):
        """나중에 찾은 바퀴도 그 앞 프레임까지 거슬러 따라갑니다."""
        keep=q.poly
        for g in reversed(old):
            m=self.move(now,g,q,r)
            if m is None:break
            q.moves[k]=np.linalg.inv(m);q.poly=cv.transform(q.poly[None],m[:2])[0].astype(np.float32);k-=1;q.first=k;now=g
        q.poly=keep
    def at(self,k):
        """원본 프레임 k의 바퀴들: (바퀴, 가려지지 않은 곳, c, A, e)."""
        k-=self.start;return [(q,q.show(k),*q.rows[k]) for q in self.wheels if k in q.rows]

# ---- 그리기
def flat(xy,c,A,e):
    """화면의 점을 정면에서 본 자리로. 휠은 가운데가 안으로 들어가 있어서 가장자리와 다르게 밀려 보입니다."""
    B=np.linalg.inv(A).astype(np.float32);u=(xy-c.astype(np.float32))@B.T;v=(B@e).astype(np.float32);p=u
    n=np.linalg.norm(v)
    if n>1e-3:
        if n>.8:v=v*(.8/n)
        for _ in range(5):p=u-v*np.maximum(0,1-np.sqrt((p*p).sum(-1,keepdims=True)))
    return p,(A@v).astype(np.float32)

def look(table,p):return cv.remap(table,((p/WIDE+1)*GRID/2-.5).astype(np.float32),None,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT,borderValue=0)

def spin(img,q,clear,c,A,e,turn,before,ratio=1.):
    """휠만 turn도 돌립니다. before = 앞 프레임의 각도로, 빠르게 돌 때 번지게 합니다. ratio = 완성 화면에 그려질 배율."""
    if abs(turn)<.05 and abs(before)<.05:return img
    h,w=img.shape[:2];half=np.sqrt((A*A).sum(1))*1.08+3;a,b=np.maximum(0,np.floor(c-half)).astype(int);U,V=np.minimum([w,h],np.ceil(c+half)).astype(int)
    if U-a<8 or V-b<8:return img
    r=min(1.,max(ratio,60/half[1]));part=img[b:V,a:U];src=cv.resize(part,None,fx=r,fy=r,interpolation=cv.INTER_AREA) if r<1 else part;H,W=src.shape[:2];s=np.float32([W/(U-a),H/(V-b)])
    c=(c-[a,b]+.5)*s-.5;A=A*s[:,None];e=e*s;xy=np.dstack(np.meshgrid(np.arange(W,dtype=np.float32),np.arange(H,dtype=np.float32)));p,e=flat(xy,c,A,e);far=np.sqrt((p*p).sum(-1))
    alpha=np.clip((1.06-far)/.06,0,1)*look(clear,p)
    if alpha.max()<.05:return img
    # 색이 진한 캘리퍼는 돌지 않는 부품이라 다른 살 사이의 모습으로 메웁니다. 휠 자체가 진한 색이면 그대로 둡니다.
    ok=np.ones((H,W),np.float32)
    if q.folds:
        hsv=cv.cvtColor(src,cv.COLOR_BGR2HSV);vivid=((hsv[...,1]>120)&(hsv[...,2]>55)).astype(np.uint8)
        if vivid[alpha>.5].mean()<.35:n=max(3,round(half[1]*s[1]*.05))|1;ok=1-cv.dilate(vivid,np.ones((n,n),np.uint8)).astype(np.float32);ok=cv.blur(ok,(n,n))**2
    deep=np.maximum(0,1-far)[...,None]*e+c.astype(np.float32);A=A.astype(np.float32);count=min(6,1+int(abs(turn-before)/3));total=0
    for t in np.linspace(turn,(turn+before)/2,count) if count>1 else (turn,):
        out=np.zeros((H,W,3),np.float32);left=np.ones((H,W),np.float32)
        order=[0]+[j*g for j in range(1,(q.folds or 1)//2+1) for g in (1,-1)] if q.folds else [0]
        for n,j in enumerate(order):
            z=math.radians(t)+(2*math.pi*j/q.folds if j else 0);R=np.float32([[math.cos(z),math.sin(z)],[-math.sin(z),math.cos(z)]]);g=p@R.T;at=g@A.T+deep
            pic=cv.remap(src,at,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).astype(np.float32);good=look(clear,g)*cv.remap(ok,at,None,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT,borderValue=0) if q.folds else np.ones((H,W),np.float32)
            if n==0:plain=src if q.folds else pic   # 어디에서도 못 가져온 곳은 원래 모습 그대로
            k=left*good;out+=pic*k[...,None];left-=k
            if (left*alpha).max()<.03:break
        total=total+out+plain*left[...,None]
    new=total/count;a3=alpha
    if r<1:new=cv.resize(new,(U-a,V-b),interpolation=cv.INTER_LINEAR);a3=cv.resize(alpha,(U-a,V-b),interpolation=cv.INTER_LINEAR)
    a3=a3[...,None];img=img.copy();img[b:V,a:U]=np.rint(part*(1-a3)+new*a3).clip(0,255).astype(np.uint8);return img

def side_of(e,A,angle=None):
    """바퀴 바깥면이 향한 쪽 (-1 왼쪽, 1 오른쪽). 휠 가운데는 안으로 들어가 있어서 반대쪽으로 밀려 보입니다. 뚜렷하지 않으면 차를 본 각도로 정합니다."""
    v=e[0]/A[1,1]
    if abs(v)>.05 or angle is None:return -1 if v>0 else 1
    t=math.radians(angle);return 1 if math.sin(t)*math.cos(t)>=0 else -1

def steer(img,clear,c,A,e,turn,side,ratio=1.):
    """바퀴를 세로축으로 turn도 꺾습니다. 바깥면은 좁아지거나 넓어지고, 좁아진 자리에는 타이어 옆면이 보입니다. 차체는 건드리지 않습니다."""
    A=A*TIRE;tall=A[1,1];now=side*math.acos(min(1,max(.12,A[0,0]/tall)));limit=math.radians(78);new=max(-limit,min(limit,now+math.radians(turn)))
    k=min(1.5,max(.45,math.cos(new)/math.cos(now)))
    if abs(k-1)<.002:return img
    h,w=img.shape[:2];half=np.array([math.hypot(*A[0])*1.25,math.hypot(*A[1])*1.05])+4;a,b=np.maximum(0,np.floor(c-half)).astype(int);U,V=np.minimum([w,h],np.ceil(c+half)).astype(int)
    if U-a<8 or V-b<8:return img
    full=img[b:V,a:U];r=min(1.,max(ratio,60/half[1]));part=cv.resize(full,None,fx=r,fy=r,interpolation=cv.INTER_AREA) if r<1 else full;H,W=part.shape[:2];s=np.float32([W/(U-a),H/(V-b)])
    c=(c-[a,b]+.5)*s-.5;A=A*s[:,None];tall=A[1,1];xy=np.dstack(np.meshgrid(np.arange(W,dtype=np.float32),np.arange(H,dtype=np.float32)))-c.astype(np.float32);B=np.linalg.inv(A).astype(np.float32)
    p=xy@B.T;edge=side if new*side>=0 or abs(now)>.3 else -side   # 이쪽 가장자리를 축으로 넓어지고 좁아집니다
    # 원근: 앞으로 나온 쪽은 조금 커지고 들어간 쪽은 작아집니다.
    out=edge*.07*(k-1);lean=.1*(math.sin(new)-math.sin(now));X=(p[...,0]-edge-out)/k+edge;g=np.dstack([X,p[...,1]/(1-lean*np.clip(X,-1.2,1.2))]).astype(np.float32)
    def disc(v):
        r=np.sqrt((v*v).sum(-1));return np.clip((1-r)*tall*.5+.5,0,1)
    near=look(clear,p*TIRE);old=disc(p)*near;at=(g@A.T.astype(np.float32)+c.astype(np.float32)).astype(np.float32)
    pic=cv.remap(part,at,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).astype(np.float32)
    # 새 바퀴는 원래 바퀴가 보이던 자리와, 바깥쪽으로 조금 나온 자리에만 그립니다. 그래서 차체 뒤로는 가려집니다.
    free=np.maximum(near,(p[...,0]*edge>.45).astype(np.float32)*np.clip((k-1)*20,0,1));wheel=disc(g)*look(clear,g*TIRE)*free
    ring=part[(old>.9)&((p*p).sum(-1)>.8)];dark=np.percentile(ring,35,axis=0) if len(ring)>30 else np.zeros(3)
    # 타이어 옆면(트레드): 바퀴 폭을 따라 세로 홈 네 줄이 있고 위쪽이 조금 밝습니다.
    edge_x=edge*np.sqrt(np.clip(1-p[...,1]**2,0,1));back=(edge_x-p[...,0]*1.)*edge;groove=.5+.5*np.cos(back*2*np.pi/.24);groove=np.clip((groove-.75)/.25,0,1)
    shade=((.8+.45*np.clip(1-np.abs(p[...,1]+.3),0,1))*(1-.28*groove))[...,None]*(dark+3);base=part*(1-old[...,None])+shade*old[...,None];cover=np.maximum(old,wheel);wheel=wheel[...,None];new=base*(1-wheel)+pic*wheel
    if r<1:new=cv.resize(new,(U-a,V-b),interpolation=cv.INTER_LINEAR);cover=cv.resize(cover,(U-a,V-b),interpolation=cv.INTER_LINEAR)
    cover=cover[...,None];img=img.copy();img[b:V,a:U]=np.rint(full*(1-cover)+new*cover).clip(0,255).astype(np.uint8);return img

# ---- 휠 클로즈업: 휠을 정면으로 펴서 크게 보여 주다가 차로 빠집니다 (2027-01-01, 사용자가 보낸 참고 영상의 첫 장면)
FULL=.53       # 클로즈업에서 타이어 반지름. 보이는 화면의 짧은 변에 견준 값이라 .5를 넘으면 꽉 찹니다
PULL=.3        # 휠에서 차로 빠지는 시간(초)
PACE=(.16,.14,.14,.14,.42)   # 클로즈업을 나누는 비율. 홀수 번째는 그대로, 짝수 번째는 좌우로 뒤집힌 휠입니다
DARK=.88       # 클로즈업의 밝기

def closing(a,b,grid,fps):
    """클립 a~b에서 클로즈업이 끝나고 차가 다 보이는 프레임. 0.75초 뒤의 첫 박자에 맞추고, 짧은 클립에서는 60%까지만 씁니다."""
    most=a+.6*(b-a);t=next((g for g in grid if g>=a+.75*fps),None);return round(min(most,t if t is not None and t<=a+1.3*fps else a+.85*fps))

def closeup(i,a,end,fps,power):
    """프레임 i의 (클로즈업 정도 1~0, 뒤집힘, 휠 각도, 앞 프레임의 휠 각도). 뒤집힘은 1초에 두 번까지만 오갑니다."""
    pull=min(PULL*fps,.45*(end-a));hold=end-a-pull;marks=np.cumsum((0,)+PACE)*hold
    if hold<.25*fps:marks=np.array([0,hold])           # 아주 짧은 클립은 뒤집지 않고 돌기만 합니다
    elif hold<.42*fps:marks=np.array([0,.3,.55,1])*hold  # 짧은 클립은 한 번만 뒤집습니다
    def turn(j):
        n=min(len(marks)-2,max(0,int(np.searchsorted(marks,j,side='right'))-1));x=max(0,j-marks[n])/fps
        return power*(n*.37+.5*(1-math.exp(-x/.09))+.5*x),n   # 바뀔 때마다 확 돌고 천천히 이어집니다
    last=turn(hold)[0]
    def angle(j):return turn(j)[0] if j<=hold else last+(360-last)*(1-(1-min(1,(j-hold)/max(1,pull)))**1.6)   # 빠지는 동안 한 바퀴를 채워 원래 모습에서 멈춥니다
    j=i-a;now,n=angle(j),turn(min(j,hold-.01))[1];old,m=angle(j-1),turn(min(j-1,hold-.01))[1];return 1-np.clip((j-hold)/max(1,pull),0,1),n%2==1,now,old if m==n and j>=1 else now-.25*power

def ease(u):
    """클로즈업 정도를 부드럽게. 빠르게 빠져나와 천천히 멈춥니다."""
    return u**2.6

def close(img,c,A,e,u,step,flip,power,ratio,seen):
    """휠 (c, A, e)이 화면 가운데에 정면으로 오도록 키웁니다. u = 1이면 꽉 찬 휠, 0이면 원래 화면. step = 한 프레임에 줄어드는 u.
    seen = 완성 화면에 보이는 원본의 크기 (가로, 세로). 크기가 같은 그림을 돌려줍니다."""
    if u<=0:return img
    h,w=img.shape[:2];r=min(1.,ratio);W,H=max(2,round(w*r)),max(2,round(h*r));mid=np.float32([w/2,h/2]);size=FULL*min(seen)/TIRE   # size = 휠 반지름이 될 길이
    grid=np.dstack(np.meshgrid((np.arange(W,dtype=np.float32)+.5)*w/W,(np.arange(H,dtype=np.float32)+.5)*h/H));L=A/size;s1=math.sqrt(max(1e-6,np.linalg.det(L)));total=0
    # 빠지는 동안에는 조금씩 다른 순간을 겹쳐 둥글게 번지게 합니다.
    times=np.clip(u+step*np.linspace(0,1,11),0,1) if u<1 else (1.,)
    for v in times:
        v=ease(float(v));B=s1**v*((1-v)*np.eye(2)+v*L/s1);q=v*mid+(1-v)*c;t=math.radians(.45*power*4*v*(1-v));B=B@np.array([[math.cos(t),-math.sin(t)],[math.sin(t),math.cos(t)]])
        d=grid-q.astype(np.float32)
        if flip:d=d*np.float32([-1,1])
        far=np.sqrt((d*d).sum(-1))/size;at=d@B.T.astype(np.float32)+c.astype(np.float32)+(v*np.maximum(0,1-far))[...,None]*e.astype(np.float32)
        pic=cv.remap(img,(at-.5).astype(np.float32),None,cv.INTER_CUBIC if s1<.7 and u>=1 else cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).astype(np.float32)
        # 휠 바깥은 어둡게 덮어 휠만 떠오르게 하고, 빠지면서 한 번만 밝아집니다.
        light=1-v+v*DARK*np.clip((1.38-far)/.3,.06,1);total=total+pic*light[...,None]
    out=np.rint(total/len(times)).clip(0,255).astype(np.uint8);return out if (W,H)==(w,h) else cv.resize(out,(w,h),interpolation=cv.INTER_LINEAR)

def chosen(tr,start,stop):
    """클로즈업할 바퀴: 원본 프레임 start~stop 동안 계속 보이는 것 가운데 가장 큰 것. 없으면 None."""
    rows=[(q,*q.rows[start-tr.start]) for q in tr.wheels if start-tr.start in q.rows and stop-tr.start in q.rows];rows=[x for x in rows if x[2][0,0]>=(.35 if x[0].folds or tr.hand else .75)*x[2][1,1]]   # 비스듬한 바퀴는 살 무늬를 맞췄거나 직접 그린 것만. 아니면 펴도 둥글지 않습니다
    return max(rows,key=lambda x:x[2][1,1]*math.sqrt(x[2][0,0]/x[2][1,1]))[0] if rows else None

# ---- 박자에 맞춘 움직임
def swing(name,cfg,power,grid,i,a,b,fps):
    """프레임 i에서의 각도. 클립(또는 효과 구간) a~b는 원래 모습에서 시작하고, 박자마다 반대쪽으로 넘어갑니다."""
    if not a<=i<b or len(grid)<2:return 0.
    most=power*.01*(TURN if name==SPIN else LOCK);beat=float(np.median(np.diff(grid)))
    if not cfg['interval']:return most*math.sin((i-a)/beat*math.pi/2)   # 계속: 박자와 관계없이 부드럽게 오갑니다
    step=cfg['interval'];n=(int(np.searchsorted(grid,i,side='right'))-1)//step
    if n<0:return 0.
    begin=grid[n*step];sign=(-1)**n;old=-sign
    if begin<=a:begin=a;old=0
    # 휠은 박자에 확 돌고 천천히 멈춥니다. 조향은 핸들을 돌리듯 부드럽게 갑니다.
    u=min(1,(i-begin)/max(1,min((.75 if name==SPIN else .85)*step*beat,.8*fps)));u=1-(1-u)**3 if name==SPIN else u*u*(3-2*u)
    return most*(old+(sign-old)*u)

def roll(first,now,count,fps):
    """'휠 계속 회전'에서 count프레임 뒤의 각도. first와 now는 시작할 때와 지금의 세기로, 구간에서 세기가 변하면 속도도 고르게 변합니다.
    한 프레임에 28도를 넘으면 살이 거꾸로 도는 것처럼 보여서 그 아래로 막습니다."""
    return count*min(28,SPEED*.01*(first+now)/2/fps)

def fronts(rows,angle):
    """보이는 바퀴 가운데 앞바퀴. angle = 차를 본 각도(relation.view), 모르면 None이고 가장 큰 바퀴를 고릅니다."""
    if not rows:return []
    if angle is None:return [max(rows,key=lambda q:q[2][1,1])]
    t=math.radians(angle);ahead=-math.sin(t)
    if abs(ahead)<.15:return rows if math.cos(t)>0 else []      # 바로 앞이나 바로 뒤에서 본 차
    if len(rows)==1 and math.cos(t)<-.25:return []               # 뒤에서 보아 뒷바퀴만 보입니다
    return [max(rows,key=lambda q:q[1][0]*ahead)]

def track(path,start,frames,hand=None,check=lambda:None,wait=True):
    """클립의 추적 결과. wait=False이면 이미 끝난 것만 돌려줍니다."""
    p=Path(path);key=str(p),p.stat().st_mtime_ns,start,frames,repr(hand);old=_tracks.get(key)
    if old is not None or not wait:return old
    # 미리보기와 재생이 같은 클립을 찾으면 하나만 찾고 다른 쪽은 기다립니다.
    while not _work.acquire(timeout=.1):check()
    try:
        if key not in _tracks:
            t=Track(path,start,start+frames-1,hand,check);t.angle=None
            if t.wheels and not hand:
                import relation
                cap=cv.VideoCapture(str(path));info=cap.get(cv.CAP_PROP_FPS),int(cap.get(cv.CAP_PROP_FRAME_COUNT));cap.release()
                best=max((relation.view(path,start+round((frames-1)*u),info,check) for u in (.1,.5,.9)),key=lambda v:v['sure'])
                if best['sure']>=.5:t.angle=best['angle']
            # 앞바퀴와 바깥면이 향한 쪽은 클립 가운데에서 한 번만 정해 도중에 바뀌지 않게 합니다.
            t.steered=[];t.way=-1 if t.angle is not None and math.sin(math.radians(t.angle))>0 else 1   # 앞으로 구를 때 도는 방향. 왼쪽을 보는 차는 시계 반대 방향
            for q in t.wheels:c,A,e=q.rows[(q.first+q.last)//2];q.side=side_of(e,A,t.angle)
            rows=[(q,*q.rows[(q.first+q.last)//2]) for q in t.wheels if q.last-q.first>=.3*frames] or [(q,*q.rows[q.last]) for q in t.wheels]
            t.steered=[q for q,*_ in (rows if hand else fronts(rows,t.angle))];_tracks[key]=t
            while len(_tracks)>60:_tracks.popitem(last=False)
        return _tracks[key]
    finally:_work.release()

def ready(shot,names):
    """이 클립에 필요한 추적이 모두 끝났는지."""
    return all(track(shot['file'],shot['start'],shot['frames'],place(shot,k),wait=False) is not None for k in names)

def shown(shot,name,f):
    """위치 지정 창에 보여 줄 바퀴의 테두리 (0~1). 추적이 끝났으면 실제로 움직이는 바퀴입니다."""
    t=track(shot['file'],shot['start'],shot['frames'],wait=False);size=f.shape[1::-1]
    if t:
        rows=[outline(c,A@A.T*TIRE**2) for q,_,c,A,_ in t.at(shot['start']) if name!=STEER or any(q is s for s in t.steered)]
    else:rows=boxed(f)
    return (max(rows,key=cv.contourArea)/size).clip(0,1) if rows else None

def place(shot,name):
    """직접 그린 위치 (0~1), 없으면 None."""
    import partcut
    spot=(shot.get('spot') or {}).get(name);return partcut.moved(shot['file'],spot,shot['start']).tolist() if spot else None

def draw(img,tr,name,k,turn,before,ratio):
    for q,clear,c,A,e in tr.at(k):
        if name!=STEER and not q.folds and not tr.hand and A[0,0]<.45*A[1,1]:continue   # 거의 옆에서 보이고 살 무늬도 못 맞춘 바퀴는 번져 보여서 그대로 둡니다
        if name!=STEER:img=spin(img,q,clear,c,A,e,turn,before,ratio)
        elif any(q is s for s in tr.steered):img=steer(img,clear,c,A,e,turn,q.side,ratio)
    return img
