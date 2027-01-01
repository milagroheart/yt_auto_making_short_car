"""Effects modelled on After Effects: '거울 타일' (Motion Tile), '만화경' (CC Kaleida), '빛 훑기' (CC Light Sweep), '잔상' (Echo), '조각 전환' (Card Wipe) and '페이지 넘김' (Page Turn)."""
import math
import cv2 as cv
import numpy as np
import surge,warps   # surge = 세기 100%를 넘긴 값 다루기

TILE,KALEIDO,SWEEP,ECHO,SLICE,PAGE='거울 타일','만화경','빛 훑기','잔상','조각 전환','페이지 넘김'
BEAT=(TILE,KALEIDO,SWEEP)
PASS=.42      # seconds the light needs to cross the picture
STEADY=1.8    # seconds between two passes without a beat
OUT={SLICE:.32,PAGE:.42}   # seconds these transitions need before the cut
KEEP=.26      # seconds of earlier pictures that the echo uses

def apply(img,names,level,beat,dt,t=None,age=None):
    """level(name) gives the strength 0 to 1. Without t the effect fades after the beat, with t it keeps moving."""
    if TILE in names:
        a=level(TILE)*(math.exp(-6*dt) if t is None else .55+.45*math.sin(t*1.8))
        if a>.012:img=tile(img,a,beat,t)
    if KALEIDO in names:
        a=level(KALEIDO)*(math.exp(-4*dt) if t is None else 1)
        if a>.02:img=kaleido(img,a,beat*.7+dt*.5 if t is None else t*.35)
    if SWEEP in names:
        p=dt/PASS if t is None else ((t if age is None else age)%STEADY)/PASS
        if 0<=p<1:img=sweep(img,p,level(SWEEP))
    return img

