"""Convert one video into a new file: larger picture, more frames per second (up to 120), a clearer picture, or all of them.

This is separate from the editing. The original is never changed. New frames are drawn by RIFE, an AI program that runs on
the graphics card of this PC. It is stored in SharedTools/bin/rife and only the needed 12 MB of its large package are downloaded.
"""
import hashlib,math,re,shutil,subprocess as sp,tempfile,threading,time,uuid,zlib
from fractions import Fraction
from pathlib import Path
import cv2 as cv
import numpy as np
import quality,shared
from link_save import call
from music import FF,HIDE

SIZES={'크기 그대로':0,'1080p':1080,'1440p (2K)':1440,'2160p (4K)':2160}   # shorter side of the new picture
RATES={'프레임 그대로':0,'60fps':60,'120fps':120}
BASIC='기본 (빠름)'
METHODS={BASIC:None,**{'AI · '+k:m for k,m in quality.MODELS.items()}}
# Clearer picture at the same size. A poor 4K video holds far less detail than its size. It is made smaller first, to this
# shorter side, which removes noise and blur without losing real detail, and the AI then draws it large again.
CLEAR={'끄기':0,'보통':1080,'강하게 (많이 흐릴 때)':720}
HOME=shared.place('bin/rife',quality.WORK/'rife','rife-ncnn-vulkan*')
MODEL='rife-v4.6'
PACK='https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-windows.zip'
# Place of each needed file inside the package (first byte, packed size) and the checksum of the unpacked file.
PARTS={'rife-ncnn-vulkan.exe':(131127515,2201831,'4b970319db2814c82b15fceed8193151560a676a9eb63f20d4877be77b98f44f'),
 'vcomp140.dll':(431439140,91040,'54fe6b087528b33c2969143d811eb62f1bd49071d37de9db0745fc079764d698'),
 'rife-v4.6/flownet.bin':(421544908,9891608,'f334ed2260149ce0188a6dcf049844e8b0cdd912e01cbcfb63553157d2508958'),
 'rife-v4.6/flownet.param':(431436603,2461,'28df14d57a225725ee5386f52eba422488450d37c9f40800ed4f62e8ba846692'),
 'LICENSE':(135,641,'de18cbedb0c3b0d1eeb9ccac3988cdf69c21fa89039cd97dd8846cb68f661f81')}
BATCH=24
LARGE=4_000_000   # pixels. Larger pictures (4K) are drawn fewer at a time
STRIPS=(1,2,4,8)   # a graphics card that cannot draw a whole picture gets it in this many overlapping strips

# ---- the program that draws new frames
def tool():return next((p for p in (HOME/'rife-ncnn-vulkan.exe',HOME/'rife-ncnn-vulkan') if p.is_file()),None)
def installed():return tool() is not None and all((HOME/MODEL/n).is_file() for n in ('flownet.bin','flownet.param'))

def install(say=lambda s:None,check=lambda:None):
    HOME.mkdir(parents=True,exist_ok=True)
    for name,(start,size,want) in PARTS.items():
        dest=HOME/name
        if dest.is_file():continue
        dest.parent.mkdir(exist_ok=True);part=dest.with_name(uuid.uuid4().hex+'.part');failed=[]
        try:
            for way in (quality.by_windows,quality.by_python):
                try:
                    way(PACK,part,say,check,(start,start+size-1))
                    data=zlib.decompress(part.read_bytes(),-15)
                    if hashlib.sha256(data).hexdigest()!=want:raise OSError('받은 파일이 예상한 파일과 다릅니다.')
                    part.write_bytes(data);break
                except InterruptedError:raise
                except (OSError,zlib.error) as ex:failed.append(quality.reason(ex))
            else:raise ValueError('프레임 만들기 도구를 내려받지 못했습니다. 인터넷 연결을 확인하세요.\n원인: '+'\n'.join(failed))
            quality.move(part,dest,check)
        finally:quality.discard(part)

# ---- what will be made
def info(path):
    """Width, height, frames per second and number of frames, as the picture is shown."""
    v=cv.VideoCapture(str(path));ok,f=v.read();rate=v.get(cv.CAP_PROP_FPS);n=int(v.get(cv.CAP_PROP_FRAME_COUNT));v.release()
    if not ok or not 1<=rate<=1000 or n<1:raise ValueError('영상을 읽을 수 없습니다. '+Path(path).name)
    return f.shape[1],f.shape[0],rate,n

def steady(rate):
    """Exact frame rate. 29.97 is really 30000/1001."""
    for k in (24,25,30,48,50,60,90,100,120,240):
        for x in (Fraction(k),Fraction(k*1000,1001)):
            if abs(float(x)/rate-1)<.0004:return x
    return Fraction(rate).limit_denominator(1000)

def target(w,h,rate,size,fps):
    """New width, height and frame rate factor. None and 1 mean unchanged. Nothing is ever made smaller."""
    r=SIZES[size]/min(w,h);want=RATES[fps];near=max(1,round(rate))
    return ((round(w*r/2)*2,round(h*r/2)*2) if r>1.02 else None),(Fraction(want,near) if want>near*1.02 else Fraction(1))

