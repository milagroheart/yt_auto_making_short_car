"""Animated title text on the timeline.

Title: text (up to ROWS lines, divided by a line break), a / b (first and last+1 frame of the video), x / y (centre in %), size (letter height in % of the width),
font, color, look (outline, shadow, glow ...), bend (straight or along a curve), slant, enter / leave / pulse (animations).
"""
import colorsys,math,os,re
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import effects

MOST=300
ROWS=6   # lines in one title
FONTS={'맑은 고딕 굵게':'malgunbd.ttf','맑은 고딕':'malgun.ttf','바탕':'batang.ttc','임팩트 (영문)':'impact.ttf','손글씨 (영문)':'segoesc.ttf'}
LATIN=('임팩트 (영문)','손글씨 (영문)')   # fonts without Korean letters
LOOKS=('외곽선','그림자','네온','색 띠','글자만','4색 그라데이션','선 테두리')
BEND=('곧게','위로 둥글게','아래로 둥글게','물결선')
ENTER=('없음','서서히','올라오기','옆에서 밀려오기','톡 튀어나오기','쾅 찍기','타자기','글리치','글자씩 튀어오르기','글자씩 커지기','손글씨처럼 써지기','선 따라 들어오기','3D 카메라','흩어졌다 모이기')
SLOW=('타자기','글자씩 튀어오르기','글자씩 커지기','손글씨처럼 써지기')   # finished only by the middle of the title
LEAVE=('없음','서서히','올라가며 사라지기','옆으로 나가기','작아지기','글리치','흩어지기')
PULSE=('없음','박자에 커지기','박자에 번쩍이기','천천히 흔들리기','빛 훑기','3D로 천천히 돌기','물결치기')
# Part of a 9:16 picture that buttons and descriptions of YouTube Shorts and TikTok leave free: left, top, right, bottom.
SAFE=(.11,.14,.89,.75)
WIDEST=.78   # longer text is made smaller to stay inside
IN,OUT=.45,.35   # seconds
CHOICES=dict(font=tuple(FONTS),look=LOOKS,bend=BEND,enter=ENTER,leave=LEAVE,pulse=PULSE)
DEFAULT=dict(text='',a=0,b=90,x=50,y=24,size=13,font='맑은 고딕 굵게',color='#FFFFFF',look='외곽선',bend='곧게',slant=False,enter='톡 튀어나오기',leave='서서히',pulse='없음')

def trim(text):
    """The part of a typed text that a title can hold: 60 letters, ROWS lines."""
    return '\n'.join(text.replace('\r','').split('\n')[:ROWS])[:60]

def clean(rows,total):
    out=[]
    for r in rows if isinstance(rows,list) else []:
        if not isinstance(r,dict) or not isinstance(r.get('text'),str):continue
        d={k:r[k] if type(r.get(k))==type(v) else v for k,v in DEFAULT.items()}
        d['a']=max(0,d['a']);d['b']=min(total,d['b'])
        if d['a']>=d['b']:continue
        d['text']=trim(d['text'])
        for k,v in CHOICES.items():
            if d[k] not in v:d[k]=DEFAULT[k]
        for k,lo,hi in (('x',0,100),('y',0,100),('size',4,40)):d[k]=min(hi,max(lo,d[k]))
        if not re.fullmatch('#[0-9A-Fa-f]{6}',d['color']):d['color']=DEFAULT['color']
        out.append(d)
    return out[:MOST]

def carry(old,tl):
    """Keep titles when the scenes are arranged again, at the same seconds."""
    if not old or not old.get('titles'):return
    k=tl['fps']/old['fps'];rows=clean([dict(r,a=round(r['a']*k),b=round(r['b']*k)) for r in old['titles']],tl['marks'][-1])
    if rows:tl['titles']=rows

