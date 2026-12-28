import tkinter as tk
from tkinter import ttk
import cv2 as cv
import car_ai, effects, part_ui, pulse, parts
from tkinter import filedialog
from music import MODES
from library_ui import center
from tracks import MUSIC

def show(app):
    from engine import fit,dims
    i=(app.list.curselection() or (0,))[0]
    bg='#181e24';fg='#eef3ff';green='#97f7b3';font=('맑은 고딕',13)

    # 창 생성 및 중앙 배치 개선
    w=tk.Toplevel(app.r)
    w.title('영상 효과')
    w.configure(bg=bg,padx=18,pady=16)
    w.transient(app.r)  # 부모 창 위에 표시
    w.resizable(True, True)  # 크기 조절 가능하도록 변경

    # 레이아웃: 좌우 분할 구조 유지
    left=tk.Frame(w,bg=bg);left.pack(side='left',padx=(0,18),fill='y')
    right=tk.Frame(w,bg=bg);right.pack(side='left',fill='both',expand=True)
    def label(p,t):
        tk.Label(p,text=t,font=font,bg=bg,fg=green).pack(anchor='w',pady=4)
    def btn(p,t,fn):
        tk.Button(p,text=t,font=font,command=fn,bg='#33404c',fg=fg,relief='flat').pack(side='left',padx=3)
    label(left,'적용 대상')
    target=ttk.Combobox(left,values=['전체 영상']+[f'{j+1:02}   '+str(f).replace(chr(92),'/').split('/')[-1] for j,f in enumerate(app.files)],state='readonly',font=font,width=34)
    target.pack(fill='x');target.current(i+1 if app.files else 0)
    names={k:tk.BooleanVar() for k in effects.NAMES}
    power=tk.IntVar();interval=tk.IntVar();mute=tk.BooleanVar()
    label(left,'비트 효과  ·  여러 개 선택 가능')
    box=tk.Frame(left,bg=bg);box.pack(anchor='w')
    def check(p,k,v):
        return tk.Checkbutton(p,text=k,variable=v,font=font,bg=bg,fg=fg,selectcolor='#303944',activebackground=bg,activeforeground=green,command=preview)
    groups=tk.StringVar();pattern=tk.StringVar()
    def selected():return groups.get().split(',') if groups.get() else []
    def config():
        return dict(car=selected(),pattern=pattern.get(),names=[k for k,v in names.items() if v.get()],power=power.get(),interval=interval.get(),mute=mute.get())
    def preview(*_):
        player.stop()
        if frame[0] is None:return
        g=effects.apply(frame[0],config(),0,0)
        pic=tk.PhotoImage(data=cv.imencode('.png',g)[1].tobytes())
        image.config(image=pic,text='');image.pic=pic
    for j,(k,v) in enumerate(names.items()):check(box,k,v).grid(row=j//2,column=j%2,sticky='w',padx=6)
    for title,var,vals in [('강도 (%)',power,[20,40,60,80,100]),('간격 (박)',interval,[1,2,4])]:
        row=tk.Frame(left,bg=bg);row.pack(fill='x',pady=3)
        cb=ttk.Combobox(row,textvariable=var,values=vals,state='readonly',width=6,font=font);cb.pack(side='right');cb.bind('<<ComboboxSelected>>',preview);label(row,title)
    check(left,'기본 비트 줌 · 흔들림 제외',mute).pack(anchor='w')
    label(right,'선택 영상  ·  음악 비트 미리보기')
    frame=[None];image=tk.Label(right,text='영상 추가 후 미리보기',bg='#101419',fg=fg,font=font);image.pack()
    zones=[parts.clean(z) for z in app.zones]
    msg=tk.StringVar();player=pulse.Player(w,image,msg)
    controls=tk.Frame(right,bg=bg);controls.pack(pady=5)
    def index():return i if target.current()==0 else target.current()-1
    def update_note():
        indicator.set(f'{len(selected())}종 · {pattern.get()}' if selected() else '꺼짐')
        if app.files:msg.set(f'{index()+1}번 영상 · 포인트 {len(zones[index()])}개 · 최대 6초')
    def draw():
        if not app.files:return
        player.stop();j=index()
        def accept(items):
            zones[j]=items;preview();update_note()
        part_ui.draw(w,app.files[j],zones[j],accept)
    def recognize():
        player.stop()
        dlg=tk.Toplevel(w);dlg.title('로컬 AI · 차량 부품');dlg.transient(w);dlg.configure(bg=bg,padx=18,pady=12)
        label(dlg,'영상 재생과 출력 중 자동 재인식 · CPU')
        found=[]
        if app.files:
            cap=cv.VideoCapture(str(app.files[index()]));ok,f=cap.read();cap.release()
            if ok:
                try:found=car_ai.detect(f,car_ai.GROUPS)
                except Exception as ex:msg.set(str(ex)[:130]);dlg.destroy();return
                h,b=f.shape[:2];r=min(500/b,220/h)
                g=cv.resize(f,(int(b*r),int(h*r)))
                for _,_,poly in found:cv.polylines(g,[(poly*[g.shape[1],len(g)]).astype('int32')],True,(78,255,170),2)
                pic=tk.PhotoImage(data=cv.imencode('.png',g)[1].tobytes())
                tk.Label(dlg,image=pic,bg=bg).pack();dlg.pic=pic
                tk.Label(dlg,text='첫 장면  ·  '+(' / '.join(dict.fromkeys(x[0] for x in found)) or '미검출 · 이후 장면도 검색합니다'),bg=bg,fg=fg,font=('맑은 고딕',11),wraplength=490).pack()
        box=tk.Frame(dlg,bg=bg);box.pack()
        opts={k:tk.BooleanVar(value=k in (selected() or list(car_ai.GROUPS)[:5])) for k in car_ai.GROUPS}
        for n,(k,v) in enumerate(opts.items()):
            tk.Checkbutton(box,text=k,variable=v,font=font,bg=bg,fg=fg,selectcolor='#303944').grid(row=n//3,column=n%3,sticky='w')
        choice=ttk.Combobox(dlg,state='readonly',values=car_ai.MODES,font=font)
        choice.set(pattern.get());choice.pack(pady=6)
        actions=tk.Frame(dlg,bg=bg);actions.pack()
        def close():dlg.destroy();w.grab_set()
        def accept(off=False,manual=False):
            keys=[] if off else [k for k,v in opts.items() if v.get()]
            if manual:
                items=car_ai.regions([item for item in found if item[0] in keys],choice.get())
                if not items:return
                zones[index()].extend(items);keys=[]
            groups.set(','.join(keys));pattern.set(choice.get());close();preview();update_note()
            if manual:draw()
        btn(actions,'자동 켜기',accept);btn(actions,'자동 끄기',lambda:accept(True))
        if found:btn(actions,'첫 장면 수동 편집',lambda:accept(manual=True))
        btn(actions,'취소',close);center(dlg,w);dlg.grab_set()
    cached=['']
    def play():
        if not app.files:return
        player.stop()
        o={k:v.get() for k,v in app.var.items()}
        if o['mode']==MODES[3]:
            if not cached[0]:
                cached[0]=filedialog.askopenfilename(parent=w,title='미리보기용 기존 음원 선택 · 새 크레딧 사용 없음',initialdir=str(MUSIC),filetypes=[('음악','*.mp3 *.wav *.m4a *.aac *.flac *.ogg')])
            if not cached[0]:return
            o['music']=cached[0]
        o.update(path=app.files[index()],original=app.files[0],volume=app.vol.get(),breakend=app.end.get(),eq=app.eq,amount=int(o['amount']))
        player.start(o,config(),zones[index()])
    btn(controls,'▶ 비트 재생',play);btn(controls,'정지',lambda:(preview(),update_note()));btn(controls,'부위 지정',draw)
    airow=tk.Frame(right,bg=bg);airow.pack()
    btn(airow,'AI 부품 자동 인식',recognize)
    indicator=tk.StringVar()
    tk.Label(airow,textvariable=indicator,bg=bg,fg=green,font=('맑은 고딕',11)).pack(side='left')
    tk.Label(right,textvariable=msg,font=('맑은 고딕',11),bg=bg,fg=green,wraplength=430).pack()
    status=tk.StringVar()
    tk.Label(left,textvariable=status,font=('맑은 고딕',11),bg=bg,fg=green).pack(anchor='w',pady=6)
    bar=tk.Frame(left,bg=bg);bar.pack(anchor='w')
    def load(*_):
        j=target.current()-1
        custom=j>=0 and app.fx_rows[j] is not None
        c=app.fx_rows[j] if custom else app.fx
        for k,v in names.items():v.set(k in c['names'])
        groups.set(','.join(c['car']));pattern.set(c['pattern'])
        power.set(c['power']);interval.set(c['interval']);mute.set(c['mute'])
        status.set('전체 적용 시 개별 설정도 교체됩니다.' if j<0 else ('개별 설정' if custom else '전체 설정 사용 중'))
        reset.config(state='normal' if j>=0 else 'disabled')
        if app.files:
            cap=cv.VideoCapture(str(app.files[i if j<0 else j]));ok,f=cap.read();cap.release()
            x,y=dims(app.var['ratio'].get(),720);r=min(480/x,400/y)
            frame[0]=fit(f,int(x*r),int(y*r),app.var['fit'].get()) if ok else None
            if not ok:image.config(image='',text='읽기 실패')
        preview();update_note()
    def save(inherit=False):
        j=target.current()-1
        if j<0:app.fx=config();app.fx_rows=[None]*len(app.files)
        else:app.fx_rows[j]=None if inherit else config()
        app.zones=zones
        app.refresh(i if j<0 else j);w.destroy()
    btn(bar,'적용',save);btn(bar,'전체 설정으로 복귀',lambda:save(True));reset=bar.winfo_children()[-1];btn(bar,'취소',w.destroy)
    target.bind('<<ComboboxSelected>>',load)
    load()

    # 메인 창 중앙에 배치 (창이 완전히 생성된 후)
    w.update_idletasks()
    center(w,app.r)
    w.grab_set()
    return w
