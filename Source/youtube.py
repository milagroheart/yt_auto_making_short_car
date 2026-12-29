"""완성한 쇼츠를 유튜브에 올리고 공개 시간을 예약합니다. 화면은 youtube_ui.py에 있습니다.

사용자가 Google Cloud에서 직접 만든 데스크톱 앱 키로 브라우저에서 로그인합니다. 비밀번호는 BeatCut을 거치지 않습니다.
키와 로그인 정보는 다른 API 키처럼 Windows 암호화로 BeatCut-Private/youtube.dpapi에 저장하고, 화면이나 기록에 남기지 않습니다.
"""
import base64,hashlib,http.client,json,secrets,time,urllib.error,urllib.parse,urllib.request,webbrowser
from datetime import datetime,timedelta,timezone
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
from music import getkey,setkey,vault

AUTH='https://accounts.google.com/o/oauth2/v2/auth';TOKEN='https://oauth2.googleapis.com/token';REVOKE='https://oauth2.googleapis.com/revoke'
API='https://www.googleapis.com/youtube/v3/';UPLOAD='https://www.googleapis.com/upload/youtube/v3/videos'
SCOPE_UP='https://www.googleapis.com/auth/youtube.upload';SCOPES=SCOPE_UP+' https://www.googleapis.com/auth/youtube.readonly'   # 올리기 + 채널 이름 읽기
SETUP='https://console.cloud.google.com/auth/overview/personal';ENABLE='https://console.cloud.google.com/apis/library/youtube.googleapis.com'
PART=8*1024*1024   # 한 번에 보내는 크기. 256KB의 배수여야 합니다
SOON=10            # 예약은 지금부터 이만큼(분) 뒤부터. 올리는 동안 예약 시간이 지나지 않게 합니다
CARS='2'           # 유튜브 분류: 자동차
MODES=('예약 공개','바로 공개','비공개')
WHY=dict(accessNotConfigured='Google Cloud에서 YouTube Data API v3를 "사용"으로 켠 뒤 몇 분 후 다시 하세요.',quotaExceeded='오늘 쓸 수 있는 유튜브 API 한도를 넘었습니다. 내일 다시 하세요.',
 uploadLimitExceeded='이 채널이 하루에 올릴 수 있는 영상 수를 넘었습니다. 내일 다시 하세요.',youtubeSignupRequired='이 계정에는 유튜브 채널이 없습니다. 유튜브에서 채널을 먼저 만드세요.',
 invalidTitle='유튜브가 제목을 받지 않았습니다. 제목을 줄이거나 바꾸세요.',invalidDescription='유튜브가 설명을 받지 않았습니다. 설명을 줄이거나 바꾸세요.',invalidTags='유튜브가 태그를 받지 않았습니다. 태그를 줄이세요.',
 invalidPublishAt='예약 시간을 확인하세요.',insufficientPermissions='업로드 권한이 없습니다. 로그아웃한 뒤 다시 로그인하며 모든 항목을 허용하세요.')
WHY['SERVICE_DISABLED']=WHY['accessNotConfigured'];WHY['rateLimitExceeded']='요청이 잠시 몰렸습니다. 조금 뒤 다시 하세요.'

class LoginNeeded(ValueError):
    """로그인이 풀렸습니다."""

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None   # 로그인 정보가 다른 주소로 따라가지 않게 합니다. 308(계속 보내기)도 그대로 받습니다

def open_(req,timeout=60):return urllib.request.build_opener(NoRedirect).open(req,timeout=timeout)

# ---- 키와 로그인
def load():
    """저장한 것: id, secret, 로그인했으면 refresh와 channel. 없으면 {}."""
    if not vault('youtube').exists():return {}
    try:d=json.loads(getkey('youtube'))
    except ValueError:return {}
    return d if isinstance(d,dict) else {}

def store(d):
    # setkey는 빈칸 없는 영문만 받으므로 한글과 빈칸은 \u 표기로 바꿉니다.
    try:setkey(json.dumps(d,separators=(',',':')).replace(' ','\\u0020'),'youtube')
    except Exception:raise ValueError('로그인 정보를 안전하게 저장하지 못했습니다.') from None

