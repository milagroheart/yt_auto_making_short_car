"""Songs with a sung voice, made on this PC by ACE-Step 1.5 (MIT licence) through acestep.cpp. Free and offline after the download.

Each song is kept as three files in Exports/music: name_LocalAI.mp3, .lyrics.txt and .song.json (the settings it was made with).
"""
import glob,hashlib,json,os,random,re,shutil,subprocess as sp,tempfile,threading,time,urllib.request
from pathlib import Path
import quality,shared
from music import PRESETS,HIDE,SHORTEST,LONGEST,FF,RATE,decode,writeaudio
from tracks import seconds
import numpy as np
import ai_voices,sounds,segments,overlay
from song import FIELDS,VOICE,STYLE,LANG,HOOKS,stages,background,backdrop,chop_voice,effective,entrance,humming,intro,lyric_plan,normalize_song,mixed,syllables,bare,MOODS,SIZES

HOME=shared.place('bin/acestep',quality.WORK/'acestep','ace-lm*')   # program and models, usable by other projects too
MARK='_LocalAI'
CODES={'한국어':'ko','영어':'en','일본어':'ja','스페인어':'es','중국어':'zh'}
# The programs compare the whole file name, so .gguf belongs to it.
LM='acestep-5Hz-lm-4B-Q8_0.gguf';DIT='acestep-v15-turbo-Q8_0.gguf'
# File inside HOME: (address, bytes, SHA-256).
# The programs come from the address in the README of acestep.cpp, the models from the pages of its author.
# The author replaces the programs in place. Then the check below fails and the sizes and hashes here have to be renewed.
SITE='https://www.serveurperso.com/temp/acestep.cpp-win64/build/Release/'
HUB='https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF/resolve/666ac70204440867d8c01ba4b119cc79c95b370a/'
FILES={
 'ace-lm.exe':(SITE+'ace-lm.exe',422912,'52b5e0d5ca85226b580e8dba5bdb1cafa4a36ed3f31b6d34f9fa5399cfcfcf99'),
 'ace-synth.exe':(SITE+'ace-synth.exe',646144,'c61a08e7ca9208ddca362df5ce6fb669f8a5bde6121c5bb50de3158227f5dbd6'),
 'ggml-base.dll':(SITE+'ggml-base.dll',732160,'5e9307e72737e28961ee658c35a3d37e45d181da26f605495dece05b5db9d3d7'),
 'ggml-cpu-alderlake.dll':(SITE+'ggml-cpu-alderlake.dll',1015296,'0c05e8d0d7224f7eb23c9491dd26a507a1545beabeb59f4182e57c2bcf9f95aa'),
 'ggml-cpu-cannonlake.dll':(SITE+'ggml-cpu-cannonlake.dll',1058304,'7c0aa120de81df3a8e55ce0f01bc2d711e30f4c8318154ea7944b182a6293a27'),
 'ggml-cpu-cascadelake.dll':(SITE+'ggml-cpu-cascadelake.dll',1072128,'efdfdc581d7fadc748637822252d003475db7e36bfdbc8e9a1b923b2b353c5e2'),
 'ggml-cpu-haswell.dll':(SITE+'ggml-cpu-haswell.dll',1016832,'ffbe622b33e2a84721e204df43bffd45a1830426911ea9f2d11f5bcd78df188e'),
 'ggml-cpu-icelake.dll':(SITE+'ggml-cpu-icelake.dll',1072128,'20d83d152b70d684eb9942a9e450b66d7e5b261d88ff6189b7315e2ce307f501'),
 'ggml-cpu-sandybridge.dll':(SITE+'ggml-cpu-sandybridge.dll',1054208,'e45668747ba9f6c8388adb8178f4223088d1df675aabbe11dd49c73d7a60f556'),
 'ggml-cpu-skylakex.dll':(SITE+'ggml-cpu-skylakex.dll',1058304,'811ae36f619b0fd40bf1d8ccc315efa3a0042643b2f9c8d5298abc0357845caf'),
 'ggml-cpu-sse42.dll':(SITE+'ggml-cpu-sse42.dll',891904,'beafc6a8aae9e5120d755d17259a4245fde16a457d9d9a0d876d5a21f488db6b'),
 'ggml-cpu-x64.dll':(SITE+'ggml-cpu-x64.dll',896512,'bb5d88f8af148cd63771c9fd9511e3aa4048d9f93222ff2427f21a19b84f50d6'),
 'ggml-vulkan.dll':(SITE+'ggml-vulkan.dll',43788288,'2dfb3ee836f8d779a126815226da489f4eb4fe534acff00e3cb46b225705fa06'),
 'ggml.dll':(SITE+'ggml.dll',61440,'53270835b2c3fded44a3ee468953fce77e9abcecbeacdb29b44210fafd71178c'),
 'models/Qwen3-Embedding-0.6B-Q8_0.gguf':(HUB+'Qwen3-Embedding-0.6B-Q8_0.gguf',784144960,'972f23255e46adfe744a0eb9a0039f3c63988f65753b0968d776e8b27168c321'),
 'models/vae-BF16.gguf':(HUB+'vae-BF16.gguf',337420928,'0599862ac5d15cd308e1d2e368373aea6c02e25ebd1737ad4a4562a0901b0ef8'),
 'models/acestep-v15-turbo-Q8_0.gguf':(HUB+'acestep-v15-turbo-Q8_0.gguf',2549528000,'288f708a61cfc241013a98a62f98ba331f83fe34d0d3559acdd9b0f6a2f7cd6b'),
 'models/acestep-5Hz-lm-4B-Q8_0.gguf':(HUB+'acestep-5Hz-lm-4B-Q8_0.gguf',4457323648,'972f91147a167f0c041f1b158d67985a82c0f6a852e68cdf70e46030cf08b1bc'),
}

