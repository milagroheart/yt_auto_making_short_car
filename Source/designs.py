"""Design sets for the extra scenes of hyper.py. One set is used for a whole video, so that its intro, three pictures and ending belong together.

Every set has the functions intro, trio and outro. They get a scene, its number, the look, the size of the picture and U (1 % of the
short side), and return the HTML and the GSAP code. The slanted set is the first one and lives in hyper.py.
New set: write three functions, add them to SETS and name the set in FITS for the moods it suits.
"""
import json,random
from html import escape
import hyper

DARK='#101114';PAPER='#efece5'
FITS={'질주':('사선','블록','네온사인'),'네온':('네온사인','사선','블록','포스터'),'시네마':('필름','포스터','사선')}   # moods of autopilot.LOOKS

def choose(mood,rng=random):
    """A set that suits the mood. The last two sets are left out, also between projects."""
    f=hyper.WORK/'designs.json'
    try:old=[k for k in json.loads(f.read_text('utf-8')) if isinstance(k,str)]
    except (OSError,ValueError,TypeError):old=[]
    rows=[k for k in FITS.get(mood,SETS) if k not in old[-2:]];name=rng.choice(rows)
    try:f.parent.mkdir(parents=True,exist_ok=True);f.write_text(json.dumps([*old[-5:],name],ensure_ascii=False),'utf-8')
    except OSError:pass   # only the memory is lost
    return name

# ---- parts that several sets use
def ink(color):
    """Black or white, whichever can be read on this colour."""
    r,g,b=(int(color[q:q+2],16) for q in (1,3,5));return DARK if .3*r+.59*g+.11*b>120 else '#ffffff'
# 사용자가 고른 배경색(look['back'], introcar.py)을 바탕에 씁니다. 고르지 않으면 예전 그대로입니다.
def base(look):return look.get('back') or look['accent']
def sheet(look):
    """포스터의 종이 색과 그 위의 글자 색."""
    return (look['back'],ink(look['back'])) if look.get('back') else (PAPER,DARK)
def bars(look):return look.get('back') or '#000'
def tint(look):return f'<div class="fill" style="background:{look["back"]};opacity:.18"></div>' if look.get('back') else ''
def box(i,x,y,w,h,style='',inside='',cls=''):
    return f'<div id="{i}" class="{cls}" style="position:absolute;left:{x:.0f}px;top:{y:.0f}px;width:{w:.0f}px;height:{h:.0f}px;{style}">{inside}</div>'
def photo(i,p,style=''):return f'<div class="pic" id="{i}" style="background-image:url({p});{style}"></div>'
def move(what,a,b,time,at,ease='power3.out',more=''):
    return f'tl.fromTo("{what}",{{{a}}},{{{b},duration:{time:.3f},ease:"{ease}"{more}}},{at:.3f});'
def leave(what,b,time,at,ease='power3.in'):return f'tl.to("{what}",{{{b},duration:{time:.3f},ease:"{ease}"}},{at:.3f});'
def title(i,text,x,y,w,high,style='',side='left',size=.98):
    """Lines of a title, each in a box that hides what sticks out. Returns HTML, the ids of the lines."""
    out='';ids=[]
    for n,q in enumerate(text):
        out+=f'<div style="position:absolute;left:{x:.0f}px;top:{y+n*high:.0f}px;width:{w:.0f}px;height:{high:.0f}px;overflow:hidden;text-align:{side}"><span class="big" id="{i}{n}" data-fit="{w:.0f},{high*size:.0f}" style="display:inline-block;{style}">{escape(q)}</span></div>';ids.append(f'#{i}{n}')
    return out,ids
def hero(i,s,x,y,w,h,style=''):
    """The cut out car standing on the lower edge of a place, or a sharp picture when no whole car was found. Returns HTML and the lower edge."""
    if s.get('car'):
        cw,ch=s['car_size'];r=min(w/cw,h/ch);a,b=cw*r,ch*r
        return box(i,x+(w-a)/2,y+h-b,a,b,f'background-image:url({s["car"]});{style}',cls='car')
    return box(i,x+w*.06,y+h*.06,w*.88,h*.9,'overflow:hidden;'+style,photo(i+'p',s['pictures'][0]))
