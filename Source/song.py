import vocal,sounds,shared,segments,overlay
from pathlib import Path
import math,os,re,subprocess as sp,time,tempfile,threading,random
EXE=shared.find('bin/llama-b13604-vulkan/llama-completion.exe')   # 프로그램 폴더를 먼저 찾습니다 (shared.py)
MODELS={'4B':2497280256,'8B':5027783488,'14B':9001752960}
LANG={'한국어':'Korean','영어':'English','일본어':'Japanese','스페인어':'Spanish','중국어':'Mandarin Chinese'}
VOICE={'남성':'male lead','여성':'female lead','혼성':'male and female duet'}
STYLE={'강렬한 보컬':'powerful belting','저음 랩':'deep rap','랩':'rhythmic rap','팝':'melodic pop','록':'gritty rock','감성':'intimate emotional singing','부드러운 보컬':'soft airy singing'}
START=['처음부터','3초 후','5초 후','8초 후']
DEVICE=['자동 (Vulkan)','CPU 전용']
FIELDS=dict(model=list(MODELS),device=DEVICE,language=list(LANG),voice=list(VOICE),sing=list(STYLE),start=START,source=['영상 기반','직접 주제'],method=['Qwen 작사','직접 입력'])
FIELDS['arrangement']=['새 노래','기존 반주 + 새 보컬','기존 반주 + 보컬 파일']
# Sound that takes the lead in background music: a voice, an animal, a sound that does not exist, or none. See sounds.py.
FIELDS['chop']=sounds.ALL
FIELDS['melody']=['짧게 반복','멜로디로 이어지게']   # how an ElevenLabs song without lyrics moves
FIELDS['first']=['로컬로 먼저 듣기','바로 ElevenLabs']   # order of work for a new song: listen to a free local one, or pay at once
FIELDS['hand']=['들어 본 노래까지','가사와 스타일만']   # what ElevenLabs gets of a local song
FIELDS['kind']=['보컬 있는 노래','배경음악만']   # sung lyrics, or background music. The background may hold a wordless voice (chop). Lyrics are kept, but not used there
# Mood of background music, added to the description of the genre.
MOODS={'장르에 맞춤':'','강렬하게':'intense, aggressive, high energy','어둡게':'dark, tense, brooding','신나게':'uplifting, energetic, feel-good','차분하게':'calm, relaxed, gentle','몽환적으로':'dreamy, atmospheric, spacious reverb','웅장하게':'epic, cinematic, building to a huge climax'}
FIELDS['mood']=list(MOODS)
# 배경음악에서 목소리나 다른 소리가 나오기 시작하는 때. 그 전에는 반주만 나옵니다. 가사 있는 노래는 START를 씁니다
ENTER={'처음부터':0,'3초 후':3,'5초 후':5,'8초 후':8,'12초 후':12,'16초 후':16,'20초 후':20}
FIELDS['enter']=list(ENTER)
# 넣을 소리의 크기. AI가 반주와 소리를 한 번에 섞어 만들므로, 만들기 전에 말로 부탁합니다. 보통은 아무 말도 더하지 않습니다
SIZES={'작게':'lead sound very quiet, low in the mix behind the beat','보통':'','크게':'lead sound very loud, upfront in the mix'}
FIELDS['size']=list(SIZES)
HOOKS=sounds.VOICES
DEFAULT={k:v[0] for k,v in FIELDS.items()}
DEFAULT.update(enabled=False,lyrics='',topic='',backing='',stem='',leadvol='100',backvol='75',offset='0',origin='직접 입력',voice_id='',voice_name='',recipe='',ai_voice='',enter='5초 후',size='보통')   # enter: 처음부터 목소리가 나오면 부자연스러워서 반주로 시작합니다.
# recipe: what the new sound is mixed of. ai_voice: 저장한 로컬 AI 목소리의 번호(ai_voices.py)
def out_of(d,k):return d.get(k) if isinstance(d,dict) else None
def normalize_song(d):
    out=DEFAULT.copy()
    if isinstance(d,dict):
        # Songs without lyrics were background music before this setting existed.
        if 'kind' not in d:d=dict(d,kind=FIELDS['kind'][d.get('enabled') is not True])
        for k,vals in FIELDS.items():
            if d.get(k) in vals:out[k]=d[k]
        for k in ('lyrics','topic','backing','stem','leadvol','backvol','offset','origin','voice_id','voice_name','recipe','ai_voice'):
            if isinstance(d.get(k),str):out[k]=d[k]
        out['enabled']=d.get('enabled') is True
    out['parts']=segments.clean(out_of(d,'parts'));out['lays']=overlay.clean(out_of(d,'lays'))   # 구간별 박자와 소리, 얹을 소리
    return out
