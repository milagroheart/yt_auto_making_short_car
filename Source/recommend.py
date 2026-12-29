from music import *
import shared,frames,threading
def recommend(files,count=12,describe=False,ranked=False):
 # 프로그램 폴더를 먼저 찾습니다. 모델이 없으면 None이고 밝기와 움직임으로 고릅니다.
 model=shared.find('models/mobilenetv2-7.onnx');net=shared.net('models/mobilenetv2-7.onnx')
 lock=threading.Lock()   # OpenCV 모델은 한 번에 한 장씩만 처리할 수 있습니다
 def look(p):
  motions=[];light=[];cars=[];hits=[]
  with frames.Reader(p) as video:   # 앞에서부터 이어서 읽음 (frames.py)
   c=video.cap;n=max(1,int(c.get(7)));fps=max(1,c.get(5))
   for i in np.linspace(0,max(0,n-5),max(2,count//len(files)),dtype=int):
    f=video.get(i)
    if f is None:continue
    def gray(x):return cv.cvtColor(cv.resize(x,(128,72)),cv.COLOR_BGR2GRAY)
    g=gray(f);light.append(g.mean())
    f2=video.get(i+min(10,max(0,int(fps/10)-1))+1)
    if f2 is not None:motions.append(cv.absdiff(g,gray(f2)).mean())
    if net is None:continue
    h,w=f.shape[:2];r=min(h,w)//2
    a=cv.resize(f[h//2-r:h//2+r,w//2-r:w//2+r],(224,224))[:,:,::-1]
    a=(a/255-[.485,.456,.406])/[.229,.224,.225]
    with lock:net.setInput(np.ascontiguousarray(a.transpose(2,0,1)[None],dtype='f'));v=net.forward().flatten()
    v=np.exp(v-v.max());v/=v.sum()
    cars.append(sum(v[j] for j in [407,436,468,511,609,627,654,656,661,675,705,717,734,751,779,817]))
    hits.append(int(v.argmax()))
  return motions,light,cars,hits
 # 영상 여러 개를 동시에 살펴보고, 결과는 영상 순서대로 모읍니다.
 motions,light,cars,hits=([v for r in q for v in r] for q in zip(*frames.each(look,files))) if files else ([],[],[],[])
 if not light:raise ValueError('읽을 수 있는 영상이 없습니다.')
 speed=float(np.mean(motions or [0]));dark=np.mean(light)<100
 car=np.mean(cars or [0])>.12
 if car:k=0 if speed<25 else 7
 elif speed>36:k=9
 elif speed>25:k=3 if dark else 6
 elif speed>15:k=8 if dark else 7
 elif speed>8:k=5 if dark else 1
 else:k=4 if dark else 2
 bpm=PRESETS[STYLES[k]][0]
 reason=('차량 추정' if car else '어두운 화면' if dark else '밝은 화면')+f' · 움직임 {speed:.1f} · {len(light)}장'
 if describe:
  from collections import Counter
  tags=[]
  try:
   names=(model.parent/'classes.txt').read_text(encoding='utf8').splitlines()
   tags=[names[i] for i,n in Counter(hits).most_common(3) if n>=max(2,len(hits)*.2)]
  except (OSError,IndexError):pass
  return ('자동차 · ' if car else '')+('어두운 장면' if dark else '밝은 장면')+' · '+('빠른 움직임' if speed>15 else '부드러운 움직임' if speed>6 else '차분한 장면')+(' · 객체 추정 '+', '.join(tags) if tags else '')
 if ranked:
  # Preset targets for inter-frame change, luminance and automotive focus.
  profiles=[(18,70,1),(12,160,0),(3,155,0),(31,70,0),(4,68,.3),(10,82,.1),(25,155,0),(26,140,.8),(17,80,.2),(40,130,.1),(8,60,.7),(17,85,.6)]
  scores=[abs(speed-m)/9+abs(float(np.mean(light))-l)/85+abs(float(car)-focus)*1.45 for m,l,focus in profiles]
  # A car alone used to force dark phonk. Now light and movement decide among all genres, whether a car is seen or not.
  picks=[int(j) for j in np.argsort(scores)][:3]
  return [STYLES[j] for j in picks],reason+(' · 로컬 AI' if hits else ' · 밝기/움직임 기준')
 return STYLES[k],bpm,reason+(' · AI' if hits else ' · 기본')
