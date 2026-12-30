"""여러 CPU 코어로 영상을 나누어 읽고 그리는 도구 (v1.2.3).

4K 원본은 바로 찾아갈 수 있는 지점이 몇 초에 하나뿐이라, 위치를 옮길 때마다 앞에서부터 다시 풀어야 해서 느렸습니다.
Reader는 가까운 장면을 이어서 읽고, each는 영상마다, ordered는 완성 화면의 구간마다 나누어 처리합니다. 결과는 한 줄로 처리할 때와 같습니다.
"""
import ctypes,os,sys,threading
from concurrent.futures import ThreadPoolExecutor
import cv2 as cv

NEAR=90       # 이 프레임 수 안쪽이면 위치를 옮기지 않고 이어서 읽습니다
HOLD=500e6    # 차례를 기다리는 완성 화면이 쓸 수 있는 메모리 (바이트)
BASE=1080*1920*3   # 이보다 큰 화면을 그리면 일꾼의 메모리를 더 잡습니다
MORE=60       # 커진 화면 1바이트마다 더 잡는 메모리 (효과를 그릴 때의 임시 그림)
EACH=1.2e9    # 일꾼 하나가 4K 영상을 풀 때 넉넉히 잡은 메모리 (바이트)

def free():
    """지금 쓸 수 있는 메모리 (바이트). 알 수 없으면 None."""
    if sys.platform!='win32':return None
    class Status(ctypes.Structure):
        _fields_=[('size',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ('total','avail','total_page','avail_page','total_virtual','avail_virtual','extended')]
    s=Status();s.size=ctypes.sizeof(s)
    return s.avail if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else None

def workers(size=0):
    """동시에 일할 수. 코어 4개마다 하나, 최대 4. 메모리가 부족하면 줄입니다.
    size = 그릴 화면 하나의 바이트. 4K 화면은 효과를 그릴 때 메모리를 더 쓰므로 일꾼을 더 적게 둡니다."""
    n=max(1,min(4,(os.cpu_count() or 1)//4));room=free()
    return n if room is None else max(1,min(n,int((room-HOLD)//(EACH+max(0,size-BASE)*MORE))))

class Reader:
    """영상 하나에서 원하는 프레임을 읽습니다. with 문으로 쓰면 저절로 닫힙니다."""
    def __init__(self,path):self.cap=cv.VideoCapture(str(path));self.last=None
    def __enter__(self):return self
    def __exit__(self,*_):self.cap.release()
    def get(self,k):
        """k번째 프레임, 읽을 수 없으면 None."""
        k=int(k)
        if self.last is not None and self.last<k<=self.last+NEAR:
            for _ in range(self.last+1,k):self.cap.grab()
        else:self.cap.set(cv.CAP_PROP_POS_FRAMES,k)
        ok,f=self.cap.read();self.last=k if ok else None
        return f if ok else None

def each(work,rows):
    """work(row)를 여러 개씩 동시에 하고, 결과는 rows의 순서대로 하나씩 돌려줍니다."""
    rows=list(rows);n=min(workers(),len(rows))
    if n<2:yield from map(work,rows);return
    pool=ThreadPoolExecutor(n)
    try:yield from pool.map(work,rows)
    finally:pool.shutdown(cancel_futures=True)

def ordered(work,parts,count,size):
    """work(part)가 하나씩 내놓는 화면을 여러 구간에서 동시에 만들고, 구간 순서대로 돌려줍니다.
    size = 화면 하나의 바이트. 지금 내보내는 구간은 기다리지 않고, 뒤 구간은 메모리가 찰 만큼만 미리 만듭니다."""
    lock=threading.Condition();ready=[[] for _ in parts];done=[False]*len(parts);room=max(8,int(HOLD/size));state=dict(next=0,head=0,held=0,error=None,stop=False)
    def run():
        while True:
            with lock:
                n=state['next'];state['next']+=1
            if n>=len(parts) or state['stop']:return
            rows=None
            try:
                rows=work(parts[n])
                for g in rows:
                    with lock:
                        while state['held']>=room and n!=state['head'] and not state['stop']:lock.wait()
                        if state['stop']:return
                        ready[n].append(g);state['held']+=1;lock.notify_all()
            except BaseException as ex:
                with lock:
                    state['error']=state['error'] or ex;state['stop']=True;lock.notify_all()
                return
            finally:
                if rows is not None:rows.close()   # 열어 둔 원본 영상을 바로 닫습니다
            with lock:done[n]=True;lock.notify_all()
    team=[threading.Thread(target=run,daemon=True) for _ in range(count)]
    for t in team:t.start()
    try:
        for n in range(len(parts)):
            with lock:state['head']=n;lock.notify_all()
            while True:
                with lock:
                    while not ready[n] and not done[n] and not state['error']:lock.wait()
                    if state['error']:raise state['error']
                    rows,ready[n]=ready[n],[]
                if not rows:break   # 이 구간이 끝났습니다
                while rows:
                    g=rows.pop(0);yield g;del g
                    with lock:state['held']-=1;lock.notify_all()
    finally:
        with lock:state['stop']=True;lock.notify_all()
        for t in team:t.join()
