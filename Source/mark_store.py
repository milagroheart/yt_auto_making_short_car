"""워터마크의 내 기본값: 새 프로젝트에 쓰고, 이미 있는 프로젝트는 건드리지 않습니다."""
import hashlib,json,uuid
from pathlib import Path
from tracks import BASE
from watermark import normalize

# dist 밖에 두므로 다시 빌드해도 남습니다
FILE=BASE/'BeatCut-Private'/'watermark-default.json'
LOGOS=FILE.parent/'Watermark'

def load():
    """저장한 기본값. 없거나 읽지 못하면 프로그램의 처음 값."""
    try:return normalize(json.loads(FILE.read_text('utf-8-sig')))
    except (OSError,ValueError):return normalize(None)

def save(data):
    d=normalize(data);p=Path(d['image'])
    LOGOS.mkdir(parents=True,exist_ok=True)
    if d['image'] and p.is_file():
        # 원본이나 프로젝트를 지워도 쓸 수 있게 로고를 복사. 이름이 내용에서 나와 다른 로고를 덮어쓰지 않습니다
        raw=p.read_bytes();logo=LOGOS/(hashlib.sha256(raw).hexdigest()[:16]+p.suffix.lower())
        if not logo.exists():
            temp=logo.with_suffix('.'+uuid.uuid4().hex+'.tmp');temp.write_bytes(raw);temp.replace(logo)
        d['image']=str(logo)
    temp=FILE.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    temp.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8');temp.replace(FILE)
    return d
