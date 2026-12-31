"""작업이 끝나면 울리는 사이버 느낌의 짧은 알림음(약 1.4초). 새 작업을 만들면 성공한 자리에서 chime.ring()을 부릅니다.

녹음을 가져온 것이 아니라 코드로 계산한 소리입니다. 듣는 볼륨을 따르고, 완성 영상에는 들어가지 않습니다.
듣던 노래가 끊기지 않게 soundmeter(winsound)가 아니라 Windows의 다른 재생 통로(MCI)로 겹쳐 틉니다. 화면을 맡은 쪽(poll, pump)에서만 부르세요."""
import ctypes
import numpy as np
import soundmeter
from music import RATE,writeaudio
from tracks import BASE

FILE=BASE/'.cache'/'done-chime-1.wav'   # 소리를 고치면 숫자를 올려야 새로 만듭니다
NAME='beatcut_done'

def sound():
    """위로 훑는 전자음 다음에 네 음이 올라가고, 마지막 음이 좌우로 메아리칩니다."""
    n=int(RATE*1.4);t=np.arange(n)/RATE;x=np.zeros((n,2))
    def add(at,length,wave,gain,side=0):
        """side: -1 왼쪽, 0 가운데, 1 오른쪽"""
        a=int(at*RATE);k=min(int(length*RATE),n-a)
        if k>0:x[a:a+k]+=(wave(t[:k])*gain)[:,None]*(1-max(0,side),1+min(0,side))
    def note(hz,fall):
        """금속 느낌의 전자음(FM). 앞 3ms를 부드럽게 열어 딱 소리를 막습니다."""
        return lambda s:np.sin(2*np.pi*hz*s+2.6*np.exp(-s*14)*np.sin(4*np.pi*hz*s*1.003))*np.exp(-s*fall)*np.minimum(1,s/.003)
    add(0,.16,lambda s:np.sin(2*np.pi*(180*s+6500*s*s))*np.sin(np.pi*s/.16)**2,.3)
    for i,hz in enumerate((659.26,987.77,1318.51,1975.53)):   # 미, 시, 미, 시
        last=i==3;at=.11+.085*i;add(at,.95 if last else .4,note(hz,5 if last else 14),.42)
        for r in range(1,4):add(at+.13*r,.5,note(hz,12),.42*.38**r,.7*(-1)**r)
    add(.365,1.1,note(329.63,5),.25)
    x*=np.minimum(1,(t[-1]-t)/.08)[:,None]   # 끝을 부드럽게 닫습니다
    return x/np.abs(x).max()*.6

def ring():
    """알림음을 한 번 울립니다. 소리를 못 내도 작업 결과에는 영향을 주지 않습니다."""
    try:
        if not FILE.is_file():FILE.parent.mkdir(parents=True,exist_ok=True);writeaudio(FILE,sound())
        soundmeter.volume();send=ctypes.windll.winmm.mciSendStringW
        send(f'close {NAME}',None,0,None)   # 앞의 알림음이 남아 있으면 닫고 처음부터
        if send(f'open "{FILE}" type waveaudio alias {NAME}',None,0,None) or send(f'play {NAME}',None,0,None):
            play=soundmeter.winsound   # 겹쳐 틀 수 없는 PC에서는 듣는 소리가 없을 때만 울립니다
            if soundmeter.spot() is None:play.PlaySound(str(FILE),play.SND_FILENAME|play.SND_ASYNC|play.SND_NODEFAULT)
    except Exception:pass
