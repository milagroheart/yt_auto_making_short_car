from pathlib import Path
import json,os,time,uuid
from music import APP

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
