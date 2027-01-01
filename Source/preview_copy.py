"""미리보기용 작은 사본. 4K 원본은 한 장을 읽는 데 오래 걸려 타임라인 재생 준비가 느렸습니다.

편집 창이 열려 있는 동안 뒤에서 영상마다 한 번만 만들고 .cache/preview에 둡니다. 원본과 프레임 번호가 같아서 클립 위치를 그대로 씁니다.
완성 영상은 이 사본을 쓰지 않습니다. 폴더를 지워도 다음에 다시 만듭니다.
"""
import os,subprocess as sp,threading,time,uuid
from pathlib import Path
import cv2 as cv
import quality
from music import FF,HIDE
from tracks import BASE

HOME=BASE/'.cache'/'preview'
LARGE=2.5e6     # 이보다 화소가 많은 원본만 사본을 만듭니다 (FHD는 그대로도 빠릅니다)
TALL=1080       # 재생 화면의 가장 큰 높이 (timeline_ui.PLAY_H와 같음)
ROOM=2e9        # 사본이 모두 합쳐 쓸 수 있는 디스크. 넘으면 오래 안 쓴 것부터 지웁니다
_sizes={}       # 원본의 (폭, 높이). 매번 파일을 열지 않게 기억합니다

def need(size):
    """재생 화면의 크기를 비율만 남겨 높이 1080에 맞춥니다. 창 크기를 바꿔도 같은 사본을 쓰기 위해서입니다."""
    w,h=size;return max(2,round(w*TALL/h/16)*16),TALL

def place(path,box):
    """사본의 자리. 원본이 바뀌면 이름도 바뀝니다."""
    s=os.stat(path);return HOME/f'{quality._name(str(path),s.st_size,int(s.st_mtime))}-{box[0]}x{box[1]}.mp4'

def ready(path,box):
    """다 만들어진 사본의 경로, 없으면 None."""
    try:p=place(path,box);return str(p) if p.is_file() else None
    except OSError:return None

def target(path,box):
    """사본의 크기. 원본이 작아서 필요 없거나 읽을 수 없으면 None."""
    if path not in _sizes:
        v=cv.VideoCapture(str(path));ok,f=v.read();v.release();_sizes[path]=f.shape[1::-1] if ok else (0,0)
    w,h=_sizes[path]
    if w*h<LARGE:return None
    r=max(box[0]/w,box[1]/h);return None if r>.75 else (-int(-w*r//2)*2,-int(-h*r//2)*2)

def make(path,box,check=lambda:None):
    """원본을 처음부터 차례로 읽어 사본을 만듭니다. 같은 도구(OpenCV)로 읽어 프레임 번호가 어긋나지 않습니다."""
    size=target(path,box)
    if size is None:return None
    out=place(path,box);HOME.mkdir(parents=True,exist_ok=True);part=out.with_name(f'{out.stem}.{uuid.uuid4().hex[:6]}.part.mp4');cap=cv.VideoCapture(str(path));p=None
    try:
        p=sp.Popen([FF,'-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','%dx%d'%size,'-r',f'{cap.get(cv.CAP_PROP_FPS) or 30:.6f}','-i','-',
                    '-an','-c:v','libx264','-preset','veryfast','-crf','16','-g','12','-bf','0','-pix_fmt','yuv420p',str(part)],stdin=sp.PIPE,stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=HIDE)
        n=0
        while True:
            check();ok,f=cap.read()
            if not ok:break
            p.stdin.write(cv.resize(f,size,interpolation=cv.INTER_AREA).tobytes());n+=1
        p.stdin.close()
        if p.wait(60) or not n:raise ValueError('미리보기용 사본을 만들지 못했습니다.')
        os.replace(part,out);return str(out)
    finally:
        cap.release()
        if p is not None and p.poll() is None:p.kill();p.wait()
        part.unlink(missing_ok=True)

def tidy(keep=()):
    """오래 안 쓴 사본과 만들다 만 파일을 지웁니다. 이 폴더에는 BeatCut이 만든 사본만 있습니다."""
    rows=[]
    for p in HOME.glob('*.mp4'):
        try:
            s=p.stat()
            if p.name.endswith('.part.mp4'):
                if time.time()-s.st_mtime>3600:p.unlink()
            else:rows.append((s.st_mtime,s.st_size,p))
        except OSError:pass
    total=sum(r[1] for r in rows)
    for _,size,p in sorted(rows):
        if total<=ROOM:break
        if str(p) in keep:continue
        try:p.unlink();total-=size
        except OSError:pass   # 지금 읽는 중인 파일

class Maker:
    """편집 창이 열려 있는 동안 사본을 하나씩 만드는 일꾼. busy()가 True인 동안(재생 중)에는 쉽니다."""
    def __init__(self,busy=lambda:False):
        self.busy=busy;self.rows=[];self.box=None;self.done=set();self.failed=set();self.stopped=False;self.thread=None;self.text='';self.lock=threading.Condition()
    def want(self,files,box):
        """만들 영상을 급한 순서대로 정합니다. 이미 있거나 작은 영상은 일꾼이 건너뜁니다."""
        with self.lock:
            if box!=self.box:self.box=box;self.done=set();self.failed=set()
            self.rows=[f for f in dict.fromkeys(files) if f not in self.done and f not in self.failed]
            if self.rows and not self.stopped and (self.thread is None or not self.thread.is_alive()):self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def wait(self,file,check):
        """이 영상의 사본이 끝날 때까지 기다립니다. 만들 차례에 없으면 바로 돌아옵니다."""
        while True:
            check()
            with self.lock:
                if self.stopped or file not in self.rows:return
                self.lock.wait(.1)
    def check(self):
        if self.stopped:raise InterruptedError()
        while self.busy():
            time.sleep(.1)
            if self.stopped:raise InterruptedError()
    def run(self):
        fresh=0
        while True:
            with self.lock:
                if self.stopped or not self.rows:self.thread=None;self.text='';break
                file,box=self.rows[0],self.box
            bad=False
            try:
                old=ready(file,box)
                if old:os.utime(old)   # 최근에 쓴 사본으로 표시
                elif target(file,box):
                    with self.lock:self.text=f'빠른 재생을 위한 작은 사본을 만드는 중입니다.  남은 영상 {len(self.rows)}개'
                    make(file,box,self.check);fresh+=1
            except InterruptedError:
                with self.lock:self.thread=None;self.text=''
                return
            except Exception:bad=True   # 만들지 못하면 예전처럼 원본으로 그립니다
            with self.lock:
                if box==self.box:(self.failed if bad else self.done).add(file)
                if box==self.box and file in self.rows:self.rows.remove(file)
                self.lock.notify_all()
        if fresh:tidy({ready(f,box) for f in self.done})
    def close(self):
        with self.lock:self.stopped=True;self.lock.notify_all()
