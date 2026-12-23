"""Keep backing audio local. Only the newly generated song is sent for stem separation."""
from pathlib import Path
import io,uuid,urllib.request,urllib.error,zipfile,re
import numpy as np
from music import RATE,decode,fit_audio,analyze,eleven,writeaudio,getkey
from tracks import remember

from voice_bank import transform,valid

def isolate(song,target,backing_file=None):
    boundary='BeatCut'+uuid.uuid4().hex
    data=(f'--{boundary}\r\nContent-Disposition: form-data; name="stem_variation_id"\r\n\r\ntwo_stems_v1\r\n'
          f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="generated.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n').encode()+song.read_bytes()+f'\r\n--{boundary}--\r\n'.encode()
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    req=urllib.request.Request('https://api.elevenlabs.io/v1/music/stem-separation?output_format=mp3_44100_128',data=data,headers={'xi-api-key':getkey(),'Content-Type':'multipart/form-data; boundary='+boundary})
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=240) as response:
            raw=response.read(64000001)
        if len(raw)>64000000:raise ValueError('응답 용량 초과')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            candidates=[item for item in archive.infolist() if item.file_size<=32000000 and item.filename.lower().endswith('.mp3') and re.search(r'(^|[^a-z])vocals?([^a-z]|$)',Path(item.filename).stem.lower()) and not re.search(r'instrument|no[ _-]?vocal|minus|backing|without',Path(item.filename).stem.lower())]
            if len(candidates)!=1:
                song.with_suffix('.stems.zip').write_bytes(raw)
                raise ValueError('보컬 파일을 식별할 수 없어 ZIP으로 보관했습니다.')
            target.write_bytes(archive.read(candidates[0]))
            if backing_file is not None:
                other=[i for i in archive.infolist() if i not in candidates and i.file_size<=32000000 and i.filename.lower().endswith('.mp3') and not i.filename.startswith('__MACOSX/')]
                if len(other)!=1:
                    song.with_suffix('.stems.zip').write_bytes(raw)
                    raise ValueError('반주 분리 파일을 확인하세요.')
                backing_file.write_bytes(archive.read(other[0]))
    except Exception as e:
        detail=f'HTTP {e.code}' if isinstance(e,urllib.error.HTTPError) else str(e) if isinstance(e,ValueError) else '요청 또는 응답 오류'
        raise RuntimeError(f'보컬 분리 실패 · {detail}\n생성곡은 저장됐습니다. 재생성 전 크레딧 내역을 확인하세요.\n{song}') from None

def accompaniment(x,bpm):
    try:
        beats=analyze(x,bpm)
        if len(beats)>=3:
            measured=round(60/np.median(np.diff(beats)))
            if 70<=measured<=200:bpm=measured
    except (IndexError,ValueError):pass
    # Chroma profile for a key suggestion, never pitch-shift the backing track.
    size=16384
    samples=x.mean(axis=1)
    spectrum=np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(samples,size)[::size]*np.hanning(size))).mean(axis=0)
    hz=np.fft.rfftfreq(size,1/RATE);mask=(hz>=55)&(hz<1100)
    pitch=np.rint(69+12*np.log2(hz[mask]/440)).astype(int)%12
    chroma=np.bincount(pitch,weights=spectrum[mask],minlength=12)
    profiles=[[6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88],[6.33,2.68,3.52,5.38,2.6,3.53,2.54,4.75,3.98,2.69,3.34,3.17]]
    score,i,j=max((np.corrcoef(chroma,np.roll(profile,i))[0,1],i,j) for j,profile in enumerate(profiles) for i in range(12)) if np.std(chroma)>0 else (0,0,0)
    key='C C# D D# E F F# G G# A A# B'.split()[i]+(' minor' if j else ' major') if score>.45 else ''
    return bpm,key

def mix(path,o):
    s=o['song'];d=int(o['duration']);n=RATE*d
    vid=s.get('voice_id','')
    if vid and not valid(vid):raise ValueError('Voice ID를 확인하세요.')
    if s['arrangement']=='새 노래':
        gen=path.with_name(path.stem+'_generated.mp3')
        voice=path.with_name(path.stem+'_vocals.mp3')
        accompaniment_path=path.with_name(path.stem+'_instrumental.mp3')
        eleven(gen,o)
        isolate(gen,voice,accompaniment_path)
        backing=fit_audio(decode(accompaniment_path,d),n,o['loop'])
    else:
        backing=fit_audio(decode(s['backing'],d),n,o['loop'])
    if s['arrangement']=='기존 반주 + 새 보컬':
        bpm,key=accompaniment(backing,int(o['bpm']))
        gen=path.with_name(path.stem+'_generated.mp3')
        voice=path.with_name(path.stem+'_vocals.mp3')
        eleven(gen,dict(o,bpm=bpm,extra=(('Key: '+key+'. ') if key else '')+'Clear isolated lead vocal, sparse accompaniment. '+o.get('extra','')))
        isolate(gen,voice)
    elif s['arrangement']=='기존 반주 + 보컬 파일':voice=Path(s['stem'])
    if vid:
        voice=transform(voice,vid,path.with_name(path.stem+'_converted.mp3'))
    lead=decode(voice,d)
    offset=int(s['offset'])*RATE//1000
    part=lead[max(0,-offset):][:n-max(0,offset)]
    if len(part)==0:raise ValueError('보컬 시간 이동이 음원 길이보다 깁니다.')
    result=backing*(int(s['backvol'])/100)
    start=max(0,offset)
    result[start:start+len(part)]+=part*(int(s['leadvol'])/100)
    result*=min(1,.98/max(.001,float(np.max(np.abs(result)))))
    dest=path.with_name(path.stem+'_mix.wav')
    writeaudio(dest,result)
    try:remember(dest.parent)
    except OSError:pass
    return dest

def soundtrack(path,o):
    s=o.get('song',{})
    if s.get('enabled') and (s.get('voice_id') or s.get('arrangement','새 노래')!='새 노래'):return mix(path,o)
    eleven(path,o);return path