def beats(s,a,b):return [q+s['start'] for q in s['beats'] if s['start']+a<q+s['start']<s['start']+b]
def arrivals(s,out):
    """Moments at which three things arrive: on the first beats, or shortly after each other."""
    at=[0,*[b for b in s['beats'] if .12<b<out-.3]][:3]
    while len(at)<3:at.append(at[-1]+.18)
    return at
def bands(W,H,edge,gap):
    """Three equal places below each other, or side by side in a wide video."""
    if H>=W:h=(H-2*edge-2*gap)/3;return [(edge,edge+n*(h+gap),W-2*edge,h) for n in range(3)]
    w=(W-2*edge-2*gap)/3;return [(edge+n*(w+gap),edge,w,H-2*edge) for n in range(3)]

# ---- 블록: plain blocks of colour that open and close like shutters
def block_intro(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'b{k}';out=d-.44;tall=H>W;col=base(look);on=ink(col);text=hyper.lines(s['title'],3 if tall else 1)
    edge=H*(.62 if tall else .66);high=min(H*(.38 if tall else .36)/len(text),W*.34);top=H*(.11 if tall else .07)
    body=f'<div class="fill" id="{i}m" style="background:{DARK}">'+box(i+'a',0,0,W,edge,f'background:{col}')
    q,ids=title(i+'t',text,W*.06,top,W*.88,high,f'color:{on}');body+=q;low=edge+H*(.1 if tall else .2);y=top+len(text)*high*.8 if s.get('car') else top+len(text)*high   # only a cut out car may overlap the title
    body+=box(i+'l',0,edge,W,U*1.2,'background:#fff')+hero(i+'c',s,W*.02,y,W*.96,low-y,f'filter:drop-shadow(0 {U*1.5:.0f}px {U*2:.0f}px rgba(0,0,0,.55))')
    code=move(f'#{i}a','x:-W','x:0',.32,t,'power4.out')+move(f'#{i}l','scaleX:0','scaleX:1',.4,t+.2)+move(f'#{i}c',f'x:W*1.1','x:0',.6,t+.25,'power4.out')
    for n,q in enumerate(ids):code+=move(q,f'y:{high*1.05:.0f}','y:0',.38,t+.18+.1*n,'power4.out')+hyper.pulse(q,beats(s,.75,out),t,t+out,1.03)
    code+=hyper.pulse(f'#{i}c',beats(s,.9,out),t,t+out,1.03)
    if s['small']:body+=box(i+'g',W*.06,low+U*4,W*.88,U*8,f'font-size:{U*5.4:.1f}px;color:#fff;white-space:nowrap',escape(s['small']),'big');code+=move(f'#{i}g','opacity:0,x:-U*8','opacity:1,x:0',.35,t+.6)
    body+='</div>'
    # Five shutters close over the page and open again on the video.
    for n in range(5):
        body+=box(f'{i}s{n}',0,n*H/5-1,W,H/5+2,f'background:{col if n%2 else DARK};transform:scaleX(0);transform-origin:{"0" if n%2 else "100%"} 50%')
        code+=leave(f'#{i}s{n}','scaleX:1',.18,t+out+.012*n,'power3.inOut')+f'tl.set("#{i}s{n}",{{transformOrigin:"{"100%" if n%2 else "0%"} 50%"}},{t+out+.232:.3f});'+leave(f'#{i}s{n}','scaleX:0',.17,t+out+.235,'power3.inOut')
    return body,code+f'tl.set("#{i}m",{{visibility:"hidden"}},{t+out+.231:.3f});'

def block_trio(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'b{k}';out=d-.32;tall=H>=W;col=base(look);body=code='';grow='scaleX' if tall else 'scaleY'
    for n,((x,y,w,h),p,at) in enumerate(zip(bands(W,H,0,0),s['pictures'],arrivals(s,out))):
        j=f'{i}w{n}';a,b=('0%','100%') if n%2==0 else ('100%','0%');spot=lambda v:f'{v} 50%' if tall else f'50% {v}'
        word=box(j+'t',0,h*.62 if tall else h*.7,w,U*(15 if tall else 11),f'text-align:{"left" if n%2==0 or not tall else "right"};font-size:{U*(11 if tall else 7.5):.1f}px',f'<span style="display:inline-block;background:{col};color:{ink(col)};padding:{U*1.2:.0f}px {U*4:.0f}px">{escape(s["words"][n%len(s["words"])])}</span>','big')
        body+=box(j,x,y,w,h+1,'overflow:hidden;visibility:hidden',photo(j+'p',p)+word)+box(j+'b',x,y,w,h+1,f'background:{DARK if n%2 else col};transform:{grow}(0);transform-origin:{spot(a)}')
        # A block covers the place, then opens on the picture.
        code+=leave(f'#{j}b',grow+':1',.13,t+at,'power2.in')+f'tl.set("#{j}",{{visibility:"visible"}},{t+at+.132:.3f});tl.set("#{j}b",{{transformOrigin:"{spot(b)}"}},{t+at+.133:.3f});'+leave(f'#{j}b',grow+':0',.2,t+at+.136,'power3.out')
        code+=move(f'#{j}p','scale:1.22','scale:1.02',max(.3,out-at),t+at+.13,'power1.out')+move(f'#{j}t',f'{"x" if tall else "y"}:{"-" if n%2==0 and tall else ""}{"W*.6" if tall else "H*.4"}',('x' if tall else 'y')+':0',.25,t+at+.2)
        code+=leave(f'#{j}',f'clipPath:"inset({"0 100% 0 0" if n%2 else "0 0 0 100%"})"' if tall else f'clipPath:"inset({"100% 0 0 0" if n%2 else "0 0 100% 0"})"',.3,t+out)
        code+=f'tl.set("#{j}",{{clipPath:"inset(0 0 0 0)"}},{t+at+.1:.3f});'
    return body,code

def block_outro(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'b{k}';tall=H>W;col=base(look);on=ink(col);text=hyper.lines(s['title'],2);edge=H*(.46 if tall else .5);high=min(H*(.2 if tall else .3)/len(text),W*.22)
    body=f'<div class="fill" id="{i}d" style="background:rgba(0,0,0,.45)"></div>'+box(i+'a',0,edge,W,H-edge,f'background:{col}')+box(i+'l',0,edge-U*1.2,W,U*1.2,'background:#fff')
    code=move(f'#{i}d','opacity:0','opacity:1',.3,t)+move(f'#{i}a',f'y:{H-edge:.0f}','y:0',.4,t,'power4.out')+move(f'#{i}l','scaleX:0','scaleX:1',.4,t+.25)
    size=min(W*.27,H*.3);gap=(W-3*size)/4
    for n,p in enumerate((s['pictures']*3)[:3]):
        body+=box(f'{i}p{n}',gap+n*(size+gap),edge-size*.62,size,size,f'overflow:hidden;border:{U*.9:.0f}px solid #fff',photo(f'{i}q{n}',p));code+=move(f'#{i}p{n}',f'y:{H*.4:.0f},opacity:0','y:0,opacity:1',.42,t+.2+.09*n,'back.out(1.4)')+hyper.pulse(f'#{i}p{n}',beats(s,.9,d)[n::3],t,t+d,1.06)
    q,ids=title(i+'t',text,W*.07,edge+size*.38+U*6,W*.86,high,f'color:{on}','center');body+=q
    for n,q in enumerate(ids):code+=move(q,f'y:{high*1.05:.0f}','y:0',.4,t+.45+.1*n,'power4.out')
    return body,code

# ---- 포스터: a bright printed page, cards with white borders
def poster_intro(s,k,look,W,H,U):
    PAPER,DARK=sheet(look)
    d,t,i=s['length'],s['start'],f'p{k}';out=d-.42;tall=H>W;soft=look['soft'];col=look['accent'];text=hyper.lines(s['title'],3 if tall else 1);e=U*5
    high=min(H*(.36 if tall else .34)/len(text),W*.3);top=H*(.1 if tall else .09);size=min(W*.8,H*(.62 if tall else .54));cy=H*(.6 if tall else .56);low=H*(.75 if tall else .82);slow=.75 if soft else .5
    body=f'<div class="fill" id="{i}m" style="background:{PAPER}">'+box(i+'o',W/2-size/2,cy-size/2,size,size,f'background:{col};border-radius:50%')
    q,ids=title(i+'t',text,W*.09,top,W*.82,high,f'color:{DARK}','center');body+=q
    body+=hero(i+'c',s,W*.03,cy-size*.42,W*.94,low-cy+size*.42,f'filter:drop-shadow(0 {U*1.5:.0f}px {U*1.8:.0f}px rgba(0,0,0,.4))')+box(i+'f',e,e,W-2*e,H-2*e,f'border:{U*.5:.1f}px solid {DARK}')
    code=move(f'#{i}o','scale:0','scale:1',slow+.1,t+.05,'power3.out' if soft else 'back.out(1.5)')+move(f'#{i}f','opacity:0,scale:1.06','opacity:1,scale:1',.4,t)+move(f'#{i}c','x:-W*1.1','x:0',slow+.1,t+.2)+move(f'#{i}m','scale:1','scale:1.03',out,t,'none')
    for n,q in enumerate(ids):code+=move(q,f'y:{high*1.05:.0f}','y:0',slow,t+.12+.1*n)
    code+=hyper.pulse(f'#{i}o',beats(s,.8,out),t,t+out,1.02 if soft else 1.06)
    if s['small']:
        body+=box(i+'g',W*.09,max(low,cy+size/2)+U*2.5,W*.82,U*9,f'text-align:center;color:{DARK};font-size:{U*4.4:.1f}px;letter-spacing:.12em;white-space:nowrap',f'<span id="{i}h" data-fit="{W*.8:.0f},{U*4.4:.1f}" style="display:inline-block">{escape(s["small"])}</span>');code+=move(f'#{i}g','opacity:0,y:U*4','opacity:1,y:0',.4,t+.55)
    # The page is pulled off upwards with a slight turn.
    return body+'</div>',code+leave(f'#{i}m',f'y:-H*1.25,rotation:{-7 if s["seed"]%2 else 7}',.42,t+out)

def poster_trio(s,k,look,W,H,U):
    PAPER,DARK=sheet(look)
    d,t,i=s['length'],s['start'],f'p{k}';out=d-.34;tall=H>=W;soft=look['soft'];flip=1 if s['seed']%2 else -1
    body=f'<div class="fill" id="{i}d" style="background:rgba(12,12,14,.62)"></div>';code=move(f'#{i}d','opacity:0','opacity:1',.2,t)+leave(f'#{i}d','opacity:0',.3,t+out)
    w,h=(W*.68,H*.285) if tall else (W*.32,H*.68);e=U*2.2;foot=U*(11 if tall else 9)
    for n,(p,at) in enumerate(zip(s['pictures'],arrivals(s,out))):
        x=(W-w)/2+flip*(n-1)*(-1 if n==2 else 1)*W*.07 if tall else W*(.03+.31*n);y=H*(.055+.303*n) if tall else H*(.12+(.06 if n==1 else 0));turn=flip*(-5,4,-3)[n];j=f'{i}w{n}'
        inside=f'<div style="position:absolute;left:{e:.0f}px;right:{e:.0f}px;top:{e:.0f}px;bottom:{foot:.0f}px;overflow:hidden">{photo(j+"p",p)}</div><div class="big" style="position:absolute;left:{e:.0f}px;right:{e:.0f}px;bottom:{e*.7:.0f}px;color:{DARK};font-size:{foot*.62:.0f}px;text-align:{"center" if n==1 else "left"}">{escape(s["words"][n%len(s["words"])])}</div>'
        body+=box(j,x,y,w,h,f'background:{PAPER};box-shadow:0 {U*2:.0f}px {U*5:.0f}px rgba(0,0,0,.55)',inside)
        side=flip*(1 if n%2 else -1);code+=move(f'#{j}',f'x:{side}*W*1.1,y:{H*.1:.0f},rotation:{turn+side*(8 if soft else 26)}',f'x:0,y:0,rotation:{turn}',.5 if soft else .34,t+at,'power3.out' if soft else 'back.out(1.1)')
        code+=move(f'#{j}p','scale:1.18','scale:1.02',max(.3,out-at),t+at,'power1.out')+leave(f'#{j}',f'x:{-side}*W*1.15,rotation:{turn-side*14}',.32,t+out+.01*n)
    return body,code

def poster_outro(s,k,look,W,H,U):
    PAPER,DARK=sheet(look)
    d,t,i=s['length'],s['start'],f'p{k}';tall=H>W;soft=look['soft'];col=look['accent'];text=hyper.lines(s['title'],2);w,h=(W*.84,H*.6) if tall else (W*.62,H*.84);x,y=(W-w)/2,H*(.15 if tall else .08);e=U*3
    ph=h*(.62 if tall else .6);high=min((h-ph-e*3.4)/len(text),w*.2);pics=(s['pictures']*2)[:2];q,ids=title(i+'t',text,e,ph+e*1.9,w-2*e,high,f'color:{DARK}','center')
    inside=f'<div style="position:absolute;left:{e:.0f}px;right:{e:.0f}px;top:{e:.0f}px;height:{ph-e:.0f}px;overflow:hidden">{photo(i+"p0",pics[0])}{photo(i+"p1",pics[1])}</div>'+box(i+'l',e,ph+e*.5,w-2*e,U*1.1,f'background:{col}')+q
    body=f'<div class="fill" id="{i}d" style="background:rgba(12,12,14,.66)"></div>'+box(i+'b',x,y,w,h,f'background:{col}')+box(i+'c',x,y,w,h,f'background:{PAPER};box-shadow:0 {U*2:.0f}px {U*6:.0f}px rgba(0,0,0,.5)',inside)
    code=move(f'#{i}d','opacity:0','opacity:1',.35,t)+move(f'#{i}c','y:H,rotation:9','y:0,rotation:-1.5',.65 if soft else .5,t,'power3.out' if soft else 'back.out(1.1)')+move(f'#{i}b','y:H,rotation:-9','y:0,rotation:3.5',.65 if soft else .5,t+.08)
    code+=move(f'#{i}p0','scale:1.2','scale:1.02',d*.55,t,'power1.out')+move(f'#{i}p1','opacity:0','opacity:1',.3,t+d*.5,'none')+move(f'#{i}l','scaleX:0','scaleX:1',.4,t+.4)
    for n,q in enumerate(ids):code+=move(q,f'y:{high*1.05:.0f}','y:0',.45,t+.5+.1*n)
    return body,code

# ---- 필름: dark bars, wide thin letters and slow movement
def wide(i,text,W,y,w,size,style=''):
    """One centred line of widely spaced letters that never gets wider than w."""
    return f'<div style="position:absolute;left:0;width:{W:.0f}px;top:{y:.0f}px;text-align:center"><span id="{i}" data-fit="{w:.0f},{size:.1f}" style="display:inline-block;white-space:nowrap;letter-spacing:.2em;margin-right:-.2em;{style}">{escape(text)}</span></div>'
def film_intro(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'f{k}';out=d-.5;tall=H>W;col=look['accent'];text=hyper.lines(s['title'],3 if tall else 1);bar=H*(.13 if tall else .12);size=min(W*(.12 if tall else .075),U*13);step=size*1.45;top=H*(.62 if tall else .6)-len(text)*step/2
    body=f'<div class="fill" id="{i}m">{photo(i+"p",s["pictures"][0])}<div class="fill" style="background:linear-gradient(180deg,rgba(0,0,0,.35),rgba(0,0,0,.62) 50%,rgba(0,0,0,.4))"></div>{tint(look)}</div>'
    code=move(f'#{i}p','scale:1.2','scale:1.02',d,t,'none')
    for n,q in enumerate(text):body+=wide(f'{i}t{n}',q,W,top+n*step,W*.8,size,'text-shadow:0 0 24px rgba(0,0,0,.7)');code+=move(f'#{i}t{n}','opacity:0,filter:"blur(14px)",letterSpacing:"0.45em"','opacity:1,filter:"blur(0px)",letterSpacing:"0.2em"',.9,t+.15+.15*n,'power2.out')+leave(f'#{i}t{n}','opacity:0',.3,t+out)
    y=top+len(text)*step+U*3;body+=box(i+'l',W*.3,y,W*.4,max(2,U*.35),f'background:{col}');code+=move(f'#{i}l','scaleX:0','scaleX:1',.8,t+.4,'power2.inOut')+leave(f'#{i}l','scaleX:0',.3,t+out)
    if s['small']:body+=wide(i+'g',s['small'],W,y+U*4,W*.7,U*3.7,f'color:{col}');code+=move(f'#{i}g','opacity:0','opacity:1',.6,t+.7,'none')+leave(f'#{i}g','opacity:0',.3,t+out)
    for n in range(2):body+=box(f'{i}b{n}',0,n*(H-bar),W,bar,f'background:{bars(look)}');code+=leave(f'#{i}b{n}',f'y:{(bar if n else -bar):.0f}',.48,t+out,'power2.inOut')
    return body,code+leave(f'#{i}m','opacity:0',.48,t+out,'power1.inOut')

def film_trio(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'f{k}';out=d-.36;tall=H>=W;body=f'<div class="fill" id="{i}d" style="background:{bars(look)}"></div>';code=move(f'#{i}d','opacity:0','opacity:1',.28,t,'none')+leave(f'#{i}d','opacity:0',.34,t+out,'none')
    for n,((x,y,w,h),p,at) in enumerate(zip(bands(W,H,0,U*1.6),s['pictures'],arrivals(s,out))):
        j=f'{i}w{n}';way=1 if n%2 else -1;body+=box(j,x,y,w,h,'overflow:hidden',photo(j+'p',p,'inset:-4% -10%')+f'<div class="fill" style="background:rgba(0,0,0,.22)"></div>'+wide(j+'t',s['words'][n%len(s['words'])],w,h*.74,w*.7,U*(6 if tall else 4.4),'text-shadow:0 0 18px rgba(0,0,0,.8)'))
        code+=move(f'#{j}','opacity:0','opacity:1',.4,t+at,'power1.out')+move(f'#{j}p',f'x:{way}*W*.05',f'x:{-way}*W*.05',d-at,t+at,'none')+move(f'#{j}t','opacity:0','opacity:1',.4,t+at+.15,'none')+leave(f'#{j}','opacity:0',.34,t+out,'none')
    return body,code

def film_outro(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'f{k}';tall=H>W;col=look['accent'];text=hyper.lines(s['title'],2);bar=H*(.3 if tall else .24);size=min(W*(.1 if tall else .065),U*11);step=size*1.5;top=H/2-len(text)*step/2
    body=f'<div class="fill" id="{i}d" style="background:rgba(0,0,0,.6)"></div>';code=move(f'#{i}d','opacity:0','opacity:1',.7,t,'none')
    for n in range(2):body+=box(f'{i}b{n}',0,n*(H-bar),W,bar,f'background:{bars(look)}');code+=move(f'#{i}b{n}',f'y:{(bar if n else -bar):.0f}','y:0',.9,t,'power2.inOut')
    for n,y in enumerate((bar,H-bar)):body+=box(f'{i}l{n}',0,y-U*.15,W,max(2,U*.3),f'background:{col}');code+=move(f'#{i}l{n}','scaleX:0','scaleX:1',.9,t+.5,'power2.inOut')
    for n,q in enumerate(text):body+=wide(f'{i}t{n}',q,W,top+n*step,W*.8,size);code+=move(f'#{i}t{n}','opacity:0,filter:"blur(12px)"','opacity:1,filter:"blur(0px)"',.8,t+.5+.15*n,'power2.out')
    return body,code

# ---- 네온사인: glowing outlines over a moving grid
def glow(col,U,on=1):return f'color:#fff;text-shadow:0 0 {U*.6*on:.1f}px #fff,0 0 {U*2*on:.1f}px {col},0 0 {U*5*on:.1f}px {col}'
def tube(col,U):return f'border:{U*.7:.1f}px solid #fff;border-radius:{U*2.5:.0f}px;box-shadow:0 0 {U*1.5:.1f}px {col},0 0 {U*4:.1f}px {col},inset 0 0 {U*1.5:.1f}px {col},inset 0 0 {U*4:.1f}px {col}'
def flicker(what,at):
    """A lamp that catches after a short flicker."""
    return f'gsap.set("{what}",{{opacity:0}});'+''.join(f'tl.set("{what}",{{opacity:{v}}},{at+q:.3f});' for q,v in ((0,.0),(.06,.9),(.12,.15),(.2,1),(.26,.45),(.32,1)))
def neon_intro(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'n{k}';out=d-.42;tall=H>W;col=look['accent'];text=hyper.lines(s['title'],3 if tall else 1);high=min(H*(.33 if tall else .32)/len(text),W*.26);top=H*(.13 if tall else .1);floor=H*(.6 if tall else .58);low=H*(.76 if tall else .9);cell=U*14
    body=f'<div class="fill" id="{i}m" style="background:#07070c"><div class="fill" style="height:{floor:.0f}px;bottom:auto;opacity:.55">{photo(i+"b",s["back"])}</div><div class="fill" style="background:linear-gradient(180deg,rgba(7,7,12,.55),rgba(7,7,12,.2) 45%,{col}30 {floor/H*100:.0f}%,rgba(7,7,12,0) {floor/H*100+.1:.1f}%)"></div>'
    # The floor: a flat grid that is tilted and runs towards the viewer.
    body+=f'<div style="position:absolute;left:0;top:{floor:.0f}px;width:{W}px;height:{H-floor:.0f}px;overflow:hidden;perspective:{U*60:.0f}px;perspective-origin:50% 0"><div id="{i}r" style="position:absolute;left:-100%;width:300%;top:0;height:300%;transform-origin:50% 0;background-image:linear-gradient({col} {U*.5:.1f}px,transparent {U*.5:.1f}px),linear-gradient(90deg,{col} {U*.5:.1f}px,transparent {U*.5:.1f}px);background-size:{cell:.0f}px {cell:.0f}px"></div></div>'+box(i+'h',0,floor-U*.3,W,U*.6,f'background:#fff;box-shadow:0 0 {U*3:.0f}px {U*1.2:.0f}px {col}')
    code=f'tl.set("#{i}r",{{rotationX:68}},{t:.3f});'+move(f'#{i}r','backgroundPosition:"0px 0px"',f'backgroundPosition:"0px {cell*max(2,round(d*3)):.0f}px"',d,t,'none')+move(f'#{i}b','scale:1.15','scale:1.02',d,t,'none')
    for n,q in enumerate(text):
        body+=f'<div class="row big" style="top:{top+n*high:.0f}px;height:{high:.0f}px"><span id="{i}t{n}" data-fit="{W*.84:.0f},{high*.88:.0f}" style="{glow(col,U)}">{escape(q)}</span></div>';code+=flicker(f'#{i}t{n}',t+.08+.14*n)+hyper.pulse(f'#{i}t{n}',beats(s,.8,out),t,t+out,1.03)
    body+=box(i+'u',W*.14,low-U*3,W*.72,U*5,f'background:{col};border-radius:50%;filter:blur({U*3:.0f}px)')+hero(i+'c',s,W*.03,top+len(text)*high,W*.94,low-top-len(text)*high)
    code+=move(f'#{i}c',f'scale:.35,y:{-(low-floor):.0f},opacity:0','scale:1,y:0,opacity:1',.6,t+.2,'power3.out')+move(f'#{i}u','opacity:0','opacity:.75',.4,t+.6,'none')+hyper.pulse(f'#{i}c',beats(s,.9,out),t,t+out,1.03)
    if s['small']:body+=f'<div class="row" id="{i}g" style="top:{low+U*(6 if tall else 2):.0f}px;font-size:{U*4.6:.1f}px;letter-spacing:.1em"><span data-fit="{W*.8:.0f},{U*4.6:.1f}" style="white-space:nowrap;background:#07070ccc;border-radius:{U*2:.0f}px;padding:{U:.0f}px {U*3:.0f}px;{glow(col,U,.6)}">{escape(s["small"])}</span></div>';code+=move(f'#{i}g','opacity:0','opacity:1',.3,t+.65,'none')
    # Through the sign into the video.
    return body+'</div>',code+f'tl.set("#{i}m",{{transformOrigin:"50% {floor/H*100:.0f}%"}},{t:.3f});'+leave(f'#{i}m','scale:3.2,opacity:0',.42,t+out,'power2.in')

def neon_trio(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'n{k}';out=d-.3;tall=H>=W;col=look['accent'];flip=1 if s['seed']%2 else -1
    body=f'<div class="fill" id="{i}d" style="background:rgba(5,5,10,.72)"></div>';code=move(f'#{i}d','opacity:0','opacity:1',.18,t,'none')+leave(f'#{i}d','opacity:0',.28,t+out,'none')
    for n,((x,y,w,h),p,at) in enumerate(zip(bands(W,H,U*7,U*5),s['pictures'],arrivals(s,out))):
        j=f'{i}w{n}';side=flip*(1 if n%2 else -1);x+=side*U*2.5 if tall else 0;y+=0 if tall else side*U*3
        word=f'<div class="big" id="{j}t" style="position:absolute;{"right" if n%2 else "left"}:{U*4:.0f}px;bottom:{U*3:.0f}px;font-size:{U*(11 if tall else 7):.1f}px;{glow(col,U)}">{escape(s["words"][n%len(s["words"])])}</div>'
        body+=box(j,x,y,w,h,tube(col,U),f'<div class="fill" style="border-radius:{U*2:.0f}px">{photo(j+"p",p)}<div class="fill" style="background:linear-gradient(0deg,rgba(0,0,0,.5),transparent 45%)"></div></div>{word}')
        code+=flicker('#'+j,t+at)+move(f'#{j}p','scale:1.2','scale:1.02',max(.3,out-at),t+at,'power1.out')+leave(f'#{j}','opacity:0,scale:1.12',.26,t+out+.01*n)
    return body,code

def neon_outro(s,k,look,W,H,U):
    d,t,i=s['length'],s['start'],f'n{k}';tall=H>W;col=look['accent'];text=hyper.lines(s['title'],2);w,h=(W*.84,H*.3) if tall else (W*.66,H*.46);x,y=(W-w)/2,H*(.24 if tall else .1);high=min(h*.78/len(text),W*.2);top=y+(h-len(text)*high)/2
    body=f'<div class="fill" id="{i}d" style="background:rgba(5,5,10,.74)"></div>'+box(i+'f',x,y,w,h,tube(col,U));code=move(f'#{i}d','opacity:0','opacity:1',.3,t,'none')+flicker(f'#{i}f',t+.1)
    for n,q in enumerate(text):body+=f'<div class="row big" style="top:{top+n*high:.0f}px;height:{high:.0f}px"><span id="{i}t{n}" data-fit="{w*.84:.0f},{high*.86:.0f}" style="{glow(col,U)}">{escape(q)}</span></div>';code+=flicker(f'#{i}t{n}',t+.4+.14*n)+hyper.pulse(f'#{i}t{n}',beats(s,1,d),t,t+d,1.03)
    size=(w-2*U*3)/3;hh=min(size*1.1,H*.28)
    for n,p in enumerate((s['pictures']*3)[:3]):body+=box(f'{i}p{n}',x+n*(size+U*3),y+h+U*7,size,hh,tube(col,U*.7),f'<div class="fill" style="border-radius:{U*1.4:.0f}px">{photo(f"{i}q{n}",p)}</div>');code+=flicker(f'#{i}p{n}',t+.55+.12*n)
    return body,code

SETS={'사선':dict(intro=hyper.intro,trio=hyper.trio,outro=hyper.outro),'블록':dict(intro=block_intro,trio=block_trio,outro=block_outro),'포스터':dict(intro=poster_intro,trio=poster_trio,outro=poster_outro),
      '필름':dict(intro=film_intro,trio=film_trio,outro=film_outro),'네온사인':dict(intro=neon_intro,trio=neon_trio,outro=neon_outro)}
