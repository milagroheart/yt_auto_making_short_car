"""Picture quality: simple correction while drawing, and AI enlargement that is made once per video and kept.

The original video is never changed. AI copies are stored next to the program in BeatCut-AI/Videos, and have the same frames
as the original, so a timeline works with either of them.
"""
import hashlib,math,os,shutil,subprocess as sp,tempfile,time,urllib.request,uuid,zipfile
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
import shared
from music import FF,HIDE
from tracks import BASE

AI='AI 업스케일'
MODES=('끔','기본 · 약하게','기본 · 보통','기본 · 강하게',AI)
LEVEL={MODES[1]:.5,MODES[2]:1,MODES[3]:1.6,AI:1}   # videos without an AI copy get the normal correction
WORK=BASE/'BeatCut-AI'   # own data of BeatCut: AI copies, temporary files and logs. It never goes into the shared folder.
HOME=shared.place('bin/realesrgan',WORK,'realesrgan-ncnn-vulkan*')   # the program, usable by other projects too
TOOL='https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip'
TOOL_HASH='abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d'
SMALL='https://raw.githubusercontent.com/upscayl/custom-models/4b6d2cfa59c7442af115dfc6e50fd8d7d40b96ef/models/'
SMALL_HASH={'RealESRGAN_General_x4_v3.param':'22174924330297357434ad21ed0af7f4b820008d2a502b492754d130d4142714',
            'RealESRGAN_General_x4_v3.bin':'85ee266b632a765a725425ba6a5620c088c8aa2939a03063b2d83b3462724cc1'}
MODELS={'빠름':'RealESRGAN_General_x4_v3','고화질 (매우 느림)':'realesrgan-x4plus'}
BATCH=24   # frames handed to the AI at a time