def tile(img,a,beat,t):
    """The picture shrinks and mirrored copies of it fill the space around it."""
    a=surge.ease(a,3.6);h,w=img.shape[:2];k=1/(1+2.2*a);turn=a*9*((1 if beat%2==0 else -1) if t is None else math.sin(t*1.1))
    # Reduce a small copy first when the picture gets tiny, so fine detail does not flicker.
    r=.5 if k<.5 else 1
    src=cv.resize(img,(w//2,h//2),interpolation=cv.INTER_AREA) if r<1 else img
    if k<.2:src=cv.resize(src,(w//4,h//4),interpolation=cv.INTER_AREA)   # 100%를 넘겨 아주 작아질 때
    sh,sw=src.shape[:2];m=cv.getRotationMatrix2D((sw/2,sh/2),turn,k*w/sw);m[:,2]+=[w/2-sw/2,h/2-sh/2]
    return cv.warpAffine(src,m,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT)

def kaleido(img,a,turn):
    """Six mirrored pieces around the middle."""
    h,w=img.shape[:2];x,y=warps.grid(w,h);u,v=x-w/2,y-h/2;r=np.sqrt(u*u+v*v);part=math.pi/3
    q=np.arctan2(v,u)+turn;q=np.abs((q+part/2)%part-part/2)*1.6+math.pi/2
    # The piece points down in upright pictures and sideways in wide ones, where the car usually is.
    if w>h:q=q-math.pi/2
    r=r*(1.15+.8*max(0,a-1))   # 최대에서는 무늬가 더 촘촘합니다
    out=warps.remap(img,w/2+r*np.cos(q),h/2+r*np.sin(q));mix=min(1,a*2.2)
    return out if mix>=1 else cv.addWeighted(img,1-mix,out,mix,0)

def sweep(img,p,a):
    """A slanted beam runs over the picture. Bright paint and chrome catch more of it than dark parts."""
    h,w=img.shape[:2];W,H=max(2,w//4),max(2,h//4);x=np.arange(W,dtype=np.float32)/W;y=np.arange(H,dtype=np.float32)[:,None]/W
    lean=.45;wide=1+lean*H/W;at=-.25+(wide+.5)*(p*p*(3-2*p));d=x+lean*y-at
    far=1+1.6*surge.over(a);band=np.exp(-(d/(.11*far))**2)*.75+np.exp(-(d/(.022*far))**2)*.5   # 100%를 넘으면 빛줄기가 넓어집니다
    band=cv.resize((np.minimum(band*a,1)*255).astype(np.uint8),(w,h),interpolation=cv.INTER_LINEAR);band=cv.merge([band]*3)
    lit=cv.multiply(img,band,scale=1.5/255)
    return cv.add(cv.add(img,lit),cv.multiply(band,(.30,.27,.23,0)))

class Echo:
    """Earlier pictures of the same clip, laid over the current one where they are brighter."""
    def __init__(self):self.rows=[]
    def add(self,g,i,fps,power,show=True):
        """power 0 only remembers the picture. Copies are kept at half size, since echoes are soft anyway."""
        h,w=g.shape[:2];more=round(3*surge.over(power));self.rows=[r for r in self.rows if 0<i-r[0]<=(KEEP+.08*more)*fps];out=g   # 100%를 넘으면 잔상이 여섯 장까지 늘어납니다
        if power>0 and show:
            for n in range(1,4+more):
                at=i-n*.08*fps;near=min(self.rows,key=lambda r:abs(r[0]-at),default=None)
                if near is None or abs(near[0]-at)>.045*fps:continue
                old=cv.resize(near[1],(w,h),interpolation=cv.INTER_LINEAR)
                out=cv.max(out,cv.convertScaleAbs(old,alpha=min(1,(.35+.6*power)*.78**(n-1))))   # 원래보다 밝아지지 않게
        self.rows.append((i,cv.resize(g,(max(1,w//2),max(1,h//2)),interpolation=cv.INTER_AREA)));return out

def page(img,new,p,power):
    """The scene is peeled off like paper from the lower right corner. The next scene lies below it. p runs from 0 to 1."""
    h,w=img.shape[:2];d=np.float32([.8,.6]);end=float(d@[w,h]);p=p*p*(3-2*p);size=min(h,w)
    fold=end-p*end*1.08   # distance of the fold from the upper left corner, along d. It ends just outside the picture.
    # The part past the fold is mirrored back over the picture.
    m=np.float32([[1-2*d[0]**2,-2*d[0]*d[1],2*fold*d[0]],[-2*d[0]*d[1],1-2*d[1]**2,2*fold*d[1]]])
    back=cv.warpAffine(img,m,(w,h),flags=cv.INTER_LINEAR);cover=cv.warpAffine(np.full((h,w),255,np.uint8),m,(w,h),flags=cv.INTER_LINEAR)
    # Shadows are smooth, so they are computed at quarter size.
    W,H=max(2,w//4),max(2,h//4);x=(np.arange(W,dtype=np.float32)+.5)*w/W*d[0]+(np.arange(H,dtype=np.float32)[:,None]+.5)*h/H*d[1]-fold
    big=lambda v:cv.merge([cv.resize((v*255).clip(0,255).astype(np.uint8),(w,h),interpolation=cv.INTER_LINEAR)]*3)
    # The back is pale paper, rounded and darker close to the fold.
    curl=np.clip(1+x/(size*.22),0,1);back=cv.multiply(cv.convertScaleAbs(back,alpha=.3,beta=178),big(.9*(1-.55*curl**3+.12*np.exp(-((curl-.55)/.12)**2))),scale=1/255)
    below=cv.multiply(new,big(1-(.25+.5*min(power,1.6))*np.exp(-np.maximum(x,0)/(size*(.03+.09*power)))),scale=1/255)
    soft=cv.GaussianBlur(cv.resize(cover,(W,H),interpolation=cv.INTER_AREA),(0,0),max(1,size*.0075)).astype(np.float32)/255
    top=cv.multiply(img,big(1-soft*.5*(.4+.6*min(power,2))),scale=1/255)
    def mix(under,over,mask):mask=cv.merge([mask]*3);return cv.add(cv.multiply(under,cv.bitwise_not(mask),scale=1/255),cv.multiply(over,mask,scale=1/255))
    line=np.zeros((h,w),np.uint8);side=np.float32([-d[1],d[0]]);far=2*(w+h);at=d*fold
    cv.fillConvexPoly(line,np.rint(np.stack([at+side*far,at-side*far,at-side*far-d*far,at+side*far-d*far])*8).astype(np.int32),255,cv.LINE_AA,3)
    return mix(below,mix(top,back,cover),line)

def slices(img,new,p,power):
    """Upright strips of the next scene slide in from above and below in turn. p runs from 0 to 1."""
    h,w=img.shape[:2];count=3+round(6*power);out=img.copy();edge=max(1,round(w*.004))
    for n in range(count):
        # Each strip starts a little later than the one before, and slows down as it arrives.
        u=min(1,max(0,p*1.5-.5*n/(count-1)));u=1-(1-u)**3;a,b=round(w*n/count),round(w*(n+1)/count);k=round(h*u)
        if k<1:continue
        if n%2:out[h-k:,a:b]=new[:k,a:b]
        else:out[:k,a:b]=new[h-k:,a:b]
        if k<h:   # bright front edge
            y=h-k if n%2 else k-edge;out[max(0,y):y+edge,a:b]=255
    return out
