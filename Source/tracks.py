from pathlib import Path,PureWindowsPath
import glob,json,os,re,time,uuid,subprocess as sp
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
# 파일 이름 끝의 종류 표시. 이름을 바꿔도 남겨서 종류와 노래 만들기 창의 목록이 그대로 유지됩니다
TAILS='_ElevenLabs_mix','_ElevenLabs','_LocalAI','_무료작곡'
EXTRA='.lyrics.txt','.song.json','.stems.zip'   # 음원 옆에 같은 이름으로 있는 가사, 설정, 분리한 소리
def kind_of(p):
    """파일 이름으로 정하는 음원의 종류."""
    kind='기타 음원'
    if p.suffix.lower()=='.mp3' and (p.stem.startswith('Music_') or p.stem.endswith('_ElevenLabs')):kind='ElevenLabs'
    if p.stem.endswith('_LocalAI'):kind='로컬 AI 노래'   # sung songs made on this PC
    if p.suffix.lower()=='.wav' and (p.stem.startswith('BeatCut_') and not p.stem.endswith('_mix') or p.stem.endswith('_무료작곡')):kind='무료 작곡'
    if p.name.lower()=='ignition.mp3':kind='이전 프로젝트'
    return kind
def catalog(output):
    rows={}
    dirs=[MUSIC,Path(output),APP.parent/'Exports',BASE/'dist'/'Exports',EXPORTS,BASE.parent/'Exports',BASE.parent,*folders()]
    for d in dict.fromkeys(dirs):
        try:
            for p in d.iterdir():
                if p.suffix.lower() not in ('.mp3','.wav','.flac','.m4a','.ogg','.aac') or p.name.lower()=='preview.wav':continue
                if not p.is_file():continue
                rows[p.resolve()]=(p.stat().st_mtime,kind_of(p),p.resolve())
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
def users(*paths):
    """이 음원들을 쓰는 저장된 프로젝트의 이름. 지우기 전에 알려 줄 때 씁니다."""
    names=[];wanted={p.name.lower() for p in paths}
    for f in (BASE/'Projects').glob('*/project.json'):
        try:
            d=json.loads(f.read_text('utf-8-sig'));tl=d.get('timeline') or {}
            used=[(d.get('edit') or {}).get('music'),*((d.get('vocals') or {}).get(k) for k in ('backing','stem')),tl.get('audio'),*(r.get('file') for r in tl.get('layers',[]))]
        except (OSError,ValueError,AttributeError):continue
        # 프로젝트에는 공용 음원이 상대 경로로 저장되므로 파일 이름으로 비교합니다. 프로젝트 안의 사본(Media)은 지워도 남습니다.
        if any(Path(u).name.lower() in wanted and Path(u).parts[:1]!=('Media',) for u in used if u):names.append(f.parent.name)
    return names
def split(path):
    """(바꿀 수 있는 이름, 그대로 둘 종류 표시). 앞부분으로 종류를 알던 파일에는 이름을 바꿀 때 끝에 표시를 붙입니다."""
    for t in TAILS:
        if path.stem.endswith(t) and path.stem!=t:return path.stem[:-len(t)],t
    return path.stem,{'ElevenLabs':'_ElevenLabs','무료 작곡':'_무료작곡'}.get(kind_of(path),'')
def rename(path,name):
    """음원과 딸린 파일(EXTRA)의 이름을 함께 바꾸고 새 경로를 돌려줍니다. 쓸 수 없는 이름은 ValueError, 실패하면 모두 되돌리고 OSError."""
    old,tail=split(path);name=name.strip()
    if name.lower().endswith(path.suffix.lower()):name=name[:-len(path.suffix)].rstrip()   # 확장자나 종류 표시까지 적은 경우
    if tail and name.endswith(tail):name=name[:-len(tail)]
    if name==old:return path
    new=path.with_name('x'+path.suffix) if not name else path.parent/(name+tail+path.suffix)
    if not name or len(name)>150 or re.search(r'[<>:"/\\|?*\x00-\x1f]',name) or PureWindowsPath(new.name).is_reserved() or new.name.lower()=='preview.wav':raise ValueError('파일 이름으로 쓸 수 없습니다. 다른 이름을 입력하세요.')
    # 지운 노래의 가사나 설정이 새 이름으로 남아 있어도 막습니다. 다른 노래의 설정과 섞이지 않게 합니다
    if new.name.lower()!=path.name.lower() and any(new.with_suffix(e).exists() for e in (new.suffix,*EXTRA)):raise ValueError('같은 이름의 파일이 이미 있습니다. 다른 이름을 입력하세요.')
    done=[]
    try:
        for e in (path.suffix,*EXTRA):
            a,b=path.with_suffix(e),new.with_suffix(e)
            if e==path.suffix or a.is_file():a.rename(b);done.append((a,b))
    except OSError:
        for a,b in reversed(done):b.rename(a)
        raise
    try:keep_paid(path,new)
    except (OSError,ValueError,AttributeError):pass   # 목록의 연결만 못 남긴 것이라 이름 변경은 그대로 둡니다
    return new
