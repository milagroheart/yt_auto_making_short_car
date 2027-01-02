"""Extra scenes made with HyperFrames (HTML pages turned into video on this PC) and laid over the user's own video.

A film is a folder of pictures with transparency: dir, a (first frame on the timeline), n (length in frames), fps (of the pictures), count, kind, on.
Kinds: intro (the car cut out in front of a big title), trio (three slanted pictures), scan (a frame that locks on to the car), outro (closing text over a strip of pictures).
The look of intro, trio and outro here is the set '사선'. The other sets are in designs.py, look['design'] names the wanted one.
Node.js and HyperFrames are downloaded once into SharedTools/bin/hyperframes. No account is needed and nothing is uploaded.
"""
import json,os,re,shutil,subprocess as sp,tempfile,time,uuid,zipfile
from collections import OrderedDict
from html import escape
from pathlib import Path
import cv2 as cv
import numpy as np
import introcar,quality,shared,titles
from music import FF,HIDE
from tracks import BASE

HOME=shared.place('bin/hyperframes',BASE/'BeatCut-Tools'/'hyperframes','node_modules/.package-lock.json')   # programs only, usable by other projects too
WORK=quality.WORK   # pages while they are drawn, the log and the list of recent designs
VERSION='0.10.79'
NODE='https://nodejs.org/dist/v22.24.0/node-v22.24.0-win-x64.zip'
NODE_HASH='4263b6f719b291ceec663d4416100e745429f3981e76eb97d362409e635e3366'
KINDS=dict(intro='인트로',trio='3분할 장면',scan='조준 그래픽',outro='엔딩',visual='비주얼라이저')   # visual은 HyperFrames가 아니라 visualizer.py가 그립니다
PROBE=('win32-x64','5.1.0') if os.name=='nt' else ('linux-x64','5.2.0')
ERRORS=WORK/'scene-last-error.txt'   # what went wrong the last time, for repairs
MOST=12

# ---- the programs
def node():
    """Node.js of this program, or the one of a Linux test computer."""
    return next((p for p in HOME.glob('node-*/node.exe')),None) or (None if os.name=='nt' else shutil.which('node'))
def cli():
    p=HOME/'node_modules'/'hyperframes';f=p/'package.json'
    try:
        d=json.loads(f.read_text('utf-8'));b=d['bin'];return p/(b if isinstance(b,str) else b['hyperframes']) if d['version']==VERSION else None
    except (OSError,ValueError,KeyError):return None
def browsers():
    """Chrome and Edge as far as they are on the PC. Every Windows has Edge."""
    if os.name!='nt':return [p for p in (shutil.which('google-chrome'),shutil.which('chromium')) if p]
    found=[]
    for tail in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'):
        for k in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA'):
            p=Path(os.environ.get(k) or 'C:/none')/tail
            if p.is_file():found.append(str(p));break
    return found
def probe():
    """ffprobe. HyperFrames refuses to start without it, and BeatCut itself comes with ffmpeg only."""
    name='ffprobe.exe' if os.name=='nt' else 'ffprobe'
    return next((p for p in (Path(FF).with_name(name),HOME/'node_modules'/'@ffprobe-installer'/PROBE[0]/name) if p.is_file()),None)
def installed():
    # npm writes this list last. Without it an earlier installation was stopped half way.
    return bool(node() and cli() and probe() and (HOME/'node_modules'/'.package-lock.json').is_file())

def surroundings(way=None):
    """Environment for Node: usage reports and update checks off, everything kept inside HOME. way = browser to use."""
    e=dict(os.environ,HYPERFRAMES_NO_TELEMETRY='1',DO_NOT_TRACK='1',HYPERFRAMES_NO_UPDATE_CHECK='1',HYPERFRAMES_NO_AUTO_INSTALL='1',HYPERFRAMES_SKIP_SKILLS='1',NODE_USE_SYSTEM_CA='1',
           HYPERFRAMES_CONFIG_DIR=str(HOME/'config'),HYPERFRAMES_CACHE_DIR=str(HOME/'cache'),npm_config_cache=str(HOME/'npm-cache'),npm_config_update_notifier='false')
    e['PATH']=str(Path(node()).parent)+os.pathsep+e.get('PATH','')
    if Path(FF).is_file():e['HYPERFRAMES_FFMPEG_PATH']=str(FF)
    if probe():e['HYPERFRAMES_FFPROBE_PATH']=str(probe())
    e.pop('HYPERFRAMES_BROWSER_PATH',None);e.pop('PRODUCER_HEADLESS_SHELL_PATH',None)
    if way:e['HYPERFRAMES_BROWSER_PATH']=way
    return e