def background(s):return s.get('kind')==FIELDS['kind'][1]
def effective(s):
    """Settings as they are used. Background music takes no lyrics, no changed voice and no other backing music."""
    s=normalize_song(s);return dict(s,enabled=False,arrangement='새 노래',voice_id='',voice_name='') if background(s) else s
def mixed(o):
    """넣을 소리의 크기를 부탁하는 말의 목록. 소리가 없거나 보통이면 비어 있습니다."""
    text=SIZES[normalize_song(o.get('song'))['size']] if chop_voice(o) else '';return [text] if text else []
def bare(style):
    """Description of a genre without its voices."""
    return ', '.join(p.strip() for p in style.split(',') if p.strip() and not re.search(r'\b(vocals?|voice)\b',p))
def fit(style,who):
    """Description of a genre with the chosen voice. Its own voice would work against another kind of sound."""
    return re.sub(r'\b(female and male|female|male)\b',HOOKS[who][0],style) if who in sounds.PLAIN else bare(style)
def sound_name(o):
    """Name of the leading sound for messages."""
    who=chop_voice(o);return who+(' ('+(normalize_song(o.get('song'))['recipe'] or sounds.FIRST)+')' if who==sounds.NEW else '') if who else '없음'
def backdrop(o,style):
    """Description of background music: the genre, without its voices when none is wanted, and the mood."""
    mood=MOODS[normalize_song(o.get('song'))['mood']]
    who=chop_voice(o)
    return fit(style,who)+(', '+mood if mood else '')
def intro(s):
    return [0,3,5,8][START.index(s['start'])]
def model_path(name):
    if name not in MODELS:raise ValueError('잘못된 모델입니다.')
    return shared.find(f'models/Qwen3/Qwen3-{name}-Q4_K_M.gguf')
def available(name):
    p=model_path(name)
    return EXE.exists() and p.is_file() and p.stat().st_size==MODELS[name]
def chop_voice(o):
    """The leading sound: a name of sounds.py, or '' for a song without one."""
    s=effective(o.get('song'));genre=o.get('style','')
    if s['enabled'] or s['chop']=='반주만':return ''
    if s['chop']!='장르에 맞춤':return s['chop']
    return next((k for k in ('남녀','여성','남성') if k in genre),'') if genre in vocal.STYLES else ''