def save_json(f,data,indent=None):
    tmp=f.with_suffix('.'+uuid.uuid4().hex+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=indent),'utf8');tmp.replace(f)
def keep_paid(old,new):
    """로컬 노래와 그 노래로 만든 ElevenLabs 노래는 이름으로 이어져 있습니다. 이름이 바뀌면 .song.json의 paid에 적어 이어 둡니다 (local_song.paid)."""
    if old.stem.endswith('_LocalAI'):
        f=new.with_suffix('.song.json');names=[p.name for p in new.parent.glob(glob.escape(old.stem)+'_*') if p.stem.endswith(TAILS[:2])]
        if names and f.is_file():d=json.loads(f.read_text('utf8'));d['paid']=sorted({*d.get('paid',[]),*names});save_json(f,d)
    elif old.stem.endswith(TAILS[:2]):
        for f in new.parent.glob('*_LocalAI.song.json'):
            try:d=json.loads(f.read_text('utf8'));names=d.get('paid',[])
            except (OSError,ValueError,AttributeError):continue
            if old.name in names or old.stem.startswith(f.name[:-len('.song.json')]+'_'):d['paid']=sorted({*names,new.name}-{old.name});save_json(f,d)
def swap(x,change):
    """자료 안의 모든 글자에 change를 적용한 새 자료."""
    if isinstance(x,dict):return {k:swap(v,change) for k,v in x.items()}
    if isinstance(x,list):return [swap(v,change) for v in x]
    return change(x) if isinstance(x,str) else x
def relink(old,new,skip=None):
    """저장된 모든 프로젝트에서 음원의 옛 경로를 새 경로로 바꿉니다. skip = 지금 열려 있는 project.json. 고치지 못한 프로젝트 이름을 돌려줍니다."""
    failed=[]
    for f in (BASE/'Projects').glob('*/project.json'):
        if skip and f.resolve()==Path(skip).resolve():continue
        folder=f.parent.resolve()
        def change(s):
            if not s.lower().endswith(old.name.lower()):return s
            p=Path(s);at=(folder/p).resolve()   # 절대 경로이면 그대로입니다
            if at!=old:   # 공용 음원은 projects.paths와 같은 순서로 찾습니다
                if p.is_absolute() or p.parts[:1]!=('Exports',) or at.is_file():return s
                at=EXPORTS.joinpath(*p.parts[1:]).resolve()
                if at!=old and (at.is_file() or (MUSIC/p.name).resolve()!=old):return s
            if p.is_absolute():return str(new)
            return new.relative_to(folder).as_posix() if new.is_relative_to(folder) else 'Exports/'+new.relative_to(EXPORTS).as_posix()
        try:
            data=json.loads(f.read_text('utf-8-sig'));fixed=swap(data,change)
            if fixed!=data:save_json(f,fixed,2)
        except (OSError,ValueError):failed.append(f.parent.name)
    return failed
def trash(path):
    """파일을 휴지통으로 보냅니다. 실패하거나 취소하면 OSError."""
    import ctypes
    from ctypes import wintypes as wt
    class Op(ctypes.Structure):_fields_=[('hwnd',wt.HWND),('func',wt.UINT),('src',wt.LPCWSTR),('dst',wt.LPCWSTR),('flags',wt.WORD),('aborted',wt.BOOL),('maps',ctypes.c_void_p),('title',wt.LPCWSTR)]
    # 삭제(3) · 휴지통 사용(0x40) · 진행 창과 확인 창 없음(0x4,0x10) · 오류 창 없음(0x400) · 휴지통에 못 넣을 때만 Windows가 물어봄(0x4000)
    buf=ctypes.create_unicode_buffer(str(path)+'\0');op=Op(func=3,src=ctypes.cast(buf,wt.LPCWSTR),flags=0x40|0x4|0x10|0x400|0x4000)
    code=ctypes.WinDLL('shell32').SHFileOperationW(ctypes.byref(op))
    if code or op.aborted or Path(path).exists():raise OSError(f'휴지통으로 보내지 못했습니다 ({code}).')
