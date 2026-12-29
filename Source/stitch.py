"""완성한 쇼츠 여러 개를 정한 순서대로 이어 붙여 영상 하나로 만듭니다.

각 영상의 내용, 길이, 소리는 다시 편집하지 않습니다. 원본 파일도 바뀌지 않습니다.
영상마다 크기나 프레임이 달라도 되도록 모두 같은 형식으로 맞춘 뒤 붙입니다.
"""
import re,shutil,subprocess as sp,tempfile,time,wave
from collections import Counter
from pathlib import Path
import cv2 as cv
import convert,quality
from link_save import call
from music import FF,HIDE,RATE

def look(path):
    """목록에 보여 줄 정보와 작은 그림. 돌려주는 값: (너비, 높이, 초당 프레임, 프레임 수), 그림(BGR)"""
    i=convert.info(path);v=cv.VideoCapture(str(path));v.set(cv.CAP_PROP_POS_FRAMES,int(i[3]*.4));ok,f=v.read()   # 첫 장면은 어두울 수 있어 중간쯤을 씁니다
    if not ok:v.set(cv.CAP_PROP_POS_FRAMES,0);ok,f=v.read()
    v.release()
    if not ok:raise ValueError('영상을 읽을 수 없습니다. '+Path(path).name)
    return i,f

def target(infos):
    """완성 영상의 크기와 프레임. 가장 많은 화면 비율 가운데 제일 큰 크기, 제일 높은 프레임에 맞춥니다."""
    kinds=Counter(round(w/h,2) for w,h,_,_ in infos);kind=max(kinds,key=kinds.get)   # 같은 수이면 앞에 있는 영상의 비율
    w,h=max(((w,h) for w,h,_,_ in infos if round(w/h,2)==kind),key=lambda s:s[0]*s[1])
    return w//2*2,h//2*2,max(convert.steady(r) for _,_,r,_ in infos)

def join(paths,folder,progress=lambda n,part:None,check=lambda:None):
    """paths 순서대로 붙인 새 파일을 만들고 그 위치를 돌려줍니다. 다 끝난 뒤에만 파일이 나타납니다."""
    if len(paths)<2:raise ValueError('영상을 두 개 이상 추가하세요.')
    infos=[convert.info(p) for p in paths];W,H,fps=target(infos)
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(folder).free<3*1024**3:raise ValueError('저장 공간이 3GB보다 적습니다. 공간을 비운 뒤 다시 시도하세요.')
    with tempfile.TemporaryDirectory(prefix='.stitch-',dir=folder,ignore_cleanup_errors=True) as td:
        tmp=Path(td);total=0
        with wave.open(str(tmp/'sound.wav'),'wb') as out:
            out.setnchannels(2);out.setsampwidth(2);out.setframerate(RATE)
            for n,(path,(w,h,rate,count)) in enumerate(zip(paths,infos)):
                check();progress(n,0);name=Path(path).name;clip=tmp/f'{n}.mp4';length=count/rate
                # 비율이 다른 영상은 자르지 않고 남는 곳을 검게 둡니다.
                fit=f'fps={fps},'+(f'scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,' if (w,h)!=(W,H) else '')+'setsar=1,format=yuv420p'
                last=[]
                def line(s,n=n,length=length):
                    m=re.match(r'out_time_ms=(\d+)',s)
                    if m:progress(n,min(1,int(m[1])/1e6/length))
                    elif '=' not in s:last.append(s)
                if call([FF,'-loglevel','error','-nostdin','-y','-progress','pipe:1','-i',path,'-map','0:v:0','-an','-sn','-dn','-vf',fit,'-c:v','libx264','-preset','veryfast','-crf','15','-g',str(max(12,round(fps))),
                         '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-video_track_timescale','90000',clip],line,check):raise ValueError(f'영상을 읽지 못했습니다. {name}\n'+' '.join(last)[-200:])
                v=cv.VideoCapture(str(clip));frames=int(v.get(cv.CAP_PROP_FRAME_COUNT));v.release()
                if not frames:raise ValueError(f'영상을 읽지 못했습니다. {name}')
                # 소리는 그림과 길이를 정확히 맞춥니다. 그래야 뒤로 갈수록 어긋나지 않습니다. 소리가 없으면 조용하게 채웁니다.
                total+=frames;need=(round(total/fps*RATE)-out.getnframes())*4;got=0
                p=sp.Popen([FF,'-loglevel','error','-nostdin','-i',str(path),'-map','0:a:0','-vn','-af','aresample=async=1:first_pts=0','-ac','2','-ar',str(RATE),'-f','s16le','pipe:1'],stdout=sp.PIPE,stderr=sp.DEVNULL,stdin=sp.DEVNULL,creationflags=HIDE)
                try:
                    while got<need:
                        check();b=p.stdout.read(min(1<<16,need-got));b=b[:len(b)//4*4]
                        if not b:break
                        out.writeframesraw(b);got+=len(b)
                finally:
                    if p.poll() is None:p.kill()
                    p.stdout.close();p.wait()
                while got<need:b=bytes(min(1<<16,need-got));out.writeframesraw(b);got+=len(b)
        progress(len(paths),0)
        # 목록에는 임시 이름만 적으므로 한글이나 따옴표가 든 경로도 문제가 없습니다.
        (tmp/'list.txt').write_text(''.join(f"file '{n}.mp4'\n" for n in range(len(paths))),encoding='utf-8');ready=tmp/'ready.mp4'
        if call([FF,'-loglevel','error','-nostdin','-y','-f','concat','-i',tmp/'list.txt','-i',tmp/'sound.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','256k','-movflags','+faststart',ready],lambda s:None,check):raise ValueError('영상을 붙이지 못했습니다.')
        v=cv.VideoCapture(str(ready));made=int(v.get(cv.CAP_PROP_FRAME_COUNT));v.release()
        if made!=total:raise ValueError('만든 영상의 프레임 수가 맞지 않습니다.')
        name=time.strftime('이어붙임_%Y%m%d_%H%M%S');dest=folder/(name+'.mp4');k=2
        while dest.exists():dest=folder/f'{name} ({k}).mp4';k+=1
        quality.move(ready,dest,check)
    return dest
