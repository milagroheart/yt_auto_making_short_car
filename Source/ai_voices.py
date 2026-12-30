"""AI 목소리 보관함. 이 PC에서 만든 배경음악의 가사 없는 목소리를 이름을 붙여 저장하고, 다음 노래에서 다시 씁니다 (무료).

목소리마다 BeatCut-Private/AI-Voices에 두 파일을 둡니다: 번호.json(이름, 소리 종류, 시드)과 번호.wav(음색 참고용 30초).
노래를 만들 때 ACE-Step이 wav의 음색을 따라 합니다(ace-synth의 --ref-audio). 원래 노래를 지워도 계속 쓸 수 있습니다.
ElevenLabs(유료)의 음색 보관함은 voice_bank.py이며 서로 섞이지 않습니다.
"""
import json,re,time,uuid
from pathlib import Path
import numpy as np
import sounds
from music import RATE,decode,writeaudio
from song import background,chop_voice,normalize_song
from tracks import BASE,trash

STORE=BASE/'BeatCut-Private'/'AI-Voices'
NEW='새 목소리 (매번 다름)'
PIECE,PIECES=10,3   # 참고 소리는 10초짜리 세 조각. ACE-Step 1.5가 음색을 배울 때 쓴 길이입니다

def wav(vid):return STORE/(vid+'.wav')
def write(d):
    """다 쓴 뒤 이름을 바꿔서, 도중에 꺼져도 파일이 깨지지 않습니다."""
    STORE.mkdir(parents=True,exist_ok=True);tmp=STORE/(d['id']+'.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False,indent=1),'utf8');tmp.replace(STORE/(d['id']+'.json'))
def get(vid):
    """저장한 목소리 하나. 없거나 파일이 빠졌으면 None."""
    if not isinstance(vid,str) or not re.fullmatch('[0-9a-f]{12}',vid) or not wav(vid).is_file():return None
    try:
        d=json.loads((STORE/(vid+'.json')).read_text('utf8'))
        return d if d['id']==vid and d['name'] and d['chop'] in sounds.ALL else None
    except (OSError,ValueError,KeyError,TypeError):return None
def saved():
    """저장한 목소리 전부, 새것부터."""
    return sorted(filter(None,(get(f.stem) for f in STORE.glob('*.json'))),key=lambda d:d.get('made',''),reverse=True)
def free(name):
    """목록에서 이름으로 고르므로 같은 이름에는 번호를 붙입니다."""
    name=' '.join(name.split())[:30] or '목소리';used={d['name'] for d in saved()}|{NEW};n=2;new=name
    while new in used:new=f'{name} {n}';n+=1
    return new

def loudest(x):
    """음색을 배울 부분. 노래를 셋으로 나눠, 각각 목소리 높이(300~3400Hz)의 소리가 가장 두드러진 10초를 고릅니다."""
    if len(x)<=RATE*PIECE*PIECES:return x
    count=len(x)//RATE;power=abs(np.fft.rfft(x[:count*RATE].mean(1).reshape(count,RATE),axis=1))**2   # 1초마다, 한 칸이 1Hz
    share=power[:,300:3400].sum(1)/(power.sum(1)+1e-9)*np.sqrt(power[:,300:3400].sum(1));out=[]
    for a,b in zip(*(np.linspace(0,count,PIECES+1).astype(int)[k:k+PIECES] for k in (0,1))):
        at=max(range(a,max(a,b-PIECE)+1),key=lambda s:share[s:s+PIECE].sum());out.append(x[at*RATE:(at+PIECE)*RATE])
    return np.concatenate(out)

def save(name,song,o):
    """노래 song(설정 o)의 목소리를 저장하고 그 내용을 돌려줍니다."""
    who=chop_voice(o)
    if not background(normalize_song(o['song'])) or not who:raise ValueError('가사 없는 목소리가 들어간 배경음악만 저장할 수 있습니다.')
    if not Path(song).is_file():raise ValueError('로컬 AI 노래 파일이 없어 목소리를 저장할 수 없습니다.')
    x=loudest(decode(song,o['duration']));seed=o.get('seed')
    d=dict(id=uuid.uuid4().hex[:12],name=free(name),chop=who,recipe=normalize_song(o['song'])['recipe'],seed=seed if isinstance(seed,int) else None,style=o['style'],song=Path(song).name,made=time.strftime('%Y-%m-%d %H:%M:%S'))
    STORE.mkdir(parents=True,exist_ok=True);writeaudio(wav(d['id']),x);write(d);return d
def rename(vid,name):
    d=get(vid)
    if d and ' '.join(name.split())!=d['name']:d['name']=free(name);write(d)
    return d
def delete(vid):
    """휴지통으로 보냅니다. 이 목소리로 이미 만든 노래는 그대로 남습니다."""
    for f in (STORE/(vid+'.json'),wav(vid)):
        if f.is_file():trash(f)
def apply(o,voice):
    """노래 설정에 저장한 목소리의 소리 종류를 넣습니다. 장르, 길이, 멜로디 방식은 지금 설정을 씁니다."""
    return dict(o,song=dict(o['song'],chop=voice['chop'],recipe=voice['recipe'] or o['song'].get('recipe','')))
