"""'차 주위 돌기': the car stays in its place and seems to turn a little while the next view of it appears.
With views from the front, side and back in order it looks as if one camera walks around the car. The order is made in relation.circle."""
import math
import cv2 as cv
import numpy as np
import spin,surge   # surge = 세기 100%를 넘긴 값 다루기

NAME='차 주위 돌기'
OUT=.3;INN=.3   # seconds before and after the cut
LEAN=34         # degrees that the picture turns on each side of the cut

def pose(own,other,v,turn,w,h,more=0):
    """Map of a scene at progress v: 0 = as filmed, 1 = at the cut. At v = 1 both cars have the same place and size.
    more = 0~1, 세기가 100%를 넘은 만큼 더 많이 돕니다."""
    ax,ay,a=own;bx,by,b=other;grow=min(1.6,max(.625,math.sqrt(b/a))) if a and b else 1;e=v*v*(3-2*v)
    t=math.radians(LEAN+18*more)*e*turn;c,s=math.cos(t),math.sin(t);k=grow**e*(1+.3*e);tx,ty=(ax+(bx-ax)*e/2)*w,(ay+(by-ay)*e/2)*h;far=2.6*w;to=[]
    for x,y in ((0,0),(w,0),(w,h),(0,h)):
        x-=ax*w;y-=ay*h;z=far/(far+x*s);to.append((tx+x*c*k*z,ty+y*k*z))
    return cv.getPerspectiveTransform(np.float32([(0,0),(w,0),(w,h),(0,h)]),np.float32(to))

def draw(img,own,other,v,power,turn,new=None):
    """turn = 1 when the camera walks from the front to the left side of the car. Leaving, v runs from 0 to 1 and new is the first
    picture of the next scene, which shows through more and more. Arriving, v runs from 1 to 0."""
    h,w=img.shape[:2]
    def lay(p,m):return cv.warpPerspective(p,m,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    more=surge.over(power);leaving=new is not None;out=lay(img,pose(own,other,v,-turn if leaving else turn,w,h,more));mix=max(0,(v-.35)/.65)
    if leaving and mix>0:out=cv.addWeighted(out,1-.85*mix,lay(new,pose(other,own,v,turn,w,h,more)),.85*mix,0)
    # Blur sideways, like a camera that moves fast.
    size=w*.07*v**1.5*power
    for k in range(1,5 if not more else 7):
        if size/2**k>.5:out=cv.addWeighted(out,.5,cv.warpAffine(out,np.float32([[1,0,-turn*size/2**k],[0,1,0]]),(w,h),borderMode=cv.BORDER_REFLECT_101),.5,0)
    return out