def tool(name):return next((p for p in (HOME/(name+'.exe'),HOME/name) if p.is_file()),HOME/(name+'.exe'))
def missing():return [n for n,(_,size,_h) in FILES.items() if not (HOME/n).is_file() or (HOME/n).stat().st_size!=size]
def installed():return bool(FILES) and not missing()
def need():
    """Bytes that still have to be downloaded."""
    return sum(FILES[n][1] for n in missing())

def digest(path,check):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        while data:=f.read(1<<22):check();h.update(data)
    return h.hexdigest()

def download(url,size,want,dest,say,check):
    """Download one large file. A stopped download goes on where it ended."""
    dest.parent.mkdir(parents=True,exist_ok=True);part=dest.with_name(dest.name+'.part');why=''
    def tell():say(f'{dest.name} 내려받는 중  {(part.stat().st_size if part.exists() else 0)/1e9:.2f} / {size/1e9:.2f}GB')
    curl=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'/'curl.exe'
    for turn in range(4):
        check()
        if part.exists() and part.stat().st_size>size:quality.discard(part)
        if not part.exists() or part.stat().st_size<size:
            try:
                # The curl of Windows first: it finds missing root certificates by itself.
                if curl.is_file() and turn%2==0:
                    p=sp.Popen([str(curl),'-fsSL','--connect-timeout','30','--speed-limit','1000','--speed-time','60','-C','-','-o',str(part),url],stdout=sp.DEVNULL,stderr=sp.DEVNULL,stdin=sp.DEVNULL,creationflags=HIDE)
                    try:
                        while p.poll() is None:check();tell();time.sleep(.3)
                    finally:
                        if p.poll() is None:p.kill();p.wait()
                    if p.returncode:raise OSError(f'curl {p.returncode}')
                else:
                    have=part.stat().st_size if part.exists() else 0
                    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0',**({'Range':f'bytes={have}-'} if have else {})})
                    with urllib.request.urlopen(req,timeout=60) as r,open(part,'ab' if r.status==206 else 'wb') as f:
                        while data:=r.read(1<<20):check();f.write(data);tell()
            except InterruptedError:raise   # a kind of OSError, so it goes first
            except OSError as ex:why=quality.reason(ex);continue
        if part.stat().st_size<size:why='연결이 중간에 끊겼습니다.';continue   # the next turn goes on from here
        say(dest.name+' 확인 중')
        if part.stat().st_size==size and digest(part,check)==want:quality.move(part,dest,check);return
        why='받은 파일이 예상한 파일과 다릅니다.';quality.discard(part)
    raise ValueError(f'{dest.name} 파일을 내려받지 못했습니다. 다시 누르면 이어서 받습니다.\n원인: {why}')

