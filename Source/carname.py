"""완성한 영상의 사진을 이 PC의 AI(Qwen)에게 보여 주고 차 이름을 알아냅니다. 업로드 문구 창(posting_ui.py)이 씁니다.

사진은 PC 밖으로 나가지 않습니다. 실행기는 작사에 쓰는 llama.cpp에 함께 들어 있고, 모델만 한 번 내려받습니다(shared.py의 공유 폴더).
AI는 틀려도 자신 있게 답하므로 서로 다른 사진으로 두 번 묻고, 두 답이 같을 때만 모델 이름까지 씁니다.
"""
import json,re,shutil,tempfile
from pathlib import Path
import cv2 as cv
import local_song,quality,shared,song

TITLE='Qwen3.5 9B (사진을 보는 AI, Apache 2.0)'
HUB='https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/3885219b6810b007914f3a7950a8d1b469d598a5/'
# 파일 이름: (주소, 크기, SHA-256)
FILES={'Qwen3.5-9B-Q4_K_M.gguf':(HUB+'Qwen3.5-9B-Q4_K_M.gguf',5680522464,'03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8'),
 'mmproj-F16.gguf':(HUB+'mmproj-F16.gguf',918166080,'f70dc3509053962b0d0d3ee8a7eacebf5d60aa560cad78254ae8698516ae029f')}
MODEL,EYES=FILES   # 글을 쓰는 부분, 사진을 읽는 부분
HOME=shared.place('models/Qwen3.5-9B',quality.WORK/'Qwen3.5-9B',MODEL)
SIZE,SHOTS,TRIES=768,4,3   # 사진 크기, 한 번에 보여 줄 장수, 한 장을 고를 때 견줄 장면 수

# 세부 등급(Competition 등)은 시험에서 자주 틀려 묻지 않습니다. 필요하면 사용자가 덧붙입니다.
ASK=('These pictures are moments of one short car video. Effects, blur and printed words were added by the editor, so ignore them. Identify the car from badges, grille, lights, wheels and body shape. '
 'cars: the maker and model in English for every different car model in the video, main car first, for example "Porsche 911" or "BMW M3". Leave out trims, editions, generations and years such as Competition, Black Series or RS. '
 'sure: your confidence from 0 to 100 that maker and model are right. Answer with JSON only.')
FORM=dict(type='object',properties=dict(cars=dict(type='array',minItems=0,maxItems=3,items=dict(type='object',properties=dict(name=dict(type='string',maxLength=50),sure=dict(type='integer')),
 required=['name','sure'],additionalProperties=False))),required=['cars'],additionalProperties=False)

def runner():return next((p for p in (song.EXE.with_name('llama-mtmd-cli.exe'),song.EXE.with_name('llama-mtmd-cli')) if p.is_file()),song.EXE.with_name('llama-mtmd-cli.exe'))
def missing():return [n for n,(_,size,_h) in FILES.items() if not (HOME/n).is_file() or (HOME/n).stat().st_size!=size]
def installed():return runner().is_file() and not missing()
def need():return sum(FILES[n][1] for n in missing())

def install(say=lambda s:None,check=lambda:None):
    """모델을 공유 폴더에 내려받습니다. 끊기면 다음에 이어서 받습니다."""
    HOME.mkdir(parents=True,exist_ok=True);size=need()
    if shutil.disk_usage(HOME).free<size+1e9:raise ValueError(f'디스크 공간이 부족합니다. {size/1e9+1:.0f}GB 이상 비워 주세요.')
    for n in missing():local_song.download(*FILES[n],HOME/n,say,check)

