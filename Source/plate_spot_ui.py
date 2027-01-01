"""번호판이 없는 차에 번호판을 직접 놓는 창. 한 장면에 놓으면 plate.Hand가 앞뒤 장면을 따라가고, 장면 막대를 옮기면 따라간 자리가 보입니다.

어긋난 장면에서 다시 맞추면 그 장면도 기준(keys)이 되고, 기준 사이는 자연스럽게 이어집니다.

휠은 화면 확대, 빈 곳을 끌면 화면 이동, 번호판은 세 각도로 기울이는 입체 판입니다.
"""
import queue,threading
import tkinter as tk
import cv2 as cv
import numpy as np
import partcut,plate
from library_ui import center
from main_ui import SideBar

BG='#171e25';FG='#ecf5ff';A='#97f7b3';B='#324353';F='맑은 고딕'
MOST=12   # 가장 크게 확대하는 배율
FAR=1.3   # 카메라까지의 거리(화면 긴 변의 배수). 작을수록 원근이 강해집니다
ANGLES=(('yaw','좌우로 돌리기',80),('pitch','위아래로 기울이기',70),('roll','기울기 (수평)',90))

def solid(pose,ratio,far):
    """입체 판의 네 모서리. pose = 가운데 x, y, 너비, 좌우 · 위아래 · 수평 각도(도). 차가 돌고, 카메라가 내려다보고, 화면이 기우는 순서입니다."""
    x,y,w,*turn=pose;a,b,c=np.radians(turn);p=np.array([[-.5,-.5,0],[.5,-.5,0],[.5,.5,0],[-.5,.5,0]])*[w,w/ratio,1]
    ry=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]);rx=np.array([[1,0,0],[0,np.cos(b),-np.sin(b)],[0,np.sin(b),np.cos(b)]]);rz=np.array([[np.cos(c),-np.sin(c),0],[np.sin(c),np.cos(c),0],[0,0,1]])
    p=p@(rz@rx@ry).T;return p[:,:2]*(far/np.maximum(far*.2,far+p[:,2:]))+[x,y]

def pose_of(q,ratio,far):
    """네 모서리에 가장 가까운 입체 판의 pose. 모서리를 끌어 맞춘 모양에서 각도 막대의 값을 얻습니다."""
    q=np.asarray(q,float);c=q.mean(0);d=(q[1]-q[0]+q[2]-q[3])/2;wide=max(4,np.hypot(*d));roll=np.degrees(np.arctan2(d[1],d[0]));best=None
    def miss(v):return np.concatenate([((solid(v,ratio,far)-q)/wide).ravel(),v[3:]*2e-5])   # 각도는 꼭 필요한 만큼만
    for yaw in (-45,0,45):
        for pitch in (-30,30):
            v=np.array([*c,wide/np.cos(np.radians(yaw)),yaw,pitch,roll]);e=miss(v);damp=1e-3
            for _ in range(30):
                step=np.array([.01,.01,.01,.01,.01,.01]);J=np.stack([(miss(v+step*(np.arange(6)==n))-e)/step[n] for n in range(6)],1);H=J.T@J
                new=v-np.linalg.solve(H+damp*np.diag(np.diag(H)+1e-12),J.T@e);new[2]=max(2,new[2]);new[3:]=np.clip(new[3:],[-80,-70,-180],[80,70,180]);f=miss(new)
                if f@f<e@e:
                    done=e@e-f@f<1e-12;v,e,damp=new,f,damp*.3
                    if done:break
                else:damp*=8
                if damp>1e8:break
            if best is None or e@e<best[0]:best=e@e,v
    return best[1]

