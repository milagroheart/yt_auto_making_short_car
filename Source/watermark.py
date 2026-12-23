"""Render an RGBA overlay once per export, then composite only its footprint."""
from pathlib import Path
import math,os,re
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps

MOTIONS=['고정','좌우 이동','상하 이동','원형 이동','부드러운 점멸']
FONTS={'맑은 고딕':'malgun.ttf','맑은 고딕 굵게':'malgunbd.ttf','바탕':'batang.ttc'}
DEFAULT=dict(enabled=False,kind='문자',text='©2026 ackk_edits COPYRIGHT RESERVED',image='',font='맑은 고딕',
             color='#FFFFFF',shadow=True,outline=False,size=52,opacity=40,x=50,y=86,motion='고정',radius=4,cycles=2)
def normalize(data):
    d=DEFAULT.copy()
    if not isinstance(data,dict):return d
    for k,v in data.items():
        if k in d and type(v)==type(d[k]):d[k]=v
    for k,valid in [('motion',MOTIONS),('font',FONTS),('kind',['문자','이미지'])]:
        if d[k] not in valid:d[k]=DEFAULT[k]
    for k,lo,hi in [('x',0,100),('y',0,100),('size',3,98),('opacity',1,100),('radius',0,20),('cycles',1,10)]:
        d[k]=min(hi,max(lo,d[k]))
    if not re.fullmatch('#[0-9A-Fa-f]{6}',d['color']):d['color']=DEFAULT['color']
    d['text']=d['text'][:120]
    return d

def artwork(d,w,h):
    if d['kind']=='이미지':
        try:
            with Image.open(d['image']) as source:
                if source.width*source.height>32000000:raise ValueError()
                im=ImageOps.exif_transpose(source).convert('RGBA')
        except Exception:raise ValueError('로고 파일을 확인하세요. 최대 3,200만 화소까지 지원합니다.') from None
    else:
        text=d['text'].strip()
        if not text:raise ValueError('워터마크 문구를 입력하세요.')
        font=ImageFont.truetype(str(Path(os.environ['SystemRoot'])/'Fonts'/FONTS[d['font']]),100)
        x,y,r,b=font.getbbox(text)
        im=Image.new('RGBA',(r-x+32,b-y+32))
        draw=ImageDraw.Draw(im);stroke=4 if d['outline'] else 0
        if d['shadow']:draw.text((20-x,22-y),text,font=font,fill='#000000AB',stroke_width=stroke)
        draw.text((16-x,16-y),text,font=font,fill=d['color'],stroke_width=stroke,stroke_fill='#000000')
    box=im.getbbox()
    if not box:raise ValueError('표시할 문자 또는 불투명한 이미지 부분이 없습니다.')
    im=im.crop(box)
    scale=min(w*d['size']/100/im.width,h*.94/im.height, .28*h/im.height if d['kind']=='문자' else h/im.height)
    return im.resize((max(1,round(im.width*scale)),max(1,round(im.height*scale))),Image.Resampling.LANCZOS)

class Mark:
    def __init__(self,settings,w,h):
        self.d=normalize(settings);self.w=w;self.h=h
        pic=artwork(self.d,w,h);self.width,self.height=pic.size
        pixels=np.asarray(pic)
        self.alpha=pixels[:,:,3:4].astype('f')*(self.d['opacity']/25500)
        self.rgb=pixels[:,:,2::-1].astype('f')
    def position(self,t):
        d=self.d;phase=2*math.pi*t*d['cycles'];mode=d['motion'];power=1.
        dx=dy=0.
        if mode in ('좌우 이동','원형 이동'):dx=math.sin(phase)
        if mode=='상하 이동':dy=math.sin(phase)
        if mode=='원형 이동':dy=-math.cos(phase)
        if mode=='부드러운 점멸':power=.68+.32*math.cos(phase)
        radius=d['radius']*min(self.w,self.h)/100
        def axis(k,delta,limit):
            return max(0,min(limit,round(limit*d[k]/100+delta*radius)))
        return axis('x',dx,self.w-self.width),axis('y',dy,self.h-self.height),power
    def apply(self,frame,t):
        x,y,p=self.position(t)
        roi=frame[y:y+self.height,x:x+self.width]
        roi[:]=np.clip(roi+(self.rgb-roi)*(self.alpha*p)+.5,0,255).astype('uint8')
        return frame