def read_client(path):
    """Google Cloud에서 받은 JSON 파일에서 데스크톱 앱 키를 읽습니다."""
    try:
        if Path(path).stat().st_size>100_000:raise ValueError
        d=json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError,ValueError):raise ValueError('Google에서 받은 JSON 파일이 아닙니다.') from None
    if isinstance(d,dict) and 'web' in d:raise ValueError('웹용 키입니다. 애플리케이션 유형을 "데스크톱 앱"으로 골라 다시 만드세요.')
    d=d.get('installed') if isinstance(d,dict) else None
    if not isinstance(d,dict) or not str(d.get('client_id','')).endswith('.apps.googleusercontent.com'):raise ValueError('데스크톱 앱 키가 들어 있는 JSON 파일이 아닙니다.')
    return dict(id=d['client_id'],secret=str(d.get('client_secret') or ''))

def form(url,**data):
    """주소에 값을 보내고 답(dict)을 받습니다."""
    with open_(urllib.request.Request(url,data=urllib.parse.urlencode({k:v for k,v in data.items() if v}).encode()),30) as r:return json.loads(r.read() or b'{}')

def reason(e):
    """유튜브 오류에서 이유의 이름을 꺼냅니다."""
    try:
        d=json.loads(e.read())['error']
        if isinstance(d,str):return d
        names=[x.get('reason') for x in [*d.get('details',()),*d.get('errors',())] if x.get('reason')]
        return next((n for n in names if n in WHY),names[0] if names else str(d.get('status','')))
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return ''

def explain(e):
    name=reason(e)
    if e.code==401 or name in ('invalid_grant','authError'):return LoginNeeded('로그인이 풀렸습니다. 다시 로그인하세요.')
    return ValueError(WHY.get(name) or f'유튜브 오류 {e.code}{" ("+name[:60]+")" if name else ""}')

OFFLINE=(urllib.error.URLError,TimeoutError,ConnectionError,http.client.HTTPException)   # HTTPError도 URLError의 한 종류라서 항상 먼저 처리합니다

def login(client,check=lambda:None,browser=webbrowser.open,wait=300):
    """브라우저에서 로그인하고 저장할 정보(dict)를 돌려줍니다. 답은 이 PC 안의 임시 주소(127.0.0.1)로만 받습니다."""
    state=secrets.token_urlsafe(24);proof=secrets.token_urlsafe(64);got={}
    class Answer(BaseHTTPRequestHandler):
        timeout=5   # 브라우저가 미리 연결만 해 두어도 멈추지 않게 합니다
        def do_GET(self):
            q={k:v[0] for k,v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
            mine=secrets.compare_digest(q.get('state','').encode(),state.encode()) and ('code' in q or 'error' in q)
            if mine:got.update(q)
            page='<meta charset="utf-8"><title>BeatCut</title><p style="font:20px sans-serif;margin:3em">'+('이 창을 닫고 BeatCut으로 돌아가세요.' if mine else '잘못된 요청입니다.')
            self.send_response(200 if mine else 404);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(page.encode())
        def log_message(self,*args):pass   # 주소에 로그인 코드가 있으므로 출력하지 않습니다
    with HTTPServer(('127.0.0.1',0),Answer) as server:
        server.timeout=.5;back=f'http://127.0.0.1:{server.server_port}'
        challenge=base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b'=').decode()
        browser(AUTH+'?'+urllib.parse.urlencode(dict(client_id=client['id'],redirect_uri=back,response_type='code',scope=SCOPES,state=state,code_challenge=challenge,code_challenge_method='S256',access_type='offline',prompt='consent select_account')))
        end=time.monotonic()+wait
        while not got:
            check();server.handle_request()
            if not got and time.monotonic()>end:raise ValueError('로그인 시간이 지났습니다. 다시 시도하세요.')
    if 'code' not in got:raise ValueError('로그인을 허용하지 않아 연결하지 않았습니다.' if got.get('error')=='access_denied' else 'Google 로그인에서 오류가 났습니다. 다시 시도하세요.')
    try:d=form(TOKEN,client_id=client['id'],client_secret=client.get('secret'),code=got['code'],code_verifier=proof,grant_type='authorization_code',redirect_uri=back)
    except urllib.error.HTTPError as e:raise ValueError(f'Google이 로그인을 받지 않았습니다 ({reason(e)[:40] or e.code}). 키 파일을 확인하세요.') from None
    except OFFLINE:raise ValueError('Google에 연결하지 못했습니다. 인터넷을 확인하세요.') from None
    if SCOPE_UP not in str(d.get('scope','')).split():raise ValueError('유튜브 업로드 권한이 빠졌습니다. 다시 로그인하며 모든 항목을 허용하세요.')
    if not d.get('refresh_token') or not d.get('access_token'):raise ValueError('Google의 답을 읽지 못했습니다. 다시 시도하세요.')
    return dict(id=client['id'],secret=client.get('secret',''),refresh=d['refresh_token'],channel=channel(d['access_token']))

