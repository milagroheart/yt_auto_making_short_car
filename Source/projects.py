"""BeatCut projects. Store asset paths relative to each project's folder."""
import copy,json,os,re,shutil,uuid,hashlib,soundmeter
import version
from pathlib import Path
import tkinter as tk
from tkinter import simpledialog,messagebox as mb,filedialog as fd
from preferences import snapshot,restore,FILE
import mark_store
from tracks import BASE,EXPORTS,MUSIC
ROOT=BASE/'Projects'
POINTER=FILE.with_name('last-project.json')
NAME='project.json'

def write(file,data):
    file.parent.mkdir(parents=True,exist_ok=True)
    temp=file.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
    temp.replace(file)

def read(file):return json.loads(file.read_text('utf-8-sig'))

def create(root,name):
    name=name.strip()
    if not name or len(name)>75 or name.endswith('.') or re.search(r'[<>:"/\\|?*\x00-\x1f]',name) or Path(name).is_reserved():
        raise ValueError('폴더 이름에 사용할 수 없는 문자 또는 이름입니다.')
    folder=root/name
    if folder.exists():raise ValueError('같은 이름의 프로젝트가 있습니다. 다른 이름을 입력하세요.')
    folder.mkdir(parents=True)
    for sub in ('Media','Exports','Lyrics'):(folder/sub).mkdir()
    return folder/NAME

def asset(folder,value):
    if not value:return ''
    p=Path(value).resolve()
    # Files in the shared Exports folder are used from there, without another copy.
    if p.is_relative_to(folder) or p.is_relative_to(EXPORTS) or not p.is_file():return str(p)
    info=p.stat()
    key=hashlib.sha256(f'{p}|{info.st_size}|{info.st_mtime_ns}'.encode()).hexdigest()[:16]
    target=folder/'Media'/key/p.name
    if not target.exists() or target.stat().st_size!=info.st_size:
        target.parent.mkdir(parents=True,exist_ok=True)
        tmp=target.with_name(uuid.uuid4().hex+'.tmp')
        shutil.copy2(p,tmp);tmp.replace(target)
    return str(target)

def paths(state,folder,loading=False):
    d=copy.deepcopy(state)
    def path(s):
        if not s:return ''
        if not isinstance(s,str):raise ValueError('파일 경로 오류')
        if loading:
            if Path(s).is_absolute():return s
            dest=(folder/s).resolve()
            if not dest.is_relative_to(folder):raise ValueError('프로젝트 경로 오류')
            # A file that is not in the project's own Exports may be in the shared one, where all music is kept.
            if not dest.is_file() and Path(s).parts[0]=='Exports':
                shared=EXPORTS.joinpath(*Path(s).parts[1:]).resolve()
                if not shared.is_relative_to(EXPORTS):raise ValueError('프로젝트 경로 오류')
                for p in (shared,MUSIC/dest.name):
                    if p.is_file():return str(p)
            return str(dest)
        p=Path(asset(folder,s))
        if p.is_relative_to(EXPORTS):return 'Exports/'+p.relative_to(EXPORTS).as_posix()
        return p.relative_to(folder).as_posix() if p.is_relative_to(folder) else str(p)
    d['files']=[path(s) for s in d['files']]
    for group,k in [('edit','music'),('vocals','backing'),('vocals','stem'),('watermark','image')]:
        if d.get(group,{}).get(k):d[group][k]=path(d[group][k])
    # 노래에 얹을 소리 파일 (segment_ui.py)
    for row in ((d.get('vocals') or {}).get('lays') or {}).get('rows',[]):
        if row['sound'] and not row['sound'].startswith('*'):row['sound']=path(row['sound'])
    if d.get('timeline'):
        for shot in d['timeline']['shots']:shot['file']=path(shot['file'])
        d['timeline']['audio']=path(d['timeline']['audio'])
        for row in d['timeline'].get('layers',[]):row['file']=path(row['file'])
        for row in d['timeline'].get('plate',[]):
            if row['file']:row['file']=path(row['file'])
        for row in d['timeline'].get('plate_at',[]):row['file']=path(row['file'])   # 직접 놓은 번호판 자리
        # 추가 장면은 그림이 든 폴더로 저장
        for row in d['timeline'].get('films',[]):row['dir']=path(row['dir'])
        for row in d['timeline'].get('sounds',[]):
            if not row['sound'].startswith('*'):row['sound']=path(row['sound'])
    d['edit']['out']=str(folder/'Exports') if loading else 'Exports'
    return d

def migrate(root,legacy):
    data=read(legacy)
    if data.get('version')!=1:raise ValueError('기존 설정 형식 오류')
    file=create(root,'자동차 영상 00')
    old=legacy.parent.parent/'dist'/'Exports';dest=file.parent/'Exports'
    if old.is_dir():
        shutil.copytree(old,dest,dirs_exist_ok=True)
        for group,k in [('edit','music'),('vocals','backing'),('vocals','stem')]:
            value=data.get(group,{}).get(k)
            if value and Path(value).parent==old:data[group][k]=str(dest/Path(value).name)
    lyrics=legacy.parent/'Lyrics'
    if lyrics.exists():shutil.copytree(lyrics,file.parent/'Lyrics',dirs_exist_ok=True)
    write(file,paths(data,file.parent))
    return file

