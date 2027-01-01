"""'회전 매치 컷': the picture turns once around the car and the scene changes in the middle of the turn.
The next car takes the place and size of the one before, so two similar scenes flow into each other."""
import math
import cv2 as cv

NAME='회전 매치 컷'
OUT=.34;INN=.34   # seconds of the turn before and after the cut

def place(car):
    """Middle and size of a car box (x, y, width, height from 0 to 1). Without a car the middle of the picture."""
    return (car[0],car[1],math.sqrt(car[2]*car[3])) if car else (.5,.5,None)

def pose(own,other,v,turn,w,h):
    """How a scene lies at progress v: 0 = as filmed, 1 = at the cut, half a turn on. At v = 1 both scenes lie alike."""
    ax,ay,a=own;bx,by,b=other;grow=min(1.6,max(.625,math.sqrt(b/a))) if a and b else 1
    e=v*v*(3-2*v);scale=grow**e*(1+.22*e)   # a little larger, so that less of the border is seen
    x,y=(ax+bx)/2,(ay+by)/2;tx,ty=ax+((x+.5)/2-ax)*e,ay+((y+.5)/2-ay)*e   # half way between both cars and the middle
    m=cv.getRotationMatrix2D((ax*w,ay*h),turn*180*v**2.2,scale);m[:,2]+=[(tx-ax)*w,(ty-ay)*h];return m,(tx*w,ty*h)

def draw(img,own,other,v,power,turn,new=None):
    """turn = 1 or -1. Leaving, v runs from 0 to 1 and new is the first picture of the next scene, which slowly shows through.
    Arriving, v runs from 1 to 0 and the same turn is finished."""
    h,w=img.shape[:2]
    def lay(p,m):return cv.warpAffine(p,m,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    m,at=pose(own,other,v,turn if new is not None else -turn,w,h);out=lay(img,m)
    mix=max(0,(v-.55)/.45)
    if new is not None and mix>0:
        n,_=pose(other,own,v,turn,w,h);out=cv.addWeighted(out,1-.8*mix,lay(new,n),.8*mix,0)
    # The faster the turn, the longer the blur along it.
    angle=26*v**1.2*power
    for k in range(1,5 if power<=1.6 else 7):   # 세기 100%를 넘으면 사본을 늘려 매끈하게 번집니다
        if angle/2**k>.12:out=cv.addWeighted(out,.5,lay(out,cv.getRotationMatrix2D(at,turn*angle/2**k,1)),.5,0)
    return out
