"""Warps: effects that bend the picture itself on the beat, and '워프 전환', a jump at the speed of light into the next clip."""
import math
from functools import lru_cache
import cv2 as cv
import numpy as np

SWIRL,HOLE,STRETCH,JELLY,TUNNEL,JUMP='소용돌이','블랙홀','늘이기','젤리','거울 터널','워프 전환'
BEAT=(SWIRL,HOLE,STRETCH,JELLY,TUNNEL)
OUT,INN=.3,.2   # seconds of the jump before and after the cut

@lru_cache(4)
def grid(w,h):
    """Sample places about every eighth pixel. Maps are smooth, so they are computed small and enlarged."""
    y,x=np.mgrid[0:h-1:complex(max(2,h//8)),0:w-1:complex(max(2,w//8))].astype(np.float32);return x,y

def remap(img,x,y):
    h,w=img.shape[:2];m=np.float32([[(x.shape[1]-1)/(w-1),0,0],[0,(x.shape[0]-1)/(h-1),0]])
    big=[cv.warpAffine(v.astype(np.float32),m,(w,h),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE) for v in (x,y)]
    return cv.remap(img,*big,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)

def apply(img,names,level,beat,dt,t=None):
    """level(name) gives the strength 0 to 1. Without t the effect fades after the beat, with t it keeps moving."""
    for name in BEAT:
        if name not in names:continue
        # Strength now. Springy effects swing past their rest position while they settle.
        a=level(name)*(math.exp(-DECAY[name]*dt) if t is None else .55+.45*math.sin(t*2.4))
        if a>.015:img=FUNCTIONS[name](img,a,beat,dt if t is None else t,t is not None)
    return img

def swirl(img,a,beat,dt,steady):
    """The middle turns further than the edge."""
    h,w=img.shape[:2];x,y=grid(w,h);u,v=x-w/2,y-h/2;q=(u*u+v*v)/(w*w+h*h)*4
    t=a*2.5*np.exp(-q*3.2)*(1 if steady or beat%2==0 else -1);c,s=np.cos(t),np.sin(t)
    return remap(img,w/2+u*c-v*s,h/2+u*s+v*c)

def hole(img,a,beat,dt,steady):
    """Everything is pulled into a dark middle with a bright rim."""
    h,w=img.shape[:2];x,y=grid(w,h);u,v=x-w/2,y-h/2;r=np.sqrt(u*u+v*v)+1e-3;size=min(w,h)*.5
    k=1+a*1.9*np.exp(-(r/size)**2*1.6);t=a*1.5*np.exp(-r/size*2.2);c,s=np.cos(t),np.sin(t)
    img=remap(img,w/2+(u*c-v*s)*k,h/2+(u*s+v*c)*k)
    core=size*.34*a**.7;dark=np.clip((core-r)/(size*.05)+.5,0,1)*min(1,a*5);rim=np.exp(-((r-core*1.12)/(size*.045))**2)*a
    dark,rim=(cv.resize(q.astype(np.float32),(w,h),interpolation=cv.INTER_LINEAR) for q in (dark,rim))
    out=img*(1-cv.merge([dark]*3))+cv.merge([rim*150,rim*190,rim*255]);return out.clip(0,255).astype(np.uint8)

def stretch(img,a,beat,dt,steady):
    """The middle is pulled long like rubber, sideways on one beat and upwards on the next."""
    h,w=img.shape[:2];x,y=grid(w,h);swing=a if steady else a*math.cos(15*dt);k=2**(swing*1.1)
    def pull(p,size,k):q=(p-size/2)/(size/2);return size/2+np.sign(q)*np.abs(q)**k*size/2
    # While one direction gets longer the other gets a little shorter, which looks like rubber.
    wide=steady or beat%2==0;return remap(img,pull(x,w,k if wide else k**-.35),pull(y,h,k**-.35 if wide else k))

def jelly(img,a,beat,dt,steady):
    """The picture wobbles like jelly."""
    h,w=img.shape[:2];x,y=grid(w,h);s=min(w,h)*.13*a;p=dt*(8 if steady else 27)
    return remap(img,x+s*np.sin(y/h*7.5+p)*np.cos(x/w*3+.4*p),y+s*.8*np.sin(x/w*6.5-p*.9)*np.cos(y/h*3))

def tunnel(img,a,beat,dt,steady):
    """The picture contains itself again and again, falling towards the middle."""
    h,w=img.shape[:2];q=min(.8,.12+.72*a) if not steady else .5+.3*a;turn=a*16*(1 if beat%2==0 else -1);out=img;k=1.
    inner=img
    for n in range(1,7):
        k*=q
        if k*min(w,h)<14:break
        # Reduce from a smaller copy, so distant pictures do not flicker.
        while inner.shape[1]*.5>w*k:inner=cv.resize(inner,(inner.shape[1]//2,inner.shape[0]//2),interpolation=cv.INTER_AREA)
        ih,iw=inner.shape[:2];m=cv.getRotationMatrix2D((iw/2,ih/2),turn*n,k*w/iw);m[:,2]+=[w/2-iw/2,h/2-ih/2]
        pic=cv.warpAffine(inner,m,(w,h),flags=cv.INTER_LINEAR);mask=cv.warpAffine(np.full((ih,iw),255,np.uint8),m,(w,h),flags=cv.INTER_LINEAR)
        mask=cv.merge([mask]*3);out=cv.add(cv.multiply(out,cv.bitwise_not(mask),scale=1/255),cv.multiply(pic,mask,scale=1/255))
    return out

FUNCTIONS={SWIRL:swirl,HOLE:hole,STRETCH:stretch,JELLY:jelly,TUNNEL:tunnel}
DECAY={SWIRL:5.,HOLE:5.5,STRETCH:4.5,JELLY:4.5,TUNNEL:6.5}

@lru_cache(4)
def stars(w,h):
    """Thin lines of light from the middle to the edge, at quarter size."""
    w,h=max(2,w//4),max(2,h//4);rng=np.random.default_rng(9);y,x=np.mgrid[0:h,0:w].astype(np.float32);u,v=x-w/2,y-h/2
    turn=((np.arctan2(v,u)/(2*np.pi)+.5)*900).astype(int)%900;r=np.sqrt(u*u+v*v)/math.hypot(w/2,h/2)
    line=np.where(rng.random(900)>.86,rng.random(900)**.6,0).astype(np.float32);begin=rng.random(900).astype(np.float32)*.55+.12
    return cv.GaussianBlur(line[turn]*np.clip((r-begin[turn])*4,0,1),(0,0),.7)

def jump(img,v,power,arriving):
    """v runs up to 1 at the cut. Leaving, the scene is drawn into lines of light. Arriving, it comes out of them."""
    h,w=img.shape[:2];x,y=grid(w,h);u,q=x-w/2,y-h/2;r=np.sqrt(u*u+q*q)/math.hypot(w/2,h/2);e=v*v*power
    # Near the middle the picture grows a lot, at the edge it is pulled outwards.
    k=(1+e*(-.62 if not arriving else .55)*np.exp(-r*1.1));img=remap(img,w/2+u*k,h/2+q*k)
    small=cv.resize(img,(max(2,w//2),max(2,h//2)),interpolation=cv.INTER_AREA);H,W=small.shape[:2]
    for n in range(6):small=cv.addWeighted(small,.5,cv.warpAffine(small,cv.getRotationMatrix2D((W/2,H/2),0,1+.9*e/2**(n+1)),(W,H),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101),.5,0)
    mix=min(1,v*4);img=cv.addWeighted(img,1-mix,cv.resize(small,(w,h),interpolation=cv.INTER_LINEAR),mix,0)
    light=cv.resize(stars(w,h),(w,h),interpolation=cv.INTER_LINEAR)*(v**1.4*(.4+.6*power));flash=max(0,v-.7)/.3*.45*power
    return (img+cv.merge([light*255,light*235,light*205])+flash*255).clip(0,255).astype(np.uint8)
