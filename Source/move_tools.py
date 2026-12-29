"""예전 위치(BeatCut-AI, BeatCut-Tools)에 받아 둔 외부 도구와 AI 모델을 공유 폴더로 옮깁니다. Move_To_SharedTools.bat이 실행합니다.

순서: 새 자리에 임시 이름으로 복사 → 파일 수와 크기 확인 → 이름 바꾸기 → 원본 지우기. 중간에 멈춰도 원본은 남고 다시 실행하면 됩니다.
AI 변환 영상(BeatCut-AI/Videos), 기록, 프로젝트는 옮기지 않습니다. 새 자리에 이미 있으면 덮어쓰지 않고 원본도 그대로 둡니다.
"""
import os,shutil,stat,sys
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
AI,TOOLS=BASE/'BeatCut-AI',BASE/'BeatCut-Tools'
SHARE=BASE/'SharedTools' if (BASE/'SharedTools').is_dir() or not Path('E:/SharedTools').is_dir() else Path('E:/SharedTools')   # shared.store와 같은 규칙
# 이름, 새 자리, 옮길 것 [(원본, 새 자리 안의 이름)]
def plan():
    models=sorted((AI/'models').glob('[rR]eal*')) if (AI/'models').is_dir() else []
    yield 'AI 업스케일 (Real-ESRGAN)','bin/realesrgan',[(AI/'realesrgan-ncnn-vulkan.exe','realesrgan-ncnn-vulkan.exe'),(AI/'vcomp140.dll','vcomp140.dll'),*((p,'models/'+p.name) for p in models)]
    yield '프레임 늘리기 (RIFE)','bin/rife',[(AI/'rife','')]
    yield '로컬 노래 (ACE-Step)','bin/acestep',[(AI/'acestep','')]
    yield '링크 저장 (yt-dlp, Deno)','bin/link-tools',[*((p,p.name) for p in sorted(TOOLS.glob('yt-dlp-*'))),(TOOLS/'deno.exe','deno.exe')]
    yield '추가 장면 (HyperFrames, Node.js)','bin/hyperframes',[(TOOLS/'hyperframes','')]
    for n,t in (('yolo11n-seg.onnx','자동차 찾기 모델'),('plate-yolov9t-640.onnx','번호판 찾기 모델')):yield t,'models/'+n,[(AI/'models'/n,'')]
OWN={'last-run.txt':'song-last-run.txt','last-error.txt':None,'designs.json':'designs.json'}   # BeatCut의 기록은 BeatCut-AI에 남깁니다

def far(p):
    """Windows에서 260자가 넘는 경로도 다룰 수 있는 이름."""
    return '\\\\?\\'+str(p) if os.name=='nt' else str(p)
def files(p):
    """폴더 안의 모든 파일과 크기. 파일 하나면 이름은 빈칸입니다."""
    p=far(p)
    if os.path.isfile(p):return {'':os.path.getsize(p)}
    return {os.path.relpath(os.path.join(d,n),p):os.path.getsize(os.path.join(d,n)) for d,_,names in os.walk(p) for n in names}
def erase(p):
    def again(f,q,_):os.chmod(q,stat.S_IWRITE);f(q)   # 읽기 전용 파일
    p=far(p)
    if os.path.isdir(p) and not os.path.islink(p):shutil.rmtree(p,onerror=again)
    elif os.path.exists(p):os.remove(p)

def keep_records():
    """기록 파일은 공유 폴더로 가지 않게 먼저 BeatCut-AI에 옮겨 둡니다."""
    for d,names in ((AI/'acestep',('last-run.txt','last-error.txt')),(TOOLS/'hyperframes',('designs.json','last-error.txt'))):
        for n in names:
            new=OWN[n] or ('song-' if d.name=='acestep' else 'scene-')+n
            if (d/n).is_file() and not (AI/new).exists():AI.mkdir(exist_ok=True);shutil.move(str(d/n),str(AI/new))

