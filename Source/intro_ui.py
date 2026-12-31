"""인트로의 차와 배경색을 고르는 화면 (내용은 introcar.py).

Picker: 'AI 자동 완성' 창과 '인트로 바꾸기' 창에 함께 쓰는 한 줄. CarBoard: 영상들의 차 사진에서 고르는 창.
Remake: 타임라인의 '추가 장면 ▼'에서 여는 창. 컷과 효과는 두고 인트로만 다시 만듭니다.
"""
import copy,queue,threading
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser,ttk
import cv2 as cv
import numpy as np
import autopilot,chime,designs,frames,hyper,introcar
from engine import read_info
from library_ui import center
from main_ui import BG,P,T,M,A,B,F,Choice,SideBar,small

ANY='AI가 고르기';OWN='직접 고르기…';CELL=(118,150);COLUMNS=6
_small={}   # 영상마다 한 번만 읽은 작은 차 사진

def photo(img):return tk.PhotoImage(data=cv.imencode('.png',img)[1].tobytes())
def cover(img,w,h):
 """잘라서 칸을 꽉 채운 그림."""
 r=max(w/img.shape[1],h/img.shape[0]);img=cv.resize(img,(max(w,round(img.shape[1]*r)),max(h,round(img.shape[0]*r))),interpolation=cv.INTER_AREA);y,x=(img.shape[0]-h)//2,(img.shape[1]-w)//2;return img[y:y+h,x:x+w]
def picture(path):
 """영상에서 차가 잘 보이는 장면의 작은 그림. 읽지 못하면 None."""
 if path not in _small:
  try:img=autopilot.view(path,read_info,480)
  except Exception:img=None   # 깨진 영상 하나 때문에 창이 멈추지 않게 합니다
  if img is None:return None
  _small[path]=cover(img,*CELL)
 return _small[path]
def short(path,n=18):
 s=Path(path).stem;return s if len(s)<=n else s[:n-1]+'…'