def pictures(video,info):
    """영상을 고르게 나누고 구간마다 가장 선명한 장면을 고릅니다. 번지는 전환 효과를 피하기 위한 것입니다. 두 묶음을 돌려줍니다."""
    total=info(video)[1];count=SHOTS*2;out=[];cap=cv.VideoCapture(str(video))
    try:
        for part in range(count):
            best=None
            for t in range(TRIES):
                cap.set(cv.CAP_PROP_POS_FRAMES,int(total*(part+(t+.5)/TRIES)/count));ok,f=cap.read()
                if not ok:continue
                r=min(1,SIZE/max(f.shape[:2]));f=cv.resize(f,None,fx=r,fy=r,interpolation=cv.INTER_AREA);sharp=cv.Laplacian(cv.cvtColor(f,cv.COLOR_BGR2GRAY),3).var()
                if best is None or sharp>best[0]:best=(sharp,f)
            if best:out.append(best[1])
    finally:cap.release()
    if len(out)<2:raise ValueError('영상에서 사진을 읽지 못했습니다.')
    return out[::2],out[1::2]

def clean(name):
    """AI가 쓴 이름을 다듬습니다. 모른다는 답이면 빈 글입니다."""
    name=' '.join(re.sub(r'[^\w\s./+-]',' ',str(name)).split())[:50]
    name=re.sub(r'^Scion FR-?S\b','Toyota 86',name,flags=re.I)   # 미국에서만 쓴 이름. 같은 차인데 두 답이 갈리지 않게 합니다
    return '' if not name or re.search(r'\b(unknown|unidentified|generic|none|n/a)\b',name,re.I) else name

def read(text):
    """실행기의 출력에서 답(JSON)을 찾습니다. 가장 중요한 차의 이름을 돌려줍니다."""
    for m in reversed(list(re.finditer(r'\{\s*"cars"',text))):
        try:rows=json.JSONDecoder().raw_decode(text[m.start():])[0]['cars']
        except (ValueError,KeyError):continue
        return next((n for n in (clean(r.get('name')) for r in rows if (r.get('sure') or 0)>=50) if n),'')
    raise ValueError('차 이름 AI의 답을 읽지 못했습니다. 다시 시도하세요.')

def agree(a,b):
    """두 답에 함께 있는 앞부분. BMW M4 Competition과 BMW M4 -> BMW M4, BMW M4와 BMW M2 -> BMW"""
    x,y=a.split(),b.split();same=[]
    for p,q in zip(x,y):
        if p.casefold()!=q.casefold():break
        same.append(p)
    return ' '.join(same)

def ask(pics,folder,check):
    names=[]
    for k,p in enumerate(pics):names.append(f'{k}.png');quality.save(folder/names[-1],p)
    # 사진 이름은 쉼표로 이으므로 폴더 없이 넘깁니다. chatml은 생각 과정을 건너뛰고 바로 답하게 합니다.
    args=[runner(),'-m',HOME/MODEL,'--mmproj',HOME/EYES,'--image',','.join(names),'-p',ASK,'-j',json.dumps(FORM),'--chat-template','chatml','--image-max-tokens','400','-c','4096','-n','160','--temp','0','--no-warmup']
    try:out=local_song.call(args,folder,check,10,'car-last-error.txt')
    except ValueError:   # 그래픽카드 메모리가 모자라면 느리더라도 CPU로 한 번 더 합니다
        check();out=local_song.call(args+['--device','none','--no-mmproj-offload'],folder,check,20,'car-last-error.txt')
    return read(out)

def look(video,info,say=lambda s:None,check=lambda:None):
    """(이름, 짐작)을 돌려줍니다. 이름은 믿을 만할 때만 있고, 짐작은 두 답이 갈렸을 때 보여 줄 후보입니다."""
    quality.WORK.mkdir(parents=True,exist_ok=True);sets=pictures(video,info);got=[]
    with tempfile.TemporaryDirectory(dir=quality.WORK,prefix='car-') as td:
        for k,pics in enumerate(sets):
            check();say(f'영상에서 차 이름을 찾는 중… ({k+1}/2)');got.append(ask(pics,Path(td),check))
    return verdict(*got)

def verdict(a,b):
    name=agree(a,b);guess=' / '.join(dict.fromkeys(n for n in (a,b) if n))
    return name,'' if name.casefold() in (a.casefold(),b.casefold()) else guess
