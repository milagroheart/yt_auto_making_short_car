"""Window for the place of the tail light or wheel that a part transition opens through."""
import tkinter as tk
import cv2 as cv
import numpy as np
import partcut,wheels   # 2027-01-01: 그린 도형을 끌어서 옮기고, 손잡이나 마우스 휠로 크기를 바꿀 수 있습니다
from library_ui import center

BG='#171e25';FG='#ecf5ff';A='#97f7b3';F='맑은 고딕'

LEAST=12   # 도형의 가장 작은 크기(화면 픽셀)
GRIPS=[(x,y) for y in (-1,0,1) for x in (-1,0,1) if x or y]   # 손잡이 8개: 네 모서리와 네 변의 가운데
CURSOR={(-1,-1):'size_nw_se',(1,1):'size_nw_se',(1,-1):'size_ne_sw',(-1,1):'size_ne_sw',(0,-1):'sb_v_double_arrow',(0,1):'sb_v_double_arrow',(-1,0):'sb_h_double_arrow',(1,0):'sb_h_double_arrow'}

def grip(pts,x,y,W,H):
    """(x, y)에 있는 것: 손잡이 (가로, 세로), 도형 안이면 'move', 아니면 None."""
    if pts is None or len(pts)<3:return None
    p=np.asarray(pts,np.float32);a,b=p.min(0),p.max(0);spot=lambda g:np.clip((a+b)/2+(b-a)/2*g,2,[W-3,H-3]);near=min(GRIPS,key=lambda g:np.hypot(*(spot(g)-(x,y))))   # 그림 밖의 손잡이는 가장자리에 보입니다
    far=np.hypot(*(spot(near)-(x,y)));inside=cv.pointPolygonTest(p,(float(x),float(y)),False)>=0
    return near if far<=(min(10,(b-a).min()/4) if inside else 10) else 'move' if inside else None   # 작은 도형도 가운데를 잡아 옮길 수 있게

def moved(pts,dx,dy,W,H):
    """옮긴 도형. 가운데가 그림 밖으로 나가지 않습니다."""
    p=np.asarray(pts,float);c=(p.min(0)+p.max(0))/2;return p+np.clip(c+[dx,dy],0,[W,H])-c

def resized(pts,g,dx,dy):
    """손잡이 g를 (dx, dy)만큼 끈 도형. 반대쪽은 그대로 있습니다."""
    p=np.asarray(pts,float);a,b=p.min(0),p.max(0);size=np.maximum(b-a,1);new=np.maximum(LEAST,size+np.array([dx,dy])*g);new=np.where(np.array(g)==0,size,new)
    fix=np.where(np.array(g)<0,b,a);return fix+(p-fix)*new/size

def scaled(pts,k,W,H):
    """가운데를 두고 k배로 키운 도형."""
    p=np.asarray(pts,float);a,b=p.min(0),p.max(0);size=b-a;k=max(k,LEAST/max(1,size.min())) if k<1 else min(k,2*max(W,H)/max(1,size.max()));c=(a+b)/2;return c+(p-c)*(min(k,1) if size.min()<=LEAST and k<1 else k)