def chop_plan(o,style,who):
    """Song whose only words are short syllables. Without given lines ElevenLabs would write full lyrics."""
    name,lines=HOOKS[who]
    # The genre text may name another voice than the chosen one.
    style=re.sub(r'\b(female and male|female|male)\b',name,style)
    base=[p.strip() for p in style.split(',') if p.strip()]+[f"{o['bpm']} BPM, 4/4",'strong downbeat','seamless loopable ending']
    extra=o.get('extra','').strip()[:400]
    if extra:base.append(extra)
    voice=[f'{name} vocal chops','one short vocal sample sliced and repeated rhythmically','chopped vocal stabs locked to the beat','vocal hook starts immediately']
    loud=mixed(o)   # 소리 크기
    # 한 구간은 120초까지라서 긴 노래는 같은 구간을 여러 개로 나눕니다.
    lead=entrance(o,o['duration']);size=o['duration']*1000-lead;count=1 if size<=90000 else -(-size//60000);edges=[size*k//count for k in range(count+1)];pieces=list(zip(edges,edges[1:]))
    if lead:voice[-1]='vocal hook enters right after the instrumental intro'
    first=[dict(section_name='Intro',positive_local_styles=['instrumental intro','groove and bass set the mood'],negative_local_styles=['vocals','singing','voice'],duration_ms=lead,lines=[])] if lead else []   # 반주만 나오는 앞부분
    return dict(model_id='music_v1',composition_plan=dict(positive_global_styles=base,negative_global_styles=['full lyrics','verses','storytelling singing','rap'],
        sections=first+[dict(section_name='Hook',positive_local_styles=voice+loud,negative_local_styles=['long sung sentences'],duration_ms=b-a,lines=list(lines)) for a,b in pieces]),respect_sections_durations=True)
# Long wordless phrases. Each line answers the one before, so the tune keeps moving.
PHRASES=[['(ooooh, ah-ah-aaah)','(na na na, oh-oh-ooooh)','(ooh-ah, na na naaa)','(ah-ah-ah, heeey, oooooh)'],
 ['(oh-oh-oh, eh-eh, ooooh)','(la la la, ah-ah-aaah)','(oh-eh-oh, la la laaa)','(eh-oh, ooooh, ah-aaah)'],
 ['(hey-ya, na na, ooooh)','(oh-na-na, oh-na-naaa)','(hey-ya-ya, ah-ah-aaah)','(na-na-oh, heeey-yaaa)'],
 ['(mmm-ah, oooh-ooooh)','(ah-oh-ah, da da daaa)','(oooh-ah-ah, ooooh)','(da-da-oh, ah-ah-aaaah)']]
IDEAS=['glassy bell counter melody answering the lead','short filtered string swells between the phrases','octave-jumping synth doubling the lead in the last part','half-time switch right before the final drop',
 'pitch-gliding lead that bends into each long note','plucked arpeggio weaving around the lead','wide choir pad lifting the final drop','muted guitar licks filling the gaps']
KEYS=['A minor','C minor','D minor','E minor','F minor','F# minor','G minor','B minor']
def parts(duration,bpm):
    """Song sections as (name, milliseconds). Changes fall on a new bar and every part lasts at least three seconds.
    90초가 넘으면 고조 · 드롭 · 쉬어 가기를 되풀이합니다. ElevenLabs는 한 구간 120초, 한 곡 30구간까지 받습니다."""
    rows=[('Drop',1)] if duration<9 else [('Intro',.3),('Drop',.7)] if duration<16 else [('Intro',.2),('Drop',.4),('Final Drop',.4)] if duration<28 else [('Intro',.14),('Build',.14),('Drop',.3),('Break',.14),('Final Drop',.28)]
    if duration>90:
        cycle=[('Build',.6),('Drop',1.4),('Break',.6)];rows=[('Intro',.6)]+cycle*max(1,round(duration/75))+[('Final Drop',1.2)]
        total=sum(v for _,v in rows);rows=[(k,v/total) for k,v in rows]
    bar=240/bpm;edges=[0];done=0
    for k,(_,share) in enumerate(rows[:-1]):
        done+=share;at=round(duration*done/bar)*bar
        while at<edges[-1]+3:at+=bar
        edges.append(at)
    edges=[round(1000*x) for x in edges]+[round(duration*1000)]
    return [(name,b-a) for (name,_),a,b in zip(rows,edges,edges[1:])]
def entrance(o,length):
    """반주만 나오는 앞부분의 길이(ms). 마디에 맞추고, 곡의 40%를 넘지 않으며, 한 구간의 최소인 3초가 안 되면 0입니다."""
    secs=min(ENTER[normalize_song(o.get('song'))['enter']],length*.4) if chop_voice(o) else 0
    if secs<3:return 0
    bar=240/o['bpm'];return round(1000*bar*max(math.ceil(3/bar),round(secs/bar)))
def sections(o,length):
    """parts와 같지만, 소리가 늦게 나오면 맨 앞에 반주 구간 Lead를 둡니다."""
    lead=entrance(o,length)
    if not lead:return parts(length,o['bpm'])
    return [('Lead',lead)]+[('Build' if n=='Intro' else n,ms) for n,ms in parts(length-lead/1000,o['bpm'])]
QUIET_INTRO='[Intro - instrumental]'   # 로컬 AI에 반주만 나오는 구간을 알리는 이름
def syllables(who,short):return HOOKS[who][1] if short or who=='비트박스' else random.choice(PHRASES)   # a beatbox has no long melody
def stages(o,who):
    """Song parts for the local AI that name an animal or a new sound. Syllables would be sung by a person."""
    what='strange creature sound' if who==sounds.NEW else sounds.DESCRIBED[who]   # the description tells the rest
    names={'Intro':'Intro','Build':'Build','Drop':'Drop','Break':'Break','Final Drop':'Drop'}
    return '\n\n'.join(QUIET_INTRO if p=='Lead' else f'[{names[p]} - {what}]' for p,_ in sections(o,max(10,o['duration'])))
def humming(o,who):
    """Lines without words for the local AI: short repeated syllables, or long phrases that go on."""
    lines=syllables(who,normalize_song(o['song'])['melody']==FIELDS['melody'][0])
    names={'Intro':'Intro','Build':'Verse','Drop':'Chorus','Break':'Bridge','Final Drop':'Chorus'};text=[];used=0
    for part,size in sections(o,max(10,o['duration'])):
        if part=='Lead':text.append(QUIET_INTRO);continue
        count=max(1,min(4,round(size/1000/(480/o['bpm']))));text.append('\n'.join([f'[{names[part]}]']+[lines[(used+k)%4] for k in range(count)]));used+=count
    return '\n\n'.join(text)
def melody_plan(o,style,who):
    """Song with a long tune and sections that rise and fall. A few choices are random, so every song is new."""
    s=normalize_song(o.get('song'));name=HOOKS[who][0] if who in HOOKS else '';other=who and not name   # other: an animal or a new sound
    # The first three voices have their own short plan, see chop_plan.
    short=who and who not in sounds.PLAIN and (s['melody']==FIELDS['melody'][0] or who=='비트박스')
    # Words that ask for a short repeated voice would work against a long melody.
    style=re.sub(r'\b(finely chopped|fast repeated|chopped|repeated|repeating one syllable)\b ?','',style)
    base=[p.strip() for p in fit(style,who).split(',') if p.strip()]
    # A song that follows an uploaded one takes its key and ideas from there.
    base+=[f"{o['bpm']} BPM, 4/4"]+([] if o.get('guide') else [random.choice(KEYS),random.choice(IDEAS)])+['polished modern production']
    base+=[p.strip()[:100] for p in re.split(r'[,.\n]',o.get('extra','')[:400]) if p.strip()][:24]   # a part of a song takes up to 50 styles
    lead=f'{name} wordless vocal lead' if who else 'expressive synth lead melody'
    tune=[lead,'long flowing 8-bar melody','phrases that rise and fall and answer each other','memorable topline, never the same bar twice']
    if short and name:tune=[f'{name} vocals','short vocal hook repeated on the beat','catchy rhythmic pattern with small changes']
    if other:tune=sounds.lead(who,s['recipe'],short)
    tune=tune+mixed(o)   # 소리 크기
    moves={'Intro':['melody introduced softly over a light beat','atmospheric, building anticipation'],'Build':['rising energy, snare build, melody climbing higher'],
        'Drop':['full beat and deep bass','melody opens up with wide leaps'],'Break':['beat drops away, intimate emotional melody','spacious reverb'],
        'Final Drop':['biggest energy of the song','melody varied and higher than before, with harmony','ending that loops back to the start']}
    lines=syllables(who,short) if name else [];chunks=[];used=0;used_base=False
    for part,size in sections(o,o['duration']):
        if part=='Lead':   # 반주만 나오는 앞부분
            chunks.append(dict(text='[Intro]\n{instrumental}',duration_ms=size,positive_styles=[p for p in base if not re.search(r'\b(vocals?|voice)\b',p)]+['instrumental intro','groove and bass set the mood','anticipation before the lead enters'],
                negative_styles=['vocals','singing','voice','spoken words']+(['animal sounds','creature sounds'] if other else [])));continue
        # About one phrase for two bars.
        count=max(1,min(6,round(size/1000/(480/o['bpm']))));text=[f'[{part}]']+([lines[(used+k)%4] for k in range(count)] if name else ['{instrumental}']);used+=count
        chunks.append(dict(text='\n'.join(text),duration_ms=size,positive_styles=(base if not used_base else base[:3])+tune+moves[part],
            negative_styles=['monotonous one-note loop','static arrangement','full lyrics','rap']+([] if name else ['human singing'] if other else ['vocals'])));used_base=True
    return dict(model_id='music_v2_5',composition_plan=dict(chunks=chunks))
def payload(o,style,prompt):
    s=effective(o.get('song'));who=chop_voice(o)
    # An uploaded example, an animal and a new sound need a plan with parts.
    if not s['enabled'] and (o.get('guide') or who and who not in sounds.PLAIN or s['melody']!=FIELDS['melody'][0]):return melody_plan(o,style,who)
    if who:return chop_plan(o,style,who)
    if not s['enabled']:return dict(prompt=prompt,music_length_ms=o['duration']*1000,force_instrumental=True)
    lines=[l.strip() for l in s['lyrics'].splitlines() if l.strip()]
    if not lines:raise ValueError('노래 만들기 창에서 먼저 가사를 창작하거나 입력하세요.')
    if len(lines)>30 or max(map(len,lines))>200:raise ValueError('가사는 최대 30줄, 한 줄당 200자까지 입력하세요.')
    delay=intro(s);seconds=o['duration']-delay
    if seconds<3:raise ValueError('인트로 뒤 노래 구간이 3초 이상 남도록 시작 시간을 조정하세요.')
    return lyric_plan(o,s,style,lines,delay)

def lyric_plan(o,s,style,lines,delay):
    """Song with verses and a chorus that comes back. One long section with few lines ended early and began again in the middle."""
    seconds=o['duration']-delay
    order=['Chorus'] if seconds<16 else ['Verse 1','Chorus'] if seconds<30 else ['Verse 1','Chorus','Verse 2','Final Chorus'] if seconds<50 else ['Verse 1','Chorus','Break','Verse 2','Final Chorus']
    if seconds>90:
        # 긴 노래는 절과 후렴을 되풀이합니다. 한 구간은 25초 안팎이고 맨 끝은 항상 마지막 후렴입니다.
        order=[('Verse 1','Chorus','Break','Verse 2','Chorus','Break')[n%6] for n in range(min(28,round(seconds/25))-1)]
        while order[-1]!='Break' and not order[-1].startswith('Verse'):order.pop()   # 후렴 바로 뒤에 마지막 후렴이 오지 않게
        order.append('Final Chorus')
    share={'Break':.6,'Final Chorus':1.2};total=sum(share.get(n,1) for n in order);bar=240/o['bpm'];edges=[0.];done=0
    for name in order[:-1]:done+=share.get(name,1);edges.append(max(edges[-1]+3,round(seconds*done/total/bar)*bar))
    edges.append(seconds);edges=[round(1000*(e+delay)) for e in edges]
    # Every line is given once in order, only the chorus is sung again at the end.
    names=[n for n in ('Verse 1','Chorus','Verse 2') if n in order];parts=dict(zip(names,(list(q) for q in split_lines(lines,len(names)))))
    parts['Final Chorus']=parts['Chorus'] or lines
    voice=[VOICE[s['voice']]+' vocals',STYLE[s['sing']],LANG[s['language']]+' vocals']
    base=[p.strip() for p in style.split(',') if p.strip()]+[f"{o['bpm']} BPM, 4/4",'strong downbeat','polished modern production']
    base+=[p.strip()[:100] for p in re.split(r'[,.\n]',o.get('extra','')[:400]) if p.strip()][:24]
    moves={'Intro':['instrumental intro','anticipation'],'Verse 1':['vocals start immediately','steady groove'],'Chorus':['full energy','catchy hook'],'Break':['instrumental break','the beat keeps going'],'Verse 2':['new variation of the groove','rising energy'],'Final Chorus':['biggest energy of the song','ending exactly on the last beat']}
    rows=([('Intro',0,1000*delay)] if delay else [])+list(zip(order,edges,edges[1:]));chunks=[]
    for n,(name,a,b) in enumerate(rows):
        words=parts.get(name,[]);sung=bool(words)
        chunks.append(dict(text='\n'.join([f'[{name}]']+(words or ['{instrumental}'])),duration_ms=b-a,positive_styles=(base if not n else base[:3])+(voice if sung else [])+moves[name],
            negative_styles=([] if n==len(rows)-1 else ['ending','fade out','silence','song starting over'])+([] if sung else ['vocals'])))
    return dict(model_id='music_v2_5',composition_plan=dict(chunks=chunks))

def guided(plan,song_id,seconds):
    """Let every part follow the same place of an uploaded song. One reference may last 30 seconds."""
    at=0
    for c in plan['composition_plan']['chunks']:
        a,b=at,min(at+c['duration_ms'],at+30000,int(seconds*1000));at+=c['duration_ms']
        if b-a>=50:c.update(conditioning_ref=dict(song_id=song_id,range=dict(start_ms=a,end_ms=b)),condition_strength='high')
    return plan

def split_lines(lines,count):
    """Lines in count groups as even as possible, the first groups get more."""
    out=[];k=0
    for n in range(count):size=-(-(len(lines)-k)//(count-n));out.append(lines[k:k+size]);k+=size
    return out

def lyric_prompt(song,summary,style,bpm,duration):
    length=duration-intro(song)
    if length<3:raise ValueError('보컬 구간이 너무 짧습니다.')
    theme=song['topic'].strip()[:350]
    if song['source']=='직접 주제' and not theme:raise ValueError('주제를 입력하세요.')
    lines=max(1,min(26,round(length/3.7)))
    context=f"{summary}. Theme: {theme}" if song['source']=='영상 기반' else theme
    context=context.replace('<|','').replace('|>','')
    return ('<|im_start|>system\nYou write original catchy short song lyrics. Only output singable lines, no quotes, labels, numbering, translations, explanations or stage directions.<|im_end|>\n'
        f"<|im_start|>user\nWrite exactly {lines} short lines in {LANG[song['language']]} only. Use concrete images and a memorable hook. About {length} seconds, {style} at {bpm} BPM. {VOICE[song['voice']]}, {STYLE[song['sing']]}. Inspiration: {context}. /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")

def generate(name,prompt,device,work,stop,status=lambda s:None,seed=None,temp='0.75'):
    if not available(name):raise ValueError(f'Qwen3 {name} 파일 또는 실행기가 없습니다.')
    work=Path(work);work.mkdir(parents=True,exist_ok=True)
    begin=time.perf_counter()
    env=dict(os.environ,LLAMA_CACHE=str(EXE.parents[2]/'cache/llama'),TEMP=str(work),TMP=str(work),TMPDIR=str(work))
    with tempfile.TemporaryDirectory(dir=work) as td:
        f=Path(td)/'lyrics.txt';f.write_text(prompt,encoding='utf8')
        args=[str(EXE),'-m',str(model_path(name)),'-f',str(f),'-no-cnv','--no-display-prompt','--simple-io','--offline','--no-escape','--perf','-lv','4','-c','2048','-n','640','--no-warmup','--temp',temp,'--top-p','0.85','--seed',str(seed if seed is not None else random.randrange(1,100000000))]
        args+=['-ngl','0','--device','none'] if device==DEVICE[1] else ['-ngl','auto','--fit','on']
        proc=sp.Popen(args,cwd=td,env=env,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.PIPE,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
        output=[]
        drain=threading.Thread(target=lambda:output.append(proc.stdout.read()),daemon=True);drain.start()
        logs=[];gpu=['','']
        def consume():
            for line in proc.stderr:
                s=line.decode('utf8','replace');logs.append(s)
                m=re.search(r'using device Vulkan\d+ \(([^)]+)',s)
                if m:gpu[0]=m[1]
                m=re.search(r'offloaded (\d+)/(\d+) layers to GPU',s)
                if m:
                    a,b=map(int,m.groups())
                    gpu[1]=(f"{'GPU' if a==b else 'GPU+CPU'} {a}/{b}층" if a else 'CPU')
                    status(gpu[1]+' '+gpu[0])
        reader=threading.Thread(target=consume,daemon=True);reader.start()
        while proc.poll() is None:
            if stop.wait(.1) or time.perf_counter()-begin>420:
                proc.kill();proc.wait();reader.join()
                raise ValueError('중지했습니다.' if stop.is_set() else '생성 시간이 초과됐습니다.')
        reader.join();drain.join()
        elapsed=time.perf_counter()-begin
        text=output[0].decode('utf8','replace').replace('\r','').replace('[end of text]','').split('<|im_end|>')[0].strip()
        if proc.returncode or not text:raise ValueError(f'{name} 실행 실패 ({proc.returncode}). 다른 모델이나 CPU 전용으로 시도하세요.')
        log=''.join(logs)
        speeds=re.findall(r'(?<!prompt )eval time\s*=.*?([\d.]+) tokens per second',log)
        speed=float(speeds[-1]) if speeds else None
        hw=gpu[1] or ('CPU' if device==DEVICE[1] or not gpu[0] else 'GPU 사용 미확인')
        return dict(model=name,seconds=round(elapsed,2),speed=speed,device=hw,gpu=gpu[0],text=text)