def channel(access):
    """로그인한 채널의 이름. 다른 채널에 잘못 올리지 않도록 화면에 보여 줍니다."""
    try:
        with open_(urllib.request.Request(API+'channels?part=snippet&mine=true',headers={'Authorization':'Bearer '+access}),30) as r:rows=json.loads(r.read()).get('items') or []
    except urllib.error.HTTPError as e:raise explain(e) from None
    except OFFLINE:raise ValueError('유튜브에 연결하지 못했습니다. 인터넷을 확인하세요.') from None
    if not rows:raise ValueError(WHY['youtubeSignupRequired'])
    return str(rows[0]['snippet']['title'])[:100]

def token(d):
    """올릴 때 쓰는 임시 열쇠(1시간)."""
    if not d.get('refresh'):raise LoginNeeded('먼저 로그인하세요.')
    try:return form(TOKEN,client_id=d['id'],client_secret=d.get('secret'),refresh_token=d['refresh'],grant_type='refresh_token')['access_token']
    except urllib.error.HTTPError as e:raise explain(e) from None
    except OFFLINE:raise ValueError('Google에 연결하지 못했습니다. 인터넷을 확인하세요.') from None
    except (KeyError,ValueError):raise ValueError('Google의 답을 읽지 못했습니다. 다시 시도하세요.') from None

def logout(d):
    """Google에서 권한을 거두고 로그인만 지웁니다. 키는 남겨서 다시 로그인하기 쉽게 합니다. 돌려주는 값: Google에서도 지웠는지"""
    try:form(REVOKE,token=d.get('refresh'));ok=True
    except (OSError,ValueError):ok=False
    store(dict(id=d['id'],secret=d.get('secret','')));return ok

# ---- 올릴 내용
def parse_time(day,clock,now=None):
    """화면에 적은 이 PC의 날짜와 시각 -> 시간대가 붙은 시각."""
    try:when=datetime.strptime(f'{day.strip()} {clock.strip()}','%Y-%m-%d %H:%M').astimezone()
    except (ValueError,OverflowError,OSError):raise ValueError('예약 시간은 2027-01-05 와 19:00 처럼 적으세요.') from None
    now=now or datetime.now().astimezone()
    if when<now+timedelta(minutes=SOON):raise ValueError(f'예약 시간은 지금부터 {SOON}분 뒤부터 고를 수 있습니다.')
    if when>now+timedelta(days=365):raise ValueError('예약 시간이 1년보다 멉니다. 날짜를 확인하세요.')
    return when

def body(title,about,tags,mode,when=None,kids=False,synthetic=False):
    """유튜브에 보내는 영상 정보. 공개 방식은 항상 직접 적습니다. 비워 두면 유튜브가 전체 공개로 올립니다."""
    title=' '.join(title.split());about=about.strip();rows=[t.strip() for t in tags.replace('\n',',').split(',') if t.strip()]
    if not title:raise ValueError('제목을 적으세요.')
    if len(title)>100:raise ValueError(f'제목은 100자까지입니다. 지금 {len(title)}자입니다.')
    if len(about)>5000:raise ValueError(f'설명은 5000자까지입니다. 지금 {len(about)}자입니다.')
    if any(c in title+about for c in '<>'):raise ValueError('제목과 설명에는 < 와 > 를 쓸 수 없습니다.')
    if sum(len(t)+(2 if ' ' in t else 0) for t in rows)+max(0,len(rows)-1)>500:raise ValueError('태그는 모두 합쳐 500자까지입니다.')
    if mode not in MODES or (mode==MODES[0])!=(when is not None):raise ValueError('공개 방식을 고르세요.')
    status=dict(privacyStatus='public' if mode==MODES[1] else 'private',selfDeclaredMadeForKids=bool(kids),containsSyntheticMedia=bool(synthetic))
    if when:status['publishAt']=when.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')   # 예약은 비공개로 올려 두고 시간이 되면 공개됩니다
    return dict(snippet=dict(title=title,description=about,tags=rows,categoryId=CARS),status=status)

