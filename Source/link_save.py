"""Save a public YouTube or TikTok video: one MP4 with its original sound, and one MP3 for every audio track.

The work is done by yt-dlp, with Deno to run the scripts of the YouTube page. Both are downloaded once into SharedTools/bin/link-tools
and checked against the checksums of their makers. No sign-in, cookies or protected (DRM) videos are used.
"""
import hashlib,json,os,queue,re,shutil,subprocess as sp,tempfile,threading,urllib.parse,uuid,zipfile
from pathlib import Path
from music import FF,HIDE
from quality import by_python,by_windows,discard,fetch,move,reason
from tracks import BASE
import shared

HOME=shared.place('bin/link-tools',BASE/'BeatCut-Tools','yt-dlp-*/yt-dlp*')   # usable by other projects too
YT='https://github.com/yt-dlp/yt-dlp/releases/latest/download/'
DENO='https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip'
EASY='편집용 (H.264)';BEST='최고 화질'   # H.264 opens everywhere. The best quality can be VP9 or AV1.
HOSTS=('youtube.com','youtu.be','tiktok.com')
LANGS=dict(ko='한국어',en='영어',ja='일본어',zh='중국어',es='스페인어',fr='프랑스어',de='독일어',it='이탈리아어',pt='포르투갈어',ru='러시아어',hi='힌디어',id='인도네시아어',vi='베트남어',th='태국어',ar='아랍어',tr='튀르키예어',pl='폴란드어',nl='네덜란드어',uk='우크라이나어',ms='말레이어',fil='필리핀어',bn='벵골어',ta='타밀어',te='텔루구어',he='히브리어',iw='히브리어',sv='스웨덴어')

# ---- the programs
def program():
    """The newest installed yt-dlp, or None."""
    found=[p for n in ('yt-dlp.exe','yt-dlp_linux') for p in HOME.glob('yt-dlp-*/'+n)]
    return max(found,key=lambda p:p.stat().st_mtime,default=None)

def deno():return next((p for p in (HOME/'deno.exe',HOME/'deno') if p.is_file()),None)
def installed():return program() is not None and deno() is not None

def text_of(url,say,check):
    """A small text file from the internet."""
    part=HOME/(uuid.uuid4().hex+'.part');failed=[]
    try:
        for way in (by_windows,by_python):
            try:way(url,part,lambda s:None,check);return part.read_text('utf-8',errors='replace')
            except InterruptedError:raise
            except OSError as ex:failed.append(reason(ex))
        raise ValueError('\n'.join(failed))
    finally:discard(part)

def install(say=lambda s:None,check=lambda:None):
    """Install or update. Returns True when yt-dlp changed."""
    HOME.mkdir(parents=True,exist_ok=True);pack=HOME/(uuid.uuid4().hex+'.zip');pack2=HOME/(uuid.uuid4().hex+'.zip');changed=False
    try:
        say('최신 버전 확인 중')
        want=re.search(r'([0-9a-f]{64})\s+\*?yt-dlp_win\.zip',text_of(YT+'SHA2-256SUMS',say,check))
        if not want:raise ValueError('yt-dlp 버전 정보를 읽지 못했습니다.')
        want=want[1];folder=HOME/('yt-dlp-'+want[:12])
        if not (folder/'yt-dlp.exe').is_file():
            fetch(YT+'yt-dlp_win.zip',want,pack,lambda s:say('yt-dlp '+s),check);say('압축 푸는 중')
            new=HOME/('new-'+uuid.uuid4().hex)
            try:
                with zipfile.ZipFile(pack) as z:z.extractall(new)
                shutil.rmtree(folder,ignore_errors=True);move(new,folder,check);changed=True
            finally:shutil.rmtree(new,ignore_errors=True)
            os.utime(folder/'yt-dlp.exe')   # the newest installed copy is used
            for old in HOME.glob('yt-dlp-*'):
                if old!=folder:shutil.rmtree(old,ignore_errors=True)
        if deno() is None:
            want=re.search(r'\b([0-9a-fA-F]{64})\b',text_of(DENO+'.sha256sum',say,check))
            if not want:raise ValueError('Deno 버전 정보를 읽지 못했습니다.')
            fetch(DENO,want[1].lower(),pack2,lambda s:say('Deno '+s),check);say('압축 푸는 중')
            part=HOME/'deno.part'
            with zipfile.ZipFile(pack2) as z,z.open('deno.exe') as a,open(part,'wb') as b:shutil.copyfileobj(a,b)
            move(part,HOME/'deno.exe',check)
    finally:
        for p in (pack,pack2,HOME/'deno.part'):discard(p)
    return changed

