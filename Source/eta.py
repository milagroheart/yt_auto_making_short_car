"""AI 자동 완성의 예상 시간: 시작 전에는 범위로, 진행 중에는 남은 시간과 완료 시각으로 알려 줍니다.

작업을 네 단계(새 노래, 영상 살펴보기, 추가 장면, 영상 출력)로 나누어 어림합니다. 끝까지 완성할 때마다 단계별로 걸린 시간을
FILE에 남기고, 다음 예상은 이 PC에서 최근에 걸린 시간에 맞춥니다. 영상 출력 중에는 실제 그리는 속도로 다시 계산합니다.
"""
import json,math,os,time
from datetime import datetime,timedelta
import autopilot,hyper,scenes
from engine import dims,read_info
from tracks import BASE

FILE=BASE/'.cache'/'ai-times.json';KEEP=30;RECENT=5   # 남겨 두는 기록 수와 예상에 쓰는 최근 기록 수
SECS=dict(intro=2.2,trio=1.6,scan=1.8,outro=2.6)      # 추가 장면 하나의 길이(초)

# ---- 기록이 없을 때 쓰는 단계별 시간(초). films와 export는 2026년 12월에 사용자 PC에서 만든 영상들의 시각을 보고 정했습니다
def base_look(new):return 15+.1*new                    # new = 처음 보는 영상에서 살펴볼 그림 수
def base_films(count):return 40+.3*count if count else 0   # count = 추가 장면의 그림 수
def base_export(o):
    w,h=dims(o['ratio'],o['resolution']);return 18+.015*w*h/1e6*o['fps']*o['duration']

def look(files):
    """아직 분석하지 않은 영상에서 살펴볼 그림 수와 그 영상 수. 영상을 하나씩 열어 보므로 화면이 멈추지 않게 따로 돌립니다."""
    new=many=0
    for p in dict.fromkeys(files):
        try:info=read_info(p)
        except (ValueError,OSError):continue
        if not scenes.known(p,info):new+=len(scenes.places(info));many+=1
    return new,many

def load():
    """지난 기록. 파일이 없거나 깨졌으면 처음부터 다시 쌓습니다."""
    try:return [r for r in json.loads(FILE.read_text('utf-8')) if isinstance(r,dict) and all(isinstance(v,list) and len(v)==2 and isinstance(v[1],(int,float)) and v[1]>0 for v in r.values())]
    except (OSError,ValueError,TypeError):return []

def keys(o,new):return dict(song='',look='new' if new else 'known',films='',export=str(o['resolution']))   # 같은 조건의 기록끼리 견줍니다

def factor(rows,stage,key):
    """기본 시간에 곱할 값. 조건이 같은 최근 기록의 가운데 값을 쓰고, 없으면 조건이 다른 기록을 씁니다."""
    had=[r[stage] for r in rows if stage in r];same=[v for k,v in had if k==key] or [v for _,v in had];v=sorted(same[-RECENT:])
    return (v[len(v)//2]+v[(len(v)-1)//2])/2 if v else 1.

def guess(o,wish,found,rows=None):
    """단계별 예상 시간(초). o = 메인 화면 설정, wish = 음악과 추가 장면 선택, found = look의 결과."""
    rows=load() if rows is None else rows;count=0
    for k in wish['scenes']:count+=30*SECS.get(k,0)*(2 if k=='trio' and o['duration']>=25 else 1)   # 긴 영상에는 3분할이 두 번 들어갑니다
    count=round(count*min(30,o['fps'])/30);key=keys(o,found[0])
    base=dict(song=110 if wish['music']==autopilot.PAID else 0,look=base_look(found[0]),films=base_films(count),export=base_export(o))
    return {k:v*factor(rows,k,key[k]) for k,v in base.items()}

def span(total,runs):
    """시작 전에 보여 줄 범위. 이 PC의 기록이 3번 쌓이기 전에는 넓게 잡습니다."""
    a,b=(.8,1.25) if runs>=3 else (.7,1.5);a,b=max(1,round(total*a/60)),max(1,math.ceil(total*b/60))
    return f'약 {a}~{b}분' if a<b else f'약 {b}분'

def left(s,now=None):
    """'약 3분 남음 · 23:52쯤 완료'"""
    if s<10:return '곧 완료'
    text=f'약 {math.ceil(s/10)*10}초' if s<=50 else f'약 {max(1,round(s/60))}분'
    return f'{text} 남음 · {(now or datetime.now())+timedelta(seconds=s):%H:%M}쯤 완료'

class Track:
    """진행 중인 작업 하나. 작업 스레드가 stage와 export로 알리고, 화면은 text만 읽습니다."""
    def __init__(self,o,wish,found=None,clock=time.monotonic):
        self.found=found or look(o['files']);self.o=o;self.clock=clock;self.plan=guess(o,wish,self.found)
        self.ready=not wish['scenes'] or hyper.installed()   # 프로그램을 내려받은 때의 시간은 기록하지 않습니다
        self.spent={};self.ended=set();self.part=0.;self.now=None;self.since=0.;self.stage('look')
    def used(self,k):return self.spent.get(k,0)+(self.clock()-self.since if k==self.now else 0)
    def stage(self,name):
        """다음 단계로 넘어갑니다. 새 노래를 만드는 동안에는 영상 살펴보기가 아직 남아 있습니다."""
        if self.now:
            self.spent[self.now]=self.used(self.now)
            if name!='song':self.ended.add(self.now)
        if name=='export':self.ended|=set(self.plan)-{'export'}
        self.now=name;self.since=self.clock()
    def export(self,v):self.part=min(1,max(0,(v-6)/92))   # engine.run은 그림을 그리는 동안 6에서 98까지 알립니다
    def rest(self):
        """남은 시간(초)."""
        out=0
        for k,p in self.plan.items():
            if k in self.ended or not p:continue
            t=self.used(k)
            if k=='export' and self.part:
                w=min(1,self.part/.2);out+=w*t*(1-self.part)/self.part+(1-w)*p*(1-self.part)   # 처음에는 예상, 20%부터는 실제 속도
            else:out+=max(p-t,.15*p if k==self.now else 0)   # 예상보다 길어지면 조금 남은 것으로 둡니다
        return out
    def text(self):return left(self.rest() if self.part>.9 else max(10,self.rest()))   # '곧 완료'는 출력이 거의 끝났을 때만 씁니다
    def finish(self,tl):
        """완성했을 때만 단계별 시간을 남깁니다."""
        self.spent[self.now]=self.used(self.now);count=sum(r['count'] for r in tl.get('films',()));key=keys(self.o,self.found[0])
        base=dict(song=110,look=base_look(self.found[0]),films=base_films(count),export=base_export(self.o))
        row={k:[key[k],round(self.spent[k]/b,3)] for k,b in base.items() if b and self.spent.get(k,0)>1 and (self.ready or k in ('song','export'))}
        if not row:return
        try:
            FILE.parent.mkdir(parents=True,exist_ok=True);part=FILE.with_suffix('.part');part.write_text(json.dumps((load()+[row])[-KEEP:]),'utf-8');os.replace(part,FILE)
        except OSError:pass   # 다음 예상이 덜 맞을 뿐입니다
