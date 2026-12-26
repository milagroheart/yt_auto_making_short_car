"""'배경 질주' (the background streaks past on the beat while the car stays sharp) and '비트 타코미터' (an rpm gauge driven by the music)."""
import math
from functools import lru_cache
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import carzoom,titles

RUSH,GAUGE='배경 질주','비트 타코미터'
GEARS=6
SIZES=(50,250)   # smallest and largest gauge in %

# ---- background
def level(now,beat,dt):
    """How strong the streaks are at this moment, 0 to 1. now = effect settings of the frame."""
    if RUSH in now.get('steady',{}).get('names',()):return 1
    if RUSH not in now['names']:return 0
    if not now['interval']:return 1
    return math.exp(-3.6*dt) if dt>=0 and beat%now['interval']==0 else 0

def rush(img,mask,amount):
    """Smear everything but the car sideways. Bright spots leave long lines of light."""
    h,w=img.shape[:2];r=min(1,540/min(h,w));size=max(2,round(w*r)),max(2,round(h*r))
    s=cv.resize(img,size,interpolation=cv.INTER_AREA).astype(np.float32);m=cv.resize(mask,size,interpolation=cv.INTER_AREA)
    # The car has no weight in the average, so its colour does not leak into the background.
    v=s.max(axis=2)/255;weight=(1-m)**2*(1+5*v**6)+1e-3;k=max(1,round(size[0]*.34*amount))
    top=cv.merge([weight]*3)*s
    for n in (k,max(1,k//3)):top=cv.blur(top,(n,1));weight=cv.blur(weight,(n,1))
    back=cv.resize(top/weight[:,:,None],(w,h),interpolation=cv.INTER_LINEAR)
    a=cv.merge([(1-mask)*min(1,amount*8)]*3)
    return np.rint(img*(1-a)+back*a).clip(0,255).astype(np.uint8)

# ---- gauge
FROM,SWEEP=135,270   # degrees, clockwise from the right
TOP=8                # thousand rpm at the end of the scale
RED=6.5
def rpm(beat,dt,period):
    """Needle position in thousand rpm. Every beat is a push on the pedal, every fourth one reaches the red zone."""
    def fall(n,t):return 1.6+((7.7 if n%4==0 else 6.1)-1.6)*math.exp(-2.6*max(0,t))
    if dt<0:return 1.2
    rise=min(1,(dt+.012)/.06);before=fall(beat-1,period+dt) if beat else 1.2
    return before+(fall(beat,dt)-before)*rise*(2-rise)

def font(size):
    try:return ImageFont.truetype(titles.font_file('맑은 고딕 굵게','0'),size)
    except (ValueError,OSError):return ImageFont.load_default(size)

@lru_cache(16)
def dial(R,gear):
    """The parts that do not move, as colour (BGR) and cover (0 to 1)."""
    S=2;r=R*S;c=r+4*S;im=Image.new('RGBA',(2*c,2*c),(0,0,0,0));d=ImageDraw.Draw(im)
    d.ellipse((c-r,c-r,c+r,c+r),fill=(8,11,16,176),outline=(210,222,235,120),width=max(1,r//70))
    box=[c-r*.86,c-r*.86,c+r*.86,c+r*.86];d.arc(box,FROM,FROM+SWEEP,fill=(70,80,92,255),width=max(2,r//16))
    d.arc(box,FROM+SWEEP*RED/TOP,FROM+SWEEP,fill=(255,52,48,255),width=max(2,r//16))
    f=font(max(8,round(r*.17)))
    for n in range(TOP*2+1):
        t=math.radians(FROM+SWEEP*n/(TOP*2));x,y=math.cos(t),math.sin(t);red=n/2>=RED;big=n%2==0
        q=.62 if big else .7;d.line((c+x*r*q,c+y*r*q,c+x*r*.77,c+y*r*.77),fill=(255,90,84,255) if red else (235,240,246,255),width=max(1,r//(38 if big else 70)))
        if big:d.text((c+x*r*.48,c+y*r*.48),str(n//2),font=f,fill=(255,110,104,255) if red else (225,232,240,255),anchor='mm')
    d.text((c,c+r*.56),str(gear),font=font(max(10,round(r*.42))),fill=(255,255,255,255),anchor='mm')
    d.text((c,c+r*.84),'x1000 rpm',font=font(max(7,round(r*.1))),fill=(170,182,196,255),anchor='mm')
    a=np.asarray(im.resize((2*c//S,2*c//S),Image.LANCZOS)).astype(np.float32)
    return a[:,:,2::-1],a[:,:,3:]/255

def clean(d):
    """Checked place of the gauge: centre x and y in % of the picture, size in %. None = usual place."""
    if not isinstance(d,dict) or any(type(d.get(k)) not in (int,float) or not math.isfinite(d[k]) for k in ('x','y','size')):return None
    return dict(x=round(min(100,max(0,d['x'])),1),y=round(min(100,max(0,d['y'])),1),size=round(min(SIZES[1],max(SIZES[0],d['size']))))

def place(w,h,spot=None):
    """Left, top, width and radius of the gauge in a picture of w x h."""
    R=max(12,round(min(w,h)*.17*(spot['size']/100 if spot else 1)));n=2*(R+4)
    # The usual place is the lower left, inside the part that YouTube and TikTok buttons leave free.
    x,y=(w*spot['x']/100-n/2,h*spot['y']/100-n/2) if spot else (w*titles.SAFE[0],h*titles.SAFE[3]-n)
    return max(0,min(w-n,round(x))),max(0,min(h-n,round(y))),n,R

def gauge(img,value,gear,power,spot=None):
    """Draw the gauge. All clips share one place, so it does not jump at the cuts."""
    h,w=img.shape[:2];x,y,n,R=place(w,h,spot);col,cover=dial(R,gear);img=img.copy();spot=img[y:y+n,x:x+n].astype(np.float32);a=cover*(.35+.65*power)
    spot=spot*(1-a)+col*a;top=spot.clip(0,255).astype(np.uint8);c=n/2;angle=FROM+SWEEP*value/TOP;hot=value>=RED
    paint=(70,60,255) if hot else (190,255,120)
    # Lit part of the scale, then the needle. Coordinates carry 4 extra bits for smooth motion.
    at=lambda q,t:(round((c+math.cos(math.radians(t))*R*q)*16),round((c+math.sin(math.radians(t))*R*q)*16))
    arc=np.array([at(.82,t) for t in np.linspace(FROM,angle,40)],np.int32);light=np.zeros_like(top)
    cv.polylines(light,[arc],False,paint,max(2,R//11),cv.LINE_AA,4);tip=at(.78,angle)
    cv.line(light,at(-.12,angle),tip,(80,70,255) if hot else (90,120,255),max(2,R//22),cv.LINE_AA,4)
    glow=cv.GaussianBlur(light,(0,0),max(1,R/14));shape=(light.max(axis=2)/255.)[:,:,None].astype(np.float32)
    full=.35+.65*power;top=top*(1-shape*full)+(light.astype(np.float32)+glow*(1.3 if hot else .8))*full
    top=top.clip(0,255).astype(np.uint8);cv.circle(top,(round(c*16),round(c*16)),round(R*.09*16),(235,240,245),-1,cv.LINE_AA,4)
    img[y:y+n,x:x+n]=top;return img
