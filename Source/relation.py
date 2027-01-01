"""How two scenes belong together. Used by 'AI 자동 완성' to put similar scenes side by side and to choose effects that fit.

Every moment of a video is described by numbers: place, size and outline of the car, movement of the picture, light and colour.
It runs on this PC and costs nothing. The numbers are kept, so every moment is measured only once.
"""
import json,math,os,threading
import cv2 as cv
import numpy as np
import aefx,car_ai,carzoom,cube,drive,frames,negative,orbit,scenes,spin,timeline,warps
from tracks import BASE

FILE=BASE/'.cache'/'relations.json';KEEP=6000   # moments remembered
GRID=12     # the outline of the car is kept as a grid of this many cells each way
ALIKE=.74   # likeness from which two scenes can be joined by a turning match cut
_known=None;_lock=threading.RLock()

def store():
    """Saved moments. A damaged file only means that they are measured again."""
    global _known
    with _lock:
        if _known is None:
            try:_known={k:v for k,v in json.loads(FILE.read_text('utf-8')).items() if isinstance(v,dict) and ({'angle','sure'}<=v.keys() or {'car','shape','flow','light','rich','glow','color','layout'}<=v.keys())}
            except (OSError,ValueError,AttributeError):_known={}
        return _known

def save():
    with _lock:
        d=store()
        while len(d)>KEEP:d.pop(next(iter(d)))
        try:
            FILE.parent.mkdir(parents=True,exist_ok=True);part=FILE.with_suffix('.part');part.write_text(json.dumps(d,ensure_ascii=False),'utf-8');os.replace(part,FILE)
        except OSError:pass   # only costs a new measurement next time

def movement(a,b,secs):
    """Movement between two pictures in picture widths per second: sideways, down, and towards the viewer."""
    f=cv.calcOpticalFlowFarneback(a,b,None,.5,3,21,3,5,1.1,0);h,w=a.shape;y,x=np.mgrid[0:h,0:w].astype(np.float32);x-=w/2;y-=h/2
    u,v=(float(np.median(f[:,:,k])) for k in (0,1));grow=float(((f[:,:,0]-u)*x+(f[:,:,1]-v)*y).sum()/(x*x+y*y).sum())
    return [round(q/secs,3) for q in (u/w,v/w,grow)]