class CarBoard:
 """영상마다 차 사진을 보여 주고 하나를 고르게 합니다. done(영상 경로 또는 '')"""
 def __init__(self,parent,files,now,done):
  self.parent=parent;self.done=done;self.closed=False;self.q=queue.Queue();self.pics=[];self.cells={}
  w=self.w=tk.Toplevel(parent);w.withdraw();w.title('BeatCut   /   인트로에 나올 차');w.configure(bg=P,padx=18,pady=14);w.transient(parent)
  tk.Label(w,text='인트로에 나올 차를 고르세요.',font=(F,14),bg=P,fg=T,anchor='w').pack(fill='x')
  tk.Label(w,text='고른 영상에서 차가 가장 온전하게 보이는 장면을 자동으로 찾아 오려 씁니다.',font=(F,11),bg=P,fg=M,anchor='w').pack(fill='x',pady=(0,8))
  row=tk.Frame(w,bg=P);row.pack(fill='x',side='bottom',pady=(10,0));small(row,'닫기',self.close).pack(side='right');b=small(row,ANY,lambda:self.pick(''),A if not now else T);b.pack(side='left')
  files=list(dict.fromkeys(map(str,files)));rows=-(-len(files)//COLUMNS);tall=CELL[1]+44
  box=tk.Frame(w,bg=P);box.pack(fill='both',expand=True);c=self.canvas=tk.Canvas(box,bg=P,highlightthickness=0,width=COLUMNS*(CELL[0]+14),height=min(3,max(1,rows))*tall);c.pack(side='left',fill='both',expand=True)
  inside=tk.Frame(c,bg=P);c.create_window(0,0,window=inside,anchor='nw');blank=tk.PhotoImage(width=CELL[0],height=CELL[1]);self.pics.append(blank)
  for n,f in enumerate(files):
   b=self.cells[f]=tk.Button(inside,image=blank,text=f'{n+1:02} {short(f,12)}',compound='top',command=lambda f=f:self.pick(f),font=(F,9),bg=B,fg=T,relief='flat',bd=0,highlightthickness=2,highlightbackground=A if f==now else P,activebackground='#3a4450',activeforeground=T,cursor='hand2')
   b.grid(row=n//COLUMNS,column=n%COLUMNS,padx=3,pady=3)
  inside.update_idletasks();c.config(scrollregion=(0,0,inside.winfo_reqwidth(),inside.winfo_reqheight()))
  if rows>3:
   side=SideBar(box,c.yview);side.pack(side='right',fill='y');c.config(yscrollcommand=side.set);w.bind('<MouseWheel>',lambda e:c.yview_scroll(-1 if e.delta>0 else 1,'units'));c.config(yscrollincrement=60)
  def work():
   for f,img in zip(files,frames.each(lambda f:None if self.closed else picture(f),files)):
    if self.closed:return
    self.q.put((f,img))
  threading.Thread(target=work,daemon=True).start()
  w.protocol('WM_DELETE_WINDOW',self.close);w.bind('<Escape>',lambda e:self.close());center(w,parent);w.grab_set();self.poll()
 def poll(self):
  while not self.q.empty():
   f,img=self.q.get()
   if img is not None:p=photo(img);self.pics.append(p);self.cells[f].config(image=p)
  self.job=self.w.after(100,self.poll)
 def pick(self,f):self.close();self.done(f)
 def close(self):self.closed=True;self.w.after_cancel(self.job);self.w.destroy();self.parent.grab_set()

class Picker(tk.Frame):
 """[차 고르기] [배경색] 한 줄. car = 영상 경로 또는 '', color = '#rrggbb' 또는 ''."""
 def __init__(self,parent,win,files,car='',color=''):
  super().__init__(parent,bg=parent['bg']);self.win=win;self.files=files;self.car=car if car in map(str,files) else '';self.color=color
  self.button=small(self,'',lambda:CarBoard(win,files,self.car,self.set_car),size=12);self.button.pack(side='left')
  tk.Label(self,text='배경색',font=(F,13),bg=self['bg'],fg=M).pack(side='left',padx=(16,6))
  self.name=tk.StringVar();box=ttk.Combobox(self,textvariable=self.name,values=[ANY,*introcar.COLORS,OWN],state='readonly',font=(F,12),width=12,height=12);box.pack(side='left');box.bind('<<ComboboxSelected>>',lambda e:self.chosen())
  self.chip=tk.Label(self,width=4,bg=self['bg'],font=(F,12));self.chip.pack(side='left',padx=8);self.show()
 def set_car(self,f):self.car=f;self.show()
 def chosen(self):
  k=self.name.get()
  if k==OWN:
   picked=colorchooser.askcolor(self.color or '#10264f',parent=self.win,title='인트로 배경색')[1];self.win.grab_set()
   if picked:self.color=picked
  else:self.color=introcar.COLORS.get(k,'')
  self.show()
 def show(self):
  self.button.config(text='차:  '+(short(self.car) if self.car else ANY),fg=A if self.car else T)
  self.name.set(next((k for k,v in introcar.COLORS.items() if v==self.color),self.color) if self.color else ANY);self.chip.config(bg=self.color or self['bg'])

class Remake:
 """이미 만든 영상의 인트로를 다시 만드는 창. win = 타임라인 창."""
 def __init__(self,win):
  self.win=win;self.app=win.app;self.q=queue.Queue();self.stop=threading.Event();self.working=False;self.pics=[];tl=win.tl;old=introcar.before(tl,self.app.var['style'].get());self.kinds={r['kind'] for r in tl['films']}
  w=self.w=tk.Toplevel(win.w);w.withdraw();w.title('BeatCut   /   인트로 바꾸기');w.configure(bg=P,padx=22,pady=16);w.transient(win.w)
  self.text(w,'컷과 효과는 그대로 두고 인트로를 다시 만듭니다.',14,T).pack(fill='x',pady=(0,8))
  body=tk.Frame(w,bg=P);body.pack(fill='both');side=tk.Frame(body,bg=P);side.pack(side='left',anchor='n',padx=(0,18));self.main=tk.Frame(body,bg=P);self.main.pack(side='left',fill='both',expand=True)
  for kind,name in (('intro','지금 인트로'),*((('outro','지금 엔딩'),) if not old['known'] else ())):
   r=next((r for r in tl['films'] if r['kind']==kind),None);img=hyper.picture(str(Path(r['dir'])/f"{int(r['count']*(.55 if kind=='intro' else .8)):04}.webp"),270,480) if r else None
   if img is None:continue
   self.text(side,name,11,M).pack(anchor='w');p=photo(cover(img[:,:,:3],135 if not old['known'] else 180,240 if not old['known'] else 320));self.pics.append(p);tk.Label(side,image=p,bg=BG,bd=0).pack(pady=(2,8))
  self.pick=Picker(self.row('인트로'),w,self.app.files,old['car'],old['color']);self.pick.pack(side='left')
  self.design=tk.StringVar(value=old['design']);Choice(self.row('디자인'),self.design,[(k,k) for k in designs.SETS],size=12).pack(side='left')
  self.night=tk.BooleanVar(value=old['night']);Choice(self.row('차 사진'),self.night,[(False,'원본 그대로'),(True,'밤처럼')],size=12).pack(side='left')
  self.fields={}
  for k,name,hint in (('title','제목',''),('small','작은 글자','비우면 넣지 않습니다'),('end','마지막 글자','엔딩을 다시 만들 때 씁니다')):
   if k=='end' and 'outro' not in self.kinds:self.fields[k]=tk.StringVar(value=old[k]);continue
   row=self.row(name);v=self.fields[k]=tk.StringVar(value=old[k]);tk.Entry(row,textvariable=v,font=(F,14),bg=B,fg=T,insertbackground=T,bd=0,width=26).pack(side='left',ipady=5);self.text(row,hint,11,M).pack(side='left',padx=10)
  self.all=tk.BooleanVar(value=True)
  if len(self.kinds)>1:tk.Checkbutton(self.row(''),text='3분할, 엔딩 등 나머지 추가 장면도 같은 색으로 맞추기',variable=self.all,font=(F,12),bg=P,fg=T,selectcolor=BG,activebackground=P,activeforeground=A,bd=0).pack(side='left')
  if not old['known']:self.text(self.main,'이 영상은 글자와 디자인 기록이 없습니다. 왼쪽 그림을 보고 제목을 적고, 디자인과 마지막 글자가 맞는지 확인하세요.',11,A,470).pack(fill='x',pady=(4,0))
  self.say=tk.StringVar();tk.Label(w,textvariable=self.say,font=(F,12),bg=P,fg=A,anchor='w',justify='left',wraplength=680).pack(fill='x',pady=(8,0))
  row=tk.Frame(w,bg=P);row.pack(fill='x',pady=(8,0));self.go=small(row,'다시 만들기',self.start,BG,15,True,7);self.go.config(bg=A);self.go.pack(side='right');small(row,'닫기',self.close,size=13,pady=7).pack(side='right',padx=8)
  w.protocol('WM_DELETE_WINDOW',self.close);w.bind('<Escape>',lambda e:self.close());center(w,win.w);w.grab_set();self.poll()
 def text(self,p,t,size,color,wrap=0):return tk.Label(p,text=t,font=(F,size),bg=P,fg=color,anchor='w',justify='left',wraplength=wrap)
 def row(self,name):
  row=tk.Frame(self.main,bg=P);row.pack(fill='x',pady=4);tk.Label(row,text=name,font=(F,13),bg=P,fg=M,width=9,anchor='w').pack(side='left');return row
 def start(self):
  if self.working:return
  pick={k:v.get().strip()[:n] for (k,v),n in zip(self.fields.items(),(40,30,40))};pick.update(car=self.pick.car,color=self.pick.color,design=self.design.get(),night=self.night.get(),all=self.all.get())
  if not pick['title']:self.say.set('인트로에 넣을 제목을 적어 주세요.');return
  if pick['all'] and 'outro' in self.kinds and not pick['end']:self.say.set('엔딩에 넣을 마지막 글자를 적어 주세요.');return
  try:o=self.win.job()
  except ValueError:self.say.set('메인 화면의 길이와 BPM을 확인하세요.');return
  tl=copy.deepcopy(self.win.tl);o['track_dir']=str(Path(tl['audio']).parent)   # 지금 추가 장면이 있는 곳
  self.working=True;self.stop.clear();self.go.config(state='disabled');self.say.set('준비하는 중…');self.step='';self.part=0
  def check():
   if self.stop.is_set():raise InterruptedError('취소했습니다.')
  def work():
   try:self.q.put(('done',introcar.remake(o,tl,pick,lambda s:self.q.put(('say',s)),check,lambda v:self.q.put(('part',v)))))
   except InterruptedError:self.q.put(('fail','취소했습니다. 바뀐 것은 없습니다.'))
   except Exception as ex:self.q.put(('fail','만들지 못했습니다. 예전 인트로는 그대로 있습니다.\n'+str(ex)[:200]))
  threading.Thread(target=work,daemon=True).start()
 def poll(self):
  while not self.q.empty():
   k,x=self.q.get()
   if k in ('say','part'):
    if self.stop.is_set():continue
    if k=='say':self.step=x;self.part=0
    else:self.part=x
    self.say.set(self.step+(f' {self.part:.0f}%' if self.part else '…'));continue
   self.working=False;self.go.config(state='normal')
   if k=='fail':self.say.set(x);continue
   rows,note=x;win=self.win;chime.ring();self.close()
   def fn():win.tl['films']=rows
   if win.edit(fn):
    r=next(r for r in rows if r['kind']=='intro');win.play((r['a'],min(win.total,r['a']+r['n']+win.tl['fps']//2)))   # 바뀐 인트로를 바로 보여 줍니다
    win.msg.set((note+' ' if note else '')+"인트로를 바꿨습니다. '이 타임라인으로 영상 만들기'를 누르면 저장됩니다. Ctrl+Z로 되돌립니다.")
   return
  self.job=self.w.after(120,self.poll)
 def close(self):
  if self.working:self.stop.set();self.say.set('취소하는 중…');return
  self.w.after_cancel(self.job);self.w.destroy();self.win.w.grab_set();self.win.w.focus_set()