def kill(p):
    """Stop a program together with the programs it started."""
    if p.poll() is None and os.name=='nt':
        sp.run(['taskkill','/T','/F','/PID',str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=HIDE)
    if p.poll() is None:p.kill()
    p.wait()

def call(args,line,check):
    """Run a program, hand over its output line by line and stop it when check raises. Returns the exit code."""
    env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT='1')   # yt-dlp is packed with PyInstaller too
    p=sp.Popen([str(a) for a in args],stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,creationflags=HIDE,env=env);q=queue.Queue()
    def read():
        for x in p.stdout:q.put(x.decode('utf-8','replace').rstrip())
        q.put(None)
    threading.Thread(target=read,daemon=True).start()
    try:
        while True:
            check()
            try:x=q.get(timeout=.2)
            except queue.Empty:continue
            if x is None:return p.wait()
            line(x)
    finally:kill(p);p.stdout.close()

# ---- the link
def clean_url(text):
    """The link of one video, or an error the user can understand."""
    m=re.search(r'(https?://)?[\w.-]+\.\w+/\S+',text.strip())
    url=m[0] if m else '';url=url if '://' in url else 'https://'+url
    host=(urllib.parse.urlsplit(url).hostname or '').lower()
    if not m or not any(host==h or host.endswith('.'+h) for h in HOSTS):raise ValueError('유튜브나 틱톡 영상 링크를 넣어 주세요.')
    return url

WHY=(('not a bot','사이트가 자동 접속으로 보고 막았습니다. 잠시 뒤 다시 하거나 [도구 업데이트]를 눌러 보세요.'),
     ('confirm your age','나이 확인(로그인)이 필요한 영상은 저장할 수 없습니다.'),
     ('private','비공개 영상은 저장할 수 없습니다.'),('members-only','회원 전용 영상은 저장할 수 없습니다.'),('join this channel','회원 전용 영상은 저장할 수 없습니다.'),
     ('log in','로그인이 필요한 영상은 저장할 수 없습니다.'),('login','로그인이 필요한 영상은 저장할 수 없습니다.'),('sign in','로그인이 필요한 영상은 저장할 수 없습니다.'),
     ('drm','보호된(DRM) 영상은 저장할 수 없습니다.'),('your country','이 나라에서 볼 수 없는 영상입니다.'),
     ('unavailable','볼 수 없거나 삭제된 영상입니다.'),('unsupported url','영상 하나의 링크를 넣어 주세요.'),
     ('403','사이트가 요청을 거절했습니다. [도구 업데이트]를 누른 뒤 다시 해 보세요.'),
     ('resolve','인터넷 연결을 확인하세요.'),('timed out','인터넷 연결을 확인하세요.'))
def explain(lines):
    error=next((x for x in reversed(lines) if x.startswith('ERROR')),lines[-1] if lines else '알 수 없는 오류')
    low=error.lower();hint=next((t for k,t in WHY if k in low),'영상을 읽지 못했습니다. [도구 업데이트]를 누른 뒤 다시 해 보세요.')
    return hint+'\n'+error[:300]

