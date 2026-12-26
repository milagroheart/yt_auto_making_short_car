from pathlib import Path
import os,re,subprocess as sp,time,tempfile,threading,random
ROOT=Path('E:/SharedTools')
EXE=ROOT/'bin/llama-b13604-vulkan/llama-completion.exe'
MODELS={'4B':2497280256,'8B':5027783488,'14B':9001752960}
LANG={'한국어':'Korean','영어':'English','일본어':'Japanese','스페인어':'Spanish','중국어':'Mandarin Chinese'}
VOICE={'남성':'male lead','여성':'female lead','혼성':'male and female duet'}
STYLE={'강렬한 보컬':'powerful belting','저음 랩':'deep rap','랩':'rhythmic rap','팝':'melodic pop','록':'gritty rock','감성':'intimate emotional singing','부드러운 보컬':'soft airy singing'}
START=['처음부터','3초 후','5초 후','8초 후']
DEVICE=['자동 (Vulkan)','CPU 전용']
FIELDS=dict(model=list(MODELS),device=DEVICE,language=list(LANG),voice=list(VOICE),sing=list(STYLE),start=START,source=['영상 기반','직접 주제'],method=['Qwen 작사','직접 입력'])
FIELDS['arrangement']=['새 노래','기존 반주 + 새 보컬','기존 반주 + 보컬 파일']
DEFAULT={k:v[0] for k,v in FIELDS.items()}
DEFAULT.update(enabled=False,lyrics='',topic='',backing='',stem='',leadvol='100',backvol='75',offset='0',origin='직접 입력',voice_id='',voice_name='')
def normalize_song(d):
    out=DEFAULT.copy()
    if isinstance(d,dict):
        for k,vals in FIELDS.items():
            if d.get(k) in vals:out[k]=d[k]
        for k in ('lyrics','topic','backing','stem','leadvol','backvol','offset','origin','voice_id','voice_name'):
            if isinstance(d.get(k),str):out[k]=d[k]
        out['enabled']=d.get('enabled') is True
    return out
def intro(s):
    return [0,3,5,8][START.index(s['start'])]
def model_path(name):
    if name not in MODELS:raise ValueError('잘못된 모델입니다.')
    return ROOT/'models/Qwen3'/f'Qwen3-{name}-Q4_K_M.gguf'
def available(name):
    p=model_path(name)
    return EXE.exists() and p.is_file() and p.stat().st_size==MODELS[name]
def payload(o,style,prompt):
    s=normalize_song(o.get('song'))
    if not s['enabled']:return dict(prompt=prompt,music_length_ms=o['duration']*1000,force_instrumental=True)
    lines=[l.strip() for l in s['lyrics'].splitlines() if l.strip()]
    if not lines:raise ValueError('가사 · 보컬 창에서 먼저 가사를 창작하거나 입력하세요.')
    if len(lines)>30 or max(map(len,lines))>200:raise ValueError('가사는 최대 30줄, 한 줄당 200자까지 입력하세요.')
    delay=intro(s);seconds=o['duration']-delay
    if seconds<3:raise ValueError('인트로 뒤 노래 구간이 3초 이상 남도록 시작 시간을 조정하세요.')
    base=[style,f"{o['bpm']} BPM, 4/4", 'strong downbeat, loopable ending']
    extra=o.get('extra','').strip()[:400]
    if extra:base.append(extra)
    sections=[]
    if delay:sections.append(dict(section_name='Intro',positive_local_styles=['instrumental intro'],negative_local_styles=['vocals'],duration_ms=delay*1000,lines=[]))
    vocals=[VOICE[s['voice']],STYLE[s['sing']],LANG[s['language']]+' vocals','vocals start immediately']
    sections.append(dict(section_name='Chorus',positive_local_styles=vocals,negative_local_styles=[],duration_ms=seconds*1000,lines=lines))
    return dict(model_id='music_v1',composition_plan=dict(positive_global_styles=base,negative_global_styles=[],sections=sections),respect_sections_durations=True)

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
    env=dict(os.environ,LLAMA_CACHE=str(ROOT/'cache/llama'),TEMP=str(work),TMP=str(work),TMPDIR=str(work))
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