# ---- frames
def read(path,rate,w,h,check):
    """All frames at an even rate. Phones record slightly uneven ones."""
    p=sp.Popen([FF,'-loglevel','error','-nostdin','-i',str(path),'-map','0:v:0','-vf',f'fps={rate}','-f','rawvideo','-pix_fmt','bgr24','pipe:1'],stdout=sp.PIPE,stderr=sp.DEVNULL,stdin=sp.DEVNULL,creationflags=HIDE)
    try:
        while True:
            check();b=p.stdout.read(w*h*3)
            if len(b)<w*h*3:break
            yield np.frombuffer(b,np.uint8).reshape(h,w,3)
    finally:
        if p.poll() is None:p.kill()
        p.stdout.close();p.wait()

def shrink(frames,side):
    """Smaller pictures for the AI to draw again, see CLEAR."""
    for f in frames:
        h,w=f.shape[:2];k=side/min(w,h);yield cv.resize(f,(round(w*k),round(h*k)),interpolation=cv.INTER_AREA) if k<1 else f

def larger(frames,size,model,tmp,check):
    """Frames in the new size."""
    if model is None:
        for f in frames:
            ratio=size[0]/f.shape[1];yield quality.crisp(cv.resize(quality.soften(f,1),size,interpolation=cv.INTER_CUBIC),ratio,1)
        return
    n=0;batch=BATCH//3 if size[0]*size[1]>LARGE else BATCH   # the AI's pictures are 4 times larger, so a few at a time
    while True:
        a=tmp/f'small{n}';b=tmp/f'large{n}';a.mkdir();got=0;n+=1
        for f in frames:
            quality.save(a/f'{got:04}.png',f);got+=1
            if got==batch:break
        if not got:return
        for p in quality.upscale(a,b,model,check):yield cv.resize(quality.load(p),size,interpolation=cv.INTER_AREA)
        shutil.rmtree(a,ignore_errors=True);shutil.rmtree(b,ignore_errors=True)