def stop(p):
    """End the program together with the browser windows it started."""
    if p.poll() is not None:return
    if os.name=='nt':sp.run(['taskkill','/T','/F','/PID',str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=HIDE)
    if p.poll() is None:p.kill()
    p.wait()

def call(args,folder,check,tell=lambda s:None,way=None):
    """Run Node hidden. Returns its text. tell gets the newest text while it is running."""
    log=Path(folder)/('log-'+uuid.uuid4().hex[:6]+'.txt')
    with open(log,'wb') as f:
        try:p=sp.Popen([str(node()),*map(str,args)],cwd=str(folder),stdout=f,stderr=f,stdin=sp.DEVNULL,env=surroundings(way),creationflags=HIDE)
        except OSError as ex:raise ValueError('추가 장면 프로그램을 실행할 수 없습니다. 백신이 막았는지 확인하세요.') from ex
        try:
            while True:
                try:code=p.wait(.3);break
                except sp.TimeoutExpired:check();tell(log.read_text('utf-8',errors='replace')[-400:])
        finally:stop(p)
    text=re.sub(r'\x1b\[[0-9;?]*[A-Za-z]','',log.read_text('utf-8',errors='replace'))
    if code:
        try:
            with open(ERRORS,'a',encoding='utf-8') as f:f.write(time.strftime('\n%Y-%m-%d %H:%M:%S')+f' · code {code} · {way}\n'+text[-6000:])
        except OSError:pass
        # The line with the cross names the problem.
        found=re.search(r'✗\s*(.{5,200})',re.sub(r'\s+',' ',text));raise ValueError(found[1] if found else ' '.join(text.split())[-200:])
    return text

def install(say=lambda s:None,check=lambda:None):
    HOME.mkdir(parents=True,exist_ok=True);WORK.mkdir(parents=True,exist_ok=True);quality.discard(ERRORS)
    if not node():
        pack=HOME/(uuid.uuid4().hex+'.zip');new=HOME/('new-'+uuid.uuid4().hex)
        try:
            quality.fetch(NODE,NODE_HASH,pack,lambda s:say('Node.js '+s),check);say('압축 푸는 중')
            with zipfile.ZipFile(pack) as z:z.extractall(new)
            inside=next(new.iterdir());shutil.rmtree(HOME/inside.name,ignore_errors=True);quality.move(inside,HOME/inside.name,check)
        finally:quality.discard(pack);shutil.rmtree(new,ignore_errors=True)
    if not installed():
        say('HyperFrames 설치 중 (약 210MB, 처음 한 번만)')
        (HOME/'package.json').write_text('{"private":true}','utf-8')
        npm=next((p for p in (Path(node()).parent/'node_modules/npm/bin/npm-cli.js',Path(node()).resolve().parent.parent/'lib/node_modules/npm/bin/npm-cli.js') if p.is_file()),None)
        if not npm:raise ValueError('npm을 찾을 수 없습니다. 이 폴더를 지우고 다시 시도하세요.\n'+str(HOME))
        # Scripts of packages are not needed, so they are not run.
        call([npm,'install','hyperframes@'+VERSION,*([] if probe() else ['@ffprobe-installer/'+'@'.join(PROBE)]),'--ignore-scripts','--no-audit','--no-fund','--save-exact'],HOME,check)
        if not installed():raise ValueError('HyperFrames 설치를 확인하지 못했습니다.')
        for f in HOME.glob('log-*.txt'):quality.discard(f)

# ---- the page
CSS='''
*{margin:0;padding:0;box-sizing:border-box}
@font-face{font-family:Big;font-weight:100 900;src:url(big.ttf)}@font-face{font-family:Small;font-weight:100 900;src:url(small.ttf)}
html,body{width:WWpx;height:HHpx;overflow:hidden;background:transparent}
#root{position:relative;width:WWpx;height:HHpx;overflow:hidden;font-family:Small,'Malgun Gothic',sans-serif;font-weight:700;color:#fff}
.scene,.fill{position:absolute;inset:0;overflow:hidden}
.pic{position:absolute;inset:-4%;background-size:cover;background-position:center}
.big{font-family:Big,'Malgun Gothic',sans-serif;line-height:1.02;white-space:nowrap;text-transform:uppercase}
.row{position:absolute;left:0;width:100%;text-align:center}
.row span{display:inline-block;transform-origin:50% 50%}
.tag{position:absolute;background:ACC;color:INK;font-family:Big,'Malgun Gothic',sans-serif;white-space:nowrap;padding:calc(var(--u)*1.3) calc(var(--u)*3.4);font-size:calc(var(--u)*5)}
.streak{position:absolute;height:calc(var(--u)*.45);background:linear-gradient(90deg,transparent,ACC,#fff)}
.car{position:absolute;background-size:contain;background-repeat:no-repeat;background-position:center}
.edge{position:absolute;background:ACC}
.corner{position:absolute;width:26%;height:26%;border:calc(var(--u)*.75) solid ACC}
'''
PAGE='''<!doctype html><html><head><meta charset="utf-8"><script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>:root{--u:UUpx}CSS</style></head><body><div id="root" data-composition-id="main" data-start="0" data-duration="DUR" data-width="WW" data-height="HH">BODY</div>
<script>
window.__timelines=window.__timelines||{};const tl=gsap.timeline({paused:true}),W=WW,H=HH,U=UU;
// Make every line of a title as wide as its place allows.
document.querySelectorAll('[data-fit]').forEach(e=>{const [w,h]=e.dataset.fit.split(',').map(Number);e.style.fontSize='100px';const r=Math.min(w/e.offsetWidth*100,h);e.style.fontSize=r+'px'});
CODE
tl.set({}, {}, DUR);window.__timelines["main"]=tl;tl.seek(0);
</script></body></html>'''

def lines(text,most=3):
    """Title divided into short lines of similar length."""
    words=text.split()
    if len(words)<2:return [text]
    k=min(most,len(words),max(2,round(len(text)/9)));size=len(text)/k;out=['']
    for w in words:
        if out[-1] and len(out)<k and len(out[-1])+len(w)/2>size:out.append('')
        out[-1]=(out[-1]+' '+w).strip()
    return out

def pulse(target,beats,a,b,size=1.05):
    """Code that lets something jump a little on every beat between a and b."""
    return ''.join(f'tl.fromTo("{target}",{{scale:{size}}},{{scale:1,duration:.22,ease:"power2.out",immediateRender:false}},{t:.3f});' for t in beats if a<t<b)

def intro(s,k,look,W,H,U):
    """Big title behind the cut out car. Then the page is torn off along a diagonal and the video starts."""
    d=s['length'];t=s['start'];way=1 if s['seed']%2 else -1;out=d-.42;soft=look['soft'];ease='expo.out' if not soft else 'power3.out'
    text=lines(s['title'],3 if H>W else 1);tall=H*(.36 if s.get('car') else .4);high=min(tall/len(text),W*.42);top=H*.17 if H>W else H*.12
    low=0
    body=f'<div class="fill" id="i{k}m"><div class="pic" id="i{k}b" style="background-image:url({s["back"]})"></div><div class="fill" style="background:linear-gradient(180deg,rgba(0,0,0,.35),{look.get("back") or look["accent"]}38 55%,rgba(0,0,0,.72))"></div>'
    code=f'tl.fromTo("#i{k}b",{{scale:1.28}},{{scale:1.04,duration:{d:.3f},ease:"none"}},{t:.3f});'
    rng=np.random.default_rng(s['seed'])
    for n in range(5 if soft else 16):
        y,w,delay,time=rng.uniform(6,94),rng.uniform(18,60),rng.uniform(0,.55),rng.uniform(.28,.7)*(2.4 if soft else 1)
        body+=f'<div class="streak" id="i{k}s{n}" style="top:{y:.1f}%;width:{w:.0f}%;left:0;opacity:{rng.uniform(.25,.8):.2f}"></div>'
        code+=f'tl.fromTo("#i{k}s{n}",{{x:{-way}*W*1.1}},{{x:{way}*W*1.1,duration:{time:.2f},ease:"none",repeat:{max(0,int(d/time)-1)}}},{t+delay:.3f});'
    for n,q in enumerate(text):
        side=way if n%2 else -way;y=top+n*high
        body+=f'<div class="row big" style="top:{y:.0f}px;height:{high:.0f}px"><span id="i{k}t{n}" data-fit="{W*.9:.0f},{high*.98:.0f}">{escape(q)}</span></div>'
        code+=(f'tl.fromTo("#i{k}t{n}",{{x:{side}*W*1.1,skewX:{-side*24}}},{{x:0,skewX:0,duration:.5,ease:"{ease}"}},{t+.05+.1*n:.3f});' if not soft else
               f'tl.fromTo("#i{k}t{n}",{{y:H*.05,opacity:0,letterSpacing:"0.25em"}},{{y:0,opacity:1,letterSpacing:"0em",duration:.6,ease:"{ease}"}},{t+.12*n:.3f});')
        code+=pulse(f'#i{k}t{n}',[b+t for b in s['beats']],t+.75,t+out,1.06 if not soft else 1.02)
    if s.get('car'):
        cw,ch=s['car_size'];w=min(W*.98,H*(.4 if H>W else .56)*cw/ch);h=w*ch/cw;y=min(top+(len(text)-.22)*high,H*(.79 if H>W else .95)-h);low=y+h
        body+=f'<div class="car" id="i{k}c" style="background-image:url({s["car"]});left:{(W-w)/2:.0f}px;top:{y:.0f}px;width:{w:.0f}px;height:{h:.0f}px;filter:drop-shadow(0 {U*2:.0f}px {U*3:.0f}px rgba(0,0,0,.75))"></div>'
        code+=f'tl.fromTo("#i{k}c",{{x:{way}*W*1.25,skewX:{0 if soft else way*14}}},{{x:0,skewX:0,duration:{.95 if soft else .6},ease:"{"power3.out" if soft else "back.out(1.3)"}"}},{t+.18:.3f});'
        code+=pulse(f'#i{k}c',[b+t for b in s['beats']],t+.8,t+out,1.045)+f'tl.to("#i{k}c",{{scale:2.1,y:{-H*.08:.0f},duration:.42,ease:"power3.in"}},{t+out:.3f});'
    else:
        # No whole car was found: sharp parts of the video in slanted windows.
        for n,p in enumerate(s['pictures'][:2]):
            y=H*(.60+.135*n) if H>W else H*(.52+.17*n);h=H*.125 if H>W else H*.16;low=y+h;side=way if n else -way
            body+=f'<div class="fill" id="i{k}w{n}" style="top:{y:.0f}px;height:{h:.0f}px;bottom:auto;left:{4+4*n}%;right:{8-4*n}%;clip-path:polygon(7% 0,100% 0,93% 100%,0 100%)"><div class="pic" id="i{k}p{n}" style="background-image:url({p})"></div></div>'
            code+=f'tl.fromTo("#i{k}w{n}",{{x:{side}*W*1.1}},{{x:0,duration:.55,ease:"{ease}"}},{t+.22+.12*n:.3f});tl.fromTo("#i{k}p{n}",{{scale:1.35,x:{side}*W*.05}},{{scale:1.05,x:0,duration:{d:.2f},ease:"none"}},{t:.3f});'
    if s['small']:
        y=min(low+U*1.5,H*.88)   # below the car or the windows
        body+=f'<div class="tag" id="i{k}g" style="left:7%;top:{y:.0f}px;{"" if soft else "transform:skewX(-12deg)"}">{escape(s["small"])}</div>'
        code+=f'tl.fromTo("#i{k}g",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:.35,ease:"power2.out"}},{t+.62:.3f});'
    body+='</div>';full='polygon(0% 0%,100% 0%,100% 135%,0% 135%)';gone='polygon(0% 0%,100% 0%,100% -35%,0% 0%)'
    code+=f'tl.fromTo("#i{k}m",{{clipPath:"{full}"}},{{clipPath:"{gone}",duration:.42,ease:"power2.in",immediateRender:false}},{t+out:.3f});'
    for n in range(3):
        body+=f'<div class="edge" id="i{k}e{n}" style="left:-10%;width:120%;height:{H*(.05-.013*n):.0f}px;top:0;opacity:{1-.25*n}"></div>'
        code+=f'tl.fromTo("#i{k}e{n}",{{y:H*1.4,rotation:{-np.degrees(np.arctan(.35*H/W)):.2f}}},{{y:{-H*(.45-.07*n):.0f},duration:.42,ease:"power2.in"}},{t+out-.02+.03*n:.3f});'
    return body,code

def trio(s,k,look,W,H,U):
    """Three slanted pictures that arrive one after the other on the beat and fly apart again."""
    d=s['length'];t=s['start'];out=d-.36;tall=H>=W;soft=look['soft'];body=code='';slant=7
    at=[0,*[b for b in s['beats'] if .12<b<out-.25]][:3]
    while len(at)<3:at.append(at[-1]+.18)
    for n,p in enumerate(s['pictures'][:3]):
        a,b=100/3*n,100/3*(n+1);lo=0 if n==0 else slant/2;hi=0 if n==2 else slant/2;i=f'r{k}w{n}'
        shape=[(0,a+lo),(100,a-lo),(100,b-hi),(0,b+hi)] if tall else [(a+lo,0),(b+hi,0),(b-hi,100),(a-lo,100)]
        shape=','.join(f'{x:.2f}% {y:.2f}%' for x,y in shape);move='x' if tall else 'y';side=(1 if n%2 else -1);far='W' if tall else 'H'
        body+=f'<div class="fill" id="{i}" style="clip-path:polygon({shape})"><div class="pic" id="{i}p" style="{"top" if tall else "left"}:{33.4*n-4:.1f}%;{"height" if tall else "width"}:41%;{"bottom" if tall else "right"}:auto;background-image:url({p})"></div></div>'
        code+=f'tl.fromTo("#{i}",{{{move}:{side}*{far}*1.05}},{{{move}:0,duration:{.45 if soft else .26},ease:"{"power3.out" if soft else "power4.out"}"}},{t+at[n]:.3f});tl.fromTo("#{i}p",{{scale:1.3}},{{scale:1.02,duration:{d:.2f},ease:"power1.out"}},{t+at[n]:.3f});'
        code+=f'tl.to("#{i}",{{{move}:{-side}*{far}*1.05,duration:.34,ease:"power3.in"}},{t+out+.01*n:.3f});'
        w=s['words'][n%len(s['words'])]
        place=f'top:{a+25:.1f}%;left:7%;width:86%' if tall else f'left:{a:.1f}%;width:33.3%;top:50%'
        body+=f'<div class="big" id="{i}t" style="position:absolute;{place};text-align:{("left","right","left")[n] if tall else "center"};margin-top:{-U*8:.0f}px;font-size:{U*(17 if tall else 12):.0f}px;text-shadow:0 0 {U*3:.0f}px rgba(0,0,0,.65)">{escape(w)}</div>'
        code+=f'tl.fromTo("#{i}t",{{scale:{1.2 if soft else 2.2},opacity:0}},{{scale:1,opacity:1,duration:.22,ease:"power3.out"}},{t+at[n]+.1:.3f});tl.to("#{i}t",{{opacity:0,duration:.12}},{t+out:.3f});'
        if n:
            # Coloured line between two pictures.
            turn=-np.degrees(np.arctan(slant/100*(H/W if tall else W/H)))
            place=f'left:-5%;width:110%;top:{a:.2f}%;height:{U*.9:.0f}px;margin-top:{-U*.45:.0f}px' if tall else f'top:-5%;height:110%;left:{a:.2f}%;width:{U*.9:.0f}px;margin-left:{-U*.45:.0f}px'
            body+=f'<div class="edge" id="{i}l" style="{place}"></div>';grow='scaleX' if tall else 'scaleY'
            code+=f'tl.fromTo("#{i}l",{{{grow}:0,rotation:{turn if tall else -turn:.2f}}},{{{grow}:1,duration:.25,ease:"power2.out"}},{t+at[n]+.12:.3f});tl.to("#{i}l",{{{grow}:0,duration:.2}},{t+out:.3f});'
    return body,code

def scan(s,k,look,W,H,U):
    """A frame that follows the car in the running video. boxes = (second, x, y, width, height) in parts of the picture."""
    d=s['length'];t=s['start'];out=d-.25;a=s['boxes'][0];i=f'c{k}'
    corners=''.join(f'<div class="corner" style="{y}:0;{x}:0;border-{"bottom" if y=="top" else "top"}:0;border-{"right" if x=="left" else "left"}:0"></div>' for y in ('top','bottom') for x in ('left','right'))
    body=f'<div id="{i}" style="position:absolute;left:0;top:0;width:{a[3]*W:.0f}px;height:{a[4]*H:.0f}px">{corners}<div class="edge" id="{i}l" style="left:0;width:100%;height:{U*.5:.0f}px;box-shadow:0 0 {U*3:.0f}px {U*.8:.0f}px {look["accent"]}"></div></div>'
    code=f'tl.fromTo("#{i}",{{x:{a[1]*W-W*.2:.0f},y:{a[2]*H-H*.12:.0f},scale:1.7,opacity:0}},{{x:{a[1]*W:.0f},y:{a[2]*H:.0f},scale:1,opacity:1,duration:.32,ease:"power3.out"}},{t:.3f});'
    for p,q in zip(s['boxes'],s['boxes'][1:]):
        if q[0]>.33:code+=f'tl.to("#{i}",{{x:{q[1]*W:.0f},y:{q[2]*H:.0f},width:{q[3]*W:.0f},height:{q[4]*H:.0f},duration:{q[0]-max(p[0],.33):.3f},ease:"none"}},{t+max(p[0],.33):.3f});'
    code+=f'tl.fromTo("#{i}l",{{top:"0%"}},{{top:"98%",duration:.5,ease:"sine.inOut",repeat:{max(0,int((out-.3)/.5)-1)},yoyo:true}},{t+.3:.3f});tl.to("#{i}",{{opacity:0,scale:1.25,duration:.22}},{t+out:.3f});'
    y=H*(.68 if H>W else .78)
    body+=f'<div class="tag" id="{i}g" style="left:12%;top:{y:.0f}px">{escape(s["small"])}</div><div class="big" id="{i}n" style="position:absolute;left:12%;top:{y-U*15:.0f}px;font-size:{U*13:.0f}px;text-shadow:0 0 {U*2:.0f}px rgba(0,0,0,.7)">0%</div>'
    code+=f'tl.fromTo("#{i}g",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:.3}},{t+.2:.3f});const v{k}={{n:0}};tl.to(v{k},{{n:100,duration:{out-.35:.2f},ease:"power2.out",onUpdate:()=>document.getElementById("{i}n").textContent=Math.round(v{k}.n)+"%"}},{t+.1:.3f});tl.to("#{i}g,#{i}n",{{opacity:0,duration:.2}},{t+out:.3f});tl.fromTo("#{i}n",{{opacity:0}},{{opacity:1,duration:.15}},{t+.1:.3f});'
    return body,code

def outro(s,k,look,W,H,U):
    """The video gets darker, a strip of its best pictures passes by and the closing text appears."""
    d=s['length'];t=s['start'];i=f'o{k}';tall=H>W;soft=look['soft'];h=H*(.23 if tall else .36);w=h*(.72 if tall else 1.35);pics=s['pictures'];y=H*(.2 if tall else .1)
    body=f'<div class="fill" id="{i}d" style="background:linear-gradient(180deg,rgba(0,0,0,.55),rgba(0,0,0,.8) 60%,rgba(0,0,0,.6))"></div><div id="{i}s" style="position:absolute;top:{y:.0f}px;left:0;height:{h:.0f}px;white-space:nowrap">'
    many=max(len(pics),int(np.ceil(W*1.9/w)))
    body+=''.join(f'<div style="display:inline-block;position:relative;overflow:hidden;width:{w:.0f}px;height:{h:.0f}px;margin-right:{U*2:.0f}px;transform:skewX(-6deg);border-bottom:{U*.8:.0f}px solid {look["accent"]}"><div class="pic" style="background-image:url({pics[n%len(pics)]})"></div></div>' for n in range(many))+'</div>'
    code=f'tl.fromTo("#{i}d",{{opacity:0}},{{opacity:1,duration:.4}},{t:.3f});tl.fromTo("#{i}s",{{x:W*1.05}},{{x:{-W*.45:.0f},duration:{d:.2f},ease:"{"none" if soft else "power2.out"}"}},{t:.3f});'
    text=lines(s['title'],2);high=min(H*(.2 if tall else .34)/len(text),W*.2);top=y+h+U*6;n=0
    for m,q in enumerate(text):
        body+=f'<div class="row big" style="top:{top+m*high:.0f}px;height:{high:.0f}px"><span id="{i}t{m}" data-fit="{W*.8:.0f},{high*.95:.0f}">'+''.join(f'<span class="{i}c" style="white-space:pre">{escape(c)}</span>' for c in q)+'</span></div>'
        code+=pulse(f'#{i}t{m}',[b+t for b in s['beats']],t+.95,t+d,1.05)
    code+=f'tl.fromTo(".{i}c",{{y:{high*.7:.0f},opacity:0,rotation:{0 if soft else 12}}},{{y:0,opacity:1,rotation:0,duration:{.6 if soft else .32},stagger:{.4/max(1,len(s["title"])):.3f},ease:"{"power2.out" if soft else "back.out(2)"}"}},{t+.3:.3f});'
    body+=f'<div class="edge" id="{i}l" style="left:20%;width:60%;height:{U*.8:.0f}px;top:{top+len(text)*high+U*3:.0f}px"></div>'
    code+=f'tl.fromTo("#{i}l",{{scaleX:0}},{{scaleX:1,duration:.5,ease:"power3.out"}},{t+.6:.3f});'
    return body,code

def page(specs,look,W,H,length):
    """One page with all scenes one after the other, so that the browser starts only once."""
    import designs   # here, because designs.py uses this file
    U=min(W,H)/100;body=code='';draw=dict(designs.SETS[look.get('design','사선')],scan=scan)
    for k,s in enumerate(specs):
        b,c=draw[s['kind']](s,k,look,W,H,U)
        # Moments between two frames would show the next scene too early, so scenes are switched slightly before their first frame.
        a,e=s['start'],s['start']+s['length'];body+=f'<div class="scene" id="s{k}" style="visibility:hidden">{b}</div>';code+=c+f'tl.set("#s{k}",{{visibility:"visible"}},{max(0,a-.004):.4f});tl.set("#s{k}",{{visibility:"hidden"}},{e-.004:.4f});'
    r,g,b=(int(look['accent'][q:q+2],16) for q in (1,3,5));ink='#101010' if .3*r+.59*g+.11*b>120 else '#ffffff'
    css=CSS.replace('ACC',look['accent']).replace('INK',ink).replace('WW',str(W)).replace('HH',str(H))
    # All places are filled in one pass, so that letters of the user's title are never mistaken for a place.
    put=dict(CSS=css,BODY=body,CODE=code,DUR=f'{length:.4f}',WW=str(W),HH=str(H),UU=f'{U:.3f}')
    out=re.sub('|'.join(put),lambda m:put[m[0]],PAGE)
    return out

# ---- from the page to pictures
def make(specs,look,pictures,size,fps,folder,say=lambda s:None,check=lambda:None,progress=lambda v:None):
    """Render scenes and return their films. specs = kind, a and n (frames on the timeline), texts and names of pictures.
    pictures = name -> image. The films are kept in folder, one folder for each."""
    W,H=size;rate=min(30,fps);folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);WORK.mkdir(parents=True,exist_ok=True);at=0
    for old in WORK.glob('page-*'):   # left over from a program that was closed in the middle
        if time.time()-old.stat().st_mtime>86400:shutil.rmtree(old,ignore_errors=True)
    for s in specs:s['count']=max(2,round(s['n']*rate/fps));s['start']=at/rate;s['length']=s['count']/rate;at+=s['count']
    rows=[]
    with tempfile.TemporaryDirectory(prefix='page-',dir=WORK,ignore_cleanup_errors=True) as td:
        td=Path(td)
        for name,img in pictures.items():(td/name).write_bytes(cv.imencode(Path(name).suffix,img,[cv.IMWRITE_JPEG_QUALITY,92] if name.endswith('.jpg') else [])[1].tobytes())
        if installed():quality.discard(ERRORS)
        text=''.join(s.get('title','')+s.get('small','') for s in specs);plain=all(ord(c)<0x250 for c in text)
        shutil.copyfile(titles.font_file('임팩트 (영문)' if plain else '맑은 고딕 굵게',text),td/'big.ttf');shutil.copyfile(titles.font_file('맑은 고딕 굵게',''),td/'small.ttf')
        (td/'index.html').write_text(page(specs,look,W,H,at/rate),'utf-8')
        out=td/'out';say('추가 장면 그리는 중')
        def tell(s):
            found=re.findall(r'(\d{1,3})%',s)
            if found:progress(min(100,int(found[-1])))
        # When one browser cannot do it, the next one is tried without the graphics card. The last way downloads the browser made for this.
        ways=[(p,['--workers','2']) for p in browsers()[:1]]+[(p,['--workers','1','--no-browser-gpu']) for p in browsers()[::-1]]+[(None,['--workers','1','--no-browser-gpu'])]
        for n,(way,more) in enumerate(ways):
            shutil.rmtree(out,ignore_errors=True)
            try:
                if way is None:say('장면을 그릴 브라우저 내려받는 중');call([cli(),'browser','ensure'],td,check)
                call([cli(),'render','.','--format','png-sequence','-f',rate,'-o',out,*more],td,check,tell,way);break
            except ValueError:
                if n==len(ways)-1:raise
                say('다른 방법으로 다시 그리는 중')
        made=sorted(out.rglob('*.png'),key=lambda p:int(re.findall(r'\d+',p.stem)[-1]))
        if len(made)<at:raise ValueError(f'추가 장면의 그림 수가 맞지 않습니다. ({len(made)}/{at})')
        say('추가 장면 저장 중');k=0
        for s in specs:
            home=folder/('film_'+uuid.uuid4().hex[:10]);home.mkdir()
            for n in range(s['count']):
                check();img=cv.imdecode(np.frombuffer(made[k].read_bytes(),np.uint8),cv.IMREAD_UNCHANGED);k+=1
                if img.ndim!=3 or img.shape[2]!=4:img=cv.cvtColor(img,cv.COLOR_BGR2BGRA)
                # WebP keeps the transparency and needs about a tenth of the space.
                (home/f'{n:04}.webp').write_bytes(cv.imencode('.webp',img,[cv.IMWRITE_WEBP_QUALITY,92])[1].tobytes())
            introcar.write(home,s,look)   # 나중에 인트로만 다시 만들 때 씁니다
            rows.append(dict(dir=str(home),a=s['a'],n=s['n'],count=s['count'],kind=s['kind'],on=True))
    return rows

