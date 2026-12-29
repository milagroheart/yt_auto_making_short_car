"""Optional help from an AI outside this PC: OpenAI or Claude looks at a few small pictures of the videos and
suggests genre, texts, lyrics and the order of the scenes. Used by 'AI 자동 완성' only when the user chooses it."""
import base64,json,urllib.error,urllib.request
import cv2 as cv
import numpy as np
import timeline
from music import PRESETS,getkey,vault
from song import LANG

LOCAL='이 PC (무료)'
# Vault name, model, dollars for a million input and output tokens. From the official price lists, December 2026.
SERVICES={'OpenAI':('openai','gpt-6.2-sol',2,10),'Claude':('claude','claude-opus-5-6',4,20)}
SIZE=768;MOST=12

def ready(name):return vault(SERVICES[name][0]).exists()

def pictures(files,info):
    """At most 12 small pictures from all videos in turn. Returns (file, frame, picture) rows."""
    files=list(dict.fromkeys(files));out=[];files=[files[k] for k in np.unique(np.linspace(0,len(files)-1,min(MOST,len(files))).round().astype(int))]
    for i,p in enumerate(files):
        count=MOST//len(files)+(i<MOST%len(files));total=info(p)[1];cap=cv.VideoCapture(str(p))
        try:
            for q in range(count):
                k=int(total*(q+.5)/count);cap.set(cv.CAP_PROP_POS_FRAMES,k);ok,f=cap.read()
                if ok:r=min(1,SIZE/max(f.shape[:2]));out.append((str(p),k,cv.resize(f,None,fx=r,fy=r,interpolation=cv.INTER_AREA)))
        finally:cap.release()
    if not out:raise ValueError('영상에서 그림을 읽지 못했습니다.')
    return out

def schema(genres):
    text=dict(type='string')
    fields=dict(genre=dict(type='string',enum=genres),title=text,small=text,end=text,words=dict(type='array',items=text),order=dict(type='array',items=dict(type='integer')),lyrics=text,music=text,reason=text)
    return dict(type='object',properties=fields,required=list(fields),additionalProperties=False)

def ask_text(count,duration,ratio,topic,song,genre,last):
    """The request. song = None, or settings of song.py when lyrics are wanted."""
    s=(f'You direct a {duration} second {ratio} short car video that is cut to the beat. The {count} numbered pictures are moments of the source videos.\n'
       +(f'genre: the user chose {genre} ({PRESETS[genre][-1]}). Create everything for this genre.\n' if genre else
         'genre: the music genre that fits light, colours, places and speed of these pictures best. Weigh every genre in the list. A car alone is no reason for phonk: calm, bright, elegant or night pictures often want something else.'+(f' The last video used {last}, so take another one unless nothing else fits.' if last in PRESETS else '')+'\n')
       +'music: your own idea for a new song in this genre, at most 200 characters in English: instruments, groove, feeling and one surprising detail. No names of artists or songs.\n'
       +'title: a striking opening title, at most 18 characters. small: a small line under it, at most 24. end: a closing line, at most 22. words: exactly three single words, at most 9 characters each. '
       'Write these in English capitals and fit them to what is really visible. Do not name a car model unless you are sure, and never write number plates or names of people.\n'
       f'order: numbers of the pictures in the order in which they should be shown, to build a small story: a strong opening, a build-up, the best moment about two thirds in, a calm or proud ending. Use every good picture once and leave out blurred or empty ones.\n'
       'reason: one short Korean sentence on why this fits.\n')
    if song:
        lines=max(2,min(26,round(duration/3.7)))
        s+=f"lyrics: exactly {lines} short singable lines, one per line, in {LANG[song['language']]}, with concrete images and a memorable hook. Only the lines, no labels. Original words only."
    else:s+='lyrics: an empty string.'
    return s+(f"\nWishes of the user for the topic: {topic[:350]}" if topic else '')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    # A redirect would carry the key to another address.
    def redirect_request(self,*args):return None

def post(url,headers,body):
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers=dict(headers,**{'Content-Type':'application/json'}))
    with urllib.request.build_opener(NoRedirect).open(req,timeout=240) as r:return json.loads(r.read())

