"""만든 노래 위에 녹음된 소리를 얹습니다. AI에게 부탁하는 소리와 달리 정한 시각과 볼륨 그대로 나옵니다 (화면은 segment_ui.py).

소리 하나: sound('*' + BeatCut에 들어 있는 효과음 이름, 또는 파일 경로), at 시작(초), size 길이(초, None = 끝까지), gain 볼륨(0~200%), loop(길이만큼 반복)
"""
from pathlib import Path
import numpy as np
import sfx,tune
from music import RATE

MOST=12
def row(sound,at=0,size=None,gain=100,loop=False):return dict(sound=str(sound),at=float(at),size=None if size is None else float(size),gain=int(gain),loop=bool(loop))
def clean(d):
    """저장된 값을 검사합니다. 잘못된 소리는 버립니다."""
    out=[]
    for r in d.get('rows',[]) if isinstance(d,dict) and isinstance(d.get('rows'),list) else []:
        try:q=row(r['sound'],r['at'],r['size'],r['gain'],r['loop'] is True)
        except (KeyError,TypeError,ValueError,OverflowError):continue
        if (not q['sound'] or sfx.known(q['sound'])) and 0<=q['at']<=600 and 0<=q['gain']<=200 and (q['size'] is None or 0<q['size']<=600):out.append(q)
    return dict(on=isinstance(d,dict) and d.get('on') is True,rows=out[:MOST])
def active(s):
    """얹을 소리. 꺼져 있거나 고르지 않은 줄은 뺍니다."""
    d=s.get('lays') or {};return [r for r in d.get('rows',[]) if r['sound'] and r['gain']] if d.get('on') else []
def missing(rows):
    """찾을 수 없는 소리의 이름. 모두 있으면 빈 글자."""
    return next((sfx.label(r['sound']) for r in rows if not (sfx.ready(r['sound'][1:]) if r['sound'].startswith('*') else Path(r['sound']).is_file())),'')

def mix(x,rows,check=lambda:None):
    """노래 x에 소리를 더합니다. 녹음마다 크기가 달라서 먼저 같은 크기로 맞춘 뒤 정한 볼륨을 씁니다."""
    x=np.array(x,np.float32);cache={}
    for r in rows:
        check();s=sfx.load(r['sound'],cache);a=round(r['at']*RATE);room=len(x)-a
        if room<1:continue
        want=min(room,round(r['size']*RATE)) if r['size'] else room if r['loop'] else min(room,len(s))
        s=np.resize(s,(want,2)) if r['loop'] else s[:want];s=s*(.8/max(1e-6,float(np.abs(s).max()))*r['gain']/100);k=min(len(s)//2,int(.05*RATE))
        if k:f=np.linspace(0,1,k,dtype=np.float32)[:,None];s[:min(k,240)]*=np.linspace(0,1,min(k,240),dtype=np.float32)[:,None];s[-k:]*=f[::-1]   # 끊기는 소리가 나지 않게 앞뒤를 줄입니다
        x[a:a+len(s)]+=s
    return tune.limit(x,.98) if np.abs(x).max()>.98 else x