def install(say=lambda s:None,check=lambda:None):
    HOME.mkdir(parents=True,exist_ok=True);size=need()
    if shutil.disk_usage(HOME).free<size+1e9:raise ValueError(f'디스크 공간이 부족합니다. {size/1e9+1:.0f}GB 이상 비워 주세요.')
    for n in missing():download(*FILES[n],HOME/n,say,check)
    # The programs need this library of Microsoft. BeatCut already has a copy for the upscaler.
    lib=quality.HOME/'vcomp140.dll'
    if lib.is_file() and not (HOME/lib.name).exists():shutil.copyfile(lib,HOME/lib.name)

# ---- what the song should be
def own_set(d):
    """노래 만들기 창에서 정한 장르, BPM, 길이를 검사합니다. 하나라도 잘못되면 빈 값이고, 그때는 메인 화면의 값을 씁니다."""
    try:d=dict(style=d['style'],bpm=int(d['bpm']),duration=int(d['duration']))
    except (KeyError,TypeError,ValueError):return {}
    return d if d['style'] in PRESETS and 70<=d['bpm']<=200 and SHORTEST<=d['duration']<=LONGEST else {}
def request(o):
    """Settings for ACE-Step. The parts of the song are the same as in the ElevenLabs plan, so both versions line up."""
    s=effective(o['song'])
    base=dict(bpm=int(o['bpm']),duration=max(10,int(o['duration'])),timesignature='4',use_cot_caption=False,lm_model=LM,synth_model=DIT,output_format='mp3',mp3_bitrate=192)
    if background(s) and o.get('stages'):
        # 구간마다 다른 소리, 또는 여러 소리를 동시에 (segments.py). 장르가 정한 목소리는 고른 소리와 부딪히므로 뺍니다
        steps=o['stages'];short=s['melody']==FIELDS['melody'][0];size=SIZES[s['size']] if any(names for _,names,_,_ in steps) else ''
        caption=[segments.caption(steps,s['recipe'],short),bare(PRESETS[o['style']][-1]),MOODS[s['mood']],size,o.get('extra','').strip()[:400],'full arrangement with steady drums and deep bass','polished modern mix']
        return dict(base,caption=', '.join(c for c in caption if c),lyrics=segments.lyrics(steps,s['recipe'],o['bpm'],lambda who:syllables(who,short)),vocal_language='unknown')
    if background(s):
        # A wordless voice is part of the music. Without one, exactly [Instrumental] stands for music without a singer.
        who=chop_voice(dict(o,song=s))
        voice=f"wordless {HOOKS[who][0] if who in HOOKS else ''} vocals used like an instrument, "+('short chopped vocal hook repeated on the beat' if s['melody']==FIELDS['melody'][0] or who=='비트박스' else 'long flowing ooh and aah vocal melody') if who else 'instrumental background music'
        words=(humming if who in HOOKS else stages)(dict(o,song=s),who) if who else '[Instrumental]'
        # Animals and sounds that do not exist are described as an instrument, nobody sings them.
        if who and who not in HOOKS:voice=', '.join(sounds.lead(who,s['recipe'],s['melody']==FIELDS['melody'][0]))+', no human singing'
        voice=', '.join([voice]+mixed(dict(o,song=s)))   # 넣을 소리의 크기
        lead=entrance(dict(o,song=s),base['duration'])
        if lead:voice+=f", starts with an instrumental intro, the {'voice' if who in HOOKS else 'lead sound'} enters after about {lead/1000:.0f} seconds"
        # The user's own request (the English translation if there is one) stands before the general words.
        caption=[backdrop(dict(o,song=s),PRESETS[o['style']][-1]),voice,o.get('extra','').strip()[:400],'full arrangement with steady drums and deep bass','polished modern mix']
        return dict(base,caption=', '.join(c for c in caption if c),lyrics=words,vocal_language='unknown')
    lines=[l.strip() for l in s['lyrics'].splitlines() if l.strip()]
    if not lines:raise ValueError('부를 가사를 적어 주세요.')
    if len(lines)>30 or max(map(len,lines))>200:raise ValueError('가사는 최대 30줄, 한 줄당 200자까지 입력하세요.')
    if o['duration']-intro(s)<3:raise ValueError('인트로 뒤 노래 구간이 3초 이상 남도록 시작 시간을 조정하세요.')
    style=PRESETS[o['style']][-1];text=[];who=VOICE[s['voice']].replace(' lead','').replace(' duet','')
    # Some genres describe a chopped or another voice, which would work against the chosen singer.
    sound=re.sub(r'\b(finely chopped|fast repeated|chopped|repeated|repeating one syllable)\b ?','',style)
    sound=', '.join(p.strip() for p in sound.split(',') if not re.search(r'\b(vocals?|voice)\b',p))
    for chunk in lyric_plan(o,s,style,lines,intro(s))['composition_plan']['chunks']:
        name,_,words=chunk['text'].partition('\n')
        text.append('['+re.sub(r'^Final | \d$','',name.strip('[]'))+(' - instrumental]' if words=='{instrumental}' else f' - {who} vocal]\n'+words))
    # The singer comes first. A genre made of instruments alone gave a song without a voice.
    caption=[f"{LANG[s['language']]} vocal song with {VOICE[s['voice']]} vocals",STYLE[s['sing']]+' vocals','loud clear singing upfront in the mix',
        'vocals start '+('after a short intro' if intro(s) else 'immediately')+' and carry the whole song',o.get('extra','').strip()[:400],sound,'polished modern production']
    # use_cot_caption=False: otherwise the model rewrites the description and may leave the voice out.
    return dict(base,caption=', '.join(c for c in caption if c),lyrics='\n\n'.join(text),vocal_language=CODES[s['language']])

