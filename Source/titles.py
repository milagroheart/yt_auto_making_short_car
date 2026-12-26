"""Animated title text on the timeline.

Title: text, a / b (first and last+1 frame of the video), x / y (centre in %), size (letter height in % of the width),
font, color, look (outline, shadow, glow ...), slant, enter / leave / pulse (animations).
"""
import math,os,re
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import effects

MOST=300
FONTS={'맑은 고딕 굵게':'malgunbd.ttf','맑은 고딕':'malgun.ttf','바탕':'batang.ttc','임팩트 (영문)':'impact.ttf'}
LOOKS=('외곽선','그림자','네온','색 띠','글자만')
ENTER=('없음','서서히','올라오기','옆에서 밀려오기','톡 튀어나오기','쾅 찍기','타자기','글리치')
LEAVE=('없음','서서히','올라가며 사라지기','옆으로 나가기','작아지기','글리치')
PULSE=('없음','박자에 커지기','박자에 번쩍이기','천천히 흔들리기')
# Part of a 9:16 picture that buttons and descriptions of YouTube Shorts and TikTok leave free: left, top, right, bottom.
SAFE=(.11,.14,.89,.75)
WIDEST=.78   # longer text is made smaller to stay inside
IN,OUT=.45,.35   # seconds
CHOICES=dict(font=tuple(FONTS),look=LOOKS,enter=ENTER,leave=LEAVE,pulse=PULSE)
DEFAULT=dict(text='',a=0,b=90,x=50,y=24,size=13,font='맑은 고딕 굵게',color='#FFFFFF',look='외곽선',slant=False,enter='톡 튀어나오기',leave='서서히',pulse='없음')

def clean(rows,total):
    out=[]
    for r in rows if isinstance(rows,list) else []:
        if not isinstance(r,dict) or not isinstance(r.get('text'),str):continue
        d={k:r[k] if type(r.get(k))==type(v) else v for k,v in DEFAULT.items()}
        d['a']=max(0,d['a']);d['b']=min(total,d['b'])
        if d['a']>=d['b']:continue
        d['text']=d['text'][:60]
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
    # Impact has no Korean letters.
    if name=='임팩트 (영문)' and any(ord(c)>0x24f for c in text):name='맑은 고딕 굵게'
    for f in (FONTS[name],'malgunbd.ttf','malgun.ttf'):
        if (folder/f).is_file():return str(folder/f)
    raise ValueError('제목 글꼴을 찾을 수 없습니다.')

@lru_cache(24)
def art(text,font,size,color,look,w):
    """Picture of the text with premultiplied alpha (BGRA), the x where each letter ends, and its padding."""
    file=font_file(font,text);px=max(8,round(w*size/100));f=ImageFont.truetype(file,px)
    wide=f.getlength(text)
    if wide>w*WIDEST:px=max(6,int(px*w*WIDEST/wide));f=ImageFont.truetype(file,px)
    l,t,r,b=f.getbbox(text);pad=max(4,round(px*.45));W,H=int(r-l)+2*pad,int(b-t)+2*pad;at=pad-l,pad-t
    rgb=tuple(int(color[k:k+2],16) for k in (1,3,5));im=Image.new('RGBA',(W,H),(0,0,0,0));draw=ImageDraw.Draw(im)
    def layer(fill,stroke=0,move=0,blur=0):
        q=Image.new('L',(W,H));ImageDraw.Draw(q).text((at[0]+move,at[1]+move),text,font=f,fill=255,stroke_width=stroke)
        if blur:q=q.filter(ImageFilter.GaussianBlur(blur))
        p=Image.new('RGBA',(W,H),fill+(255,));p.putalpha(q);im.alpha_composite(p)
    if look=='외곽선':layer((0,0,0),max(2,round(px*.07)))
    elif look=='그림자':layer((0,0,0),1,max(2,round(px*.06)),px*.05)
    elif look=='네온':
        for k in (.2,.1,.05):layer(rgb,max(1,round(px*.03)),0,px*k)
        rgb=tuple(round(255-(255-v)*.25) for v in rgb)
    elif look=='색 띠':
        k=round(pad*.55);draw.rectangle((pad-k,pad-k,W-pad+k,H-pad+k),fill=rgb+(255,))
        # Black or white letters, whichever reads better on the band.
        rgb=(16,16,16) if .3*rgb[0]+.59*rgb[1]+.11*rgb[2]>120 else (255,255,255)
    layer(rgb)
    x=np.asarray(im).astype(np.float32);x[:,:,:3]*=x[:,:,3:]/255
    return x[:,:,[2,1,0,3]].round().astype(np.uint8),[pad+f.getlength(text[:k])-l for k in range(len(text)+1)],pad