def move(title,name,rows):
    rows=[(a,b) for a,b in rows if a.exists()]
    if not rows:return None
    dest=SHARE/name
    if dest.exists():print(f'- {title}: 공유 폴더에 이미 있어 건너뜁니다. 원본은 그대로 둡니다.');return False
    size=sum(sum(files(a).values()) for a,_ in rows);SHARE.mkdir(exist_ok=True)
    if shutil.disk_usage(SHARE).free<size+1e9:raise OSError(f'공유 폴더의 남은 공간이 부족합니다. {size/1e9+1:.1f}GB 이상 비워 주세요.')
    print(f'- {title}: {size/1e6:,.0f}MB 옮기는 중...',flush=True)
    new=dest.with_name('moving-'+dest.name);erase(new);dest.parent.mkdir(parents=True,exist_ok=True)
    for a,b in rows:
        to=new/b if b else new;to.parent.mkdir(parents=True,exist_ok=True)
        if a.is_dir():shutil.copytree(far(a),far(to),symlinks=True,dirs_exist_ok=True)
        else:shutil.copy2(far(a),far(to))
        if files(a)!=files(to):raise OSError('복사한 파일이 원본과 다릅니다.')
    os.replace(far(new),far(dest))
    try:
        for a,_ in rows:erase(a)
    except OSError as ex:print('  옮겼지만 원본 일부를 지우지 못했습니다. 나중에 직접 지워도 됩니다.',ex)
    return True

GUIDE='''공유 폴더의 외부 도구와 AI 모델

BeatCut이 설치한 것입니다. 다른 프로젝트에서도 아래 위치를 그대로 쓰면 됩니다.
지우거나 이름을 바꾸면 BeatCut에서 다시 내려받습니다.

bin\\realesrgan      Real-ESRGAN: 영상과 사진을 AI로 키우기 (모델은 그 안의 models)
bin\\rife            RIFE: 영상의 프레임 늘리기
bin\\acestep         ACE-Step 1.5: 노래와 배경음악 만들기 (모델은 그 안의 models)
bin\\link-tools      yt-dlp와 Deno: 링크로 영상 받기. yt-dlp 폴더 이름은 업데이트하면 바뀝니다.
bin\\hyperframes     Node.js, HyperFrames, ffprobe: HTML로 영상 만들기
models\\yolo11n-seg.onnx          자동차와 사물 찾기 (AGPL-3.0, 배포하거나 판매할 때 조건 확인)
models\\plate-yolov9t-640.onnx    번호판 찾기 (MIT)
'''

def main():
    exe=BASE/'dist'/'BeatCut'/'BeatCut.exe'
    if exe.is_file():
        try:open(exe,'ab').close()
        except OSError:print('BeatCut이 켜져 있습니다. 모두 닫고 다시 실행하세요.');return 1
        # 예전 프로그램은 새 위치를 모르므로 먼저 빌드해야 합니다.
        if exe.stat().st_mtime<(BASE/'Source'/'shared.py').stat().st_mtime:print('먼저 Build_BeatCut_Claude.bat으로 다시 빌드한 뒤 실행하세요. 아무것도 옮기지 않았습니다.');return 1
    print('공유 폴더:',SHARE);done=[]
    try:
        keep_records()
        for row in plan():done.append(move(*row))
    except OSError as ex:print('\n멈췄습니다. 옮기지 못한 원본은 그대로 있습니다.\n원인:',ex);return 1
    if True in done:(SHARE/'도구 목록.txt').write_text(GUIDE,'utf-8-sig')
    for p in (AI/'models',TOOLS):
        try:p.rmdir()   # 비어 있을 때만 지워집니다
        except OSError:pass
    print('\n끝났습니다.' if any(d is not None for d in done) else '\n옮길 것이 없습니다.');return 0
if __name__=='__main__':sys.exit(main())
