import tkinter as tk
import queue, threading, time, tempfile
from pathlib import Path
import cv2 as cv, numpy as np
import effects,soundmeter
from music import SHORTEST,LONGEST,MODES,begin,wait,later,compose,decode,fit_audio,find_beats,RATE,dims,APP
from engine import motion,fit,read_info
from parts import Track
import equalizer   # same sound as the finished video

FPS=24
def render(o,cfg,z,check):
    d=int(o['duration']);bpm=int(o['bpm']);o['bpm']=bpm;mode=MODES.index(o['mode'])
    if not SHORTEST<=d<=LONGEST or not 70<=bpm<=200:raise ValueError('길이와 BPM을 확인하세요.')
    if mode==0:x,beats=compose(d,bpm,o['style'])
    else:
        path=o['original'] if mode==2 else o['music'];x=fit_audio(decode(path,d,begin(o)),RATE*d,o['loop'])
        beats=find_beats(x,path,begin(o),d)   # 못 찾으면 바로 아래에서 설정의 BPM을 씁니다
    if len(beats)<2:beats=np.arange(0,d,60/bpm)
    x,beats=later(x,beats,wait(o))   # 노래 지연
    check()
    if mode==0 and not o['loop']:x[-12000:]*=np.linspace(1,0,12000)[:,None]
    if o['breakend']:
        last=next((b for b in reversed(beats) if b<d-.19),d-.4)
        x=x*np.clip(1-(np.arange(len(x))/RATE-last-.07)/.12,0,1)[:,None]
    grid=np.unique(np.clip(np.rint(beats*FPS).astype(int),0,d*FPS-1))
    if grid[0]>.20*FPS:grid=np.r_[0,grid]
    path=o['path'];rate,count=read_info(path)
    n=min(6,d)*FPS
    track=Track(path,z,min(count-1,int(rate*n/FPS)),check,cfg)
    w,h=dims(o['ratio'],720);r=min(480/w,400/h);w,h=int(w*r),int(h*r)
    cap=cv.VideoCapture(str(path));last=-1;frames=[];trail=None
    try:
        for i in range(n):
            check();k=int(effects.hold(cfg,i,FPS)*rate/FPS)%count
            if k<last:cap.set(1,0);last=-1
            if k>last:
                for _ in range(last+1,k):cap.grab()
                ok,f=cap.read()
                if not ok:raise ValueError('영상 읽기 실패')
                last=k
            beat=max(0,int(np.searchsorted(grid,i,side='right'))-1)
            dt=(i-grid[beat])/FPS
            g=fit(track.light(f,k,cfg,beat,dt,(grid[beat+1]-grid[beat])/FPS if beat+1<len(grid) else 60/o['bpm']),w,h,o['fit'])
            g=motion(g,cfg,beat,dt,o,dict(i=i,period=(grid[beat+1]-grid[beat])/FPS if beat+1<len(grid) else 60/o['bpm']))   # period는 번쩍임 횟수를 정하는 데 씁니다
            if effects.trail(cfg):
                trail=g.astype(np.float32) if i==0 else cv.accumulateWeighted(g,trail,1-np.exp(-1/FPS/effects.trail(cfg)))
                g=cv.convertScaleAbs(trail)
            frames.append(cv.imencode('.png',g,[cv.IMWRITE_PNG_COMPRESSION,1])[1].tobytes())
    finally:cap.release()
    note=' · 일부 포인트 추적 끊김' if track.lost else ''
    if track.auto and not track.auto.total:note+=' · 선택한 부품 미검출'
    only=[k for k in effects.TIMELINE if k in cfg['names']]
    if only:note+=' · 타임라인 편집에서만 보이는 효과: '+', '.join(only)
    return frames,equalizer.apply(x,o.get('eq'))[:n*RATE//FPS]*(o['volume']/100),note

class Player:
    def __init__(self,w,image,msg):
        self.w=w;self.image=image;self.msg=msg;self.event=None;self.temp=None;self.job=None
        w.bind('<Destroy>',lambda e:self.stop() if e.widget==w else None,add='+')
    def stop(self):
        if self.event:self.event.set();self.event=None
        if self.job:self.w.after_cancel(self.job);self.job=None
        if self.temp:
            soundmeter.stop();self.temp.cleanup();self.temp=None
    def start(self,o,cfg,z):
        self.stop();ev=self.event=threading.Event();q=queue.Queue()
        self.msg.set('음악 분석 및 미리보기 준비 중…')
        def check():
            if ev.is_set():raise InterruptedError()
        def work():
            try:q.put(render(o,cfg,z,check))
            except Exception as e:q.put(str(e))
        def poll():
            self.job=None
            if ev.is_set():return
            if q.empty():self.job=self.w.after(50,poll);return
            result=q.get()
            if isinstance(result,str):self.msg.set(result[:90]);return
            frames,audio,lost=result
            try:
                self.temp=tempfile.TemporaryDirectory(dir=APP,prefix='.preview-',ignore_cleanup_errors=True)
                wav=Path(self.temp.name)/'beat.wav';soundmeter.play(wav,audio)
            except Exception as e:self.stop();self.msg.set(str(e)[:80]);return
            start=time.perf_counter()
            def tick():
                self.job=None;t=time.perf_counter()-start;j=int(t*FPS)
                if j>=len(frames):
                    self.stop();self.msg.set('미리보기 완료'+lost);return
                pic=tk.PhotoImage(data=frames[j]);self.image.config(image=pic,text='');self.image.pic=pic
                self.msg.set(f'재생 중  {t:.1f} / {len(frames)/FPS:.0f}초   ·   24 fps')
                self.job=self.w.after(max(1,round(1000*((j+1)/FPS-time.perf_counter()+start))),tick)
            tick()
        threading.Thread(target=work,daemon=True).start();poll()