# ---- 올리기
def upload(path,info,account,say=lambda part:None,check=lambda:None,sleep=time.sleep):
    """영상을 나누어 올리고 유튜브의 답(dict)을 돌려줍니다. 연결이 끊기면 받은 곳부터 이어 보내서 두 번 올라가지 않습니다.
    say(0~1) = 진행, check() = 취소했으면 InterruptedError"""
    path=Path(path);size=path.stat().st_size
    if not size:raise ValueError('영상 파일이 비어 있습니다.')
    key=[token(account)];data=json.dumps(info).encode()
    def ask(url,method,payload,**head):return urllib.request.Request(url,data=payload,method=method,headers={'Authorization':'Bearer '+key[0],**{k.replace('_','-'):v for k,v in head.items()}})
    def pause(n):
        for _ in range(2**n*2):check();sleep(.5)
    for n in range(4):
        check()
        try:
            with open_(ask(UPLOAD+'?uploadType=resumable&part=snippet,status','POST',data,Content_Type='application/json; charset=UTF-8',X_Upload_Content_Length=str(size),X_Upload_Content_Type='video/*')) as r:place=r.headers.get('Location','')
            break
        except urllib.error.HTTPError as e:
            if e.code not in (500,502,503,504) or n==3:raise explain(e) from None
        except OFFLINE:
            if n==3:raise ValueError('유튜브에 연결하지 못했습니다. 인터넷을 확인하세요.') from None
        pause(n)
    u=urllib.parse.urlsplit(place)
    if u.scheme!='https' or not (u.hostname or '').endswith('.googleapis.com'):raise ValueError('유튜브의 답을 읽지 못했습니다. 다시 시도하세요.')
    at=0;bad=0;lost=False;renewed=False
    with path.open('rb') as f:
        while True:
            check();say(at/size)
            if path.stat().st_size!=size:raise ValueError('올리는 동안 영상 파일이 바뀌었습니다. 다시 시도하세요.')
            if lost:part=b'';span=f'bytes */{size}'   # 어디까지 받았는지 묻습니다
            else:f.seek(at);part=f.read(PART);span=f'bytes {at}-{at+len(part)-1}/{size}'
            try:
                with open_(ask(place,'PUT',part,Content_Type='video/*',Content_Range=span),300) as r:d=json.loads(r.read())
                if not d.get('id'):raise ValueError
                say(1);return d
            except urllib.error.HTTPError as e:
                if e.code==308:
                    row=e.headers.get('Range');new=int(row.rsplit('-',1)[1])+1 if row else 0
                    if new>at:bad=0
                    elif not lost:bad+=1
                    at=new;lost=False
                    if bad>5:raise ValueError('업로드가 진행되지 않습니다. 잠시 뒤 다시 시도하세요.') from None
                    continue
                if e.code==401 and not renewed:renewed=True;key[0]=token(account);lost=True;continue
                if e.code not in (500,502,503,504):raise explain(e) from None
            except OFFLINE:pass
            except ValueError:raise ValueError('영상은 보냈지만 유튜브의 답을 읽지 못했습니다. 다시 올리기 전에 YouTube 스튜디오를 확인하세요.') from None
            lost=True;bad+=1
            if bad>6:raise ValueError('연결이 계속 끊깁니다. 다시 올리기 전에 YouTube 스튜디오에 영상이 있는지 확인하세요.')
            pause(min(bad-1,4))

# ---- 올린 기록. 같은 영상을 두 번 올리는 실수를 막고 다음 예약 시간을 정할 때 씁니다
def book():return vault('youtube').with_name('youtube-uploads.json')
def records():
    try:rows=json.loads(book().read_text(encoding='utf-8'))
    except (OSError,ValueError):return []
    return [r for r in rows if isinstance(r,dict)] if isinstance(rows,list) else []
def mark(path):s=Path(path).stat();return [Path(path).name,s.st_size,s.st_mtime_ns]
def uploaded(path):m=mark(path);return next((r for r in reversed(records()) if r.get('file')==m),None)
def remember(m,answer,title,when):
    rows=(records()+[dict(file=m,id=answer['id'],title=title,at=datetime.now().astimezone().isoformat(timespec='minutes'),when=when.isoformat() if when else '')])[-500:]
    f=book();f.parent.mkdir(parents=True,exist_ok=True);tmp=f.with_suffix('.new');tmp.write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf-8');tmp.replace(f)
def next_time(now=None):
    """처음 보여 줄 예약 시간: 마지막 예약의 다음 날 같은 시각, 예약이 없으면 다음 저녁 7시."""
    now=now or datetime.now().astimezone();last=[]
    for r in records():
        try:last.append(datetime.fromisoformat(r['when']).astimezone())
        except (KeyError,TypeError,ValueError):pass
    if last and max(last)>now:return max(last)+timedelta(days=1)
    t=now.replace(hour=19,minute=0,second=0,microsecond=0);return t if t>now+timedelta(minutes=30) else t+timedelta(days=1)
def studio(video):return 'https://studio.youtube.com/video/'+urllib.parse.quote(str(video),safe='')+'/edit'
