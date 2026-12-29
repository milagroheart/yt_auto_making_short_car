from pathlib import Path
import json,os,re,time,uuid,subprocess as sp
from music import APP,FF,HIDE

BASE=APP.parent.parent if APP.parent.name.lower()=='dist' else APP.parent
# Music of every project is kept together in EXPORTS/music. Finished videos stay in each project's own Exports.
EXPORTS=(BASE/'Exports').resolve()
MUSIC=EXPORTS/'music'
INDEX=BASE/'BeatCut-Private'/'music-folders.json'
def folders():
    try:return [Path(d) for d in json.loads(INDEX.read_text('utf8')) if isinstance(d,str)]
    except (OSError,ValueError,TypeError):return []
def remember(folder):
    folder=Path(folder).resolve()
    dirs=folders()
    if folder in dirs:return
    INDEX.parent.mkdir(exist_ok=True,parents=True)
    tmp=INDEX.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(json.dumps([str(p) for p in dirs+[folder]],ensure_ascii=False),'utf8')
    tmp.replace(INDEX)
def catalog(output):
    rows={}
    dirs=[MUSIC,Path(output),APP.parent/'Exports',BASE/'dist'/'Exports',EXPORTS,BASE.parent/'Exports',BASE.parent,*folders()]
    for d in dict.fromkeys(dirs):
        try:
            for p in d.iterdir():
                if p.suffix.lower() not in ('.mp3','.wav','.flac','.m4a','.ogg','.aac') or p.name.lower()=='preview.wav':continue
                if not p.is_file():continue
                kind='기타 음원'
                if p.suffix.lower()=='.mp3' and (p.stem.startswith('Music_') or p.stem.endswith('_ElevenLabs')):kind='ElevenLabs'
                if p.stem.endswith('_LocalAI'):kind='로컬 AI 노래'   # sung songs made on this PC
                if p.suffix.lower()=='.wav' and p.stem.startswith('BeatCut_') and not p.stem.endswith('_mix'):kind='무료 작곡'
                if p.name.lower()=='ignition.mp3':kind='이전 프로젝트'
                rows[p.resolve()]=(p.stat().st_mtime,kind,p.resolve())
        except OSError:continue
    return sorted(rows.values(),reverse=True)
def seconds(path):
    """음원의 길이(초). 소리를 풀지 않고 파일 정보만 읽어서 빠릅니다. 읽을 수 없으면 None."""
    try:r=sp.run([FF,'-hide_banner','-nostdin','-i',str(path)],stdin=sp.DEVNULL,capture_output=True,creationflags=HIDE,timeout=20)
    except (OSError,sp.SubprocessError):return None
    m=re.search(rb'Duration: (\d+):(\d+):(\d+(?:\.\d+)?)',r.stderr)
    return int(m[1])*3600+int(m[2])*60+float(m[3]) if m else None
def clock(s):
    """초를 3:25 또는 1:02:03 모양으로 바꿉니다."""
    s=int(s);h,m=divmod(s//60,60);return f'{h}:{m:02}:{s%60:02}' if h else f'{m}:{s%60:02}'
def users(path):
    """이 음원을 쓰는 저장된 프로젝트의 이름. 지우기 전에 알려 줄 때 씁니다."""
    names=[]
    for f in (BASE/'Projects').glob('*/project.json'):
        try:
            d=json.loads(f.read_text('utf-8-sig'));tl=d.get('timeline') or {}
            used=[(d.get('edit') or {}).get('music'),*((d.get('vocals') or {}).get(k) for k in ('backing','stem')),tl.get('audio'),*(r.get('file') for r in tl.get('layers',[]))]
        except (OSError,ValueError,AttributeError):continue
        # 프로젝트에는 공용 음원이 상대 경로로 저장되므로 파일 이름으로 비교합니다. 프로젝트 안의 사본(Media)은 지워도 남습니다.
        if any(Path(u).name.lower()==path.name.lower() and Path(u).parts[:1]!=('Media',) for u in used if u):names.append(f.parent.name)
    return names
def trash(path):
    """파일을 휴지통으로 보냅니다. 실패하거나 취소하면 OSError."""
    import ctypes
    from ctypes import wintypes as wt
    class Op(ctypes.Structure):_fields_=[('hwnd',wt.HWND),('func',wt.UINT),('src',wt.LPCWSTR),('dst',wt.LPCWSTR),('flags',wt.WORD),('aborted',wt.BOOL),('maps',ctypes.c_void_p),('title',wt.LPCWSTR)]
    # 삭제(3) · 휴지통 사용(0x40) · 진행 창과 확인 창 없음(0x4,0x10) · 오류 창 없음(0x400) · 휴지통에 못 넣을 때만 Windows가 물어봄(0x4000)
    buf=ctypes.create_unicode_buffer(str(path)+'\0');op=Op(func=3,src=ctypes.cast(buf,wt.LPCWSTR),flags=0x40|0x4|0x10|0x400|0x4000)
    code=ctypes.WinDLL('shell32').SHFileOperationW(ctypes.byref(op))
    if code or op.aborted or Path(path).exists():raise OSError(f'휴지통으로 보내지 못했습니다 ({code}).')
