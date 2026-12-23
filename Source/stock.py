"""Stock API adapters. Keep credentials out of logs and cache files."""
import hashlib, json, os, time, uuid, shutil
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError
from music import APP,protect,cv
P='Pexels'
X='Pixabay'
sites={P:'https://www.pexels.com/api/',X:'https://pixabay.com/api/docs/'}
root=APP.parent.parent if APP.parent.name.lower()=='dist' else APP.parent
cache=root/'.cache'/'codex'/'stock'
class Problem(Exception):pass

def keypath(site):return root/'BeatCut-Private'/(site+'.dpapi')
def readkey(site):
    p=keypath(site)
    if p.exists():return protect(p.read_text('ascii'),False)
    return os.getenv(site.upper()+'_API_KEY','').strip()
def savekey(site,key):
    if not (12<=len(key)<=256 and key.isascii() and key.isprintable() and ' ' not in key):raise Problem('키 형식을 확인하세요.')
    blob=protect(key,True)
    if protect(blob,False)!=key:raise Problem('암호화 확인 실패')
    p=keypath(site);p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.tmp');t.write_text(blob,'ascii');t.replace(p)
def valid(url,site):
    u=urlsplit(url);h=u.hostname or ''
    return u.scheme=='https' and not u.username and (h==site.lower()+'.com' or h.endswith('.'+site.lower()+'.com') or (site==P and (h=='player.vimeo.com' or h.endswith('.vimeocdn.com'))))
class Guard(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,hdr,url):
        if req.has_header('Authorization') or 'key=' in req.full_url or not any(valid(url,s) for s in sites):raise Problem('허용되지 않은 연결 경로입니다.')
        return super().redirect_request(req,fp,code,msg,hdr,url)
def fetch(url,headers=None):
    return build_opener(Guard).open(Request(url,headers={'User-Agent':'BeatCut/2.0',**(headers or {})}),timeout=25)
def search(site,q,page):
    params={'per_page':40,'page':page}
    if site==P:params['query']=q
    else:params.update(q=q,safesearch='true',lang='ko' if any('가'<=c<='힣' for c in q) else 'en')
    name=hashlib.sha256((site+urlencode(params)).encode()).hexdigest()
    f=cache/(name+'.json')
    if f.exists() and time.time()-f.stat().st_mtime<86400:
        return json.loads(f.read_text('utf8'))
    key=readkey(site)
    if not key:raise Problem('API 키 미등록')
    if site==P:url='https://api.pexels.com/v1/videos/search?'+urlencode(params);hdr={'Authorization':key}
    else:url='https://pixabay.com/api/videos/?'+urlencode(dict(params,key=key));hdr={}
    try:
        with fetch(url,hdr) as r:data=json.load(r)
    except HTTPError as ex:
        raise Problem({400:'검색 조건 또는 키 확인',401:'키 인증 실패',403:'접근 거절',429:'호출 한도 초과'}.get(ex.code,'서버 응답 오류')) from None
    result=[]
    for a in data['videos' if site==P else 'hits']:
        variants=a['video_files'] if site==P else a['videos'].values()
        opts=[]
        for v in variants:
            link=v.get('link') or v.get('url')
            if not link or not valid(link,site) or v.get('file_type','video/mp4')!='video/mp4':continue
            if v.get('width') and v.get('height'):opts.append([int(v['width']),int(v['height']),link])
        pageurl=a['url' if site==P else 'pageURL']
        if not opts or not valid(pageurl,site):continue
        result.append(dict(site=site,id=int(a['id']),author=a['user']['name'] if site==P else a['user'],
                     page=pageurl,duration=int(a['duration']),opts=sorted(opts,key=lambda v:v[0]*v[1])))
    cache.mkdir(parents=True,exist_ok=True)
    tmp=f.with_suffix('.new');tmp.write_text(json.dumps(result),'utf8');tmp.replace(f)
    return result
def pick(a,shape,size,lo,hi):
    if not lo<=a['duration']<=hi:return
    for w,h,url in reversed(a['opts']):
        if (shape=='세로' and w<h) or (shape=='가로' and w>h) or shape=='전체':
            if min(w,h)>=size:return w,h,url
def download(a,variant,folder,preview,notify):
    w,h,url=variant
    if not valid(url,a['site']):raise Problem('영상 주소 확인 실패')
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/('%s_%d_%dx%d.mp4'%(a['site'],int(a['id']),w,h))
    if path.exists() and path.with_suffix('.json').exists():return path
    if path.exists():path=folder/(path.stem+'_'+uuid.uuid4().hex[:8]+'.mp4')
    tmp=folder/(uuid.uuid4().hex+'.part.mp4')
    try:
        with fetch(url) as r,tmp.open('xb') as out:
            total=int(r.headers.get('Content-Length',0));n=0
            limit=min(shutil.disk_usage(folder).free-400*1024**2,(180 if preview else 2048)*1024**2)
            if total>limit:raise Problem('파일 크기 또는 저장 공간 한도 초과')
            while True:
                buf=r.read(512*1024)
                if not buf:break
                n+=len(buf)
                if n>limit:raise Problem('다운로드 한도 초과')
                out.write(buf);notify('%.1f MB / %s'%(n/1048576,'%.1f MB'%(total/1048576) if total else '전송 중'))
            if total and n!=total:raise Problem('불완전한 다운로드')
        v=cv.VideoCapture(str(tmp),cv.CAP_FFMPEG)
        try:
            if not v.read()[0]:raise Problem('재생할 수 없는 파일입니다.')
        finally:v.release()
        tmp.rename(path)
        path.with_suffix('.json').write_text(json.dumps({k:a[k] for k in ('site','id','author','page','duration')},ensure_ascii=False,indent=2),'utf8')
        return path
    finally:tmp.unlink(missing_ok=True)