def font_file(name,text):
    folder=Path(os.environ.get('SystemRoot','C:/Windows'))/'Fonts'
    if name in LATIN and any(ord(c)>0x24f for c in text):name='맑은 고딕 굵게'
    for f in (FONTS[name],'malgunbd.ttf','malgun.ttf'):
        if (folder/f).is_file():return str(folder/f)
    raise ValueError('제목 글꼴을 찾을 수 없습니다.')

@lru_cache(24)
def art(text,font,size,color,look,w):
    """Picture of the text with premultiplied alpha (BGRA), its lines, its padding, and the height it would have with one line.

    Lines are centred. Each one is (top, bottom, letters before it, the x where each letter ends). The tops and bottoms divide the whole picture.
    """
    file=font_file(font,text);px=max(8,round(w*size/100));f=ImageFont.truetype(file,px);words=text.split('\n')
    wide=max(f.getlength(q) for q in words)
    if wide>w*WIDEST:px=max(6,int(px*w*WIDEST/wide));f=ImageFont.truetype(file,px)
    # Many large lines are made smaller too, so that they stay on the screen.
    high=(1+1.2*(len(words)-1))*px
    if len(words)>1 and high>w*1.05:px=max(6,int(px*w*1.05/high));f=ImageFont.truetype(file,px)
    step=round(px*1.2);box=[f.getbbox(q) for q in words];seen=[n for n,q in enumerate(words) if q.strip()] or [0]
    room=max(int(r-l) for l,t,r,b in box);top=min(n*step+box[n][1] for n in seen);end=max(n*step+box[n][3] for n in seen)
    pad=max(4,round(px*.45));W,H=room+2*pad,int(end-top)+2*pad;at=[(pad-l+(room-int(r-l))//2,pad-top+n*step) for n,(l,t,r,b) in enumerate(box)]
    _,t,_,b=f.getbbox('Agj');edge=[0]+[int(y-step+(b+t+step)/2) for x,y in at[1:]]+[H];tall=H if len(words)==1 else int(b-t)+2*pad
    lines=[];n=0
    for q,(x,y),a,b in zip(words,at,edge,edge[1:]):lines.append((a,b,n,[x+f.getlength(q[:k]) for k in range(len(q)+1)]));n+=len(q)
    rgb=tuple(int(color[k:k+2],16) for k in (1,3,5));im=Image.new('RGBA',(W,H),(0,0,0,0));draw=ImageDraw.Draw(im)
    def layer(fill,stroke=0,move=0,blur=0):
        q=Image.new('L',(W,H));pen=ImageDraw.Draw(q)
        for word,(x,y) in zip(words,at):pen.text((x+move,y+move),word,font=f,fill=255,stroke_width=stroke)
        if blur:q=q.filter(ImageFilter.GaussianBlur(blur))
        p=fill if isinstance(fill,Image.Image) else Image.new('RGBA',(W,H),fill+(255,));p.putalpha(q);im.alpha_composite(p)
    if look in ('외곽선','4색 그라데이션'):layer((0,0,0),max(2,round(px*.07)))
    elif look in ('그림자','선 테두리'):layer((0,0,0),1,max(2,round(px*.06)),px*.05)
    elif look=='네온':
        for k in (.2,.1,.05):layer(rgb,max(1,round(px*.03)),0,px*k)
        rgb=tuple(round(255-(255-v)*.25) for v in rgb)
    elif look=='색 띠':
        k=round(pad*.55);draw.rectangle((pad-k,pad-k,W-pad+k,H-pad+k),fill=rgb+(255,))
        # Black or white letters, whichever reads better on the band.
        rgb=(16,16,16) if .3*rgb[0]+.59*rgb[1]+.11*rgb[2]>120 else (255,255,255)
    layer(four(rgb,W,H,pad) if look=='4색 그라데이션' else rgb)
    x=np.asarray(im).astype(np.float32);x[:,:,:3]*=x[:,:,3:]/255
    return x[:,:,[2,1,0,3]].round().astype(np.uint8),lines,pad,tall

def each(pic,lines,pad,fn):
    """Run a letter animation, fn(picture, letter ends, letters before it), on every line."""
    if len(lines)==1:return fn(pic,lines[0][3],0)
    out=np.zeros_like(pic);H=len(pic)
    for a,b,n,ends in lines:
        if len(ends)<2:continue
        # The same room above and below the line, so that letters grow from its middle.
        part=cv.copyMakeBorder(pic[a:b],pad,pad,0,0,cv.BORDER_CONSTANT);part=fn(part,ends,n);y,Y=max(0,a-pad),min(H,b+pad)
        out[y:Y]=cv.max(out[y:Y],part[y-a+pad:Y-a+pad])
    return out

def four(rgb,W,H,pad):
    """Four corner colours that run into each other. They follow the chosen colour, white and grey get a fixed set."""
    h,s,v=colorsys.rgb_to_hsv(*(q/255 for q in rgb))
    c=[(255,225,60),(255,70,150),(60,225,255),(120,90,255)] if s<.2 else [tuple(round(255*q) for q in colorsys.hsv_to_rgb((h+d)%1,max(.55,s),1)) for d in (0,.12,.45,.6)]
    m=np.float32([[1/max(1,W-2*pad),0,-pad/max(1,W-2*pad)],[0,1/max(1,H-2*pad),-pad/max(1,H-2*pad)]])
    g=cv.warpAffine(np.float32(c).reshape(2,2,3),m,(W,H),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
    return Image.fromarray(g.clip(0,255).astype(np.uint8)).convert('RGBA')

@lru_cache(12)
def strokes(text,font,size,w):
    """When each place of the text is written, 0 to 1. Ink runs along every stroke from its upper left end, piece by piece."""
    pic,lines,pad,tall=art(text,font,size,'#FFFFFF','글자만',w);H,W=pic.shape[:2];r=min(1,110/tall);a=cv.resize(pic[:,:,3],(max(2,round(W*r)),max(2,round(H*r))),interpolation=cv.INTER_AREA)
    ink=(a>70).astype(np.uint8);count,label,box,_=cv.connectedComponentsWithStats(ink)
    def letter(n):   # line, then letter in that line
        row=0 if len(lines)==1 else next((k for k,q in enumerate(lines) if box[n][1]+box[n][3]/2<q[1]*r),len(lines)-1)
        return row,int(np.searchsorted(np.array(lines[row][3])*r,box[n][0]+box[n][2]/2))
    when=np.zeros(ink.shape,np.float32);at=0;ring=np.ones((3,3),np.uint8)
    for n in sorted(range(1,count),key=lambda n:(letter(n),box[n][1]+.5*box[n][0])):
        x,y,bw,bh=box[n][:4];part=np.pad((label[y:y+bh,x:x+bw]==n).astype(np.uint8),1);py,px=np.nonzero(part);k=np.argmin(px+py)
        seen=np.zeros_like(part);seen[py[k],px[k]]=1;time=np.zeros(part.shape,np.float32);step=0
        while True:
            more=cv.dilate(seen,ring)&part
            if (more==seen).all():break
            step+=1;time[(more>0)&(seen==0)]=step;seen=more
        q=part[1:-1,1:-1]>0;when[y:y+bh,x:x+bw][q]=at+time[1:-1,1:-1][q];at+=step+3
    if not at:return np.zeros((H,W),np.float32)
    # Outlines and glow around a stroke appear together with it.
    _,near=cv.distanceTransformWithLabels(1-ink,cv.DIST_L2,5,labelType=cv.DIST_LABEL_PIXEL);value=np.zeros(near.max()+1,np.float32);value[near[ink>0]]=when[ink>0]
    return cv.resize(value[near]/at,(W,H),interpolation=cv.INTER_LINEAR)

def fade(pic,mask):return (pic*mask[:,:,None]).astype(np.uint8)

def grow(pic,ends,age,fps,n,first=0,total=None):
    """Letters grow out of nothing one after another. first = letters in the lines above, total = letters in all lines."""
    count=len(ends)-1;k=.32*fps;gap=min(.07*fps,n*.4/max(1,total or count));age-=gap*first
    if age>=gap*(count-1)+k:return pic
    out=np.zeros_like(pic);h,w=pic.shape[:2]
    for q in range(count):
        u=min(1,(age+1-gap*q)/k)
        if u<=0:continue
        a=0 if q==0 else round(ends[q]);b=w if q==count-1 else round(ends[q+1]);s=max(.02,1-(1-u)**3)
        if b>a:out[:,a:b]=cv.warpAffine(pic[:,a:b],np.float32([[s,0,(b-a)/2*(1-s)],[0,s,h/2*(1-s)]]),(b-a,h),flags=cv.INTER_AREA)
    return out

def lined(pic,color,pad,seconds):
    """A line is drawn around the text (Trim Paths), then a bright dot keeps running along it."""
    h,w=pic.shape[:2];e=pad*.38;r=min(h,w)*.16;rgb=[int(color[k:k+2],16) for k in (5,3,1)]
    t=np.linspace(-np.pi/2,0,9)
    # Clockwise from the upper left corner.
    path=[(cx+r*math.cos(v+q*np.pi/2),cy+r*math.sin(v+q*np.pi/2)) for q,(cx,cy) in enumerate(((w-e-r,e+r),(w-e-r,h-e-r),(e+r,h-e-r),(e+r,e+r))) for v in t]
    path=np.float32([(e+r,e)]+path+[(e+r,e)]);far=np.r_[0,np.cumsum(np.hypot(*np.diff(path,axis=0).T))]
    def spots(a,b):v=np.linspace(a,b,160)%far[-1] if b>far[-1] else np.linspace(a,b,160);return np.stack([np.interp(v,far,path[:,k]) for k in (0,1)],axis=1)
    p=min(1,seconds/.7);p=p*p*(3-2*p);line=np.zeros((h,w),np.uint8);wide=max(2,round(pad*.11));draw=lambda m,q,v,t:cv.polylines(m,[np.rint(q*16).astype(np.int32)],False,v,t,cv.LINE_AA,4)
    draw(line,spots(0,p*far[-1]),255,wide);spark=np.zeros((h,w),np.uint8);head=p*far[-1] if p<1 else ((seconds-.7)/2.6%1)*far[-1]+far[-1]
    draw(spark,spots(max(0,head-pad*1.6),head),255,wide*2);glow=cv.GaussianBlur(spark,(0,0),max(1,pad*.13))
    a=np.maximum(line,cv.max(spark,glow)).astype(np.float32)/255;lit=cv.max(spark,glow).astype(np.float32)/255
    c=np.float32(rgb)+(255-np.float32(rgb))*lit[:,:,None]*.8;over=np.dstack([c,np.full((h,w),255,np.float32)])*a[:,:,None]
    return (pic*(1-a[:,:,None])+over).clip(0,255).astype(np.uint8)

def bent(pic,kind,w,off=0,flat=1.,one=None):
    """Text along a curve. off = pixels still to go along the curve, flat = height of the wave, 0 to 1, one = height of one line if there are more."""
    h,W=pic.shape[:2];cw=2*w if off else W;line=one or h
    if kind=='물결선':
        rise=(line*.28*flat);ch=round(h+2*rise+2);y,x=np.mgrid[0:ch,0:cw].astype(np.float32)
        sx=x-cw/2+W/2-off;sy=y-ch/2+h/2-rise*np.sin((x-cw/2)/max(W,line*3)*2*np.pi*1.2)
    else:
        R=max(W/1.9,h*(1.5 if one else .9));sag=R*(1-math.cos(min(1.5,W/R/2)));ch=round(h+4*sag);y,x=np.mgrid[0:ch,0:cw].astype(np.float32);x-=cw/2
        if kind=='아래로 둥글게':y=ch-1-y
        dy=ch/2+R-sag/2-y;turn=np.arctan2(x,dy);out=R-np.sqrt(x*x+dy*dy)
        sx=W/2+turn*R-off;sy=h/2+(out if kind=='위로 둥글게' else -out)
    return cv.remap(pic,sx,sy,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT)

def ripple(pic,seconds,one=None):
    """Letters move like a flag in water (Wave Warp)."""
    h,w=pic.shape[:2];s=(one or h)*.055;pic=cv.copyMakeBorder(pic,round(s)+2,round(s)+2,0,0,cv.BORDER_CONSTANT);h=pic.shape[0];wave=one or h;y,x=np.mgrid[0:h,0:w].astype(np.float32)
    return cv.remap(pic,x+s*.5*np.sin(y/wave*5+seconds*5),y+s*np.sin(x/wave*3.2-seconds*6),cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT)

def scatter(pic,v,seed,one=None):
    """Break the text into grains that fly apart. v = 0 whole, 1 fully scattered."""
    k=round((one or pic.shape[0])*.3);pic=cv.copyMakeBorder(pic,k,k,k,k,cv.BORDER_CONSTANT);h,w=pic.shape[:2];far=one*1.6 if one else h;g=max(1,round(far/110));rng=np.random.default_rng(seed)
    move=rng.normal(0,1,(h//g+1,w//g+1,2)).astype(np.float32)*far*.3*v;move=np.repeat(np.repeat(move,g,0),g,1)[:h,:w];y,x=np.mgrid[0:h,0:w].astype(np.float32)
    return cv.remap(pic,x+move[:,:,0],y+move[:,:,1],cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT)

def tilt(pic,yaw,pitch,one=None):
    """The text as a flat sign in space, turned around its middle. Angles in radians."""
    h,w=pic.shape[:2];W,H=round(w*1.25)+4,round(h*1.9)+4;far=1.6*(max(w,h) if one else w);a,b=math.cos(yaw),math.sin(yaw);c,d=math.cos(pitch),math.sin(pitch);to=[]
    for x,y in ((-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)):
        y,z=y*c,y*d;x,z=x*a+z*b,z*a-x*b;k=far/(far+z);to.append((W/2+x*k,H/2+y*k))
    return cv.warpPerspective(pic,cv.getPerspectiveTransform(np.float32([(0,0),(w,0),(w,h),(0,h)]),np.float32(to)),(W,H),flags=cv.INTER_LINEAR)

def split(img,k,rng):
    """Glitch: shift colours apart and move a few rows sideways."""
    out=img.copy();k=max(1,k);out[:,k:,2]=img[:,:-k,2];out[:,:-k,0]=img[:,k:,0]
    out[:,:,3]=np.maximum(img[:,:,3],np.maximum(out[:,:,0],out[:,:,2]))
    for _ in range(5):
        y=int(rng.integers(0,len(out)));n=int(rng.integers(2,max(3,len(out)//5)));out[y:y+n]=np.roll(out[y:y+n],int(rng.integers(-4*k,4*k+1)),axis=1)
    return out

def hop(pic,ends,size,age,fps,n,first=0,total=None):
    """Letters jump up one after another, like a text animator with a range selector in After Effects."""
    count=len(ends)-1;k=.3*fps;gap=min(.06*fps,n*.4/max(1,total or count));age-=gap*first   # all letters have arrived by the middle of the title
    if age>=gap*(count-1)+k:return pic
    out=np.zeros_like(pic);h,w=pic.shape[:2]
    for q in range(count):
        u=(age+1-gap*q)/k
        if u<=0:continue
        a=0 if q==0 else round(ends[q]);b=w if q==count-1 else round(ends[q+1]);u=min(1,u)
        # Springs a little above its place, then settles.
        y=round(size*(-(1+2.7*(u-1)**3+1.7*(u-1)**2)+1));part=pic[:,a:b]
        if min(1,u*3)<1:part=cv.convertScaleAbs(part,alpha=u*3)
        if y>=0:out[y:,a:b]=part[:h-y].reshape(-1,b-a,4)
        else:out[:y,a:b]=part[-y:]
    return out

def shine(pic,seconds,one=None):
    """A band of light crosses the letters every 1.8 seconds. The letters are a little darker, so white text shows it too."""
    h,w=pic.shape[:2];x=np.arange(w,dtype=np.float32)+np.arange(h,dtype=np.float32)[:,None]*.45
    at=-h*.5+(w+h)*min(1.2,seconds%1.8/.7);band=np.exp(-((x-at)/((one or h)*.3))**2)[:,:,None]
    out=pic.astype(np.float32);c=out[:,:,:3]*.66;out[:,:,:3]=c+(out[:,:,3:]-c)*band*(c.max(axis=2,keepdims=True)>out[:,:,3:]*.2)
    return out.astype(np.uint8)

def paste(img,pic,m,alpha):
    """Blend pic, moved by the 2x3 matrix m, into img."""
    h,w=img.shape[:2];ph,pw=pic.shape[:2]
    c=m@np.float64([[0,pw,pw,0],[0,0,ph,ph],[1,1,1,1]]);x0,y0=np.floor(c.min(axis=1)).astype(int);x1,y1=np.ceil(c.max(axis=1)).astype(int)
    x0,y0,x1,y1=max(0,x0),max(0,y0),min(w,x1),min(h,y1)
    if x1<=x0 or y1<=y0:return
    m=m.copy();m[:,2]-=(x0,y0);p=cv.warpAffine(pic,m,(int(x1-x0),int(y1-y0)),flags=cv.INTER_LINEAR)
    if alpha<1:p=cv.convertScaleAbs(p,alpha=alpha)
    area=img[y0:y1,x0:x1];rest=cv.cvtColor(255-p[:,:,3],cv.COLOR_GRAY2BGR)
    img[y0:y1,x0:x1]=cv.add(cv.multiply(area,rest,scale=1/255),p[:,:,:3])

def draw(img,rows,i,fps,beat=9):
    """Draw every title that is visible at frame i. beat = seconds since the last beat."""
    now=[r for r in rows if r['a']<=i<r['b'] and r['text'].strip()]
    if not now:return img
    img=img.copy();h,w=img.shape[:2]
    for r in now:
        # A line break at the end, as while typing, does not move the text. one = height of one line, only for titles with more lines.
        text=r['text'].strip('\n');pic,lines,pad,tall=art(text,r['font'],r['size'],r['color'],r['look'],w);n=r['b']-r['a'];count=len(text.replace('\n',''));one=tall if len(lines)>1 else None
        # u goes from 0 to 1 while entering, v from 1 to 0 while leaving. Short titles animate faster.
        k=max(1,min(IN*fps,n/3));q=max(1,min(OUT*fps,n/3));u=min(1,(i-r['a']+1)/k);v=min(1,(r['b']-i)/q)
        e=1-(1-u)**3;f=1-(1-v)**3;alpha=1;scale=1;dx=dy=0;off=yaw=pitch=loose=0;flat=1;bend=r.get('bend','곧게');sec=(i-r['a'])/fps;rng=np.random.default_rng([i,r['a']])
        t=r['enter']
        if u<1:
            if t=='서서히':alpha=u
            elif t=='올라오기':alpha=u;dy+=(1-e)*h*.06
            elif t=='옆에서 밀려오기':dx-=(1-e)*w
            elif t=='톡 튀어나오기':alpha=min(1,u*3);scale=max(.05,1+2.7*(u-1)**3+1.7*(u-1)**2)
            elif t=='쾅 찍기':alpha=min(1,u*2.5);scale=1+2.2*(1-u)**2
            elif t=='선 따라 들어오기':
                off=-(1-e)*w*1.1;alpha=min(1,u*2)
                if bend=='곧게':bend,flat='물결선',1-e   # a straight line gets a wave that calms down
            elif t=='3D 카메라':alpha=min(1,u*2.5);yaw=(1-e)*1.25;pitch=(e-1)*.5;scale=1+.9*(1-e)
            elif t=='흩어졌다 모이기':alpha=min(1,u*1.6);loose=1-e
            elif t=='글리치':alpha=min(1,u*2);pic=split(pic,round(w*.012*(1.2-u)),rng)
        if t=='타자기':
            # Typing has its own pace: 14 letters a second, but done by the middle of the title.
            shown=min(count,int((i-r['a'])*max(14/fps,2*count/n))+1)
            if shown<count:
                pic=pic.copy()
                for a,b,k,ends in lines:
                    if shown<=k:pic[a:b]=0
                    elif shown-k<len(ends)-1:pic[a:b,round(ends[shown-k]):]=0
        elif t=='글자씩 튀어오르기':pic=each(pic,lines,pad,lambda p,ends,k:hop(p,ends,(tall-2*pad)*.6,i-r['a'],fps,n,k,count))
        elif t=='글자씩 커지기':pic=each(pic,lines,pad,lambda p,ends,k:grow(p,ends,i-r['a'],fps,n,k,count))
        elif t=='손글씨처럼 써지기':
            p=(i-r['a']+1)/max(1,min(n*.5,count*.24*fps))
            if p<1:pic=fade(pic,np.clip((p*1.03-strokes(text,r['font'],r['size'],w))*60,0,1))
        t=r['leave']
        if v<1:
            if t=='서서히':alpha*=v
            elif t=='올라가며 사라지기':alpha*=v;dy-=(1-f)*h*.06
            elif t=='옆으로 나가기':dx+=(1-f)*w
            elif t=='작아지기':alpha*=min(1,v*3);scale*=max(.05,f)
            elif t=='흩어지기':alpha*=min(1,v*1.6);loose=1-f
            elif t=='글리치':alpha*=min(1,v*2);pic=split(pic,round(w*.012*(1.2-v)),rng)
        if r['pulse']=='박자에 커지기':scale*=1+.14*math.exp(-8*beat)
        elif r['pulse']=='박자에 번쩍이기':
            p=.8*math.exp(-9*beat)
            if p>.02:
                white=cv.cvtColor(pic[:,:,3],cv.COLOR_GRAY2BGR);pic=np.dstack([cv.addWeighted(pic[:,:,:3],1-p,white,p,0),pic[:,:,3]])
        elif r['pulse']=='빛 훑기':pic=shine(pic,sec,one)
        elif r['pulse']=='3D로 천천히 돌기':yaw+=.5*math.sin(sec*1.7);pitch+=.16*math.sin(sec*1.2)
        # Drawn in this order: line around the text, curve, grains, tilt in space.
        if r['look']=='선 테두리':pic=lined(pic,r['color'],pad,sec)
        if r['pulse']=='물결치기':pic=ripple(pic,sec,one)
        if bend!='곧게':pic=bent(pic,bend,w,off,flat,one)
        if loose>.01:pic=scatter(pic,loose,r['a'],one)
        if yaw or pitch:pic=tilt(pic,yaw,pitch,one)
        turn=math.sin(i/fps*2.4)*.045 if r['pulse']=='천천히 흔들리기' else 0
        c,s=scale*math.cos(turn),scale*math.sin(turn);m=np.float64([[c,-s,0],[s,c,0]])
        if r['slant']:m=m@np.float64([[1,-.22,0],[0,1,0],[0,0,1]])
        m=np.float64(m[:,:3]);ph,pw=pic.shape[:2]
        m[:,2]=np.float64([r['x']*w/100+dx,r['y']*h/100+dy])-m[:,:2]@np.float64([pw/2,ph/2])
        if alpha>.004:paste(img,pic,m,alpha)
    return img