def measure(f,g,secs,model):
    """Describe picture f. g is the picture secs later (or earlier when negative), both already fitted to the frame."""
    h,w=f.shape[:2];mask=carzoom.find(f,model) if model else None;car=shape=None
    if mask is not None:
        x,y,bw,bh=cv.boundingRect(mask);H,W=mask.shape;car=[round(q,3) for q in ((x+bw/2)/W,(y+bh/2)/H,bw/W,bh/H)]
        shape=''.join('1' if q>.5 else '0' for q in cv.resize(mask[y:y+bh,x:x+bw].astype(np.float32),(GRID,GRID),interpolation=cv.INTER_AREA).ravel())
    small=cv.resize(f,(90,round(90*h/w)),interpolation=cv.INTER_AREA);lab=cv.cvtColor(small.astype(np.float32)/255,cv.COLOR_BGR2LAB);gray=lab[:,:,0]/100
    on=cv.resize(mask,small.shape[1::-1],interpolation=cv.INTER_NEAREST)>0 if mask is not None else np.ones(gray.shape,bool)
    a,b=(cv.cvtColor(cv.resize(q,(120,round(120*h/w)),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY) for q in (f,g))
    return dict(car=car,shape=shape,flow=movement(a,b,secs) if secs else [0,0,0],light=round(float(gray.mean()),3),rich=round(float(np.hypot(lab[:,:,1],lab[:,:,2]).mean()/60),3),
        glow=round(float((gray>.82).mean()),3),color=[round(float(q),1) for q in lab[on if on.any() else np.ones_like(on)].mean(0)],
        layout=[round(float(q),2) for q in cv.resize(gray,(6,8),interpolation=cv.INTER_AREA).ravel()])

def moment(path,k,info,shape,mode,check=lambda:None,video=None):
    """Description of source frame k as it looks in the finished picture. shape = (width, height) and mode = how videos fill it. video = 이미 열어 둔 frames.Reader."""
    from engine import fit
    rate,count=info;k=int(max(0,min(count-1,k)));w=360;h=round(360*shape[1]/shape[0]);key=f'{scenes.key(path)}|{k}|{h}|{mode}'
    with _lock:
        if key in store():return store()[key]
    check();model=carzoom.session(check);step=max(1,round(rate*.08));first=k if k+step<count else max(0,k-step);own=None if video else frames.Reader(path);video=video or own;pics=[]
    try:
        p=video.get(first)
        if p is not None:
            pics.append(p);p=video.get(first+step)
            if p is not None:pics.append(p)
    finally:
        if own:own.cap.release()
    if not pics:raise ValueError('프레임을 읽을 수 없습니다. '+os.path.basename(str(path)))
    pics=[fit(p,w,h,mode) for p in pics];secs=step/rate if len(pics)>1 else 0
    out=measure(pics[0],pics[-1],secs,model) if first==k else measure(pics[-1],pics[0],-secs,model)
    # Without the car model the result is only good for now. The model may arrive later.
    if model:
        with _lock:store()[key]=out
    return out

# ---- from which side the car is seen
FRONT,BACK=((8,),(16,),(10,),(12,13,15)),((0,),(2,),(4,5,7),(20,))   # class numbers of the part model, one vote for each group

def labels(f):
    """All parts in a picture as (class number, how sure, x, y, width, height), places from 0 to 1. Used to tell the front of a car from its back."""
    h,w=f.shape[:2];r=640/max(w,h);a,b=round(w*r),round(h*r);x,y=(640-a)//2,(640-b)//2;img=np.full((640,640,3),114,'uint8');img[y:y+b,x:x+a]=cv.resize(f,(a,b))
    rows=car_ai.session().run(None,{'images':cv.dnn.blobFromImage(img,1/255,swapRB=True)})[0][0].T;ids=rows[:,4:27].argmax(axis=1);conf=rows[:,4:27].max(axis=1);out=[]
    for c in range(23):
        ix=np.where((ids==c)&(conf>.25))[0]
        if not len(ix):continue
        boxes=rows[ix,:4].copy();boxes[:,:2]-=boxes[:,2:]/2
        for j in cv.dnn.NMSBoxes(boxes.tolist(),conf[ix].tolist(),.25,.45):u,v,p,q=boxes[j];out.append((c,float(conf[ix[j]]),float(u-x)/a,float(v-y)/b,float(p)/a,float(q)/b))
    return out

def angle(parts,car):
    """Angle from which the car is seen: 0 = front, 90 = its left side, 180 = back, 270 = its right side. And how sure this is, 0 to 1.
    car = box around the whole car in the same picture. The part of it that is not front or back must be the side."""
    votes=[sum(max((c for k,c,*_ in parts if k in g),default=0) for g in q) for q in (FRONT,BACK)];front=votes[0]>=votes[1];sure=abs(votes[0]-votes[1])/2
    # The bumper shows how much of the picture the front or back takes. The hood or the back lights help when it is missed.
    ends=max(((c,x,w) for k,c,x,y,w,h in parts if k==(8 if front else 0)),default=None) or max(((c,x,w) for k,c,x,y,w,h in parts if k==(16 if front else 20)),default=None)
    # Straight from the side only a narrow end of the car is left. Doors or wheels beside it make up for that.
    if ends and ends[0]>=.3 and max((c for k,c,*_ in parts if k in (1,3,6,9,11,14,22)),default=0)>=.5:sure=max(sure,.35)
    if not ends or sure<.2:return None,0.
    _,x,w=ends;a,b=max(0,x-car[0]),max(0,car[0]+car[2]-x-w);q=min(1,w/car[2]);t=math.degrees(math.atan2(1.9*(1-q),max(.02,4.5*q-.9)));right=b>a
    # A front that lies left of the side belongs to the left side of the car, a back that lies left of the side to the right side.
    return round(((t if right else -t) if front else (180+t if right else 180-t))%360,1),round(min(1.,sure),2)

def view(path,k,info,check=lambda:None):
    """dict(angle, sure) of the car in source frame k. angle is None when it cannot be told."""
    k=int(max(0,min(info[1]-1,k)));key=f'{scenes.key(path)}|{k}|view'
    with _lock:
        if key in store():return store()[key]
    check();none=dict(angle=None,sure=0.)
    try:model=carzoom.session(check);car_ai.session()
    except (ValueError,ImportError,OSError):return none
    cap=cv.VideoCapture(str(path));cap.set(cv.CAP_PROP_POS_FRAMES,k);ok,f=cap.read();cap.release();mask=carzoom.find(f,model) if ok and model else None
    if not model:return none
    out=none
    if mask is not None:
        # Look only at the car, so that parts of a small car are found too.
        H,W=mask.shape;x,y,w,h=cv.boundingRect(mask);h0,w0=f.shape[:2];m=.12*max(w,h);a,b,c,d=(int(q) for q in (max(0,x-m)*w0/W,max(0,y-m)*h0/H,min(W,x+w+m)*w0/W,min(H,y+h+m)*h0/H))
        n,s=angle(labels(f[b:d,a:c]),((x*w0/W-a)/(c-a),(y*h0/H-b)/(d-b),w*w0/W/(c-a),h*h0/H/(d-b)));out=dict(angle=n,sure=s)
    with _lock:store()[key]=out
    return out

def direction(a,b):
    """1 when the camera goes on from front to left side to back, -1 the other way round."""
    if a['angle'] is None or b['angle'] is None:return 1
    return 1 if (b['angle']-a['angle'])%360<=180 else -1

def size(m):return math.sqrt(m['car'][2]*m['car'][3]) if m['car'] else 0.

def speed(m):return math.hypot(*m['flow'][:2])

def bell(v,width):return math.exp(-(v/width)**2)

def compare(a,b):
    """Relation of two moments, each 0 to 1: place, size, shape, move, color, light, and like = all together."""
    va,vb=a['flow'],b['flow'];big=math.dist(va,(0,0,0))+math.dist(vb,(0,0,0));move=1-math.dist(va,vb)/(big+.05)
    color=bell(math.dist(a['color'],b['color']),32);light=bell(a['light']-b['light'],.22);p,q=(np.float32(m['layout']) for m in (a,b));lay=max(0.,float(((p-p.mean())*(q-q.mean())).mean()/(p.std()*q.std()+1e-3)))   # do light and dark parts lie alike
    out=dict(place=0.,size=0.,shape=0.,move=max(0.,move),color=color,light=light)
    if a['car'] and b['car']:
        x,y=a['car'],b['car'];s,t=(np.frombuffer(m['shape'].encode(),np.uint8)==49 for m in (a,b));same=(s&t).sum()/max(1,(s|t).sum())
        # Outlines of any two cars overlap a lot, so only the upper part of the range counts.
        out.update(place=bell(math.dist(x[:2],y[:2]),.28),size=bell(math.log(size(a)/size(b)),.5),shape=float(np.clip((same-.55)/.35,0,1))*bell(math.log(x[2]/x[3]*y[3]/y[2]),.5))
        out['like']=.15*out['place']+.17*out['size']+.22*out['shape']+.2*lay+.08*out['move']+.1*color+.08*light
    elif not a['car'] and not b['car']:
        out['like']=.85*(.45*lay+.2*out['move']+.22*color+.13*light)
    else:out['like']=.3*(.4*out['move']+.35*color+.25*light)
    return out

def places(info):
    """Frames that stand for a whole video when a partner is looked for."""
    rate,count=info;n=min(count,int(np.clip(round(count/rate/.8),3,6)));return [int((k+.5)*count/n) for k in range(n)]

def warm(spots,info,shape,mode,check=lambda:None,log=lambda n:None):
    """필요한 순간들을 영상마다 앞에서부터 한 번에, 여러 영상을 동시에 재어 저장해 둡니다. spots = {영상: 프레임 번호들}.
    뒤이어 moment를 부르면 저장한 값을 바로 씁니다. 읽지 못한 순간은 그때 원래 방식으로 처리됩니다."""
    if carzoom.session(check) is None:return   # 모델이 없으면 결과를 저장하지 않으므로 미리 잴 수 없습니다
    def work(row):
        path,ks=row
        with frames.Reader(path) as video:
            for k in sorted(set(ks)):
                try:moment(path,k,info(path),shape,mode,check,video)
                except InterruptedError:raise
                except (ValueError,OSError,cv.error):pass
    try:
        for n,_ in enumerate(frames.each(work,spots.items())):log(f'{n+1}/{len(spots)}')
    except InterruptedError:save();raise

def survey(files,info,shape,mode,log=lambda s:None,check=lambda:None):
    """Describe all videos. Returns {file: [(frame, moment)]}. A video that cannot be measured is left out."""
    out={};files=list(dict.fromkeys(str(f) for f in files));spots={}
    for p in files:
        try:spots[p]=places(info(p))
        except (ValueError,OSError,cv.error):pass
    warm(spots,info,shape,mode,check,lambda s:log('장면 관계 분석 '+s))
    for n,p in enumerate(files):
        try:out[p]=[(k,moment(p,k,info(p),shape,mode,check)) for k in places(info(p))]
        except InterruptedError:save();raise
        except (ValueError,OSError,cv.error):pass
    save();return out

def nearest(rows,k):return min(rows,key=lambda r:abs(r[0]-k))[1]

# ---- order of the scenes
AUTO,TURN='AI가 판단','회전 매치 컷'
# Choices of the window and the turn that each of them uses. The first one never turns: turns are chosen in the timeline. Every one but the first looks for similar scenes all the time.
WAYS={AUTO:None,TURN:spin.NAME,'좌우 회전':cube.SIDE,'위아래 회전':cube.UP,'차 주위 돌기':orbit.NAME}
PLAIN=dict(car=None,shape=None,flow=[0,0,0],light=.4,rich=.2,glow=0,color=[40,0,0],layout=[0]*48)   # stands for a moment that cannot be read

TURNS=(spin.NAME,cube.SIDE,cube.UP,orbit.NAME)   # transitions that turn, one at a time in a clip
ROW,REST=2,4   # turns in a row, and cuts without a turn after them, so that the video stays calm

def ranks(values):
    """Place of every value among all of them, 0 to 1. Videos of one shoot differ little, so only the comparison tells them apart."""
    v=np.asarray(values,float);return [float(((v<q).sum()+.5*(v==q).sum())/len(v)) for q in v]

def link(tl,files,seen,info,good,power,weights,fixed=(),turning=False):
    """Choose the clips again so that each fits the one before it. In turning mode every clip looks for a similar partner,
    otherwise similar pairs take turns with a new view. fixed = clips that stay. Lengths stay on the beat and all videos are used about equally."""
    shots=tl['shots'];n=len(shots);cuts=timeline.cuts(tl);fixed={0,*fixed}|({n-1} if tl['closed'] else set());rows={}
    for i,f in enumerate(files):
        if str(f) in seen and seen[str(f)]:rows.setdefault(str(f),i)
    if not rows:return
    keep=[shots[k] for k in fixed if k<n];pace=dict(zip(rows,ranks([np.mean([speed(m) for _,m in seen[p]]) for p in rows])))
    for k in range(1,n):
        s,prev=shots[k],shots[k-1]
        if k in fixed or prev['file'] not in rows:
            if k not in fixed:keep.append(s)
            continue
        end=nearest(seen[prev['file']],prev['start']+prev['frames']);want=1. if turning or k%2 else -.4;after=shots[k+1]['file'] if k+1 in fixed else None
        count={p:sum(q['file']==p for q in keep)/max(.1,weights[i]) for p,i in rows.items()};least=min(count.values());best=None
        for p,i in rows.items():
            span=timeline.span_of(info(p),cuts[k+1]-cuts[k],tl['fps'],s.get('speed',100));at=good(p,span) or np.linspace(0,info(p)[1]-span,9).astype(int);at=[int(at[j]) for j in np.unique(np.linspace(0,len(at)-1,min(12,len(at))).astype(int))]
            base=.25*(1-abs(pace[p]-power[k]))-.6*min(3,count[p]-least)-(1.2 if len(rows)>1 and p in (prev['file'],after) else 0);taken=[q['start'] for q in keep if q['file']==p]
            for a in at:
                v=base+.9*want*compare(end,nearest(seen[p],a))['like']-(1 if any(abs(a-q)<span for q in taken) else 0)
                if best is None or v>best[0]:best=v,p,i,a,span
        _,p,i,a,span=best;s.pop('spot',None);s.update(file=p,index=i,start=a,frames=span);keep.append(s)

STEP=18   # least change of the angle in degrees between two views

def tour(rows,used):
    """One walk around the car: views in the order of their angles, each at least STEP further. rows = (angle, points, file, frame).
    Begins behind the largest gap, so that the missing side is not jumped over in the middle. used counts how often a video was taken."""
    angles=sorted({r[0] for r in rows});gaps=[((b-a)%360 or 360,b) for a,b in zip(angles,angles[1:]+angles[:1])];begin=max(gaps)[1];last=-STEP;out=[];rows=sorted(((r[0]-begin)%360,*r) for r in rows)
    while True:
        near=[r for r in rows if r[0]>=last+STEP]
        if not near:return out
        # Among the views just ahead take the clearest one from a video that was used least.
        near=[r for r in near if r[0]<near[0][0]+STEP*.8];r=max(near,key=lambda r:r[2]-used.get(r[3],0));used[r[3]]=used.get(r[3],0)+1;last=r[0];out.append(r)

def circle(tl,files,seen,info,fixed=(),log=lambda s:None,check=lambda:None):
    """Put one or two walks around the car into the timeline, one at the beginning and one in the last part.
    Returns (clips that belong to a walk, cuts inside a walk, covered degrees). Too few views give ([], [], degrees)."""
    rows=[];paths=[str(f) for f in files]
    for n,(p,q) in enumerate(seen.items()):
        log(f'차의 각도 분석 {n+1}/{len(seen)}')
        for k,m in q:
            # Close pictures of a detail do not look like a view of the car.
            if not m['car'] or not .25<=size(m)<=.9 or whole(m)<.12:continue
            v=view(p,k,info(p),check)
            if v['angle'] is not None and v['sure']>=.3:rows.append((v['angle'],v['sure']+.5*whole(m),p,k))
    save()
    if len(rows)<3:return [],[],0
    used={};walk=tour(rows,used);wide=round(walk[-1][0]-walk[0][0]);shots=tl['shots'];n=len(shots)-(1 if tl['closed'] else 0);cuts=timeline.cuts(tl)
    if len(walk)<3 or wide<60:return [],[],wide
    clips=[];inside=[];at=1 if 0 in fixed else 0
    for _ in range(2):
        if n-at<3:break
        walk=walk[:n-at] if len(walk)>n-at else walk
        for j,(_,_,_,p,k) in enumerate(walk):
            s=shots[at+j];span=timeline.span_of(info(p),cuts[at+j+1]-cuts[at+j],tl['fps'],s.get('speed',100));s.pop('spot',None)
            s.update(file=p,index=paths.index(p),start=int(max(0,min(info(p)[1]-span,k-span//2))),frames=span);clips.append(at+j)
            if j:inside.append(at+j-1)
        at=max(at+len(walk)+REST,round(n*.6));walk=tour(rows,used)
    return clips,inside,wide

# ---- effects that fit
def exact(tl,seen,info,shape,mode,check):
    """First, middle and last moment of every clip."""
    out=[]
    def one(s,k):
        try:return moment(s['file'],k,info(s['file']),shape,mode,check)
        except (ValueError,OSError,cv.error):return nearest(seen[s['file']],k) if seen.get(s['file']) else PLAIN
    spots={}
    for s in tl['shots']:spots.setdefault(s['file'],[]).extend((s['start'],s['start']+s['frames']-1))
    warm(spots,info,shape,mode,check)   # 여러 영상을 동시에 미리 잽니다
    for s in tl['shots']:
        a,b=s['start'],s['start']+s['frames']-1;out.append((one(s,a),nearest(seen[s['file']],(a+b)//2) if seen.get(s['file']) else PLAIN,one(s,b)))
    save();return out

def whole(m):
    """1 when a complete car is in the picture, 0 when it is only a part of one."""
    c=m['car'];return float(np.clip((1.02-max(c[2],c[3]))/.15,0,1)) if c else 0.

def joins(rows,power,look,turning=None):
    """Transition after every clip but the last: (name or None, relation). rows = exact(...), power = strength of the music.
    Each transition gets points from what is seen on both sides of the cut. Without a good reason the cut stays plain.
    turning = name of the turn that the user wants, or None for no turns. At most ROW turns follow each other, then REST cuts come without."""
    n=len(rows)-1;side=ranks([abs(r[2]['flow'][0]) for r in rows]);push=ranks([abs(r[2]['flow'][2]) for r in rows]);fast=ranks([speed(r[2]) for r in rows]);out=[];used=[];turn=turning;last=-9;row=0
    for k in range(n):
        a,b=rows[k][2],rows[k+1][0];r=compare(a,b);like=r['like'];gap=abs(math.log(max(.05,size(a))/max(.05,size(b)))) if b['car'] else 0;same=a['flow'][0]*b['flow'][0]>0
        free=k-last>REST or k-last==1 and row<ROW
        fit={turn:1+.4*(like-ALIKE)/(1-ALIKE) if turn and free and like>=ALIKE else 0,'휩 팬':.7*side[k]*(1 if same else .7),carzoom.NAME:whole(b)*(.35+.35*min(1,gap)) if b['car'] else 0,
            warps.JUMP:.5*push[k]+.25*(1-r['light']),aefx.SLICE:.45*(1-like)+.25*power[k+1],aefx.PAGE:.7*(1-like),'모션 블러':.2+.4*fast[k],
            negative.BURST:.3+.6*max(0,power[k+1]-power[k])+.2*(1-like),negative.MELT:.25+.4*like+.1*min(1,gap)}   # 음악이 커지는 컷은 빛 폭발, 비슷한 두 장면은 흐림 겹침
        fit={q:v for q,v in fit.items() if q in look['cut'] or q and q==turn};rush=look.get('rush',0)   # AI 자동 완성의 효과 세기가 강하면 전환을 더 자주 넣습니다 (impact.py)
        gain=.3*max(0,power[k+1]-power[k])+(.08 if k%4==3 else 0)+rush
        def points(q):return fit[q]-(0 if q==turn else (.22 if q in used[-1:] else 0)+.3*used.count(q)/max(4,len(used)))
        best=max(fit,key=points);pick=best if fit[best]>0 and points(best)+gain>=.52 else None
        if pick!=turn and out and out[-1][0] and (rush<.1 or len(out)<2 or out[-2][0]):pick=None   # 울트라강에서는 두 번까지 이어집니다. a plain cut after every transition keeps the video calm
        if pick:used.append(pick)
        if pick and pick==turn:row=row+1 if k-last==1 else 1;last=k
        out.append((pick,r))
    return out

def accents(rows,power,strong,look,links,cars):
    """Beat effect of every clip, or None, from what the clip shows. Two clips joined by a turn share theirs, so they read as one movement. Never three in a row."""
    mid=[r[1] for r in rows];n=len(rows);R=lambda f:ranks([f(m) for m in mid])
    side,push,fast,big,dark,rich,glow=(R(f) for f in (lambda m:abs(m['flow'][0]),lambda m:abs(m['flow'][2]),speed,size,lambda m:-m['light'],lambda m:m['rich'],lambda m:m['glow']));out=[];rush=0
    for k,m in enumerate(mid):
        loud=power[k]>=strong;pool=look['beat'] if loud else look['calm'];c=m['car'];light=1-links[k-1][1]['light'] if k else 0
        centre=bell(math.dist(c[:2],(.5,.5)),.2) if c else 0;part=1-whole(m)
        fit={'카메라 흔들림':.3+.5*fast[k],'충격파':.3+.45*big[k],drive.RUSH:.3+.55*side[k] if cars[k]>.45 and rush<3 and whole(m)>.3 else 0,'RGB 분리':.25+.5*rich[k],'글리치':.25+.5*dark[k],'줌 블러':.3+.5*push[k],
            '반전 플래시':.25+.6*light,aefx.TILE:.3+.4*part,'방사형 블러':.25+.45*centre,'빛 번짐':.25+.5*glow[k],'어안 렌즈':.25+.45*whole(m)*centre,'좌우 스윙':.25+.5*side[k],aefx.SWEEP:.35+.35*(1-fast[k]),aefx.ECHO:.3+.45*fast[k],negative.MONO:.28+.35*whole(m)+.1*centre}
        pick=None
        if k and links[k-1][0] in (spin.NAME,*cube.NAMES) and out[-1] in pool and out[-1]!=drive.RUSH and out[-2:-1]!=out[-1:]:pick=out[-1]
        elif pool:
            def points(q):return fit.get(q,.3)-(.3 if out[-1:]==[q] else 0)-(.15 if out[-2:-1]==[q] else 0)-.3*out.count(q)/max(4,k)
            best=max(pool,key=points)
            # Quiet clips stay clean unless something in them asks for it.
            if fit.get(best,.3)>0 and (loud or points(best)>=.42):pick=best
        rush+=pick==drive.RUSH;out.append(pick)
    return out
