"""'좌우 회전 전환' and '위아래 회전 전환': two scenes are sides of a block that turns by a quarter in space, sideways or up and down.
Similar scenes that follow each other all turn the same way, so they look like one block that keeps turning."""
import math
import cv2 as cv
import numpy as np
import surge   # 세기 100%를 넘긴 값 다루기

SIDE,UP='좌우 회전 전환','위아래 회전 전환'
NAMES=(SIDE,UP)
OUT=.36;INN=.36   # seconds of the turn before and after the cut
EYE=3.4           # distance of the viewer, in half block widths

def chosen(cfg):return next((k for k in NAMES if k in cfg['names']),None)

def way(configs,ci):
    """1 or -1: direction of the turn after clip ci. It stays within a row of turning clips and changes with the next row."""
    name=chosen(configs[ci]);rows=0;before=None
    if not name:return 0
    for c in configs[:ci+1]:
        now=chosen(c)
        if now==name and before!=name:rows+=1
        before=now
    return 1 if rows%2 else -1

def side(pic,out,turn,upright,zoom,shade):
    """Draw one side of the block, turned by this angle from the front, over out."""
    h,w=pic.shape[:2];d=(h if upright else w)/2;c,s=math.cos(turn),math.sin(turn);to=[]
    for x,y in ((-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)):
        u=y if upright else x;z=c*d-s*u-d;k=zoom*EYE*d/(EYE*d-z);u=c*u+s*d
        to.append((w/2+(x if upright else u)*k,h/2+(u if upright else y)*k))
    to=np.float32(to);a,b=to[1]-to[0],to[3]-to[0]
    if a[0]*b[1]-a[1]*b[0]<=1:return out   # seen from behind
    light=1-shade*abs(s)
    return cv.warpPerspective(cv.convertScaleAbs(pic,alpha=light),cv.getPerspectiveTransform(np.float32([(0,0),(w,0),(w,h),(0,h)]),to),(w,h),dst=out,flags=cv.INTER_LINEAR,borderMode=cv.BORDER_TRANSPARENT)

def back(old,new,p):
    """Soft dark picture of both scenes behind the block."""
    h,w=old.shape[:2];s=cv.addWeighted(*(q for a,v in ((old,1-p),(new,p)) for q in (cv.resize(a,(max(2,w//16),max(2,h//16)),interpolation=cv.INTER_AREA),v)),0)
    return cv.convertScaleAbs(cv.resize(cv.GaussianBlur(s,(0,0),2.5),(w,h),interpolation=cv.INTER_LINEAR),alpha=.4)

def draw(old,new,p,step,name,way,power):
    """p = progress from 0 to 1 with the cut in the middle, step = progress of one frame, for the motion blur."""
    behind=back(old,new,p);out=None;more=surge.over(power);count=7+round(8*more)   # enough pictures that the blur shows no steps
    for n in range(count):
        q=min(1,max(0,p+step*((n+.5)/count-.5)*.7*power));q=q*q*(3-2*q);t=q*math.pi/2;zoom=1+(.1+.3*more)*math.sin(2*t);img=behind.copy()
        for pic,turn in ((old,-t*way),(new,(math.pi/2-t)*way)):img=side(pic,img,turn,name==UP,zoom,.25+.4*min(power,1.7))
        out=img.astype(np.uint16) if out is None else cv.add(out,img,dtype=cv.CV_16U)
    return cv.convertScaleAbs(out,alpha=1/count)