# ---- 비슷하게 다시 만들기
# 구상 프로그램(ace-lm)은 요청에 적은 시드를 쓰지 않고 늘 새로 뽑습니다. 그래서 시드가 같아도 멜로디가 달라지고, 고른 노래의 소리를 직접 넘겨야 비슷해집니다.
# 뒤로 갈수록 더 닮지만 바꾼 가사는 덜 또렷합니다(15초로 비교). 멜로디까지를 1.0으로 하면 가사가 아예 바뀌지 않아 절반만 따르게 합니다.
ALIKE=('분위기만','흐름까지','멜로디까지')
TASKS={ALIKE[1]:('cover',1.0),ALIKE[2]:('cover-nofsq',.5)}   # AI에 부탁하는 방식과 원곡을 따르는 정도. 분위기만은 새 노래처럼 구상부터 합니다
KEYS=('A','B♭','B','C','C♯','D','E♭','E','F','F♯','G','A♭')   # AI가 쓰는 조 이름, 라(A)부터 반음씩
SCALES={' major':(6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88),' minor':(6.33,2.68,3.52,5.38,2.6,3.53,2.54,4.75,3.98,2.69,3.34,3.17)}   # 장조와 단조에서 12개 음이 나오는 정도 (Krumhansl)
def key_of(x):
    """소리 x의 조. 조를 알려 주지 않으면 AI가 다른 높이로 불러서 멜로디가 달라집니다."""
    n=32768;x=x.mean(1);f=np.fft.rfftfreq(n,1/RATE);use=(f>55)&(f<2000);tone=np.round(12*np.log2(f[use]/440)).astype(int)%12
    power=sum((abs(np.fft.rfft(x[i:i+n]*np.hanning(n)))[use] for i in range(0,len(x)-n,n)),np.zeros(use.sum()))
    have=np.bincount(tone,power,12)
    return '' if have.std()==0 else max((np.corrcoef(have,np.roll(p,k))[0,1],KEYS[k]+name) for name,p in SCALES.items() for k in range(12))[1]
def alike(o,path,src):
    """고른 노래 path(설정 src)의 멜로디나 흐름을 따라갈 설정. 길이, BPM, 구간은 그 노래의 것이고 가사, 목소리, 장르는 o의 것입니다."""
    length=min(LONGEST,max(SHORTEST,round(seconds(path) or src['duration'])))
    return dict(o,bpm=src['bpm'],duration=length,song=dict(o['song'],parts=src['song']['parts'])),{k:src[k] for k in ('beats','length') if k in src}

