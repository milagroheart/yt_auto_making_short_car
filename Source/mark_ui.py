import tkinter as tk
from tkinter import ttk,filedialog,colorchooser
from pathlib import Path
import base64,time
from engine import fit,dims,cv,np
from library_ui import center
import mark_store
from watermark import DEFAULT,FONTS,MOTIONS,Mark,normalize
BG='#101317';P='#1b2027';T='#f3f5f7';M='#b5c0cd';A='#a6f4a1';B='#303946'
F=('맑은 고딕',11)
class Editor:
 def __init__(self,app):
    self.app=app;self.timer=None;self.pending=None;self.overlay=None;self.drag=None
    self.win=w=tk.Toplevel(app.r);w.withdraw();w.title('BeatCut   /   워터마크');w.configure(bg=BG,padx=14,pady=12);w.transient(app.r)
    self.vars={k:(tk.BooleanVar if type(v)==bool else tk.IntVar if type(v)==int else tk.StringVar)(w,value=v) for k,v in app.mark.items()}
    v=self.vars;self.msg=tk.StringVar()
    left=tk.Frame(w,bg=BG);left.pack(side='left',fill='y',padx=(0,14))
    right=tk.Frame(w,bg=P,padx=13,pady=9);right.pack(side='right',fill='both')
    def row():
        a=tk.Frame(right,bg=P);a.pack(fill='x',pady=3);return a
    def label(a,s):tk.Label(a,text=s,font=F,fg=M,bg=P).pack(side='left',padx=4)
    def btn(a,t,cmd,bright=False):
        b=tk.Button(a,text=t,font=F,command=cmd,bg=A if bright else B,fg=BG if bright else T,relief='flat',padx=8,pady=4)
        b.pack(side='left',padx=3);return b
    def combo(a,k,options,width):
        ttk.Combobox(a,textvariable=v[k],values=options,state='readonly',width=width,font=F).pack(side='left',padx=3)
    def check(a,k,s):
        tk.Checkbutton(a,variable=v[k],text=s,font=F,bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=T).pack(side='left')
    def scale(k,s,lo,hi):
        a=row();tk.Label(a,text=s,width=12,anchor='w',font=F,bg=P,fg=M).pack(side='left')
        tk.Scale(a,orient='horizontal',variable=v[k],from_=lo,to=hi,showvalue=False,bg=P,troughcolor=BG,activebackground=A,highlightthickness=0,bd=0,length=238).pack(side='left',fill='x',expand=True)
        tk.Label(a,textvariable=v[k],font=F,width=4,fg=A,bg=P).pack(side='right')
    self.width,self.height=dims(app.var['ratio'].get(),int(app.var['resolution'].get()))
    factor=min(385/self.width,510/self.height)
    self.pw,self.ph=round(self.width*factor),round(self.height*factor)
    self.duration=int(app.var['duration'].get()) if app.var['duration'].get().isdigit() and len(app.var['duration'].get())<=3 else 20   # 600초까지
    src=app.frame_image
    self.bg=fit(src,self.width,self.height,app.var['fit'].get()) if src is not None else np.full((self.height,self.width,3),(55,47,39),np.uint8)
    self.bg=cv.resize(self.bg,(self.pw,self.ph),interpolation=cv.INTER_AREA)
    tk.Label(left,text='미리보기   /   '+app.var['ratio'].get(),bg=BG,fg=A,font=F).pack(pady=6)
    self.canvas=c=tk.Canvas(left,width=self.pw,height=self.ph,bg=BG,highlightthickness=0,cursor='fleur')
    c.pack(expand=True);self.item=c.create_image(0,0,anchor='nw')
    for event,handler in [('<ButtonPress-1>',self.press),('<B1-Motion>',self.move),('<ButtonRelease-1>',self.release)]:c.bind(event,handler)
    tk.Label(left,text='클릭하거나 끌어서 위치 조정',font=F,bg=BG,fg=T).pack(pady=6)
    a=row();check(a,'enabled','워터마크 사용');combo(a,'kind',['문자','이미지'],8)
    btn(a,'기본값',self.reset);btn(a,'처음 값',lambda:self.reset(DEFAULT))   # 내가 저장한 기본값 / 프로그램의 처음 값
    a=row();label(a,'문구');tk.Entry(a,textvariable=v['text'],width=37,font=F,fg=T,bg=BG,insertbackground=T,bd=0).pack(fill='x',expand=True,ipady=5,padx=4)
    a=row();combo(a,'font',list(FONTS),14);self.color=btn(a,'글자색',self.pick_color);check(a,'shadow','그림자');check(a,'outline','테두리')
    a=row();btn(a,'로고 파일',self.pick_logo)
    self.logo=tk.Label(a,text='',font=F,fg=M,bg=P,width=26,anchor='w');self.logo.pack(side='left')
    scale('size','너비 (%)',3,98);scale('opacity','불투명도 (%)',1,100)
    for j,y in enumerate((5,50,95)):
        a=row()
        for i,x in enumerate((5,50,95)):
            t=[['↖ 왼쪽 위','↑ 중앙 위','↗ 오른쪽 위'],['← 왼쪽','중앙','오른쪽 →'],['↙ 왼쪽 아래','↓ 중앙 아래','↘ 오른쪽 아래']][j][i]
            btn(a,t,lambda x=x,y=y:self.position(x,y)).config(width=12)
    scale('x','가로 위치 (%)',0,100);scale('y','세로 위치 (%)',0,100)
    a=row();label(a,'움직임');combo(a,'motion',MOTIONS,14)
    scale('radius','이동 폭 (%)',0,20);scale('cycles','반복 횟수',1,10)
    tk.Label(right,textvariable=self.msg,fg=A,bg=P,font=F,wraplength=420,justify='left').pack(anchor='w',pady=4)
    a=row();btn(a,'적용',self.save,True);btn(a,'기본값으로 저장',self.save_default);btn(a,'취소',self.close)
    for key,var in v.items():var.trace_add('write',lambda *args,k=key:self.changed(k))
    w.protocol('WM_DELETE_WINDOW',self.close);w.bind('<Escape>',lambda e:self.close())
    self.start=time.monotonic();self.render();center(w,app.r);w.grab_set()
 def reset(self,values=None):
    for k,value in (values or mark_store.load()).items():self.vars[k].set(value)
    self.vars['enabled'].set(True)
 def pick_logo(self):
    path=filedialog.askopenfilename(parent=self.win,filetypes=[('로고','*.png *.jpg *.jpeg *.webp *.bmp')])
    if path:
        self.vars['image'].set(path);self.vars['kind'].set('이미지');self.vars['enabled'].set(True)
 def pick_color(self):
    color=colorchooser.askcolor(color=self.vars['color'].get(),parent=self.win)[1]
    if color:self.vars['color'].set(color)
 def current(self):return normalize({k:v.get() for k,v in self.vars.items()})
 def position(self,x,y):
    self.vars['x'].set(x);self.vars['y'].set(y)
 def press(self,e):
    if not self.overlay:return
    self.drag=(0,0);self.move(e)
 def release(self,e):self.drag=None
 def move(self,e):
    if not self.overlay or self.drag is None:return
    def pct(pos,width,total):
        return min(100,max(0,round(100*(pos-width/2)/max(1,total-width))))
    self.position(pct(e.x,self.overlay.width,self.pw),pct(e.y,self.overlay.height,self.ph))
 def changed(self,k):
    if k!='enabled' and not self.vars['enabled'].get():self.vars['enabled'].set(True)
    if k in ('x','y','cycles','radius') and self.overlay:
        self.overlay.d.update(self.current());self.paint();return
    if self.pending:self.win.after_cancel(self.pending)
    self.pending=self.win.after(45,self.render)
 def paint(self):
    frame=self.bg.copy()
    if self.overlay:
        t=(time.monotonic()-self.start)/max(1,self.duration)
        if self.drag is not None:
            mode=self.overlay.d['motion'];self.overlay.d['motion']='고정'
            self.overlay.apply(frame,0);self.overlay.d['motion']=mode
        else:self.overlay.apply(frame,t)
    self.photo=tk.PhotoImage(data=base64.b64encode(cv.imencode('.png',frame)[1]).decode())
    self.canvas.itemconfigure(self.item,image=self.photo)
 def tick(self):
    self.timer=None
    if self.overlay and self.overlay.d['motion']!='고정':
        self.paint();self.timer=self.win.after(50,self.tick)
 def render(self):
    self.pending=None
    if self.timer:self.win.after_cancel(self.timer);self.timer=None
    d=self.current();self.overlay=None
    self.logo.configure(text=Path(d['image']).name or '투명 PNG 권장')
    self.color.configure(bg=d['color'],fg='#111111' if sum(bytes.fromhex(d['color'][1:]))>380 else '#FFFFFF')
    self.msg.set('적용하면 영상 전체에 표시됩니다.' if d['enabled'] else '사용을 체크하면 미리보기가 표시됩니다.')
    if d['enabled']:
        try:self.overlay=Mark(d,self.pw,self.ph)
        except (OSError,ValueError) as e:self.msg.set(str(e))
    self.paint();self.tick()
 def save_default(self):
    # 새 프로젝트에 쓸 기본값으로 저장. 지금 영상에는 적용을 눌러야 들어갑니다
    if self.pending:self.win.after_cancel(self.pending)
    self.render();d=self.current()
    if d['enabled'] and not self.overlay:return
    try:mark_store.save(d)
    except OSError as e:self.msg.set('기본값을 저장하지 못했습니다. '+str(e)[:120]);return
    self.msg.set('기본값으로 저장했습니다. 새 프로젝트부터 '+('이 워터마크가 켜진 채로' if d['enabled'] else '워터마크가 꺼진 채로')+' 시작합니다. 지금 영상에도 쓰려면 적용을 누르세요.')
 def save(self):
    if self.pending:self.win.after_cancel(self.pending)
    self.render();d=self.current()
    if d['enabled'] and not self.overlay:return
    self.app.mark=d;self.app.mark_label.set('워터마크  ON' if d['enabled'] else '워터마크  OFF')
    self.app.schedule_image();self.close()
 def close(self):
    for job in [self.timer,self.pending]:
        if job:self.win.after_cancel(job)
    self.win.destroy()
