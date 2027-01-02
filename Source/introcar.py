"""인트로의 차와 배경색 고르기. 화면은 intro_ui.py에 있습니다.

- 차: 고른 영상에서 차가 가장 온전한 장면을 오려 씁니다 (autopilot.gather). 고르지 않으면 AI가 정합니다.
- 배경색: 다섯 디자인(hyper.py, designs.py)의 바탕에 쓰고, 선과 강조색도 어울리게 맞춥니다.
- remake: 이미 만든 타임라인에서 컷과 효과는 두고 인트로(원하면 다른 추가 장면도)만 다시 그립니다.
"""
import colorsys,json,random
from pathlib import Path
import cv2 as cv
import numpy as np

COLORS={'검정':'#0d0e12','남색':'#10264f','파랑':'#0f52ba','보라':'#3d1d6b','빨강':'#a3161b','주황':'#d9540b','초록':'#0f4a35','은회색':'#8d949e','흰색':'#eceef1'}

def rgb(color):return tuple(int(color[q:q+2],16) for q in (1,3,5))
def bright(color):
    """배경색과 같은 계열의 밝은 강조색. 검정, 회색, 흰색이면 None (차에서 고른 색을 씁니다)."""
    h,s,v=colorsys.rgb_to_hsv(*(q/255 for q in rgb(color)))
    return '#%02x%02x%02x'%tuple(round(255*q) for q in colorsys.hsv_to_rgb(h,.72,1)) if s>.3 and v>.12 else None
def paint(img,color):
    """흐린 배경 사진을 고른 색으로 물들입니다. 흰 제목이 보이도록 너무 밝은 색은 조금 어둡게 합니다."""
    c=np.array(rgb(color)[::-1],np.float32);light=float(c@np.array([.11,.59,.3],np.float32));c*=min(1,150/max(1,light))
    g=cv.cvtColor(img,cv.COLOR_BGR2GRAY).astype(np.float32);g=(g-g.min())/max(1.,float(g.max()-g.min()))
    return np.clip(c*(.6+.65*g[:,:,None]),0,255).astype(np.uint8)

# ---- 만들 때 쓴 글자와 색을 장면 폴더에 남겨, 나중에 같은 내용으로 다시 만듭니다
NOTE='recipe.json'
def write(folder,spec,look):
    row={k:spec[k] for k in ('kind','title','small','words','pictures','boxes','seed') if k in spec};row['look']={k:look.get(k) for k in ('accent','design','soft','words','night','back','car')}
    try:(Path(folder)/NOTE).write_text(json.dumps(row,ensure_ascii=False,default=float),'utf-8')
    except OSError:pass   # 다시 만들 때 글자를 새로 적으면 됩니다
def read(row):
    """추가 장면 하나의 기록. 이 기능이 생기기 전에 만든 장면은 {}."""
    try:d=json.loads((Path(row['dir'])/NOTE).read_text('utf-8'));return d if isinstance(d,dict) and isinstance(d.get('look'),dict) else {}
    except (OSError,ValueError):return {}

def mood(tl,style):
    """타임라인을 만들 때의 분위기. 기록이 없는 영상은 클립의 색감 설정으로 알아냅니다."""
    import autopilot
    rows=[(s.get('effects') or {}).get('color') for s in tl['shots']]
    found={k:sum(c==v['color'] for c in rows) for k,v in autopilot.LOOKS.items()};best=max(found,key=found.get)
    return best if found[best] else autopilot.mood(style)
def dark(tl):
    """'밤 분위기'로 만든 영상인지."""
    import night
    return sum(night.NAME in ((s.get('effects') or {}).get('names') or ()) for s in tl['shots'])*2>len(tl['shots'])
def before(tl,style):
    """다시 만들기 창에 처음 보여 줄 값. known = 글자와 디자인 기록이 있는지."""
    import autopilot,designs,hyper
    rows=[(r['kind'],read(r)) for r in tl.get('films',())];first=next((d for k,d in rows if k=='intro'),{});last=next((d for k,d in rows if k=='outro'),{});look=autopilot.LOOKS[mood(tl,style)];old=first.get('look',{})
    design=old.get('design')
    if design not in designs.SETS:
        # 기록이 없으면 가장 최근에 쓴 디자인일 가능성이 큽니다
        try:design=json.loads((hyper.WORK/'designs.json').read_text('utf-8'))[-1]
        except (OSError,ValueError,IndexError,KeyError,TypeError):pass
        if design not in designs.SETS:design=next(iter(designs.SETS))
    return dict(known=bool(first),car=old.get('car') or '',color=old.get('back') or '',design=design,night=bool(old['night']) if 'night' in old else dark(tl),title=first.get('title',''),small=first.get('small',look['small']),end=last.get('title',look['end']))

def remake(o,tl,pick,log=lambda s:None,check=lambda:None,progress=lambda v:None):
    """pick = car, color(없으면 ''), design, night, title, small, end, all(다른 추가 장면도 다시 그릴지).
    새 추가 장면 목록과 알림 글을 돌려줍니다. tl은 바꾸지 않습니다."""
    import autopilot,hyper
    from engine import dims,read_info
    cache={}
    def info(p):
        if p not in cache:cache[p]=read_info(p)
        return cache[p]
    rows=tl['films'];first=next(read(r) for r in rows if r['kind']=='intro');fps=tl['fps'];old=first.get('look',{})
    look=dict(autopilot.LOOKS[mood(tl,o.get('style',''))]);look.update({k:old[k] for k in ('soft','words') if old.get(k) is not None});look.update(car=pick['car'],back=pick['color'],night=pick['night'],design=pick['design'])
    look,names,keys,more,note=autopilot.gather(o,tl,look,info,check,log)
    if not pick['all'] and not pick['color'] and old.get('accent'):look['accent']=old['accent']   # 그대로 두는 장면과 색을 맞춥니다
    specs=[];at=[]
    for n,r in enumerate(rows):
        kind=r['kind']
        if kind=='visual':continue   # 비주얼라이저는 차나 색과 상관없어 그대로 둡니다
        if kind!='intro' and not pick['all']:continue
        d=read(r);a,b=r['a'],r['a']+r['n'];s=dict(kind=kind,a=a,n=r['n'],beats=[round((m-a)/fps,3) for m in tl['marks'] if a<m<b],seed=d.get('seed',random.randrange(9999)))
        if kind=='intro':s.update(more,title=pick['title'],small=pick['small'])
        elif kind=='outro':s.update(title=pick['end'],pictures=keys)
        elif kind=='trio':
            had=d.get('pictures') or [];s.update(words=look['words'],pictures=had if len(had)==3 and all(k in names for k in had) else random.sample(keys,3))
        else:
            boxes=d.get('boxes') or autopilot.car_boxes(o,dict(tl,films=[]),a,min(b,tl['marks'][-1]),check)
            if not boxes:note+='조준 그래픽은 차를 다시 찾지 못해 예전 색 그대로 두었습니다. ';continue
            s.update(boxes=boxes,small=pick['small'] or autopilot.LOOKS['질주']['small'])
        specs.append(s);at.append(n)
    if not hyper.installed():hyper.install(log,check)
    made=hyper.make(specs,look,names,dims(o['ratio'],min(1080,o['resolution'])),fps,Path(o['track_dir']),log,check,progress);out=[dict(r) for r in rows]
    for n,r in zip(at,made):out[n]=dict(r,on=rows[n]['on'])
    return out,note
