"""Beat aligned shot selection. Indices refer to rows, including duplicate imports."""
from collections import Counter
import random
from music import Path,np,cv

MODES_ORDER=['순차','랜덤','AI 자동']
def estimate(duration,bpm,step,fps,local):
    if not step:return 1
    beats=max(4,round(duration*bpm/240)*4) if local else duration*bpm/60
    return 1+sum(.15*fps<round(i*duration*fps/beats)<(duration-.15)*fps
                 for i in range(step,int(np.ceil(beats)),step))

def inspect_video(path,info,net,check):
    rate,n=info
    cap=cv.VideoCapture(str(path));shots=[]
    try:
        for pos in np.unique(np.linspace(0,n-1,min(12,max(3,round(n/rate))),dtype=int)):
            check();cap.set(1,int(pos));ok,f=cap.read()
            if not ok:continue
            small=cv.resize(f,(128,72),interpolation=cv.INTER_AREA)
            gray=cv.cvtColor(small,cv.COLOR_BGR2GRAY)
            signature=cv.resize(small,(16,12)).astype('f')/255
            sharp=min(1,cv.Laplacian(gray,cv.CV_32F).var()/500)
            quality=.45*sharp+.25*(1-abs(gray.mean()-128)/128)
            if net is not None:
                h,w=f.shape[:2];r=min(h,w)//2
                rgb=cv.resize(f[h//2-r:h//2+r,w//2-r:w//2+r],(224,224))[:,:,::-1]
                inp=(rgb/255-[.485,.456,.406])/[.229,.224,.225]
                net.setInput(np.ascontiguousarray(inp.transpose(2,0,1)[None],dtype='f'))
                v=net.forward().ravel()
                quality+=.30/np.exp(v-v.max()).sum()
            for _ in range(max(0,int(rate*.1)-1)):cap.grab()
            ok,g=cap.read()
            motion=min(1,cv.absdiff(gray,cv.cvtColor(cv.resize(g,(128,72),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)).mean()/40) if ok else 0
            shots.append((int(pos),signature,quality,motion))
    finally:cap.release()
    if not shots:raise ValueError('장면을 읽지 못했습니다. '+Path(path).name)
    return shots

def arrange(o,info,cuts,x,rate,log,check):
    files=o['files'];fps=o['fps'];total=len(cuts)-1
    first,last=o.get('opening'),o.get('closing')
    if total==1 and None not in (first,last) and first!=last:
        raise ValueError('첫 장면과 끝 장면이 다릅니다. 컷 간격을 줄여 주세요.')
    mode=o.get('order','순차');ai=mode=='AI 자동';avoid=o.get('avoid',False)
    pool=list(range(len(files)))
    if o.get('exclusive',True):
        pool=[i for i in pool if i not in (first,last)] or pool
    weight=[float(v) for v in o.get('weights',[1]*len(files))]
    net=None;bank={}
    if ai:
        try:net=cv.dnn.readNetFromONNX('E:/SharedTools/models/mobilenetv2-7.onnx')
        except cv.error:log('AI 모델 없음 · 선명도와 움직임으로 배치')
    if ai or avoid:
        for j,p in enumerate(files):
            check();log(f'장면 분석 {j+1}/{len(files)}')
            if p not in bank:bank[p]=inspect_video(p,info[j],net,check)
    energy=[]
    for a,b in zip(cuts,cuts[1:]):
        t=int(a*rate/fps);energy.append(float(np.mean(x[t:min(t+rate//5,int(b*rate/fps))]**2)))
    peak=max(energy) or 1
    plan=[];used=Counter();visits=Counter();prev=None;prev_sig=None
    rng=random.Random(o.get('seed'))
    for ci in range(total):
        check()
        pin=first if ci==0 else None
        if ci==total-1 and last is not None:pin=last
        choices=[pin] if pin is not None else pool
        target=(energy[ci]/peak)**.5
        scores=[]
        for i in choices:
            path=files[i];candidates=bank.get(path)
            sig=None;center=None;fit=0
            if candidates:
                def score(s):
                    pos,img,q,m=s
                    return q+.9*(1-abs(m-target))-.65*visits[path,pos]
                shot=max(candidates,key=score) if ai else candidates[0]
                if ci==0 and first is not None:shot=candidates[0]
                if ci==total-1 and last is not None:shot=candidates[-1]
                center,sig=shot[:2];fit=score(shot) if ai else 0
            penalty=0
            if avoid:
                if prev==path:penalty+=2
                elif prev_sig is not None and np.abs(sig-prev_sig).mean()<.085:penalty+=1
                if ci==total-2 and last is not None:
                    if path==files[last]:penalty+=2
                    elif np.abs(sig-bank[files[last]][-1][1]).mean()<.085:penalty+=1
            # Weighted fair scheduling; randomize within a weighted round.
            priority=used[i]/weight[i]
            if mode=='랜덤':priority=(used[i]+rng.random())/weight[i]
            elif ai:priority-=.27*fit
            scores.append(((penalty,priority,i),i,center,sig))
        _,i,center,sig=min(scores,key=lambda item:item[0])
        if pin is None:used[i]+=1
        prev=files[i];prev_sig=sig;visits[prev,center]+=1
        plan.append((i,center))
    totals=Counter(i for i,_ in plan);seen=Counter();result=[]
    for ci,(i,center) in enumerate(plan):
        srcfps,n=info[i];span=min(n,max(1,round((cuts[ci+1]-cuts[ci])*srcfps/fps)))
        start=round((n-span)*seen[i]/max(1,totals[i]-1))
        if ai:start=max(0,min(n-span,center-span//2))
        if ci==total-1 and last is not None:start=n-span
        if ci==0 and first is not None:start=0
        result.append(dict(index=i,file=Path(files[i]).name,start=int(start),frames=span))
        seen[i]+=1
    return result