# ---- making it
def call(args,folder,check,limit=30,note='song-last-error.txt'):
    """Run one program of acestep.cpp and return its messages. Raises ValueError with the last ones when it fails. limit = 기다리는 최대 시간(분). note = 실패 기록의 파일 이름(차 이름 찾기 carname.py도 이 함수를 씁니다)."""
    p=sp.Popen([str(a) for a in args],cwd=folder,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,creationflags=HIDE)
    log=[];reader=threading.Thread(target=lambda:log.extend(l.decode('utf8','replace') for l in p.stdout),daemon=True);reader.start()
    end=time.monotonic()+60*limit
    try:
        while p.poll() is None:
            check()
            if time.monotonic()>end:raise ValueError(f'{limit}분이 지나도 끝나지 않아 중지했습니다.')
            time.sleep(.1)
    finally:
        if p.poll() is None:p.kill();p.wait()
        reader.join(5)
    if p.returncode&0xffffffff==0xC0000135:raise ValueError('Microsoft Visual C++ 재배포 가능 패키지(x64)가 필요합니다. 설치한 뒤 다시 하세요.\nhttps://aka.ms/vs/17/release/vc_redist.x64.exe')
    if p.returncode:
        # All messages are kept for finding the cause, the window shows only the end.
        try:(quality.WORK/note).write_text(''.join(log),'utf8')
        except OSError:pass
        raise ValueError(f'{Path(args[0]).stem} 실행 실패 ({p.returncode})\n'+' '.join(''.join(log[-4:]).split())[-250:])
    return ''.join(log)

def make(o,folder,name,say=lambda s:None,check=lambda:None,near=None):
    """Make one song in folder. Returns its path. near = 비슷하게 만들 노래 (경로, 그 노래의 설정, ALIKE 중 하나)."""
    if not installed():raise ValueError('로컬 노래 AI를 먼저 설치하세요.')
    # 저장한 목소리를 골랐으면 그 소리 종류와 시드를 쓰고, 음색 참고 소리를 함께 넘깁니다 (ai_voices.py).
    voice=ai_voices.get(normalize_song(o['song'])['ai_voice']) if background(normalize_song(o['song'])) and not near else None   # 비슷하게 만들 때는 고른 노래의 음색이 먼저입니다
    same=bool(near) and near[2] in TASKS;kept={}   # same: 원곡의 길이와 흐름을 따라감
    if near and not Path(near[0]).is_file():raise ValueError('고른 노래의 파일을 찾을 수 없습니다.')
    if same:o,kept=alike(o,near[0],near[1])
    if voice:o=ai_voices.apply(o,voice)
    s=normalize_song(o['song']);rows=[] if same else segments.active(s,o['duration']);lays=overlay.active(s);work=o
    lost=overlay.missing(lays)
    if lost:raise ValueError('얹을 소리 파일을 찾을 수 없습니다 · '+lost)   # 오래 만든 뒤에 실패하지 않게 먼저 확인합니다
    if rows:
        # AI는 한 가지 BPM으로 만들고, 다 만든 뒤 구간의 BPM에 맞춥니다
        why=segments.problem(rows,o['duration'])
        if why:raise ValueError(why)
        work=dict(o,bpm=segments.source_bpm(rows),duration=segments.source_seconds(rows,o['duration']),stages=segments.stages(rows,o['duration'],chop_voice(o)) if background(s) else [])
    ask=request(work);ask['seed']=voice['seed'] if voice and voice['seed'] is not None else random.randrange(1,2**31)   # 시드를 남겨야 목소리를 저장할 때 함께 기억합니다
    if near and not same and isinstance(near[1].get('seed'),int):ask['seed']=near[1]['seed']
    if same:ask.update(zip(('task_type','audio_cover_strength'),TASKS[near[2]]))   # 고른 노래 위에 새 가사를 부르게 합니다
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);quality.WORK.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='work-',dir=quality.WORK,ignore_cleanup_errors=True) as td:
        if near:
            say('고른 노래를 읽는 중');whole=decode(near[0],o['duration'] if same else near[1]['duration']);ask['keyscale']=near[1].get('key') or key_of(whole)   # 노래를 만들 때 남긴 조가 있으면 그것을 씁니다
        f=Path(td)/'request.json';f.write_text(json.dumps(ask,ensure_ascii=False),'utf8');models=HOME/'models'
        # 90초가 넘는 노래는 오래 걸리고, 구상에 쓰는 기억 공간도 더 필요합니다 (1초에 5칸).
        limit=30 if ask['duration']<=90 else 120;room='4096' if ask['duration']<=300 else '8192'
        log=''
        if not same:say('1/2  멜로디와 노래 구상 중');log=call([tool('ace-lm'),'--models',models,'--request',f,'--max-seq',room],td,check,limit)
        say('고른 노래와 비슷하게 다시 만드는 중' if same else '2/2  반주와 보컬 만드는 중');synth=[tool('ace-synth'),'--models',models,'--request',f if same else Path(td)/'request0.json']
        if near:
            # 음색은 목소리가 두드러진 30초에서 배웁니다. 원곡의 흐름을 따라갈 때는 노래 전체도 넘깁니다. 한글 경로를 피하려고 임시 폴더에 둡니다
            writeaudio(Path(td)/'near.wav',ai_voices.loudest(whole));synth+=['--ref-audio',Path(td)/'near.wav']
            if same:writeaudio(Path(td)/'whole.wav',whole);synth+=['--src-audio',Path(td)/'whole.wav']
        # 구상이 정한 조를 남겨 둡니다. 나중에 비슷하게 다시 만들 때 씁니다
        try:key=ask.get('keyscale') or json.loads((Path(td)/'request0.json').read_text('utf8')).get('keyscale','')
        except (OSError,ValueError):key=''
        if voice:shutil.copyfile(ai_voices.wav(voice['id']),Path(td)/'voice.wav');synth+=['--ref-audio',Path(td)/'voice.wav']   # 한글 경로를 피하려고 복사합니다
        try:log+=call(synth,td,check,limit)
        except InterruptedError:raise
        # Usually the graphics memory was full: once more in smaller pieces.
        except ValueError:say('2/2  그래픽 메모리를 적게 쓰는 방식으로 다시 만드는 중');log+=call(synth+['--vae-chunk','256'],td,check,limit)
        made=next(Path(td).glob('request0*.mp3'),None)
        if not made or made.stat().st_size<10000:raise ValueError('노래 파일이 만들어지지 않았습니다.')
        # What the programs received and answered, for finding out why a song sounds wrong.
        try:(quality.WORK/'song-last-run.txt').write_text(json.dumps(ask,ensure_ascii=False,indent=1)+'\n\n'+log,'utf8')
        except OSError:pass
        dest=folder/(name+MARK+'.mp3');more=dict(kept,near=near[2]) if near else {}   # near: 목록에 비슷하게 만든 노래로 표시
        if rows and segments.tempo_changes(rows):
            say('구간의 박자에 맞추는 중');x,beats=segments.shape(decode(made,ask['duration']+5),rows,o['duration'],check)
            encode(x,dest,check);more.update(beats=beats,length=len(x)/RATE)   # beats, length: 영상 컷이 따라갈 박자 (music.known_beats)
        else:shutil.copyfile(made,dest)
    if rows:o=dict(o,bpm=round(60*segments.beat_line(rows,o['duration'])[1][-1]/o['duration']))   # 목록과 느리게 단추에는 평균 BPM을 씁니다
    if not background(s):dest.with_suffix('.lyrics.txt').write_text(s['lyrics'],'utf8')
    dest.with_suffix('.song.json').write_text(json.dumps(dict({k:o[k] for k in ('style','bpm','duration')},extra=o.get('extra',''),song=s,seed=ask['seed'],key=key,**more),ensure_ascii=False),'utf8')
    if not lays:return dest
    say('소리를 얹는 중');return laid(dest,json.loads(dest.with_suffix('.song.json').read_text('utf8')),lays,check)   # 얹기 전의 노래도 목록에 남습니다

