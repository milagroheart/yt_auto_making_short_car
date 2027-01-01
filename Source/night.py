"""'밤 분위기': 낮에 찍은 장면을 밤처럼 바꿉니다. 인터넷이나 AI 모델 없이 색과 밝기만으로 계산합니다.
하늘은 짙은 남색으로 바꾸고, 땅과 차는 어둡고 푸르게 하되 빨강·주황(차 색, 후미등)과 반짝이는 빛은 남깁니다.
이미 어두운 장면은 거의 그대로 둡니다."""
import cv2 as cv
import numpy as np
from functools import lru_cache
import surge   # 세기 100%를 넘긴 값 다루기

NAME='밤 분위기'
FULL=.6   # 이 세기(기본값 60)에서 완전한 밤이 되고, 더 올리면 더 어두워집니다

def soft(x,a,b):
    """a에서 0, b에서 1이 되는 부드러운 값."""
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)

def survey(img):
    """작게 줄인 그림에서 하늘의 위치(0~1)와, 얼마나 낮 장면인지(0~1)를 찾습니다."""
    h,w=img.shape[:2];r=200/min(h,w);s=cv.GaussianBlur(cv.resize(img,(max(8,round(w*r)),max(8,round(h*r))),interpolation=cv.INTER_AREA),(0,0),1)
    b,g,red=(s[:,:,k].astype(np.float32) for k in range(3));top=s.max(2).astype(np.float32);low=s.min(2).astype(np.float32);gray=cv.cvtColor(s,cv.COLOR_BGR2GRAY).astype(np.float32)
    rough=cv.blur(np.abs(gray-cv.GaussianBlur(gray,(0,0),3)),(7,7))   # 풀과 나무는 거칠고 하늘은 매끈합니다
    blue=(b>red+12)&(b>=g-4)&(top>95);white=(top>175)&(top-low<45)
    spot=((blue|white)&(rough<9)).astype(np.uint8);n,label,stats,_=cv.connectedComponentsWithStats(spot,connectivity=4);sky=np.zeros(spot.shape,np.float32)
    for k in range(1,n):
        part=label==k;area=stats[k,cv.CC_STAT_AREA]/spot.size;wide=np.count_nonzero(part[:3].any(0))/spot.shape[1]
        # 위쪽 가장자리에 닿은 넓은 부분이 하늘입니다. 유리창 너머처럼 떨어져 있으면 완전히 하얗게 날아간 곳만 하늘로 봅니다
        # 넓이와 밝기에 따라 서서히 바뀌게 해서, 하늘이 화면에 들어올 때 깜빡이지 않습니다
        sky[part]=soft(area,.004,.03)*max(soft(wide,.03,.2),soft(float(np.median(low[part])),236,248))
    day=max(float(soft(gray.mean(),38,92)),float(soft(sky.mean(),.03,.15)))
    level=cv.GaussianBlur(top*sky,(0,0),9)/(cv.GaussianBlur(sky,(0,0),9)+1e-4)   # 하늘 가까이의 하늘 밝기
    near=cv.GaussianBlur(cv.dilate(sky,np.ones((13,13))),(0,0),2)   # 넉넉히 넓혀야 경계에 흰 띠가 남지 않습니다
    return near,level,day

@lru_cache(1)
def curves():
    """낮의 밝기를 밤의 밝기로. 앞은 보통 부분, 뒤는 빨강·주황 부분입니다. 아주 밝은 빛은 남습니다."""
    x=np.linspace(0,1,256);base=.62*x**1.15+.3*x**7
    def lut(*gain):return np.stack([np.clip(base*k,0,1)*255 for k in gain],1).round().astype(np.uint8)[:,None]
    warm=.78*x**1.25+.14*x**6
    return lut(1.25,.86,.64),np.stack([warm*.75*255,warm*.8*255,warm*255],1).clip(0,255).round().astype(np.uint8)[:,None]

@lru_cache(1)
def edges():
    """둘레 하늘과 견준 밝기(128이 같음)를 하늘 비율과 구름 밝기로 바꾸는 표."""
    x=np.arange(256)/128;return (np.clip((x-.5)/.28,0,1)*255).astype(np.uint8),((.25+.75*np.clip(x,.5,1.5))*160).clip(0,255).astype(np.uint8)

