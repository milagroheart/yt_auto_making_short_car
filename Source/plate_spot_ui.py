"""번호판이 없는 차에 번호판을 직접 놓는 창. 보이는 장면에 놓으면 plate.Hand가 앞뒤 장면을 따라갑니다."""
import tkinter as tk
import cv2 as cv
import numpy as np
import partcut,plate
from library_ui import center

BG='#171e25';FG='#ecf5ff';A='#97f7b3';F='맑은 고딕'
ZOOM=3   # 확대해서 볼 때의 배율

class Place:
    """done(frame, pts)로 원본 프레임 번호와 네 모서리(0~1)를 돌려줍니다. 지우면 pts가 None입니다."""
    def __init__(self,parent,tl,shot,done):
        self.parent=parent;self.shot=shot;self.done=done;self.cfg=plate.active(tl,dict(shot,plate_off=False)) or dict(plate.DEFAULT,text='BEATCUT');self.cache={};self.near=None;self.later=None;self.grip=None
        a,n=shot['start'],shot['frames'];old=plate.placed(tl,shot);self.frame=old['frame'] if old and a<=old['frame']<a+n else a+n//2
        f=partcut.picture(shot['file'],self.frame);h,w=f.shape[:2];self.pts=None
        if old and old['frame']==self.frame:self.pts=np.float32(old['pts'])
        elif old:
            # 다른 클립에 놓은 자리를 이미 따라왔으면 그 자리에서 시작합니다.
            t=plate.track(shot['file'],a,n,wait=False,spot=old);spot=t.at(self.frame) if t else None
            if spot:self.pts=np.float32(spot[0])
        d=self.w=tk.Toplevel(parent);d.title('번호판 직접 놓기');d.transient(parent);d.configure(bg=BG,padx=16,pady=12)
        r=min(d.winfo_screenwidth()*.6/w,(d.winfo_screenheight()-330)/h);self.size=np.float32([round(w*r),round(h*r)]);W,H=map(int,self.size)
        tk.Label(d,text='번호판을 넣을 곳을 클릭하세요. 안쪽을 끌면 옮기고, 모서리를 끌면 기울기를 맞춥니다.\n마우스 휠은 크기입니다. 차가 크고 또렷한 장면에 놓으면 더 잘 따라갑니다.',font=(F,12),bg=BG,fg=FG).pack()
        self.info=tk.StringVar();tk.Label(d,textvariable=self.info,font=(F,11),bg=BG,fg=A).pack(pady=(2,4))
        c=self.c=tk.Canvas(d,width=W,height=H,highlightthickness=0,cursor='crosshair');c.pack()
        c.bind('<ButtonPress-1>',self.press);c.bind('<B1-Motion>',self.move);c.bind('<ButtonRelease-1>',lambda e:setattr(self,'grip',None))
        d.bind('<MouseWheel>',lambda e:self.scale(1.05 if e.delta>0 else 1/1.05))
        row=tk.Frame(d,bg=BG);row.pack(fill='x',pady=(8,0));tk.Label(row,text='장면',font=(F,11),bg=BG,fg=FG).pack(side='left')
        self.slide=tk.Scale(row,from_=0,to=n-1,orient='horizontal',showvalue=False,bg='#324353',troughcolor=BG,highlightthickness=0,bd=0,command=self.seek);self.slide.set(self.frame-a);self.slide.pack(side='left',fill='x',expand=True,padx=8)
        row=tk.Frame(d,bg=BG);row.pack(pady=(10,0))
        for text,fn in (('확대해서 보기',self.zoom),('번호판 −',lambda:self.scale(1/1.1)),('번호판 +',lambda:self.scale(1.1)),('모양 반듯하게',self.straight),('놓은 번호판 지우기',lambda:self.finish(None)),('확인',self.save),('취소',self.close)):
            tk.Button(row,text=text,font=(F,12),command=fn,bg='#324353',fg=FG,relief='flat',padx=10).pack(side='left',padx=4)
        self.show(f);self.info.set('아직 놓지 않았습니다.' if self.pts is None else '놓은 자리를 고칠 수 있습니다.')
        d.protocol('WM_DELETE_WINDOW',self.close);center(d,parent);d.grab_set()
    # ---- 장면
    def show(self,f):
        self.light=plate.daylight(f);self.full=f;self.cut();self.draw()
    def cut(self):
        """화면에 보일 부분. near = 확대한 부분의 왼쪽 위(0~1), None이면 전체."""
        f=self.full;h,w=f.shape[:2]
        if self.near is not None:x,y=(self.near*[w,h]).astype(int);f=f[y:y+round(h/ZOOM),x:x+round(w/ZOOM)]
        self.pic=cv.resize(f,tuple(map(int,self.size)),interpolation=cv.INTER_AREA if len(f)>self.size[1] else cv.INTER_CUBIC)
    def zoom(self):
        """번호판 둘레를 크게 보며 모서리를 맞춥니다. 한 번 더 누르면 전체가 보입니다."""
        if self.near is not None:self.near=None
        else:self.near=np.clip((np.float32([.5,.5]) if self.pts is None else self.pts.mean(0))-.5/ZOOM,0,1-1/ZOOM)
        self.cut();self.draw()
    def out(self,p):
        """원본 위치(0~1)를 창의 위치로."""
        return np.float32(p*self.size if self.near is None else (p-self.near)*ZOOM*self.size)
    def back(self,q):return np.float32(q/self.size if self.near is None else q/self.size/ZOOM+self.near)
    def seek(self,v):
        """막대를 끄는 동안에는 잠깐 기다렸다가 장면을 읽습니다."""
        k=self.shot['start']+int(float(v))
        if k==self.frame:return
        self.frame=k
        if self.later:self.w.after_cancel(self.later)
        self.later=self.w.after(80,self.read)
    def read(self):
        self.later=None
        try:self.show(partcut.picture(self.shot['file'],self.frame))
        except ValueError as ex:self.info.set(str(ex))
    def draw(self):
        """완성 영상과 같은 방법으로 번호판을 그리고, 잡을 수 있는 모서리를 표시합니다."""
        f=self.pic;q=None if self.pts is None else self.out(self.pts)
        if q is not None and self.usable(q):f=plate.draw(f,(q/self.size,1.,np.concatenate([self.light*.95,self.light*.12,self.light]),np.zeros(2)),self.cfg,self.shape(q),self.cache,True)
        self.img=tk.PhotoImage(data=cv.imencode('.ppm',f)[1].tobytes(),master=self.w);c=self.c;c.delete('all');c.create_image(0,0,anchor='nw',image=self.img)
        if q is not None:
            c.create_polygon(*q.flatten().tolist(),outline=A,width=1,fill='')
            for x,y in q.tolist():c.create_oval(x-5,y-5,x+5,y+5,outline=A,width=2)
    @staticmethod
    def shape(q):return plate.hand_shape((np.linalg.norm(q[1]-q[0])+np.linalg.norm(q[2]-q[3]))/max(1,np.linalg.norm(q[3]-q[0])+np.linalg.norm(q[2]-q[1])))
    @staticmethod
    def usable(q):
        q=np.float32(q);return cv.isContourConvex(q) and cv.contourArea(q,True)>40   # 뒤집히거나 접힌 모양은 쓰지 않습니다
    # ---- 마우스
    def fresh(self,at,wide):return np.float32(at)+np.float32([[-.5,-.5],[.5,-.5],[.5,.5],[-.5,.5]])*[wide,wide/plate.RATIO]
    def press(self,e):
        at=np.float32([e.x,e.y]);q=None if self.pts is None else self.out(self.pts)
        if q is not None:
            far=np.linalg.norm(q-at,axis=1);n=int(far.argmin())
            if far[n]<=12:self.grip=n,at;return
            if cv.pointPolygonTest(q.astype(np.float32),(float(at[0]),float(at[1])),False)>=0:self.grip=-1,at;return
            q=q-q.mean(0)+at   # 다른 곳을 누르면 모양은 그대로 옮깁니다
        else:q=self.fresh(at,self.size[0]*(.22 if self.near is None else .5))
        self.pts=self.back(q);self.grip=-1,at;self.info.set('모서리를 끌어 차의 각도에 맞추세요.');self.draw()
    def move(self,e):
        if self.grip is None:return
        n,was=self.grip;at=np.float32([e.x,e.y]);q=self.out(self.pts)
        if n<0:
            q=q+at-was;c=q.mean(0);q=q+np.clip(c,0,self.size)-c   # 번호판 가운데는 화면 안에 둡니다
        else:q[n]+=at-was
        if n>=0 and not self.usable(q):return
        self.pts=self.back(q);self.grip=n,at;self.draw()
    def scale(self,by):
        if self.pts is None:return
        c=self.pts.mean(0);q=c+(self.pts-c)*by;wide=float(np.ptp(q[:,0]))
        if .02<wide<1.2:self.pts=np.float32(q);self.draw()
    def straight(self):
        if self.pts is None:return
        q=self.out(self.pts);self.pts=self.back(self.fresh(q.mean(0),float(np.ptp(q[:,0]))));self.draw()
    # ---- 끝내기
    def close(self):
        if self.later:self.w.after_cancel(self.later)
        self.w.destroy();self.parent.grab_set()
    def finish(self,pts):self.close();self.done(self.frame,pts)
    def save(self):
        if self.pts is None:self.info.set('번호판을 넣을 곳을 먼저 클릭하세요.');return
        if self.later:self.w.after_cancel(self.later);self.read()   # 막대를 움직인 직후에도 보이는 장면과 맞춥니다
        self.finish(self.pts)