# ---- on the timeline
def clean(rows,total):
    out=[]
    for r in rows if isinstance(rows,list) else []:
        if not isinstance(r,dict) or not isinstance(r.get('dir'),str) or r.get('kind') not in KINDS or any(type(r.get(k))!=int for k in ('a','n','count')):continue
        if not 0<=r['a']<total or r['n']<1 or not 1<=r['count']<=1200:continue
        out.append({**{k:r[k] for k in ('dir','a','n','count','kind')},'on':r.get('on') is not False})
    return out[:MOST]

def carry(old,tl):
    """Keep the scenes when the clips are arranged again, at the same seconds."""
    if not old or not old.get('films') or tl.get('films'):return
    k=tl['fps']/old['fps'];rows=clean([dict(r,a=round(r['a']*k),n=max(1,round(r['n']*k))) for r in old['films']],tl['marks'][-1])
    if rows:tl['films']=rows

def active(rows,a,b):return [r for r in rows or () if r['on'] and r['a']<b and r['a']+r['n']>a]

_pics=OrderedDict()
def picture(path,w,h):
    """One picture of a film in the wanted size, its colours already multiplied by the transparency. None when it is missing."""
    key=path,w,h
    if (old:=_pics.get(key)) is not None:return old   # 한 번에 꺼냄: 다른 일꾼이 그사이 지울 수 있음
    try:x=cv.imdecode(np.frombuffer(Path(path).read_bytes(),np.uint8),cv.IMREAD_UNCHANGED)
    except (OSError,cv.error):x=None
    if x is not None:
        if x.shape[2]==3:x=cv.cvtColor(x,cv.COLOR_BGR2BGRA)
        r=max(w/x.shape[1],h/x.shape[0]);a=x[:,:,3];x=cv.merge([cv.multiply(c,a,scale=1/255) for c in cv.split(x)[:3]]+[a])
        if x.shape[:2]!=(h,w):
            x=cv.resize(x,(max(w,round(x.shape[1]*r)),max(h,round(x.shape[0]*r))),interpolation=cv.INTER_AREA if r<1 else cv.INTER_LINEAR);p,q=(x.shape[0]-h)//2,(x.shape[1]-w)//2;x=x[p:p+h,q:q+w]
    _pics[key]=x
    while len(_pics)>4:_pics.popitem(last=False)
    return x

def draw(img,rows,i):
    """Lay the scenes that play at output frame i over the picture."""
    h,w=img.shape[:2]
    for r in active(rows,i,i+1):
        x=picture(str(Path(r['dir'])/f"{min(r['count']-1,(i-r['a'])*r['count']//r['n']):04}.webp"),w,h)
        if x is not None:img=cv.add(cv.multiply(img,cv.cvtColor(255-x[:,:,3],cv.COLOR_GRAY2BGR),scale=1/255),x[:,:,:3])
    return img