@lru_cache(4)
def scene(w,h):
    """밤하늘 색(위는 거의 검은 남색, 아래로 갈수록 조금 밝게)과 가장자리를 어둡게 하는 그림."""
    y=np.linspace(0,1,h)[:,None,None];sky=np.array([30,15,9])*(1-y)+np.array([118,72,46])*y
    gx,gy=np.meshgrid(np.linspace(-1,1,w),np.linspace(-1,1,h));edge=1-.42*soft(gx**2*.6+(gy-.12)**2*.8,.12,1.25)
    return np.broadcast_to(sky,(h,w,3)).round().astype(np.uint8),cv.merge([(edge*255).astype(np.uint8)]*3)

def tone(img):
    """하늘 말고 땅과 차의 밤 색. 오려 낸 차 그림에도 씁니다."""
    h,w=img.shape[:2]
    # 하늘 말고는 색을 조금 빼고 어둡게. 밤에는 풀의 노란색이 거의 보이지 않습니다
    cool,warm=curves();gray=cv.cvtColor(cv.cvtColor(img,cv.COLOR_BGR2GRAY),cv.COLOR_GRAY2BGR)
    out=cv.LUT(cv.addWeighted(img,.45,gray,.55,0),cool)
    red=cv.subtract(img[:,:,2],img[:,:,1]);keep=cv.convertScaleAbs(cv.subtract(red,48),alpha=3.4)
    # 풀잎처럼 흩어진 작은 붉은 점은 빼고, 차나 후미등처럼 모여 있는 곳만 남깁니다
    size=max(8,w//6),max(8,h//6);solid=cv.GaussianBlur(cv.resize(keep,size,interpolation=cv.INTER_AREA),(0,0),max(1,min(size)/50));solid=cv.convertScaleAbs(cv.subtract(solid,70),alpha=2.4)
    keep=cv.min(cv.GaussianBlur(keep,(0,0),max(.6,min(h,w)/700)),cv.resize(solid,(w,h),interpolation=cv.INTER_LINEAR))
    keep=cv.merge([keep]*3);return cv.add(cv.multiply(out,cv.bitwise_not(keep),scale=1/255),cv.multiply(cv.LUT(img,warm),keep,scale=1/255))

def apply(img,p):
    """img를 밤으로 바꿉니다. p = 세기 0~4.8."""
    more=surge.over(p);p=min(p,surge.FULL)   # 100%를 넘으면 more만큼 더 캄캄해집니다
    h,w=img.shape[:2];near,level,day=survey(img);mix=min(1,p/FULL)*(.2+.8*day)
    back,edge=scene(w,h);out=cv.multiply(tone(img),edge,scale=1/255)
    if p>FULL:out=cv.convertScaleAbs(out,alpha=1-.4*(p-FULL)-.3*more)
    if near.max()>.02:
        # 가장자리(나뭇잎, 차 지붕)는 원래 크기의 밝기로 나누어 또렷하게 합니다. 빠르도록 모두 0~255 정수로 계산합니다
        big=lambda m,k:cv.resize((m*k).clip(0,255).astype(np.uint8),(w,h),interpolation=cv.INTER_LINEAR)
        top=cv.max(cv.max(img[:,:,0],img[:,:,1]),img[:,:,2]);ratio=cv.divide(top,cv.max(big(level,1),1),scale=128)   # 128 = 둘레의 하늘과 같은 밝기
        a=cv.multiply(cv.LUT(ratio,edges()[0]),big(near,255),scale=1/255);a=cv.merge([a]*3)
        dark=cv.multiply(back,cv.merge([cv.LUT(ratio,edges()[1])]*3),scale=(1-.3*max(0,p-FULL)-.35*more)/160)   # 구름의 밝고 어두운 무늬는 남깁니다
        out=cv.add(cv.multiply(out,cv.bitwise_not(a),scale=1/255),cv.multiply(dark,a,scale=1/255))
    return cv.addWeighted(img,1-mix,out,mix,0)