def choose(parent,shot,name,done):
    """Show the first picture of the clip after the transition. done(points) gets the outline from 0 to 1, or None for automatic search."""
    f=partcut.picture(shot['file'],shot['start']);h,w=f.shape[:2];own=name in wheels.NAMES;part={partcut.WHEEL:'휠',wheels.STEER:'앞바퀴',wheels.SPIN:'바퀴',wheels.ROLL:'바퀴',wheels.CLOSE:'바퀴'}.get(name,'후미등')   # own = 다음 장면이 아니라 이 클립의 바퀴
    d=tk.Toplevel(parent);d.title(f'{name} · 위치 지정');d.transient(parent);d.configure(bg=BG,padx=16,pady=12)
    r=min(d.winfo_screenwidth()*.6/w,(d.winfo_screenheight()-300)/h);W,H=round(w*r),round(h*r)
    d.pic=tk.PhotoImage(data=cv.imencode('.png',cv.resize(f,(W,H),interpolation=cv.INTER_AREA))[1].tobytes(),master=d)
    tk.Label(d,text=f'{"이 클립" if own else "다음 장면"}에서 {part+("를" if own else "을")} 끌어서 타원으로 감싸거나, 모서리를 차례로 클릭하세요.',font=(F,12),bg=BG,fg=FG).pack()
    tk.Label(d,text='도형 안을 끌면 옮겨지고, 흰 손잡이를 끌거나 마우스 휠을 돌리면 크기가 바뀝니다.',font=(F,11),bg=BG,fg='#b7c6d4').pack()
    info=tk.StringVar();tk.Label(d,textvariable=info,font=(F,11),bg=BG,fg=A).pack(pady=(2,6))
    c=tk.Canvas(d,width=W,height=H,highlightthickness=0,cursor='crosshair');c.pack()
    # pts: outline on the canvas. how: '직접', '자동' or '' when nothing is marked. corners: clicks of a shape being drawn.
    s=dict(pts=None,how='',corners=[],press=None,drag=False,hold=None,base=None)   # hold = 누른 곳에 있던 것, base = 끌기 전의 도형
    def draw():
        c.delete('all');c.create_image(0,0,anchor='nw',image=d.pic);p=s['pts']
        if p is not None and len(p)>2:c.create_polygon(*np.asarray(p,float).flatten().tolist(),outline=A,width=3,fill=A,stipple='gray25')
        elif p is not None and len(p)==2:c.create_line(*np.asarray(p,float).flatten().tolist(),fill=A,width=3)
        if p is not None and len(p)>2 and not s['corners']:   # 모서리를 찍는 동안에는 손잡이를 감춥니다
            p=np.asarray(p,float);a,b=p.min(0),p.max(0)
            for g in GRIPS:
                x,y=(np.clip((a+b)/2+(b-a)/2*g,2,[W-3,H-3]));c.create_rectangle(x-5,y-5,x+5,y+5,fill='white',outline='#171e25')
        for x,y in s['corners']:c.create_oval(x-4,y-4,x+4,y+4,fill='#ffe27a',outline='')
    def find(auto=False):
        """Outline in use now. auto=True ignores the one drawn by hand."""
        p,how=partcut.outline(dict(shot,spot={}) if auto else shot,name,f)
        s.update(pts=None if p is None else np.asarray(p)*[W,H],how=how,corners=[])
        info.set({'직접':'직접 지정한 위치입니다.','자동':f'AI가 찾은 {"바퀴" if own else part}입니다. 맞지 않으면 다시 그리세요.','':f'{part+("를" if own else "을")} 찾지 못했습니다. 직접 그려 주세요.'}[how]);draw()
    def at(e):return min(W,max(0,e.x)),min(H,max(0,e.y))
    def press(e):s.update(press=at(e),drag=False,hold=grip(s['pts'],*at(e),W,H),base=s['pts'])
    def move(e):
        a=s['press'];b=at(e)
        if a is None or not s['drag'] and max(abs(a[0]-b[0]),abs(a[1]-b[1]))<6:return
        if s['hold']:   # 이미 있는 도형을 옮기거나 크기를 바꿉니다
            go=b[0]-a[0],b[1]-a[1];s.update(drag=True,corners=[],how='직접',pts=moved(s['base'],*go,W,H) if s['hold']=='move' else resized(s['base'],s['hold'],*go));draw();return
        t=np.linspace(0,2*np.pi,49)[:-1];a,b=np.array(a),np.array(b)
        s.update(drag=True,corners=[],how='직접',pts=(a+b)/2+np.stack([np.cos(t),np.sin(t)],1)*(b-a)/2);draw()
    def hover(e):
        g=None if s['corners'] else grip(s['pts'],e.x,e.y,W,H)
        try:c.config(cursor='fleur' if g=='move' else CURSOR.get(g,'crosshair'))
        except tk.TclError:c.config(cursor='sizing')   # Windows가 아니면 대각선 커서가 없습니다
    def wheel(e):
        if s['pts'] is None or len(s['pts'])<3 or s['press'] is not None:return
        s.update(pts=scaled(s['pts'],1.05 if e.delta>0 else 1/1.05,W,H),corners=[],how='직접');info.set('확인을 누르면 이 위치를 사용합니다.');draw()
    def release(e):
        if s['hold'] and not s['drag'] and not s['corners']:s['press']=None;return   # 도형을 그냥 누르기만 하면 그대로 둡니다
        if s['press'] is not None and not s['drag'] and len(s['corners'])<100:
            s['corners'].append(at(e));s.update(pts=s['corners'].copy(),how='직접')
        s['press']=None;info.set('확인을 누르면 이 위치를 사용합니다.');draw()
    def close():d.destroy();parent.grab_set()
    def save():
        if s['how']=='직접' and (s['pts'] is None or len(s['pts'])<3 or cv.contourArea(np.array(s['pts'],'f'))<60):info.set('조금 더 크게 그리거나 모서리를 3개 이상 찍어 주세요.');return
        pts=(np.array(s['pts'])/[W,H]).clip(0,1).tolist() if s['how']=='직접' else None
        close();done(pts)
    c.bind('<ButtonPress-1>',press);c.bind('<B1-Motion>',move);c.bind('<ButtonRelease-1>',release);c.bind('<Motion>',hover);d.bind('<MouseWheel>',wheel)
    row=tk.Frame(d,bg=BG);row.pack(pady=(10,0))
    for text,fn in (('자동으로 찾기',lambda:find(True)),('확인',save),('취소',close)):tk.Button(row,text=text,font=(F,12),command=fn,bg='#324353',fg=FG,relief='flat',padx=10).pack(side='left',padx=4)
    find();d.protocol('WM_DELETE_WINDOW',close);center(d,parent);d.grab_set();return d
