import copy
import parts
import timeline
import effects
import tune
import quality
import equalizer
from watermark import normalize
from song import normalize_song
"""Local per-installation editing preferences. Excludes credentials and job state."""
import json,uuid
from pathlib import Path
from tracks import BASE
from music import SHORTEST,LONGEST,MODES,STYLES,SIZES,WAITS
from sequence import MODES_ORDER
import local_song

FILE=BASE/'BeatCut-Private'/'settings.json'
CHOICES={'mode':MODES,'style':STYLES,'ratio':list(SIZES),'resolution':['720','1080','2160'],
 'fps':['24','30','60'],'step':['1박','2박','4박','8박','컷 없이'],
 'fit':['중앙 크롭','전체 보기'],'quality':list(quality.MODES),'amount':['0','20','35','55','75','100']}
SEARCH={'provider':['전체','Pexels','Pixabay'],'shape':['전체','세로','가로'],
 'size':['전체','720p','1080p','2160p'],'length':['전체','5~15초','10~60초','30~90초']}

def snapshot(a):
    return dict(version=1,vocals=a.vocals.copy(),watermark=a.mark.copy(),edit={k:v.get() for k,v in a.var.items()},
        audio={k:getattr(a,k).get() for k in ('loud','vol','auto','end','samples','extra','extra_en')},
        manual=a.manual_style,split=a.split_ratio,search=a.search_prefs.copy(),
        selected=(a.list.curselection() or [0])[0],files=list(a.files),timeline=copy.deepcopy(a.timeline),eq=copy.deepcopy(a.eq),tl_view=dict(a.tl_view),tunes=copy.deepcopy(a.tunes),song_set=dict(a.song_set),**a.order_config())   # song_set: 노래 만들기 창의 장르, BPM, 길이

def exists(p):
    try:return isinstance(p,str) and Path(p).is_file()
    except (OSError,ValueError):return False

def restore(a,d):
    a.vocals=normalize_song(d.get('vocals'));a.song_set=local_song.own_set(d.get('song_set'));a.mode()   # 예전 프로젝트에는 song_set이 없어 메인 화면 값을 씁니다
    a.mark=normalize(d.get('watermark'));a.mark_label.set('워터마크  ON' if a.mark['enabled'] else '워터마크  OFF')
    edit=d['edit'];audio=d['audio']
    a.var['quality'].set('끔')   # older projects do not have this setting
    for k in ('nograin','deepzoom','lightpack'):a.var[k].set(True)   # 화질 옵션. 예전 프로젝트에는 없어 처음 값(켬)을 씁니다
    for k,v in edit.items():
        if k in CHOICES and v in CHOICES[k]:a.var[k].set(v)
        elif k in ('shake','flash','loop','nograin','deepzoom','lightpack') and type(v)==bool:a.var[k].set(v)
        elif k in ('out','music') and isinstance(v,str) :a.var[k].set(v)
        elif k in ('duration','bpm') and isinstance(v,str) and v.isdecimal() and len(v)<4:
            lo,hi=(SHORTEST,LONGEST) if k=='duration' else (70,200)
            if lo<=int(v)<=hi:a.var[k].set(v)
    # 음악의 시작 위치. 음악 파일을 넣으면 0으로 돌아가므로 그 뒤에 넣습니다
    v=edit.get('begin');a.var['begin'].set(v if isinstance(v,str) and v.replace('.','',1).isdecimal() and float(v)<LONGEST else '0')
    a.var['wait'].set(edit['wait'] if edit.get('wait') in WAITS else '없음')   # 노래 지연
    for k,allowed in [('vol',[25,50,75,90,100]),('samples',[6,12,24])]:
        if audio.get(k) in allowed:getattr(a,k).set(audio[k])
    # 듣는 음량은 프로그램을 켤 때만 되살립니다. 다른 프로젝트를 열어도 지금 듣는 크기가 바뀌지 않습니다
    if not getattr(a,'loud_kept',False) and type(audio.get('loud'))==int and 0<=audio['loud']<=100:a.loud.set(audio['loud'])
    a.loud_kept=True
    for k in ('auto','end'):
        if type(audio.get(k))==bool:getattr(a,k).set(audio[k])
    if isinstance(audio.get('extra'),str):a.extra.set(audio['extra'])
    a.extra_en.set(audio['extra_en'] if isinstance(audio.get('extra_en'),str) else '')
    a.manual_style=d.get('manual') is True
    if d.get('order') in MODES_ORDER:a.order=d['order']
    a.exclusive=d.get('exclusive') is not False;a.avoid=d.get('avoid') is True;a.find_cars=d.get('cars') is not False
    a.split_ratio=min(.98,max(.02,float(d.get('split',.58))))
    for k,v in d.get('search',{}).items():
        if (k in SEARCH and v in SEARCH[k]) or (k=='auto' and type(v)==bool) or (k=='term' and isinstance(v,str)):
            a.search_prefs[k]=v
    a.tunes=tune.clean_all(d.get('tunes'),STYLES);a.show_tune()
    a.timeline=timeline.clean(d.get('timeline'))
    a.set_eq(equalizer.clean(d.get('eq')))   # equalizer of the finished sound
    view=d.get('tl_view');a.tl_view={}
    if isinstance(view,dict):
        for k in ('panel','wide','strip'):
            if type(view.get(k))==float and 0<view[k]<1:a.tl_view[k]=view[k]
        if type(view.get('other')) in (bool,str):a.tl_view['other']=view['other']   # video for new clips: automatic, the same one, or a path
        if type(view.get('tall'))==bool:a.tl_view['tall']=view['tall']   # tall lanes with a scroll bar, or all lanes at once
        if type(view.get('max'))==bool and 'split' not in view:a.tl_view['max']=view['max']
    a.fx=effects.clean(d.get('fx'));rows=d.get('fx_rows',[])
    if not isinstance(rows,list):rows=[]
    zones=d.get('zones',[])
    if not isinstance(zones,list):zones=[]
    remap={};weights=d.get('weights',[])
    missing=0
    for i,p in enumerate(d.get('files',[])):
        if not isinstance(p,str):raise ValueError('영상 경로 오류')
        if not exists(p):missing+=1
        a.zones.append(parts.clean(zones[i]) if i<len(zones) else [])
        a.fx_rows.append(effects.clean(rows[i]) if i<len(rows) and isinstance(rows[i],dict) else None)
        remap[i]=len(a.files);a.files.append(p)
        a.weights.append(weights[i] if i<len(weights) and weights[i] in (.5,1,2,3,4) else 1)
    a.pins=[remap.get(d.get(k)) for k in ('opening','closing')]
    a.refresh(remap.get(d.get('selected'),0));a.layout_split()

    warnings=[]
    # A genre that was removed from the list falls back to the default one, so tell the user.
    if isinstance(edit.get('style'),str) and edit['style'] not in STYLES:warnings.append(f"없어진 장르({edit['style']}) 대신 다른 장르를 골라 주세요.")
    if missing:warnings.append(f'영상 {missing}개를 찾지 못했습니다.')
    if a.var['mode'].get()==MODES[1] and not exists(a.var['music'].get()):
        warnings.append('음원을 다시 선택하세요.')
    if warnings:a.info.set(' '.join(warnings))

