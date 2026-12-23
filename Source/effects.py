import cv2 as cv
import numpy as np
import math, car_ai
from functools import lru_cache

NAMES=('물결','RGB 분리','줌 블러','좌우 스윙','회전','빛 번짐','흑백 펄스','네온 컬러','반전 플래시','좌우 반전')
def clean(x):
    if not isinstance(x,dict):x={}
    names=x.get('names',[])
    groups=x.get('car',[])
    return dict(car=[k for k in car_ai.GROUPS if isinstance(groups,list) and k in groups],
                pattern=x.get('pattern') if x.get('pattern') in car_ai.MODES else car_ai.MODES[0],names=[k for k in NAMES if isinstance(names,list) and k in names],
                power=x.get('power') if x.get('power') in (20,40,60,80,100) else 60,
                interval=x.get('interval') if x.get('interval') in (1,2,4) else 1,
                mute=x.get('mute') is True)

@lru_cache(2)
def grid(w,h):
    return np.indices((h,w),dtype=np.float32)

def apply(img,cfg,beat,dt):
    names=cfg['names']
    if not names or dt<0 or beat%cfg['interval']:return img
    if '좌우 반전' in names and (beat//cfg['interval'])%2:img=cv.flip(img,1)
    a=cfg['power']*.01*math.exp(-10*dt)
    if a<.025:return img
    h,w=img.shape[:2];s=min(h,w)
    sign=(-1)**(int(beat)//cfg['interval'])
    border=cv.BORDER_REFLECT_101
    if '회전' in names or '좌우 스윙' in names:
        angle=sign*a*5 if '회전' in names else 0
        shift=sign*a*.055 if '좌우 스윙' in names else 0
        m=cv.getRotationMatrix2D((w/2,h/2),angle,1+abs(shift)*2+abs(angle)*.03)
        m[0,2]+=shift*w
        img=cv.warpAffine(img,m,(w,h),borderMode=border)
    if '물결' in names:
        y,x=grid(w,h)
        img=cv.remap(img,x+(a*s*.025*np.sin(y[:,0:1]*(19/h)-dt*26)*sign).astype('f'),y,cv.INTER_LINEAR,borderMode=border)
    if '줌 블러' in names:
        src=img
        for j in range(1,5):
            z=cv.getRotationMatrix2D((w/2,h/2),0,1+.023*j*a)
            img=cv.addWeighted(img,.8,cv.warpAffine(src,z,(w,h)),.2,0)
    if '빛 번짐' in names:
        small=cv.resize(img,(max(1,w//5),max(1,h//5)))
        glow=cv.GaussianBlur(cv.subtract(small,(120,120,120)),(0,0),max(1,s/180))
        img=cv.addWeighted(img,1,cv.resize(glow,(w,h)),a*1.5,0)
    if '네온 컬러' in names:
        img=cv.transform(img,np.array([[1+.3*a,0,.12*a],[0,1-.27*a,0],[.12*a,0,1+.16*a]],np.float32))
    if '흑백 펄스' in names:
        img=cv.addWeighted(img,1-a,cv.cvtColor(cv.cvtColor(img,cv.COLOR_BGR2GRAY),cv.COLOR_GRAY2BGR),a,0)
    if 'RGB 분리' in names:
        k=max(1,round(s*.018*a))
        pad=cv.copyMakeBorder(img,0,0,k,k,border)
        img=cv.merge([pad[:,:w,0],img[:,:,1],pad[:,2*k:,2]])
    if '반전 플래시' in names:
        img=cv.addWeighted(img,1-a,cv.bitwise_not(img),a,50*a)
    return img