def base():
    p=program()
    if not p:raise ValueError('내려받기 도구가 설치되지 않았습니다.')
    args=[p,'--ignore-config','--no-plugin-dirs','--no-playlist','--encoding','utf-8','--no-colors','--socket-timeout','30','--retries','5']
    return args+(['--js-runtimes','deno:'+str(deno())] if deno() else [])

def usable(f):
    return bool(re.fullmatch(r'[\w.\-]+',str(f.get('format_id','')))) and not f.get('has_drm') and f.get('protocol')!='mhtml'

def standing(f):
    """Damaged, watermarked or artificially enlarged versions come last."""
    note=(f.get('format_note') or '').lower()
    return -any(k in note for k in ('missing pot','damaged','upscaled','watermarked')),f.get('preference') or 0

def videos(info):return [f for f in info.get('formats') or [] if usable(f) and f.get('vcodec')!='none' and f.get('video_ext')!='none']

def pick_video(info,quality):
    h264=lambda f:quality==EASY and str(f.get('vcodec')).startswith(('avc','h264'))
    return max(videos(info),key=lambda f:(standing(f),h264(f),(f.get('width') or 0)*(f.get('height') or 0),f.get('fps') or 0,f.get('source_preference') or 0,f.get('tbr') or 0),default=None)

def audio_tracks(info):
    """One entry per language that was uploaded with the video, original first. Empty when the sound is inside the video only."""
    rows={}
    for f in info.get('formats') or []:
        if usable(f) and f.get('vcodec')=='none' and f.get('acodec')!='none':rows.setdefault(f.get('language') or '',[]).append(f)
    out=[]
    for lang,fs in rows.items():
        # DRC versions have flattened loudness, so the normal one wins. AAC fits into every MP4.
        f=max(fs,key=lambda f:(standing(f),'drc' not in (f.get('format_note') or '').lower().split(', '),str(f.get('acodec')).startswith('mp4a'),f.get('source_preference') or 0,f.get('abr') or f.get('tbr') or 0))
        notes=' '.join(x.get('format_note') or '' for x in fs).lower();code=lang.split('-')[0]
        name=LANGS.get(code,lang) if lang else '기본 음성'
        if lang.endswith('-desc'):name+=' 화면 해설'
        elif '-' in lang:name+=f' ({lang})'
        first=max(x.get('language_preference') or -1 for x in fs)
        out.append(dict(id=str(f['format_id']),lang=lang,name=name,original='original' in notes or first>=10,first=first))
    out.sort(key=lambda t:(-t['original'],-t['first'],t['name']))
    for t in out:
        if t['original'] and len(out)>1:t['name']+=' · 원본'
    return out