class Place:
    """done(keys, shape)로 맞춘 장면들(원본 프레임 번호 -> 네 모서리 0~1)과 가로 ÷ 세로를 돌려줍니다. 지우면 keys가 빕니다."""
    def __init__(self,parent,tl,shot,done):
        self.parent=parent;self.shot=shot;self.done=done;self.cfg=plate.active(tl,dict(shot,plate_off=False)) or dict(plate.DEFAULT,text='BEATCUT');self.cache={};self.later=self.soon=None;self.grip=None
        self.zoom=1.;self.corner=np.zeros(2)   # 확대 배율과 보이는 부분의 왼쪽 위(0~1)
        self.pose=None;self.rest=np.zeros((4,2));self.ratio=plate.RATIO   # rest = 모서리를 끌어 입체 판에서 벗어난 만큼(너비의 배수)
        a,n=shot['start'],shot['frames'];old=plate.anchors(tl,shot);self.keys={r['frame']:np.array(r['pts']) for r in old if a<=r['frame']<a+n}
        self.base=[] if self.keys else old   # 같은 영상의 다른 클립에 놓은 자리. 여기서 맞추기 전까지 씁니다
        self.frame=self.seen=min(self.keys) if self.keys else a+n//2;self.path=None;self.lost=False;self.held='';self.job=self.wait=None;self.found=queue.Queue()
        f=partcut.picture(shot['file'],self.frame);h,w=f.shape[:2]
        d=self.w=tk.Toplevel(parent);d.title('번호판 직접 놓기');d.transient(parent);d.configure(bg=BG,padx=16,pady=12)
        r=min(d.winfo_screenwidth()*.6/w,(d.winfo_screenheight()-260)/h);self.size=np.array([round(w*r),round(h*r)]);W,H=map(int,self.size);self.far=FAR*max(W,H)
        # 아래 줄(장면 막대, 확인)과 오른쪽 스크롤 막대를 먼저 자리 잡게 하고, 남는 곳에 그림을 맞춥니다. 창을 줄여도 모두 누를 수 있습니다.
        foot=tk.Frame(d,bg=BG);foot.pack(side='bottom',fill='x');right=tk.Frame(d,bg=BG);right.pack(side='right',fill='y',padx=(14,0))
        left=self.room=tk.Frame(d,bg=BG,width=W,height=H);left.pack(side='left',fill='both',expand=True);left.pack_propagate(False)
        c=self.c=tk.Canvas(left,width=W,height=H,highlightthickness=0,cursor='crosshair');c.place(relx=.5,rely=.5,anchor='center')
        roll=self.roll=tk.Canvas(right,bg=BG,highlightthickness=0,width=316,height=1,yscrollincrement=24);roll.pack(side='left',fill='y');side=tk.Frame(roll,bg=BG);roll.create_window(0,0,window=side,anchor='nw')
        self.rail=SideBar(right,roll.yview);self.rail.pack(side='right',fill='y');roll.config(yscrollcommand=self.rail.set);side.bind('<Configure>',lambda e:roll.config(scrollregion=(0,0,e.width,e.height)))
        c.bind('<ButtonPress-1>',self.press);c.bind('<B1-Motion>',self.move);c.bind('<ButtonRelease-1>',self.release)
        c.bind('<ButtonPress-3>',self.press_turn);c.bind('<B3-Motion>',self.turn)
        d.bind('<MouseWheel>',self.wheel)
        row=tk.Frame(foot,bg=BG);row.pack(fill='x',pady=(8,0));self.label(row,'장면').pack(side='left',anchor='s')
        box=tk.Frame(row,bg=BG);box.pack(side='left',fill='x',expand=True,padx=(8,0));self.ticks=tk.Canvas(box,height=12,bg=BG,highlightthickness=0,cursor='hand2');self.ticks.pack(fill='x');self.ticks.bind('<ButtonPress-1>',self.jump);self.ticks.bind('<Configure>',lambda e:self.mark())   # 맞춘 장면 표시
        self.slide=self.bar(box,0,n-1,1,self.seek);self.slide.set(self.frame-a);self.slide.pack(fill='x')
        self.label(side,'화면',True).pack(anchor='w');self.label(side,'휠: 확대 · 축소\n빈 곳을 누른 채 끌기: 화면 옮기기').pack(anchor='w')
        row=tk.Frame(side,bg=BG);row.pack(anchor='w',pady=(6,14));self.button(row,'전체 보기',self.whole).pack(side='left');self.button(row,'번호판 크게 보기',self.close_up).pack(side='left',padx=6)
        self.label(side,'번호판',True).pack(anchor='w');self.label(side,'빈 곳 클릭: 놓기\n안쪽 끌기: 옮기기\n모서리 끌기: 모양 맞추기\n오른쪽 버튼으로 끌기: 입체로 돌리기').pack(anchor='w')
        self.bars={};self.names={}
        for k,text,top in (('size','크기',200),*ANGLES):
            self.names[k]=tk.StringVar(value=text);tk.Label(side,textvariable=self.names[k],font=(F,11),bg=BG,fg=FG).pack(anchor='w',pady=(8,0))
            b=self.bars[k]=self.bar(side,1 if k=='size' else -top,top,.5,lambda v,k=k:self.slid(k,float(v)));b.pack(fill='x');b.bind('<ButtonPress-1>',lambda e,k=k:setattr(self,'held',k))
            if k!='size':b.set(0);b.bind('<Double-Button-1>',lambda e,k=k:(self.change(**{k:0}),'break')[1])   # 두 번 누르면 0도
        row=tk.Frame(side,bg=BG);row.pack(anchor='w',pady=(12,0));self.button(row,'정면으로',self.straight).pack(side='left');self.kind=self.button(row,'',self.swap);self.kind.pack(side='left',padx=6)
        self.label(side,'장면',True).pack(anchor='w',pady=(14,0));self.label(side,'막대를 옮겨 차를 잘 따라가는지 보세요.\n어긋난 장면은 거기서 다시 맞추세요.').pack(anchor='w');self.undo=self.button(side,'이 장면에서 맞춘 것 지우기',self.forget);self.undo.pack(anchor='w',pady=(6,0))
        row=tk.Frame(foot,bg=BG);row.pack(fill='x',pady=(8,0))
        for text,fn in (('확인',self.save),('취소',self.close),('모두 지우기',lambda:self.finish({}))):self.button(row,text,fn).pack(side='left',padx=(0,6))
        self.info=tk.StringVar();tk.Label(row,textvariable=self.info,font=(F,11),bg=BG,fg=A,justify='left',height=2,anchor='w').pack(side='left',padx=8)
        if old:self.ratio=old[0].get('shape') or self.guess(np.array(old[0]['pts'])*self.size)
        self.full=f;self.light=plate.daylight(f);self.settle();self.follow()
        d.protocol('WM_DELETE_WINDOW',self.close);left.bind('<Configure>',self.fit);d.update_idletasks();d.minsize(640,330);center(d,parent);d.grab_set()
    def label(self,p,text,head=False):return tk.Label(p,text=text,font=(F,12 if head else 11,'bold' if head else 'normal'),bg=BG,fg=A if head else FG,justify='left')
    def button(self,p,text,fn):return tk.Button(p,text=text,font=(F,12),command=fn,bg=B,fg=FG,relief='flat',padx=10)
    def bar(self,p,low,high,step,fn):return tk.Scale(p,from_=low,to=high,resolution=step,orient='horizontal',showvalue=False,bg=B,troughcolor='#0d1216',highlightthickness=0,bd=0,length=300,command=fn)
    @staticmethod
    def guess(q):return plate.hand_shape((np.linalg.norm(q[1]-q[0])+np.linalg.norm(q[2]-q[3]))/max(1,np.linalg.norm(q[3]-q[0])+np.linalg.norm(q[2]-q[1])))
    @staticmethod
    def usable(q):
        q=np.float32(q);return cv.isContourConvex(q) and cv.contourArea(q,True)>6   # 뒤집히거나 접힌 모양은 쓰지 않습니다
    # ---- 번호판 모양. 위치는 확대하지 않은 화면의 픽셀입니다
    def quad(self,pose=None):
        p=self.pose if pose is None else pose;return None if p is None else solid(p,self.ratio,self.far)+self.rest*p[2]
    def take(self,q):
        """네 모서리에서 각도를 얻습니다. 입체 판과 다른 나머지도 지켜서 모양이 튀지 않습니다."""
        self.pose=pose_of(q,self.ratio,self.far);self.rest=(np.asarray(q)-solid(self.pose,self.ratio,self.far))/self.pose[2]
    def change(self,**new):
        """pose의 일부를 바꿉니다. 쓸 수 없는 모양이 되면 그대로 둡니다."""
        if self.pose is None or self.lost:return
        names=('x','y','w','yaw','pitch','roll');p=self.pose.copy()
        for k,v in new.items():p[names.index(k)]=v
        p[2]=np.clip(p[2],self.size[0]*.01,self.size[0]*2.5);p[3:5]=np.clip(p[3:5],[-80,-70],[80,70])
        if self.usable(self.quad(p)):self.pose=p;self.keep()
        self.redraw()
    def slid(self,k,v):
        if self.pose is None or self.held!=k:return   # 장면을 옮길 때 막대가 저절로 움직이는 것은 고친 것이 아닙니다
        now=self.pose[2]/self.size[0]*100 if k=='size' else self.pose[3+[a[0] for a in ANGLES].index(k)]
        if abs(v-now)>.26:self.change(**({'w':v*self.size[0]/100} if k=='size' else {k:v}))   # 막대를 맞춰 놓을 때 다시 불리는 것은 넘깁니다
    def straight(self):
        if self.pose is not None:self.rest=np.zeros((4,2));self.change(yaw=0,pitch=0,roll=0)
    def swap(self):
        """긴 번호판과 짧은 번호판(미국식)을 바꿉니다."""
        self.ratio=plate.SHORT if self.ratio==plate.RATIO else plate.RATIO
        if self.pose is not None:self.rest=np.zeros((4,2));self.pose[2]*=.6 if self.ratio==plate.SHORT else 1/.6;self.keep()
        self.redraw()
    # ---- 장면과 화면
    def show(self,f):self.seen=self.frame;self.light=plate.daylight(f);self.full=f;self.settle()
    def settle(self):
        """보이는 장면의 번호판 자리: 여기서 맞춘 자리, 아니면 차를 따라온 자리."""
        spot=self.keys.get(self.seen);self.lost=False
        if spot is None and self.path:at=self.path.at(self.seen);spot=at and at[0]
        if spot is not None:self.take(np.array(spot,float)*self.size)
        elif self.path:self.lost=True
        elif not self.keys and not self.base:self.pose=None
        self.draw();self.tell()
    def keep(self):
        """고친 자리를 이 장면의 기준으로 삼고, 잠시 뒤 앞뒤를 다시 따라갑니다."""
        self.keys[self.seen]=self.quad()/self.size;self.base=[];self.mark();self.follow(350);self.tell()
    def forget(self):
        if self.keys.pop(self.seen,None) is None:return
        if not self.keys:self.path=None
        self.mark();self.follow();self.settle()
    def follow(self,delay=0):
        """화면이 멈추지 않게 뒤에서 차를 따라갑니다. 그사이 또 고치면 하던 것은 버립니다."""
        if self.job:self.job.set();self.job=None
        if self.wait:self.w.after_cancel(self.wait)
        self.wait=self.w.after(delay,self.chase) if self.keys or self.base else None
    def chase(self):
        ev=self.job=threading.Event();a,n=self.shot['start'],self.shot['frames'];spots=self.base or [dict(frame=k,pts=q.tolist(),shape=self.ratio) for k,q in self.keys.items()]
        def check():
            if ev.is_set():raise InterruptedError()
        def work():
            try:self.found.put((ev,plate.Hand(self.shot['file'],a,a+n-1,spots,check)))
            except InterruptedError:pass
            except Exception as ex:self.found.put((ev,str(ex)[:120]))
        threading.Thread(target=work,daemon=True).start();self.wait=self.w.after(60,self.poll);self.tell()
    def poll(self):
        self.wait=None
        while not self.found.empty():
            ev,t=self.found.get()
            if ev is not self.job:continue
            self.job=None
            if isinstance(t,str):self.info.set(t);return
            self.path=t
            if self.grip is None and self.seen not in self.keys:self.settle()
            self.tell();self.mark();return
        self.wait=self.w.after(60,self.poll)
    def tell(self):
        """이 장면이 어떤 상태인지 글로 알려 줍니다."""
        n=len(self.keys);self.undo.config(state='normal' if self.seen in self.keys else 'disabled')
        if not n and not self.base:text='번호판을 넣을 곳을 클릭하세요.\n차가 크고 또렷한 장면이 좋습니다.'
        elif self.seen in self.keys:text=f'직접 맞춘 장면입니다. (모두 {n}곳)'+('\n앞뒤 장면을 따라가는 중…' if self.job or self.wait else '')
        elif self.job or self.wait:text='차를 따라가는 중…'
        elif self.lost:text='이 장면에서는 차를 놓쳤습니다.\n번호판 자리를 클릭해 다시 맞추세요.'
        else:text='차를 따라온 자리입니다.\n어긋났으면 여기서 다시 맞추세요.'
        self.info.set(text)
    def mark(self):
        """장면 막대 위에 맞춘 장면(초록)과 차를 놓친 구간(빨강)을 표시합니다."""
        c=self.ticks;c.delete('all');a,n=self.shot['start'],self.shot['frames'];wide=c.winfo_width()-30;x=lambda k:15+(k-a)*wide/max(1,n-1)
        if self.path:
            for k,r in enumerate(self.path.rows):
                if r is None:c.create_line(x(a+k),9,x(a+k+1),9,fill='#ff6b6b',width=3)
        for k in self.keys:c.create_polygon(x(k)-5,1,x(k)+5,1,x(k),11,fill=A)
    def jump(self,e):
        """초록 표시를 누르면 그 장면으로 갑니다."""
        a,n=self.shot['start'],self.shot['frames'];at=a+(e.x-15)*(n-1)/max(1,self.ticks.winfo_width()-30)
        if self.keys:self.slide.set(min(self.keys,key=lambda k:abs(k-at))-a)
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
    def redraw(self):
        """마우스가 빨리 움직여도 밀리지 않게 한 번에 모아 그립니다."""
        if not self.soon:self.soon=self.w.after(12,self.draw)
    def out(self,p):return (p-self.corner*self.size)*self.zoom       # 번호판 위치를 창의 위치로
    def back(self,x,y):return np.array([x,y])/self.zoom+self.corner*self.size
    def look(self,zoom,at,x,y):
        """확대 배율을 바꾸고 at 지점을 창의 x, y에 둡니다."""
        self.zoom=float(np.clip(zoom,1,MOST));self.corner=np.clip((at-np.array([x,y])/self.zoom)/self.size,0,1-1/self.zoom);self.redraw()
    def fit(self,e):
        """창 크기가 바뀌면 그림을 남는 곳에 맞추고 번호판도 같은 비율로 바꿉니다."""
        h,w=self.full.shape[:2];r=min(max(60,e.width)/w,max(60,e.height)/h);new=np.array([round(w*r),round(h*r)])
        if (new==self.size).all():return
        if self.pose is not None:self.pose[:3]*=new[0]/self.size[0]
        self.size=new;self.far=FAR*max(new);self.c.config(width=int(new[0]),height=int(new[1]));self.redraw()
    def wheel(self,e):
        """그림 위에서는 화면 확대, 오른쪽 설정 위에서는 위아래로 넘기기."""
        if e.x_root>=self.roll.winfo_rootx() and e.y_root<self.roll.winfo_rooty()+self.roll.winfo_height():
            if self.rail.part[1]-self.rail.part[0]<1:self.roll.yview_scroll(-2 if e.delta>0 else 2,'units')
            return
        x,y=e.x_root-self.c.winfo_rootx(),e.y_root-self.c.winfo_rooty()
        if 0<=x<self.size[0] and 0<=y<self.size[1]:self.look(self.zoom*(1.2 if e.delta>0 else 1/1.2),self.back(x,y),x,y)
    def whole(self):self.look(1,np.zeros(2),0,0)
    def close_up(self):
        if self.pose is not None and not self.lost:self.look(self.size[0]*.6/max(1,np.ptp(self.quad()[:,0])),self.quad().mean(0),*self.size/2)
    def draw(self):
        """완성 영상과 같은 방법으로 번호판을 그리고, 잡을 수 있는 모서리를 표시합니다."""
        if self.soon:self.w.after_cancel(self.soon);self.soon=None
        h,w=self.full.shape[:2];W,H=map(int,self.size);r=w/W/self.zoom;x,y=self.corner*[w,h]
        # 창의 픽셀마다 원본의 자리를 읽으므로 조금씩 옮겨도 번호판과 어긋나지 않습니다.
        x0,y0=int(x),int(y);part=self.full[y0:min(h,int(y+h/self.zoom)+2),x0:min(w,int(x+w/self.zoom)+2)]
        if r>1.5:k=int(r);part=cv.resize(part,(max(1,part.shape[1]//k),max(1,part.shape[0]//k)),interpolation=cv.INTER_AREA)
        sx,sy=part.shape[1]/(min(w,int(x+w/self.zoom)+2)-x0),part.shape[0]/(min(h,int(y+h/self.zoom)+2)-y0)
        f=cv.warpAffine(part,np.float32([[r*sx,0,(x-x0)*sx],[0,r*sy,(y-y0)*sy]]),(W,H),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
        q=None if self.lost else self.quad();c=self.c
        if q is not None:
            q=self.out(q);f=plate.draw(f,(q/self.size,1.,np.concatenate([self.light*.95,self.light*.12,self.light]),np.zeros(2)),self.cfg,self.ratio,self.cache,True)
        self.img=tk.PhotoImage(data=cv.imencode('.ppm',f)[1].tobytes(),master=self.w);c.delete('all');c.create_image(0,0,anchor='nw',image=self.img)
        if q is not None:
            c.create_polygon(*q.flatten().tolist(),outline=A,width=1,fill='')
            for u,v in q.tolist():c.create_oval(u-5,v-5,u+5,v+5,outline=A,width=2)
            self.bars['size'].set(self.pose[2]/self.size[0]*100);self.names['size'].set(f'크기   {self.pose[2]/self.size[0]*100:.0f}%')
            for (k,text,_),v in zip(ANGLES,self.pose[3:]):self.bars[k].set(v);self.names[k].set(f'{text}   {v:.0f}°')
        if self.zoom>1:c.create_text(W-8,8,anchor='ne',text=f'{self.zoom:.1f}배',fill=A,font=(F,12,'bold'))
        self.kind.config(text='짧은 번호판으로' if self.ratio==plate.RATIO else '긴 번호판으로')
    # ---- 마우스
    def press(self,e):
        at=np.array([e.x,e.y],float);self.grip=dict(kind='view',was=at,first=at,far=False);q=None if self.lost else self.quad()
        if q is None:return
        q=self.out(q);gap=np.linalg.norm(q-at,axis=1);n=int(gap.argmin());inside=cv.pointPolygonTest(q.astype(np.float32),(e.x,e.y),False)>=0
        if gap[n]<=(min(12,max(5,np.linalg.norm(q[3]-q[0])*.4)) if inside else 12):self.grip.update(kind=n)   # 번호판이 작게 보일 때도 안쪽을 잡을 수 있게
        elif inside:self.grip.update(kind='plate')
    def move(self,e):
        g=self.grip
        if g is None:return
        at=np.array([e.x,e.y],float)
        if not g['far'] and np.abs(at-g['first']).max()<4:return   # 클릭할 때 손이 조금 흔들린 것
        g['far']=True;by=(at-g['was'])/self.zoom;g['was']=at
        if g['kind']=='view':self.corner=np.clip(self.corner-by/self.size,0,1-1/self.zoom);self.redraw()
        elif g['kind']=='plate':x,y=np.clip(self.pose[:2]+by,0,self.size);self.change(x=x,y=y)
        else:
            q=self.quad();q[g['kind']]+=by
            if self.usable(q):self.rest=(q-solid(self.pose,self.ratio,self.far))/self.pose[2];self.keep();self.redraw()
    def release(self,e):
        g=self.grip;self.grip=None
        if g is None:return
        if type(g['kind'])==int and g['far']:self.take(self.quad());self.keep();self.redraw()   # 끌어 맞춘 모양을 각도 막대에 반영
        elif g['kind']=='view' and not g['far']:
            at=self.back(e.x,e.y)
            if self.pose is None:self.pose=np.array([*at,self.size[0]*(.22 if self.zoom==1 else .5/self.zoom),0,0,0]);self.keep();self.redraw()
            else:self.lost=False;self.change(x=at[0],y=at[1])   # 다른 곳을 누르면 모양은 그대로 옮깁니다
    def press_turn(self,e):self.spin=e.x,e.y
    def turn(self,e):
        """오른쪽 버튼으로 끌면 판을 손으로 잡아 돌리듯 기울입니다."""
        if self.pose is None:return
        x,y=self.spin;self.spin=e.x,e.y;self.change(yaw=self.pose[3]+(e.x-x)*.4,pitch=self.pose[4]-(e.y-y)*.4)
    # ---- 끝내기
    def close(self):
        if self.job:self.job.set()
        for job in (self.later,self.soon,self.wait):
            if job:self.w.after_cancel(job)
        self.w.destroy();self.parent.grab_set()
    def finish(self,keys):self.close();self.done(keys,self.ratio)
    def save(self):
        if self.keys:self.finish(self.keys)
        elif self.base:self.close()   # 고친 것이 없으면 그대로 둡니다
        else:self.info.set('번호판을 넣을 곳을 먼저 클릭하세요.')