def split(img,k,rng):
    """Glitch: shift colours apart and move a few rows sideways."""
    out=img.copy();k=max(1,k);out[:,k:,2]=img[:,:-k,2];out[:,:-k,0]=img[:,k:,0]
    out[:,:,3]=np.maximum(img[:,:,3],np.maximum(out[:,:,0],out[:,:,2]))
    for _ in range(5):
        y=int(rng.integers(0,len(out)));n=int(rng.integers(2,max(3,len(out)//5)));out[y:y+n]=np.roll(out[y:y+n],int(rng.integers(-4*k,4*k+1)),axis=1)
    return out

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
        pic,ends,pad=art(r['text'],r['font'],r['size'],r['color'],r['look'],w);n=r['b']-r['a']
        # u goes from 0 to 1 while entering, v from 1 to 0 while leaving. Short titles animate faster.
        k=max(1,min(IN*fps,n/3));q=max(1,min(OUT*fps,n/3));u=min(1,(i-r['a']+1)/k);v=min(1,(r['b']-i)/q)
        e=1-(1-u)**3;f=1-(1-v)**3;alpha=1;scale=1;dx=dy=0;rng=np.random.default_rng([i,r['a']])
        t=r['enter']
        if u<1:
            if t=='서서히':alpha=u
            elif t=='올라오기':alpha=u;dy+=(1-e)*h*.06
            elif t=='옆에서 밀려오기':dx-=(1-e)*w
            elif t=='톡 튀어나오기':alpha=min(1,u*3);scale=max(.05,1+2.7*(u-1)**3+1.7*(u-1)**2)
            elif t=='쾅 찍기':alpha=min(1,u*2.5);scale=1+2.2*(1-u)**2
            elif t=='글리치':alpha=min(1,u*2);pic=split(pic,round(w*.012*(1.2-u)),rng)
        if t=='타자기':
            # Typing has its own pace: 14 letters a second, but done by the middle of the title.
            shown=min(len(r['text']),int((i-r['a'])*max(14/fps,2*len(r['text'])/n))+1)
            if shown<len(r['text']):pic=pic.copy();pic[:,round(ends[shown]):]=0
        t=r['leave']
        if v<1:
            if t=='서서히':alpha*=v
            elif t=='올라가며 사라지기':alpha*=v;dy-=(1-f)*h*.06
            elif t=='옆으로 나가기':dx+=(1-f)*w
            elif t=='작아지기':alpha*=min(1,v*3);scale*=max(.05,f)
            elif t=='글리치':alpha*=min(1,v*2);pic=split(pic,round(w*.012*(1.2-v)),rng)
        if r['pulse']=='박자에 커지기':scale*=1+.14*math.exp(-8*beat)
        elif r['pulse']=='박자에 번쩍이기':
            p=.8*math.exp(-9*beat)
            if p>.02:
                white=cv.cvtColor(pic[:,:,3],cv.COLOR_GRAY2BGR);pic=np.dstack([cv.addWeighted(pic[:,:,:3],1-p,white,p,0),pic[:,:,3]])
        turn=math.sin(i/fps*2.4)*.045 if r['pulse']=='천천히 흔들리기' else 0
        c,s=scale*math.cos(turn),scale*math.sin(turn);m=np.float64([[c,-s,0],[s,c,0]])
        if r['slant']:m=m@np.float64([[1,-.22,0],[0,1,0],[0,0,1]])
        m=np.float64(m[:,:3]);ph,pw=pic.shape[:2]
        m[:,2]=np.float64([r['x']*w/100+dx,r['y']*h/100+dy])-m[:,:2]@np.float64([pw/2,ph/2])
        if alpha>.004:paste(img,pic,m,alpha)
    return img