def cuts(frames):
    """True where a new scene starts between frame k and k+1. Mixing two scenes would give a broken picture."""
    small=[cv.cvtColor(cv.resize(f,(64,64),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY) for f in frames]
    d=[float(cv.absdiff(a,b).mean()) for a,b in zip(small,small[1:])]
    return [x>18 and x>3*float(np.median(d[max(0,k-4):k]+d[k+1:k+5] or [0])) for k,x in enumerate(d)]

def parts(length,n,align=32):
    """Start and end of n overlapping strips along the longer side."""
    if n==1:return [(0,length)]
    over=max(64,length//16);edge=[round(length*k/n) for k in range(n+1)]
    return [(max(0,(a-over)//align*align),min(length,b+over)) for a,b in zip(edge,edge[1:])]

def join(pieces,spots,shape,tall):
    """One picture from overlapping strips. The overlap fades from one strip to the next so that no seam is seen."""
    if len(pieces)==1:return pieces[0]
    out=np.zeros(shape,np.uint8);turn=(lambda x:x) if tall else (lambda x:x.swapaxes(0,1));o=turn(out);end=0
    for g,(a,b) in zip(pieces,spots):
        g=turn(g);same=end-a
        if same>0:
            k=((np.arange(same,dtype=np.float32)+.5)/same)[:,None,None]
            o[a:end]=np.rint(o[a:end]*(1-k)+g[:same]*k).astype(np.uint8);o[end:b]=g[same:]
        else:o[a:b]=g
        end=b
    return out

def draw(row,total,tmp,n,check):
    """Let the AI spread the pictures of row over total pictures, n strips each. Returns a reader, or the program's message as text."""
    h,w=row[0].shape[:2];tall=h>=w;spots=parts(max(h,w),n);dirs=[]
    for s,(x,y) in enumerate(spots):
        a=tmp/f'few{s}';b=tmp/f'many{s}'
        for d in (a,b):shutil.rmtree(d,ignore_errors=True);d.mkdir()
        for k,f in enumerate(row):check();quality.save(a/f'{k:05}.png',np.ascontiguousarray(f[x:y] if tall else f[:,x:y]))
        # One picture at a time on the card when it is large: two at once need twice the graphics memory.
        lines=[];code=call([tool(),'-i',a,'-o',b,'-m',HOME/MODEL,'-n',total,*(['-j','1:1:2'] if h*w>LARGE else [])],lines.append,check)
        text=' '.join(lines);made=len(list(b.glob('*.png')));shutil.rmtree(a,ignore_errors=True)
        if 'vkCreateInstance' in text or 'invalid gpu' in text:raise ValueError('이 PC의 그래픽카드에서 AI를 실행할 수 없습니다. 그래픽 드라이버를 업데이트해 보세요.')
        # When graphics memory runs out the program may still write (broken) pictures, so its messages count too.
        if code or made!=total or re.search(r'vk\w+ failed',text):return f'코드 {code}, 그림 {made}/{total}  {text[-200:]}'
        dirs.append(b)
    return lambda j:join([quality.load(b/f'{j+1:08}.png') for b in dirs],spots,row[0].shape,tall)

def smoother(frames,factor,tmp,check):
    """More frames per second. factor = new rate / old rate, for example 4 or 24/5."""
    p,q=factor.numerator,factor.denominator;frames=iter(frames);buf=[];end=False;ways=list(STRIPS);step=0
    while True:
        while not end and (not step or len(buf)<step+q):
            f=next(frames,None)
            if f is None:end=True
            else:
                buf.append(f)
                if not step:step=q*math.ceil((BATCH//2 if f.shape[0]*f.shape[1]>LARGE else BATCH)/q)
        if not buf:return
        # The program spreads its pictures evenly, so the number of inputs is a multiple of q.
        real=len(buf);take=step if not end else real;count=take*p//q if not end else round(real*factor)
        row=buf+[buf[-1]]*((-real)%q+q if end else 0)
        # Whole pictures first. If the card fails, smaller strips, which are then kept for the rest of the video.
        while True:
            made=draw(row,len(row)*p//q,tmp,ways[0],check)
            if callable(made):break
            ways.pop(0)
            if not ways:raise ValueError('새 프레임을 만들지 못했습니다. 그래픽 드라이버를 업데이트하거나 더 작은 크기로 해 보세요.\n'+made)
        cut=cuts(row)
        for j in range(count):
            at=Fraction(j*q,p);k=int(at);part=at-k
            if part==0:yield row[k]
            elif cut[k]:yield row[k+(part>=Fraction(1,2))]
            else:yield made(j)
        if end:return
        buf=buf[take:]

def convert(path,size,fps,method,clear,folder,progress=lambda done,total,left:None,check=lambda:None):
    """Make the new file and return its path. It appears only when complete."""
    w,h,rate,n=info(path);big,factor=target(w,h,rate,size,fps);side=CLEAR[clear]
    if not big and factor==1 and not side:raise ValueError('이미 고른 크기와 프레임 이상인 영상입니다.')
    base=steady(rate);new=base*factor;W,H=big or (w//2*2,h//2*2);total=max(1,round(n*factor))
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(folder).free<3*1024**3:raise ValueError('저장 공간이 3GB보다 적습니다. 공간을 비운 뒤 다시 시도하세요.')
    enc=None;start=time.time();done=0
    with tempfile.TemporaryDirectory(prefix='.convert-',dir=folder,ignore_cleanup_errors=True) as td:
        tmp=Path(td);silent=tmp/'picture.mp4';ready=tmp/'ready.mp4';source=read(path,base,w,h,check);frames=source
        if side:frames=larger(shrink(frames,side),(W,H),METHODS[method] or quality.MODELS['빠름'],tmp,check)
        elif big:frames=larger(frames,big,METHODS[method],tmp,check)
        elif (W,H)!=(w,h):frames=(f[:H,:W] for f in frames)
        if factor!=1:frames=smoother(frames,factor,tmp,check)
        try:
            enc=sp.Popen([FF,'-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(new),'-i','pipe:0','-vf','scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p',
                          '-c:v','libx264','-preset','veryfast','-crf','16','-g',str(max(12,round(new/2))),'-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-r',str(new),str(silent)],stdin=sp.PIPE,stderr=sp.DEVNULL,creationflags=HIDE)
            for f in frames:
                check();enc.stdin.write(np.ascontiguousarray(f).tobytes());done+=1
                if done%6==0:progress(done,max(total,done),(time.time()-start)/done*max(0,total-done))
            enc.stdin.close()
            if enc.wait() or not done:raise ValueError('영상을 저장하지 못했습니다.')
        except InterruptedError:raise   # cancelled by the user
        except OSError as ex:raise ValueError('영상을 저장하지 못했습니다. '+quality.reason(ex)) from ex
        finally:
            frames.close();source.close()
            if enc and enc.poll() is None:enc.kill();enc.wait()
        # AAC sound is copied as it is. Other kinds do not play everywhere inside an MP4, so they are converted.
        about=[];call([FF,'-hide_banner','-nostdin','-i',path],about.append,check)
        sound=['copy'] if any('Audio: aac' in x for x in about) else ['aac','-b:a','256k']
        if call([FF,'-loglevel','error','-nostdin','-y','-i',silent,'-i',path,'-map','0:v:0','-map','1:a:0?','-c:v','copy','-c:a',*sound,'-movflags','+faststart',ready],lambda s:None,check):raise ValueError('소리를 합치지 못했습니다.')
        v=cv.VideoCapture(str(ready));count=int(v.get(cv.CAP_PROP_FRAME_COUNT));v.release()
        if count!=done:raise ValueError('만든 영상의 프레임 수가 맞지 않습니다.')
        name=f'{Path(path).stem}_{min(W,H)}p_{round(new)}fps'+('_화질개선' if side else '');dest=folder/(name+'.mp4');k=2
        while dest.exists():dest=folder/f'{name} ({k}).mp4';k+=1
        quality.move(ready,dest,check)
    progress(done,done,0);return dest
