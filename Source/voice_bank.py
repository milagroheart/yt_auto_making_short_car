"""Reusable ElevenLabs voice IDs and singing conversion. No network on startup."""
import json,re,uuid,urllib.request,urllib.error,urllib.parse
from pathlib import Path
from music import getkey
from tracks import BASE

BANK=BASE/'BeatCut-Private'/'voices.json'
def valid(vid):return isinstance(vid,str) and bool(re.fullmatch(r'[A-Za-z0-9_-]{8,100}',vid))
def saved():
    if not BANK.exists():return {}
    data=json.loads(BANK.read_text('utf8'))
    return {k:v for k,v in data.items() if valid(k) and isinstance(v,str)}
def update(vid,name):
    if not valid(vid):raise ValueError('Voice ID 형식을 확인하세요.')
    bank=saved()
    if name:bank[vid]=name.strip()[:80]
    else:bank.pop(vid,None)
    BANK.parent.mkdir(exist_ok=True,parents=True)
    tmp=BANK.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(bank,ensure_ascii=False,indent=2),'utf8');tmp.replace(BANK)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
def request(endpoint,fields=None,filefield=None,files=(),audio=False):
    headers={'xi-api-key':getkey()};data=None
    if fields is not None:
        boundary='bc'+uuid.uuid4().hex
        headers['Content-Type']='multipart/form-data; boundary='+boundary
        chunks=[]
        for k,v in fields.items():
            chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        for i,path in enumerate(files):
            path=Path(path);suffix=path.suffix.lower()
            mime={'.mp3':'audio/mpeg','.wav':'audio/wav','.m4a':'audio/mp4','.flac':'audio/flac','.ogg':'audio/ogg','.aac':'audio/aac'}.get(suffix)
            if not mime or not path.is_file():raise ValueError('MP3, WAV, M4A, FLAC, OGG 또는 AAC 파일을 선택하세요.')
            if sum(map(len,chunks))+path.stat().st_size>50000000:raise ValueError('음성 파일 합계를 50MB 이하로 줄이세요.')
            chunks.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="{filefield}"; filename="voice{i}{suffix}"\r\nContent-Type: {mime}\r\n\r\n'.encode(),path.read_bytes(),b'\r\n'])
        data=b''.join(chunks)+f'--{boundary}--\r\n'.encode()
    req=urllib.request.Request('https://api.elevenlabs.io'+endpoint,data=data,headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=240 if data else 30) as r:
            if audio:
                if not r.headers.get('Content-Type','').lower().startswith('audio/'):raise RuntimeError('음색 변환 응답이 오디오가 아닙니다.')
                content=r.read()
                if not content:raise RuntimeError('빈 음성 응답입니다.')
                return content
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'ElevenLabs HTTP {e.code} · '+{401:'API 키와 권한 또는 크레딧을 확인하세요.',403:'플랜, 음성 사용 권한 또는 인증 상태를 확인하세요.',404:'계정에서 음성을 찾을 수 없습니다.',422:'음원 형식 및 모델 설정을 확인하세요.',429:'요청 한도를 초과했습니다.'}.get(e.code,'계정과 서비스 상태를 확인하세요.')) from None
    except (OSError,ValueError):raise RuntimeError('ElevenLabs 연결 또는 응답 오류입니다. 재요청 전에 사용 내역을 확인하세요.') from None

def account():
    voices={};token=''
    while True:
        args={'page_size':100}
        if token:args['next_page_token']=token
        result=request('/v2/voices?'+urllib.parse.urlencode(args))
        for v in result.get('voices',[]):
            vid=v.get('voice_id')
            if valid(vid) and not v.get('requires_verification'):
                voices[vid]=v.get('name') or vid
        nxt=result.get('next_page_token')
        if not result.get('has_more') or not nxt or nxt==token:break
        token=nxt
    return voices

def enroll(name,files):
    if not files or not name.strip():raise ValueError('등록할 이름과 음성 파일을 선택하세요.')
    r=request('/v1/voices/add',{'name':name},'files',files)
    vid=r.get('voice_id')
    if r.get('requires_verification') or not valid(vid):
        raise RuntimeError('ElevenLabs에서 음성 인증을 마친 뒤 계정 목록을 다시 불러오세요.')
    return vid

def transform(voice,vid,dest):
    if not valid(vid):raise ValueError('저장한 음색을 다시 선택하세요.')
    try:
        audio=request('/v1/voice-changer/'+vid+'?output_format=mp3_44100_128',
            {'model_id':'eleven_voice_changer_v2','voice_changer_mode':'singing'},'audio',[voice],True)
        dest.write_bytes(audio)
    except (ValueError,RuntimeError,OSError) as e:
        raise RuntimeError(f'음색 변환 실패 · {e}\n다시 생성하지 않고 아래 보컬 파일로 변환을 재시도할 수 있습니다.\n{voice}') from None
    return dest

def confirm_text(s):
    if not (s.get('enabled') and s.get('voice_id')):return ''
    if not valid(s['voice_id']):raise ValueError('음색 보관함에서 다시 선택하세요.')
    name=s.get('voice_name') or s['voice_id']
    if s['arrangement']=='기존 반주 + 보컬 파일':
        return f'음색 변환 1회 · {name}\n보컬 파일 {Path(s["stem"]).name} 전체를 ElevenLabs로 전송합니다. 기존 반주는 PC에 유지됩니다.'
    return f'음색 {name} · 유료 요청 3단계\n가사와 설정으로 새 곡 생성 → 생성곡 업로드 및 분리 → 분리한 보컬 업로드 및 음색 변환\n단계별 비용이 발생하며 중간 실패 시 앞 단계 비용이 남을 수 있습니다.'