# ---- simple correction
def soften(img,level):
    """Remove fine noise and colour blotches but keep edges."""
    y=cv.cvtColor(img,cv.COLOR_BGR2YCrCb);a,b,c=cv.split(y);h,w=a.shape
    a=cv.bilateralFilter(a,5,5+7*level,2)
    b,c=(cv.resize(cv.GaussianBlur(cv.resize(v,(max(1,w//2),max(1,h//2)),interpolation=cv.INTER_AREA),(0,0),.6+.5*level),(w,h),interpolation=cv.INTER_LINEAR) for v in (b,c))
    return cv.cvtColor(cv.merge([a,b,c]),cv.COLOR_YCrCb2BGR)

def crisp(img,ratio,level):
    """Sharpen after resizing. The more a picture was enlarged, the wider its soft edges are."""
    sigma=max(.8,min(2.6,.75*ratio));soft=cv.GaussianBlur(img,(0,0),sigma);k=(.65 if ratio>1 else .3)*level
    return cv.addWeighted(img,1+k,soft,-k,0)

# ---- AI copies
def tool():
    return next((p for p in (HOME/'realesrgan-ncnn-vulkan.exe',HOME/'realesrgan-ncnn-vulkan') if p.is_file()),None)

def installed():
    return tool() is not None and any(has(m) for m in MODELS.values())

def has(model):return all((HOME/'models'/(model+s)).is_file() for s in ('.param','.bin'))

def target(w,h,side=1080):
    """Size of the AI copy, or None when the video is already large enough. side = shorter side of the finished video."""
    # A wide video is cropped to its full height, so it needs 1920 lines. A tall one needs 1080 columns.
    # 4K 출력(side=2160)이면 세로 영상은 2160×3840까지 키웁니다. 가로 영상은 그대로 두면 파일이 8K에 가까워져 1080용 크기를 같이 씁니다.
    k=2 if side>1080 and w<h else 1;r=min(4,1920/h if w>=h else k*max(1080/w,1920/h))
    return None if r<1.05 else (round(w*r/2)*2,round(h*r/2)*2)

@lru_cache(256)
def _name(path,size,stamp):
    # Projects keep their own copy of a video with the same name, size and time, so both find the same AI copy.
    return hashlib.sha256(f'{Path(path).name}|{size}|{stamp}'.encode()).hexdigest()[:20]

def copy_of(path,side=1080,size=None):
    """Where the AI copy of a video belongs. 4K용 사본은 이름 끝에 -4k가 붙습니다. size = 원본의 (폭, 높이). 가로 영상은 4K에서도 1080용 사본을 씁니다."""
    big=side>1080 and not (size and size[0]>=size[1])
    s=os.stat(path);return WORK/'Videos'/(_name(str(path),s.st_size,int(s.st_mtime))+('-4k' if big else '')+'.mp4')

def source(path,mode,side=1080):
    """File to read pictures from, and whether it is an AI copy. side에 맞는 사본을 먼저 찾고, 없으면 다른 크기의 사본을 씁니다."""
    if mode==AI:
        for want in ((2160,1080) if side>1080 else (1080,2160)):
            try:
                p=copy_of(path,want)
                if p.is_file():return str(p),True
            except OSError:pass
    return str(path),False

def reason(ex):
    """The real cause of a failed download, short enough for the window."""
    return f"{type(ex).__name__}: {getattr(ex,'reason',None) or ex}"[:200]

def move(src,dst,check=lambda:None,wait=20):
    """Rename a new file or folder. Virus scanners hold fresh downloads for a moment, so try again for a while."""
    end=time.monotonic()+wait
    while True:
        try:return os.replace(src,dst)
        except PermissionError as ex:
            if time.monotonic()>end:
                raise ValueError(f'백신이나 다른 프로그램이 새로 받은 파일을 사용하고 있어 저장하지 못했습니다. 잠시 뒤 다시 하세요. 계속 같으면 백신에서 이 폴더를 예외로 추가하세요.\n{Path(dst).parent}\n원인: {reason(ex)}') from ex
        check();time.sleep(.3)

def discard(path):
    """Delete a temporary file. One that is still in use must not spoil a finished download."""
    for _ in range(10):
        try:return Path(path).unlink(missing_ok=True)
        except OSError:time.sleep(.2)

def by_windows(url,part,say,check,span=None):
    """Download with the curl program of Windows. It fetches missing root certificates itself, which Python cannot do.
    span = first and last byte when only a piece of the file is wanted."""
    exe=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'/'curl.exe'
    if not exe.is_file():raise OSError('curl 없음')
    log=part.with_suffix('.log')
    try:
        with open(log,'wb') as f:p=sp.Popen([str(exe),'-fsSL','--connect-timeout','30',*(['-r','%d-%d'%span] if span else []),'-o',str(part),url],stdout=f,stderr=f,stdin=sp.DEVNULL,creationflags=HIDE)
        try:
            while True:
                try:code=p.wait(.3);break
                except sp.TimeoutExpired:check();say(f'내려받는 중 {part.stat().st_size/1e6 if part.exists() else 0:.0f}MB')
        finally:
            if p.poll() is None:p.kill();p.wait()
        if code:raise OSError(f'curl {code} '+' '.join(log.read_text(errors='replace').split())[:150])
    finally:discard(log)

def by_python(url,part,say,check,span=None):
    done=0
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0',**({'Range':'bytes=%d-%d'%span} if span else {})}),timeout=60) as r,open(part,'wb') as f:
        while data:=r.read(1<<18):check();f.write(data);done+=len(data);say(f'내려받는 중 {done/1e6:.0f}MB')

def fetch(url,want,dest,say,check):
    """Download a file and accept it only when it is exactly the expected one."""
    dest.parent.mkdir(parents=True,exist_ok=True);part=dest.with_name(dest.name+'.'+uuid.uuid4().hex+'.part');failed=[]
    try:
        for way in (by_windows,by_python):
            try:
                way(url,part,say,check)
                if hashlib.sha256(part.read_bytes()).hexdigest()!=want:raise OSError('받은 파일이 예상한 파일과 다릅니다.')
                break
            except InterruptedError:raise
            except OSError as ex:failed.append(reason(ex))
        else:raise ValueError('\n'.join(failed))
        move(part,dest,check)
    finally:discard(part)

def install(say=lambda s:None,check=lambda:None,file=None):
    """Put the AI program into the shared folder. file = the same zip, downloaded by hand."""
    HOME.mkdir(parents=True,exist_ok=True);pack=HOME/'download.zip'
    try:
        if file:
            if hashlib.sha256(Path(file).read_bytes()).hexdigest()!=TOOL_HASH:raise ValueError('이 파일이 아닙니다. '+TOOL.rsplit('/',1)[1]+' 파일을 선택하세요.')
        else:
            try:fetch(TOOL,TOOL_HASH,pack,say,check)
            except ValueError as ex:raise ValueError(f'내려받지 못했습니다. 아래 주소에서 직접 받아 zip으로 설치하세요.\n{TOOL}\n원인: {ex}') from ex
        say('압축 푸는 중')
        with zipfile.ZipFile(file or pack) as z:
            for n in z.namelist():
                # Only the program, its library and the model for real pictures are needed.
                if n in ('realesrgan-ncnn-vulkan.exe','vcomp140.dll') or n.startswith('models/realesrgan-x4plus.'):
                    p=HOME/n;p.parent.mkdir(exist_ok=True);p.write_bytes(z.read(n))
    finally:discard(pack)
    try:
        for n,want in SMALL_HASH.items():
            if not (HOME/'models'/n).is_file():fetch(SMALL+n,want,HOME/'models'/n,say,check)
    except InterruptedError:raise
    except (OSError,ValueError):say('빠른 모델은 받지 못했습니다. 고화질 모델만 쓸 수 있습니다.');time.sleep(1.5)

def test(check=lambda:None):
    """Try the AI on a tiny picture, so a missing graphics driver shows up right after installing."""
    model=next(m for m in MODELS.values() if has(m));WORK.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='work-',dir=WORK,ignore_cleanup_errors=True) as td:
        a=Path(td)/'in';a.mkdir();save(a/'0000.png',np.full((32,32,3),128,np.uint8));upscale(a,Path(td)/'out',model,check)

# OpenCV's own imwrite and imread fail on Windows without a word when a folder name is Korean. So Python handles the file itself.
def save(path,img):Path(path).write_bytes(cv.imencode('.png',img,[cv.IMWRITE_PNG_COMPRESSION,1])[1].tobytes())
def load(path):
    img=cv.imdecode(np.frombuffer(Path(path).read_bytes(),np.uint8),cv.IMREAD_COLOR)
    if img is None:raise ValueError('AI가 만든 그림을 읽지 못했습니다.')
    return img

def upscale(folder,out,model,check):
    """Run the AI program on a folder of pictures."""
    out.mkdir();log=out.parent/'log.txt'
    with open(log,'wb') as f:
        try:p=sp.Popen([str(tool()),'-i',str(folder),'-o',str(out),'-n',model,'-s','4','-f','jpg','-m',str(HOME/'models')],stdout=f,stderr=f,stdin=sp.DEVNULL,cwd=str(HOME),creationflags=HIDE)
        except OSError as ex:raise ValueError('AI 프로그램을 실행할 수 없습니다. 백신이 막았는지 확인하세요.') from ex
        try:
            while True:
                try:code=p.wait(.2);break
                except sp.TimeoutExpired:check()
        finally:
            if p.poll() is None:p.kill();p.wait()
    made=sorted(out.glob('*.jpg'))
    if code or len(made)!=len(list(folder.iterdir())):
        text=log.read_text(errors='replace')
        if 'gpu' in text.lower() and 'invalid' in text.lower() or 'vkCreateInstance' in text:raise ValueError('이 PC의 그래픽카드에서 AI를 실행할 수 없습니다. 그래픽 드라이버를 업데이트해 보세요.')
        raise ValueError('AI 변환에 실패했습니다. 그래픽 드라이버를 업데이트하거나 다른 모델을 골라 보세요.')
    return made

def convert(path,model,progress=lambda done,total,left:None,check=lambda:None,side=1080):
    """Make the AI copy of one video. It appears only when complete. side = 완성 영상의 짧은 변. 2160이면 4K용 사본을 만듭니다."""
    path=str(path);cap=cv.VideoCapture(path);rate=cap.get(cv.CAP_PROP_FPS);total=int(cap.get(cv.CAP_PROP_FRAME_COUNT))
    dest=copy_of(path,side,(int(cap.get(cv.CAP_PROP_FRAME_WIDTH)),int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))));dest.parent.mkdir(parents=True,exist_ok=True);part=dest.with_name(dest.stem+'.'+uuid.uuid4().hex[:6]+'.part.mp4');enc=None;size=None;done=0;start=time.time()
    try:
        if shutil.disk_usage(dest.parent).free<2*1024**3:raise ValueError('저장 공간이 2GB보다 적습니다. 공간을 비운 뒤 다시 시도하세요.')
        with tempfile.TemporaryDirectory(prefix='work-',dir=WORK,ignore_cleanup_errors=True) as td:
            for n in range(0,total,BATCH):
                a=Path(td)/f'in{n}';b=Path(td)/f'out{n}';a.mkdir();got=0
                for k in range(min(BATCH,total-n)):
                    check();ok,f=cap.read()
                    if not ok:break
                    size=size or target(f.shape[1],f.shape[0],side)
                    if size is None:raise ValueError('이미 충분히 큰 영상입니다.')
                    save(a/f'{k:04}.png',f);got+=1
                if not got:break
                if enc is None:
                    # Many key frames keep jumping between scenes fast.
                    enc=sp.Popen([FF,'-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{size[0]}x{size[1]}','-r',f'{rate:.6f}','-i','pipe:0','-an',
                        '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','15','-g','15','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',str(part)],stdin=sp.PIPE,creationflags=HIDE)
                for p in upscale(a,b,model,check):
                    g=cv.resize(load(p),size,interpolation=cv.INTER_AREA);enc.stdin.write(g.tobytes());done+=1
                shutil.rmtree(a,ignore_errors=True);shutil.rmtree(b,ignore_errors=True)
                progress(done,total,(time.time()-start)/done*(total-done))
            if not done:raise ValueError('영상을 읽을 수 없습니다. '+Path(path).name)
            for _ in range(total-done):enc.stdin.write(g.tobytes())   # some files promise more frames than they have
            enc.stdin.close()
            if enc.wait():raise ValueError('변환한 영상을 저장하지 못했습니다.')
        v=cv.VideoCapture(str(part));count=int(v.get(cv.CAP_PROP_FRAME_COUNT));v.release()
        if count!=total:raise ValueError('변환한 영상의 프레임 수가 맞지 않습니다.')
        move(part,dest,check)
    finally:
        cap.release()
        if enc and enc.poll() is None:enc.kill();enc.wait()
        part.unlink(missing_ok=True)
    return dest