def encode(x,dest,check=lambda:None):
    """소리를 mp3로 저장합니다. 다 만든 뒤 옮기므로 도중에 멈춰도 깨진 파일이 남지 않습니다."""
    with tempfile.TemporaryDirectory(prefix='work-',dir=quality.WORK,ignore_cleanup_errors=True) as td:
        wav,out=Path(td)/'song.wav',Path(td)/'song.mp3';writeaudio(wav,x)
        call([FF,'-hide_banner','-nostdin','-y','-i',wav,'-c:a','libmp3lame','-b:a','256k',out],td,check);shutil.copyfile(out,dest)

def laid(path,o,rows,check=lambda:None):
    """노래 위에 녹음된 소리를 얹은 새 파일을 만듭니다. 원래 노래는 그대로 둡니다. rows = overlay.py의 소리 목록."""
    path=Path(path);lost=overlay.missing(rows)
    if lost:raise ValueError('얹을 소리 파일을 찾을 수 없습니다 · '+lost)
    if not rows:raise ValueError('07에서 얹을 소리를 먼저 고르세요.')
    quality.WORK.mkdir(parents=True,exist_ok=True);x=overlay.mix(decode(path,LONGEST),rows,check)
    dest=path.with_name(re.sub(r'_Mix\d{6}$','',path.stem.replace(MARK,''))+time.strftime('_Mix%H%M%S')+MARK+'.mp3');encode(x,dest,check)
    dest.with_suffix('.song.json').write_text(json.dumps(dict(o,laid=len(rows)),ensure_ascii=False),'utf8')
    return dest