def send(name,text,pics,form):
    """One request with all pictures. form = JSON schema of the answer. Returns the answer as a dict and its token usage."""
    _,model,_,_=SERVICES[name];key=getkey(SERVICES[name][0]);parts=[]
    for k,p in enumerate(pics):
        ok,j=cv.imencode('.jpg',p,[cv.IMWRITE_JPEG_QUALITY,80]);b=base64.b64encode(j.tobytes()).decode()
        if name=='OpenAI':parts+=[dict(type='input_text',text=f'Picture {k+1}'),dict(type='input_image',image_url='data:image/jpeg;base64,'+b,detail='high')]
        else:parts+=[dict(type='text',text=f'Picture {k+1}'),dict(type='image',source=dict(type='base64',media_type='image/jpeg',data=b))]
    if name=='OpenAI':
        d=post('https://api.openai.com/v1/responses',{'Authorization':'Bearer '+key},dict(model=model,store=False,max_output_tokens=16000,input=[dict(role='user',content=parts+[dict(type='input_text',text=text)])],
            text=dict(format=dict(type='json_schema',name='plan',strict=True,schema=form))))
        rows=[c for q in d.get('output',()) if q.get('type')=='message' for c in q.get('content',())];good=d.get('status')=='completed' and not any(c.get('type')=='refusal' for c in rows)
        answer=''.join(c['text'] for c in rows if c.get('type')=='output_text')
    else:
        d=post('https://api.anthropic.com/v1/messages',{'x-api-key':key,'anthropic-version':'2026-10-21'},dict(model=model,max_tokens=16000,messages=[dict(role='user',content=parts+[dict(type='text',text=text)])],
            output_config=dict(effort='medium',format=dict(type='json_schema',schema=form))))
        good=d.get('stop_reason')=='end_turn';answer=next((c['text'] for c in reversed(d.get('content',())) if c.get('type')=='text'),'')
    if not good or not answer:raise ValueError(f'{name}가 답을 끝내지 못했습니다. 다시 시도하거나 {LOCAL}를 고르세요.')
    return json.loads(answer),d.get('usage') or {}

def request(name,text,pics,form):
    """send with errors the user can understand. 업로드 문구(posting.py)도 함께 씁니다. Returns the answer and its cost in dollars."""
    try:d,used=send(name,text,pics,form)
    except urllib.error.HTTPError as e:
        raise ValueError(f'{name} 오류 {e.code}. '+{401:'API 키를 확인하세요.',403:'키의 권한을 확인하세요.',404:'이 계정에서 쓸 수 없는 모델입니다.',413:'그림이 너무 큽니다.',429:'사용 한도나 잔액을 확인하세요.'}.get(e.code,'잔액과 서비스 상태를 확인하세요.')) from None
    except (urllib.error.URLError,TimeoutError,ConnectionError):raise ValueError(f'{name}에 연결하지 못했습니다. 인터넷을 확인하세요.') from None
    except (KeyError,TypeError,json.JSONDecodeError):raise ValueError(f'{name}의 답을 읽지 못했습니다. 다시 시도하세요.') from None
    _,_,a,b=SERVICES[name];return d,((used.get('input_tokens') or 0)*a+(used.get('output_tokens') or 0)*b)/1e6

def advise(name,files,info,duration,ratio,topic='',song=None,genre=None,last=''):
    """Ask once and return a checked plan: genre, title, small, end, words, moments ((file, frame) in order), lyrics, music, reason and cost.
    genre = choice of the user or None, last = genre of the video before, to get some change."""
    genres=[genre] if genre else list(PRESETS)
    rows=pictures(files,info)
    d,cost=request(name,ask_text(len(rows),duration,ratio,topic.strip(),song,genre,last),[r[2] for r in rows],schema(genres))
    if not isinstance(d,dict) or d.get('genre') not in genres:raise ValueError(f'{name}의 답을 읽지 못했습니다. 다시 시도하세요.')
    def line(v,most):return ' '.join(str(v or '').split())[:most]
    order=[k-1 for k in dict.fromkeys(d.get('order') or ()) if type(k)==int and 1<=k<=len(rows)];words=[w for w in (line(v,12) for v in d.get('words') or ()) if w][:3]
    return dict(genre=d['genre'],title=line(d.get('title'),40),small=line(d.get('small'),30),end=line(d.get('end'),40),words=words if len(words)==3 else None,
        moments=[rows[k][:2] for k in order],lyrics=str(d.get('lyrics') or '').strip()[:2000] if song else '',music=line(d.get('music'),220),reason=line(d.get('reason'),120),cost=cost)

def arrange(tl,files,moments,info,good,cuts):
    """Spread the wanted moments in their order over a new timeline. The clips between them show the other videos,
    those used least first, so that a long video does not repeat the same few pictures. Lengths stay on the beat.
    Returns the numbers of the clips that show the wanted moments."""
    if len(moments)<3:return []
    files=[str(p) for p in files];shots=tl['shots'][:-1] if tl['closed'] else tl['shots'];n=len(shots)   # a chosen last scene stays
    if not n:return []
    m=min(n,len(moments));picks=[moments[round(k*(len(moments)-1)/max(1,m-1))] for k in range(m)];places=[round(k*(n-1)/max(1,m-1)) for k in range(m)];fps=tl['fps'];used=[]
    for k,(file,at) in zip(places,picks):
        s=shots[k];span=timeline.span_of(info(file),cuts[k+1]-cuts[k],fps,s.get('speed',100));s.update(file=file,index=files.index(file),start=int(max(0,min(info(file)[1]-span,at-span//2))),frames=span);used.append(s)
    for k,s in enumerate(shots):
        if k in places:continue
        near=[q['file'] for q in shots[max(0,k-1):k]+[q for i,q in enumerate(shots[k+1:k+2],k+1) if i in places]]
        s.update(timeline.fresh(used,near,files,list(range(len(files))),info,cuts[k+1]-cuts[k],fps,good,s.get('speed',100)));used.append(s)
    return places
