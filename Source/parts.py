import cv2 as cv, numpy as np, math
import effects   # 조명 세기도 effects.boost로 최대를 키웁니다

def clean(z):
    if not isinstance(z,list):return []
    result=[]
    for a in z:
        try:
            points=np.array(a['pts'],np.float32)
            if points.ndim!=2 or points.shape[1]!=2 or not 3<=len(points)<=160 or not np.isfinite(points).all():continue
            result.append(dict(pts=points.clip(0,1).tolist(),track=bool(a.get('track',True)),edge=bool(a.get('edge')),alt=bool(a.get('alt')),kind=a.get('kind') if a.get('kind') in ('부분 반전','배경 반전') else '백색 발광',seq=bool(a.get('seq'))))
        except (KeyError,TypeError,ValueError):pass
    return result

def follow(prev,cur,poly):
    mask=np.zeros_like(prev)
    cv.fillPoly(mask,[np.rint(poly).astype('i')],255)
    mask=cv.dilate(mask,np.ones((11,11),'uint8'))
    pts=cv.goodFeaturesToTrack(prev,60,.012,4,mask=mask)
    if pts is None or len(pts)<4:return None
    dest,ok,err=cv.calcOpticalFlowPyrLK(prev,cur,pts,None,winSize=(19,19),maxLevel=3)
    use=(ok.ravel()>0)&(err.ravel()<32)
    if use.sum()<4:return None
    m,inliers=cv.estimateAffinePartial2D(pts[use],dest[use],ransacReprojThreshold=2.8)
    if m is None or inliers.sum()<max(4,use.sum()*.45) or not .82<np.linalg.norm(m[0,:2])<1.2:return None
    return cv.transform(poly[None],m)[0]

class Track:
    def __init__(self,path,zones,end,check,cfg=None):
        from car_ai import Auto
        self.auto=Auto(path,cfg) if cfg and cfg.get('car') else None
        self.z=clean(zones);self.step=1;self.lost=False
        self.paths=[[np.array(z['pts'],np.float32) for z in self.z]]
        if not any(z['track'] for z in self.z):return
        cap=cv.VideoCapture(str(path))
        try:
            self.step=max(1,round(cap.get(5)/15))
            prev=None
            for k in range(end+1):
                check()
                if not cap.grab():break
                if k%self.step:continue
                ok,f=cap.retrieve()
                if not ok:break
                h,w=f.shape[:2];size=(max(2,int(w*540/max(w,h))),max(2,int(h*540/max(w,h))))
                gray=cv.cvtColor(cv.resize(f,size),cv.COLOR_BGR2GRAY)
                scale=np.array(size,'f')
                if prev is not None:
                    row=[]
                    for z,a in zip(self.z,self.paths[-1]):
                        if not z['track'] or a is None:row.append(a);continue
                        b=follow(prev,gray,a*scale)
                        if b is None:self.lost=True
                        row.append(None if b is None else b/scale)
                    self.paths.append(row)
                    if all(a is None or not z['track'] for a,z in zip(row,self.z)):break
                prev=gray
        finally:cap.release()

    def light(self,img,k,cfg,beat,dt,period=.4):
        if self.auto:
            zones=self.auto.update(img,k)
            if zones:
                auto=Track(None,[dict(z,track=False) for z in zones],0,None)
                img=auto.light(img,0,cfg,beat,dt,period)
        # An interval of 0 keeps the lights on. Taking turns still follows the beat.
        always=not cfg['interval']
        if not self.z or not always and (dt<0 or beat%cfg['interval']):return img
        j=min(k//self.step,len(self.paths)-1);t=(k%self.step)/self.step

        h,w=img.shape[:2]
        cycle=beat//(cfg['interval'] or 1)
        seq=any(z['seq'] for z in self.z)
        # Advance once every half beat, including the second pulse in the interval.
        slot=cycle*2+int(dt>=period*.5)
        if seq and dt>=period*.5:dt-=period*.5
        if always:dt=0
        if dt>.34:return img
        power=effects.boost(cfg.get('light') or cfg['power'])*.01*math.exp(-max(0,dt-.028)*15)
        alternate=any(z['alt'] for z in self.z) and any(not z['alt'] for z in self.z)
        for n,(z,a,b) in enumerate(zip(self.z,self.paths[j],self.paths[min(j+1,len(self.paths)-1)])):
            if a is None:continue
            if seq:
                if slot%len(self.z)!=n:continue
            elif alternate and z['alt']!=bool(cycle%2):continue
            mask=np.zeros((h,w),'uint8')
            pts=np.rint((a if b is None else a*(1-t)+b*t)*[w,h]).astype('i')
            if z['edge'] and z['kind']!='배경 반전':cv.polylines(mask,[pts],True,255,max(2,round(min(w,h)*.008)),cv.LINE_AA)
            else:cv.fillPoly(mask,[pts],255,cv.LINE_AA)
            if not cv.countNonZero(mask):continue
            if z['kind']=='배경 반전':mask=cv.bitwise_not(mask)
            small=cv.resize(mask,(max(1,w//5),max(1,h//5)),interpolation=cv.INTER_AREA)
            halo=cv.resize(cv.GaussianBlur(small,(0,0),max(1,min(w,h)/280)),(w,h))
            if z['kind']!='백색 발광':
                inv=cv.addWeighted(cv.bitwise_not(img),1.18,img,0,38)
                mix=min(1,power);blended=cv.addWeighted(img,1-mix,inv,mix,0)
                img=cv.copyTo(blended,mask,img.copy())
                glow=cv.addWeighted(mask,.08,halo,.22,0)
            else:glow=cv.addWeighted(mask,.92,halo,.32,0)
            img=cv.addWeighted(img,1,cv.cvtColor(glow,cv.COLOR_GRAY2BGR),power,0)
        return img