# ---- 느리게 (Slowed)
SLOW=('90%','85%','80%','75%','70%')   # 원래 빠르기에 대한 비율
def slow_bpm(o,percent):
    """늦춘 뒤의 BPM. percent = SLOW의 글자."""
    return round(int(o['bpm'])*int(percent.rstrip('%'))/100)

def slowed(path,o,percent,check=lambda:None):
    """노래를 테이프처럼 늦춰 음도 함께 낮춘 새 파일을 만듭니다. 원래 노래는 그대로 둡니다. 돌려주는 값은 새 파일의 경로."""
    path=Path(path);rate=int(percent.rstrip('%'))/100
    if o.get('slowed'):raise ValueError('이미 늦춘 노래입니다. 원래 노래를 골라 주세요.')
    low=round(min((r['bpm'] for r in segments.active(o['song'],o['duration'])),default=o['bpm'])*rate);bpm=slow_bpm(o,percent)   # 구간이 있으면 가장 느린 구간도 봅니다
    if o.get('beats') and low<50 or not o.get('beats') and bpm<70:raise ValueError(f'{percent}로 늦추면 {min(low,bpm)} BPM이 됩니다. 너무 느려서 쓸 수 없으니 덜 늦춰 주세요.')
    # 이름 끝을 MARK로 맞춰야 목록과 음원 보관함에 나옵니다. 가운데의 MARK는 빼야 원래 노래의 ElevenLabs 파일과 섞이지 않습니다.
    dest=path.with_name(path.stem.replace(MARK,'')+f"_Slowed{percent.rstrip('%')}"+MARK+'.mp3')
    with tempfile.TemporaryDirectory(prefix='work-',dir=quality.WORK,ignore_cleanup_errors=True) as td:
        out=Path(td)/'slowed.mp3'
        # 재생 속도(asetrate)만 낮추면 빠르기와 음이 같은 비율로 낮아집니다.
        call([FF,'-hide_banner','-nostdin','-y','-i',path,'-vn','-af',f'aresample={RATE},asetrate={round(RATE*rate)},aresample={RATE}','-c:a','libmp3lame','-b:a','256k',out],td,check)
        length=seconds(out)
        if not length:raise ValueError('늦춘 노래를 만들지 못했습니다.')
        shutil.copyfile(out,dest)
    more=dict(beats=[round(b/rate,4) for b in o['beats']],length=o['length']/rate) if o.get('beats') else {}   # 바뀌는 박자도 같이 늦춥니다
    dest.with_suffix('.song.json').write_text(json.dumps(dict(o,bpm=max(70,bpm),duration=min(LONGEST,round(length)),slowed=percent,key='',**more),ensure_ascii=False),'utf8')
    return dest

def takes(folder):
    """Songs made so far, newest first: (path, settings, ElevenLabs version or None). 로컬 노래를 지웠어도 ElevenLabs 노래가 있으면 남깁니다."""
    out=[]
    for f in Path(folder).glob('*'+MARK+'.song.json'):
        song=f.with_name(f.name[:-len('.song.json')]+'.mp3')
        try:
            o=json.loads(f.read_text('utf8'));o['song']=normalize_song({'enter':'처음부터',**o['song']});int(o['bpm']);int(o['duration'])   # 이 설정이 없던 때의 노래는 처음부터 소리가 나옵니다
            more=paid(song,o.pop('paid',()))   # 이름을 바꾼 ElevenLabs 노래 (tracks.keep_paid)
            if (song.is_file() or more) and o['style'] in PRESETS:out.append(((song if song.is_file() else f).stat().st_mtime,song,o,more))
        except (OSError,ValueError,KeyError,TypeError):continue
    return [r[1:] for r in sorted(out,key=lambda r:-r[0])]

def paid(song,names=()):
    """The newest ElevenLabs version of a local song. A changed voice is saved as _mix.wav."""
    found=[p for end in ('_ElevenLabs.mp3','_ElevenLabs_mix.wav') for p in song.parent.glob(glob.escape(song.stem)+'_*'+end)]+[p for p in (song.parent/n for n in names) if p.is_file()]
    return max(found,key=lambda p:p.stat().st_mtime,default=None)