class Projects:
    def __init__(self,app,root=ROOT,pointer=POINTER,legacy=FILE):
        self.app=app;self.root=root;self.pointer=pointer;self.file=None;self.timer=None
        self.empty=snapshot(app);self.previous=None
        try:
            if pointer.exists():file=Path(read(pointer)['project'])
            elif (root/'자동차 영상 00'/NAME).exists():file=root/'자동차 영상 00'/NAME
            elif legacy.exists():file=migrate(root,legacy)
            else:
                file=create(root,'첫 프로젝트');write(file,paths(self.empty,file.parent))
            self.load(file)
        except Exception as ex:app.info.set('프로젝트 열기 실패 · 프로젝트 메뉴에서 열어 주세요. '+str(ex)[:120])
        self.timer=app.r.after(1000,self.tick)

    def stamp(self):
        s=self.file.stat()
        return s.st_mtime_ns,s.st_size
    def apply(self,file,state):
        import lyric_archive
        a=self.app
        soundmeter.stop()
        if a.tmp:a.tmp.cleanup();a.tmp=None
        a.files=[];a.fx_rows=[];a.zones=[];a.weights=[];a.timeline=None;a.search_prefs={};a.pins=[None,None]
        a.after_stock=False;a.info.set('프로젝트 · '+file.parent.name)
        a.status.config(text='영상 파일을 추가해 주세요.');a.bar['value']=0
        restore(a,state)
        a.mode()
        a.result=max((file.parent/'Exports').glob('BeatCut_*.mp4'),key=lambda p:p.stat().st_mtime_ns,default=None)
        a.open.config(state='normal' if a.result else 'disabled')
        a.r.title(f'BeatCut {version.label()}   /   '+file.parent.name)   # 창 제목에 버전 표시
        a.project_name.set('프로젝트 · '+(file.parent.name if len(file.parent.name)<26 else file.parent.name[:25]+'…')+'  ▾')
        lyric_archive.STORE=file.parent/'Lyrics'
        a.links.load(file.parent)   # 이 프로젝트에서 올린 유튜브 링크, links_ui.py
    def load(self,file):
        file=file.resolve()
        data=read(file)
        if file.name!=NAME or data.get('version')!=1 or not isinstance(data.get('files'),list) or not all(isinstance(data.get(k),dict) for k in ('edit','audio')):
            raise ValueError('BeatCut 프로젝트 파일을 선택하세요.')
        state=paths(data,file.parent,True)
        (file.parent/'Exports').mkdir(exist_ok=True);MUSIC.mkdir(parents=True,exist_ok=True)
        old=snapshot(self.app)
        try:
            self.apply(file,state)
            write(self.pointer,dict(project=str(file)))
        except Exception:
            if self.file:self.apply(self.file,old)
            raise
        self.file=file;self.revision=self.stamp();self.previous=snapshot(self.app)
    def save(self):
        if not self.file:raise ValueError('먼저 프로젝트를 열거나 새로 만드세요.')
        s=snapshot(self.app)
        if s==self.previous:return
        if self.stamp()!=self.revision:raise ValueError('다른 창에서 프로젝트가 변경되었습니다. 덮어쓰지 않았습니다.')
        data=paths(s,self.file.parent)
        write(self.file,data);self.revision=self.stamp();self.previous=s
    def tick(self):
        try:
            if self.file:self.save()
        except Exception as ex:self.app.info.set('자동 저장 실패 · '+str(ex)[:120])
        self.timer=self.app.r.after(1000,self.tick)
    def close(self):
        if self.file:self.save()
        self.app.r.after_cancel(self.timer)
    def action(self,kind):
        a=self.app
        if a.running or a.busy:a.status.config(text='진행 중인 작업을 마친 뒤 '+('정리하세요.' if kind=='clean' else '프로젝트를 전환하세요.'));return
        try:
            if kind=='folder':
                if self.file:os.startfile(str(self.file.parent))
                return
            if self.file or kind=='save':self.save()
            if kind=='clean':   # 저장한 뒤 안 쓰는 파일을 찾아 보여 줌
                if not self.file:raise ValueError('먼저 프로젝트를 열거나 새로 만드세요.')
                from cleanup_ui import Cleanup
                return Cleanup(a,self.file)
            if kind=='save':a.status.config(text='저장 완료 · '+self.file.parent.name);return
            if kind=='new':
                name=simpledialog.askstring('새 프로젝트','프로젝트 이름을 입력하세요.',parent=a.r)
                if name is None:return
                file=create(self.root,name)
                # 새 프로젝트는 지금 저장된 워터마크 기본값으로 시작 (mark_store.py)
                write(file,paths(dict(self.empty,watermark=mark_store.load()),file.parent))
            else:
                name=fd.askopenfilename(parent=a.r,initialdir=str(self.root),title='프로젝트 폴더 안의 project.json 선택',filetypes=[('BeatCut','project.json')])
                if not name:return
                file=Path(name)
            self.load(file)
        except Exception as ex:mb.showerror('프로젝트',str(ex),parent=a.r)
