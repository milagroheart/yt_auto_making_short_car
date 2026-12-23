import tkinter as tk
from tkinter import ttk
from library_ui import center
import cv2 as cv, numpy as np, parts

def draw(parent,path,zones,done):
    cap=cv.VideoCapture(str(path));ok,f=cap.read();cap.release()
    if not ok:return
    w=tk.Toplevel(parent);w.title('부위 지정 · 원본 첫 장면');w.transient(parent);w.configure(bg='#171e25')
    font=('맑은 고딕',12);bg='#171e25';fg='#ecf5ff'
    h,b=f.shape[:2];scale=min(980/b,(w.winfo_screenheight()-300)/h,570/h)
    b,h=int(b*scale),int(h*scale)
    image=tk.PhotoImage(data=cv.imencode('.png',cv.resize(f,(b,h)))[1].tobytes())
    top=tk.Frame(w,bg=bg);top.pack(pady=6)
    mode=tk.StringVar(value='바퀴 · 타원');track=tk.BooleanVar(value=True);edge=tk.BooleanVar();alt=tk.BooleanVar()
    choose=ttk.Combobox(top,state='readonly',values=['바퀴 · 타원','차체 · 다각형'],textvariable=mode,width=14,font=font);choose.mode=mode;choose.pack(side='left')
    for k,v in [('움직임 추적',track),('윤곽선만',edge),('교대 B',alt)]:
        tk.Checkbutton(top,text=k,variable=v,font=font,bg=bg,fg=fg,selectcolor='#314256').pack(side='left')
    opt=tk.Frame(w,bg=bg);opt.pack()
    kind=tk.StringVar(value='백색 발광');seq=tk.BooleanVar(value=any(z.get('seq') for z in zones))
    ttk.Combobox(opt,state='readonly',values=['백색 발광','부분 반전','배경 반전'],textvariable=kind,width=13,font=font).pack(side='left')
    tk.Checkbutton(opt,text='반 박자마다 그린 순서로 점등 (A/B 대신)',variable=seq,font=font,bg=bg,fg=fg,selectcolor='#314256').pack(side='left')
    info=tk.StringVar()
    tk.Label(w,textvariable=info,bg=bg,fg=fg,font=font).pack()
    c=tk.Canvas(w,width=b,height=h,highlightthickness=0);c.pack();c.image=image
    row=tk.Frame(w,bg=bg);row.pack(pady=7)
    draft=[];items=parts.clean(zones)
    def render():
        c.delete('all');c.create_image(0,0,anchor='nw',image=image)
        info.set(f'{len(items)}개  ·  타원은 드래그, 다각형은 꼭짓점 클릭 후 영역 완성  ·  옵션은 그리기 전에 선택')
        for n,z in enumerate(items):
            pts=np.array(z['pts'])*[b,h];color='#ffb05f' if z['alt'] else '#65ffcd'
            c.create_polygon(*pts.flatten(),outline=color,width=2,fill='' if z['edge'] else color,stipple='gray25')
            c.create_text(*pts.mean(axis=0),text=z['kind']+' '+str(n+1)+('B' if z['alt'] else 'A'),fill=color,font=font)
        if draft:
            if choose.current()==0 and len(draft)>1:c.create_oval(*draft[0],*draft[-1],outline='yellow',width=2)
            elif len(draft)>1:c.create_line(*np.array(draft).flatten(),fill='yellow',width=2)
            for x,y in draft:c.create_oval(x-3,y-3,x+3,y+3,fill='yellow')
    def finish():
        pts=np.array(draft,'f')
        if choose.current()==0:
            if len(pts)<2 or min(abs(pts[1]-pts[0]))<5:return
            t=np.arange(48)*np.pi/24
            pts=pts.mean(axis=0)+np.stack([np.cos(t),np.sin(t)],1)*(pts[1]-pts[0])/2
        if len(pts)<3 or abs(cv.contourArea(pts.astype('f')))<12:return
        items.append(dict(kind=kind.get(),pts=(pts/[b,h]).tolist(),track=track.get(),edge=edge.get(),alt=alt.get()));draft.clear();render()
    def point(e):return (min(b,max(0,e.x)),min(h,max(0,e.y)))
    def start(e):
        if choose.current()==0:draft.clear()
        if len(draft)<160:draft.append(point(e))
        render()
    def drag(e):
        if choose.current()==0 and draft:draft[1:]=[point(e)];render()
    def release(e):
        if choose.current()==0:drag(e);finish()
    def undo():
        if draft:draft.pop()
        elif items:items.pop()
        render()
    def close():
        w.destroy();parent.grab_set()
    def save():
        if draft and choose.current()==1:
            finish()
            if draft:info.set('모서리를 3개 이상 지정하거나 실행 취소하세요.');return
        for item in items:item['seq']=seq.get()
        done(parts.clean(items));close()
    c.bind('<Button-1>',start);c.bind('<B1-Motion>',drag);c.bind('<ButtonRelease-1>',release)
    choose.bind('<<ComboboxSelected>>',lambda e:(draft.clear(),render()))
    for t,fn in [('영역 완성',finish),('실행 취소',undo),('모두 지우기',lambda:(draft.clear(),items.clear(),render())),('확인',save),('취소',close)]:
        tk.Button(row,text=t,font=font,command=fn,bg='#324353',fg=fg,relief='flat').pack(side='left',padx=4)
    render();w.protocol('WM_DELETE_WINDOW',close);center(w,parent);w.grab_set()
    return w


