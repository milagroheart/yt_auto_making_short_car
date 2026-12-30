"""안 쓰는 파일 정리: 프로젝트 폴더에서 지금 편집에 쓰지 않는 파일을 찾습니다. 창은 cleanup_ui.py에 있습니다.

프로젝트에 적힌 글자를 모두 경로로 보고 견주므로, 파일을 쓰는 새 기능이 생겨도 그 파일은 '쓰는 중'으로 남습니다.
찾는 곳은 Media, Timeline, Exports의 완성 영상(BeatCut_*.mp4)뿐입니다. 가사, 링크로 저장한 영상, 공용 음악(Exports/music)은 건드리지 않습니다.
"""
import json,os
from pathlib import Path
from tracks import trash

MEDIA='추가했던 영상 · 음악';CACHE='이전 편집의 임시 파일';VIDEO='완성 영상'
KINDS=(MEDIA,CACHE,VIDEO)

def words(x):
    """설정 안에 들어 있는 모든 글자."""
    if isinstance(x,dict):
        for v in x.values():yield from words(v)
    elif isinstance(x,(list,tuple)):
        for v in x:yield from words(v)
    elif isinstance(x,(str,Path)) and str(x):yield str(x)

def key(p):return os.path.normcase(os.path.normpath(p))

def used(folder,*states):
    """쓰는 파일과 폴더. 상대 경로는 프로젝트 폴더를 기준으로 봅니다."""
    return {key(os.path.join(folder,s)) for state in states for s in words(state)}

def size(p):
    try:return sum(f.stat().st_size for f in p.rglob('*') if f.is_file()) if p.is_dir() else p.stat().st_size
    except OSError:return 0

def find(file,state):
    """안 쓰는 것의 목록 [(종류, 함께 지울 경로들, 크기, 수정 시각)]. file = project.json, state = 지금 화면의 설정.
    project.json을 읽지 못하면 오류를 내고 아무것도 고르지 않습니다."""
    folder=file.parent;keep=used(folder,json.loads(file.read_text('utf-8-sig')),state);rows=[]
    def add(kind,*paths):
        if any(key(p) in keep for p in paths):return
        try:rows.append((kind,paths,sum(map(size,paths)),paths[0].stat().st_mtime))
        except OSError:pass   # 그사이 없어진 파일
    media=folder/'Media'
    if media.is_dir():
        for p in media.rglob('*'):
            if p.is_file():add(MEDIA,p)
    # 자동 배치가 만든 노래와 추가 장면만 봅니다. 다시 만들 때 바로 전 것까지 남기므로 그것이 여기에 나옵니다
    for pattern in ('track_*.wav','film_*'):
        for p in (folder/'Timeline').glob(pattern):add(CACHE,p)
    for p in (folder/'Exports').glob('BeatCut_*.mp4'):   # 같은 이름의 json은 그 영상의 편집 기록
        note=p.with_suffix('.json');add(VIDEO,p,*([note] if note.is_file() else []))
    return sorted(rows,key=lambda r:(KINDS.index(r[0]),-r[2]))

def remove(file,state,chosen):
    """고른 것을 휴지통으로 보냅니다. 보내기 직전에 다시 확인해 그사이 쓰게 된 파일은 남깁니다. (보낸 크기, 보내지 못한 이름들)"""
    free={r[1][0]:r for r in find(file,state)};done=0;failed=[]
    for first in chosen:
        row=free.get(first)
        if not row:failed.append(first.name);continue
        try:
            for p in row[1]:trash(p)
        except OSError:failed.append(first.name);continue
        done+=row[2]
        if row[0]==MEDIA and first.parent!=file.parent/'Media':
            try:first.parent.rmdir()   # 비어 있을 때만 지워집니다
            except OSError:pass
    return done,failed
