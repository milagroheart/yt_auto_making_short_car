"""Window for the place of the tail light or wheel that a part transition opens through."""
import tkinter as tk
import cv2 as cv
import numpy as np
import partcut,wheels
from library_ui import center

BG='#171e25';FG='#ecf5ff';A='#97f7b3';F='맑은 고딕'

def choose(parent,shot,name,done):
    """Show the first picture of the clip after the transition. done(points) gets the outline from 0 to 1, or None for automatic search."""
    f=partcut.picture(shot['file'],shot['start']);h,w=f.shape[:2];own=name in wheels.NAMES;part={partcut.WHEEL:'휠',wheels.STEER:'앞바퀴',wheels.SPIN:'바퀴',wheels.ROLL:'바퀴',wheels.CLOSE:'바퀴'}.get(name,'후미등')   # own = 다음 장면이 아니라 이 클립의 바퀴
    d=tk.Toplevel(parent);d.title(f'{name} · 위치 지정');d.transient(parent);d.configure(bg=BG,padx=16,pady=12)
    r=min(d.winfo_screenwidth()*.6/w,(d.winfo_screenheight()-300)/h);W,H=round(w*r),round(h*r)
    d.pic=tk.PhotoImage(data=cv.imencode('.png',cv.resize(f,(W,H),interpolation=cv.INTER_AREA))[1].tobytes(),master=d)
    tk.Label(d,text=f'{"이 클립" if own else "다음 장면"}에서 {part+("를" if own else "을")} 끌어서 타원으로 감싸거나, 모서리를 차례로 클릭하세요.',font=(F,12),bg=BG,fg=FG).pack()
    info=tk.StringVar();tk.Label(d,textvariable=info,font=(F,11),bg=BG,fg=A).pack(pady=(2,6))
    c=tk.Canvas(d,width=W,height=H,highlightthickness=0,cursor='crosshair');c.pack()
    # pts: outline on the canvas. how: '직접', '자동' or '' when nothing is marked. corners: clicks of a shape being drawn.
    s=dict(pts=None,how='',corners=[],press=None,drag=False)
    def draw():
        c.delete('all');c.create_image(0,0,anchor='nw',image=d.pic);p=s['pts']
        if p is not None and len(p)>2:c.create_polygon(*np.asarray(p,float).flatten().tolist(),outline=A,width=3,fill=A,stipple='gray25')
        elif p is not None and len(p)==2:c.create_line(*np.asarray(p,float).flatten().tolist(),fill=A,width=3)
        for x,y in s['corners']:c.create_oval(x-4,y-4,x+4,y+4,fill='#ffe27a',outline='')
    def find(auto=False):
        """Outline in use now. auto=True ignores the one drawn by hand."""
        p,how=partcut.outline(dict(shot,spot={}) if auto else shot,name,f)
        s.update(pts=None if p is None else np.asarray(p)*[W,H],how=how,corners=[])
        info.set({'직접':'직접 지정한 위치입니다.','자동':f'AI가 찾은 {"바퀴" if own else part}입니다. 맞지 않으면 다시 그리세요.','':f'{part+("를" if own else "을")} 찾지 못했습니다. 직접 그려 주세요.'}[how]);draw()
    def at(e):return min(W,max(0,e.x)),min(H,max(0,e.y))
    def press(e):s.update(press=at(e),drag=False)
    def move(e):
        a=s['press'];b=at(e)
        if a is None or not s['drag'] and max(abs(a[0]-b[0]),abs(a[1]-b[1]))<6:return
        t=np.linspace(0,2*np.pi,49)[:-1];a,b=np.array(a),np.array(b)
        s.update(drag=True,corners=[],how='직접',pts=(a+b)/2+np.stack([np.cos(t),np.sin(t)],1)*(b-a)/2);draw()
    def release(e):
        if s['press'] is not None and not s['drag'] and len(s['corners'])<100:
            s['corners'].append(at(e));s.update(pts=s['corners'].copy(),how='직접')
        s['press']=None;info.set('확인을 누르면 이 위치를 사용합니다.');draw()
    def close():d.destroy();parent.grab_set()
    def save():
        if s['how']=='직접' and (s['pts'] is None or len(s['pts'])<3 or cv.contourArea(np.array(s['pts'],'f'))<60):info.set('조금 더 크게 그리거나 모서리를 3개 이상 찍어 주세요.');return
        pts=(np.array(s['pts'])/[W,H]).clip(0,1).tolist() if s['how']=='직접' else None
        close();done(pts)
    c.bind('<ButtonPress-1>',press);c.bind('<B1-Motion>',move);c.bind('<ButtonRelease-1>',release)
    row=tk.Frame(d,bg=BG);row.pack(pady=(10,0))
    for text,fn in (('자동으로 찾기',lambda:find(True)),('확인',save),('취소',close)):tk.Button(row,text=text,font=(F,12),command=fn,bg='#324353',fg=FG,relief='flat',padx=10).pack(side='left',padx=4)
    find();d.protocol('WM_DELETE_WINDOW',close);center(d,parent);d.grab_set();return d