def probe(url,check=lambda:None):
    """Everything known about the video. Nothing is saved yet."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        lines=[];code=call(base()+['--write-info-json','--skip-download','--no-clean-info-json','--flat-playlist','-I','1','-o',Path(td)/'v','--',url],lines.append,check)
        file=next(Path(td).glob('*.info.json'),None)
        if code or not file:raise ValueError(explain(lines))
        info=json.loads(file.read_text('utf-8'))
    if info.get('_type') in ('playlist','multi_video'):raise ValueError('재생목록이나 채널이 아니라 영상 하나의 링크를 넣어 주세요.')
    if info.get('is_live'):raise ValueError('방송 중인 영상은 끝난 뒤에 저장할 수 있습니다.')
    if not videos(info):raise ValueError('영상이 없는 게시물입니다. 사진 게시물은 저장할 수 없습니다.')
    return info

def file_name(title):
    s=re.sub(r'[<>:"/\\|?*\x00-\x1f]+',' ',str(title or ''));s=' '.join(s.split())[:70].strip(' .')
    return '_'+s if re.fullmatch(r'(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?',s) else s or '영상'

def ffmpeg(args,check):
    lines=[]
    if call([FF,'-loglevel','error','-nostdin','-y',*args],lines.append,check):raise ValueError('파일을 만들지 못했습니다. '+' '.join(lines)[-250:])

def save(info,quality,chosen,folder,say=lambda s:None,progress=lambda p:None,check=lambda:None,music=None):
    """Download and write the files. MP3 files go to the music folder if one is given, else next to the video. chosen = ids of the audio tracks wanted as MP3, or None for all.
    Returns the MP4 and a list of (track name, MP3)."""
    video=pick_video(info,quality);tracks=audio_tracks(info);want=[t for t in tracks if chosen is None or t['id'] in chosen]
    sound=tracks[0] if tracks else None   # the MP4 always gets the original sound
    ids=list(dict.fromkeys([str(video['format_id'])]+([sound['id']] if sound else [])+[t['id'] for t in want]))
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);title=file_name(info.get('title'))
    with tempfile.TemporaryDirectory(prefix='.link-',dir=folder,ignore_cleanup_errors=True) as td:
        tmp=Path(td);(tmp/'info.json').write_text(json.dumps(info),'utf-8');lines=[];part=[-1];far=[0]
        def line(x):
            if x.startswith('BC '):
                try:done=float(x[3:].strip().rstrip('%'))
                except ValueError:return
                say(f"내려받는 중  {max(1,part[0]+1)}/{len(ids)}   {done:.0f}%");far[0]=max(far[0],85*(max(0,part[0])+done/100)/len(ids));progress(far[0])
            elif x.startswith('[download] Destination:'):part[0]=min(part[0]+1,len(ids)-1)
            else:lines.append(x)
        code=call(base()+['--load-info-json',tmp/'info.json','-f',','.join(ids),'--fixup','never','--no-mtime','--newline','--progress',
                          '--progress-template','download:BC %(progress._percent_str)s','-o',str(tmp/'part.%(format_id)s.%(ext)s')],line,check)
        got={i:next(tmp.glob(f'part.{i}.*'),None) for i in ids}
        if code or None in got.values():raise ValueError(explain(lines))
        clip=got[str(video['format_id'])];ready=tmp/'ready';ready.mkdir();files=[];check()
        say('영상과 음성을 합치는 중');progress(87);mp4=ready/(title+'.mp4')
        args=['-i',clip]+(['-i',got[sound['id']]] if sound else [])+['-map','0:v:0','-map','1:a:0' if sound else '0:a:0?','-c:v','copy']
        # Copying keeps the quality. Sound that does not fit into an MP4 is converted.
        try:ffmpeg(args+['-c:a','copy','-movflags','+faststart',mp4],check)
        except ValueError:ffmpeg(args+['-c:a','aac','-b:a','256k','-movflags','+faststart',mp4],check)
        rows=[(t['name'],got[t['id']]) for t in want] if tracks else [('기본 음성',clip)] if chosen is None or chosen else []
        for n,(name,src) in enumerate(rows,1):
            say(f'mp3 만드는 중  {n}/{len(rows)}   {name}');progress(88+11*n/len(rows))
            mp3=ready/(f"{title} - {n:02} {file_name(name.replace(' · ',' '))}.mp3")
            try:ffmpeg(['-i',src,'-map','0:a:0','-c:a','libmp3lame','-b:a','256k',mp3],check)
            except ValueError:
                if tracks:raise
                continue   # a silent video has no sound to save
            files.append((name,mp3.name))
        # Everything is complete, so give it its final place. An earlier save is never replaced.
        check();dest=folder/title;k=2
        while dest.exists():dest=folder/f'{title} ({k})';k+=1
        move(ready,dest,check)
    done=[]
    for name,f in files:
        p=dest/f
        if music:
            q=Path(music);q.mkdir(parents=True,exist_ok=True);to=q/f;k=2
            while to.exists():to=q/f'{Path(f).stem} ({k}).mp3';k+=1
            try:shutil.move(p,to);p=to
            except OSError:pass   # it stays next to the video
        done.append((name,p))
    progress(100);return dest/(title+'.mp4'),done
