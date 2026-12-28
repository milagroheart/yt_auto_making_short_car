"""사용 설명서 PDF를 만듭니다. 사용법: python make_manual.py

버전은 Source/version.py, 장르표는 Source/music.py에서 읽어 오므로 설명서와 프로그램의 버전이 항상 같습니다.
Chrome이나 Edge가 필요합니다. 차례의 쪽 번호에는 pymupdf가 필요하며, 없으면 쪽 번호만 빠집니다.
화면이 바뀌면 images 폴더의 같은 이름 그림을 새 캡처로 바꾼 뒤 다시 실행하세요.
"""
import ast,os,re,shutil,struct,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'Source'

def value(file,name):
    """소스를 실행하지 않고 상수 하나만 읽습니다."""
    for n in ast.parse((SRC/file).read_text('utf-8')).body:
        if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')==name:return ast.literal_eval(n.value)
    raise SystemExit(f'{file}에서 {name}을(를) 찾지 못했습니다.')

VERSION=value('version.py','VERSION');DATE=value('version.py','DATE')

def figure(m):
    """[[그림 이름 | 설명 | 번호 위치 | 너비 %]]"""
    name,text,marks,width=(*[p.strip() for p in m[1].split('|')],'','')[:4];f=HERE/'images'/f'{name}.png'
    w,h=struct.unpack('>II',f.read_bytes()[16:24])   # PNG 크기
    dots=''.join(f'<i style="left:{100*float(p.split(",")[0])/w:.2f}%;top:{100*float(p.split(",")[1])/h:.2f}%">{n}</i>' for n,p in enumerate(filter(None,(q.strip() for q in marks.split(';'))),1))
    return f'<figure style="width:{width or 100}%"><div class="shot"><img src="{f.as_uri()}">{dots}</div><figcaption>{text}</figcaption></figure>'

ABOUT={   # 효과 그림표의 설명
'카메라 흔들림':'박자에 화면이 흔들림','글리치':'신호가 깨진 듯 어긋남','RGB 분리':'색이 좌우로 갈라짐','충격파':'가운데에서 퍼지는 물결','반전 플래시':'색이 반전되며 번쩍임','좌우 스윙':'좌우로 흔들림','회전':'살짝 돌았다 돌아옴','배경 질주':'차는 선명, 배경만 흐름','비트 타코미터':'박자에 맞춘 계기판','좌우 반전':'화면이 좌우로 뒤집힘',
'모션 블러':'움직임을 부드럽게 번짐','줌 블러':'가운데에서 바깥으로 번짐','방사형 블러':'둥글게 번짐','휩 팬':'옆으로 휙 넘어감','차 확대 전환':'다음 차가 커지며 바뀜','후미등 전환':'후미등 모양에서 바뀜','휠 전환':'휠 모양에서 바뀜','속도 램프':'빠르게 시작해 느리게','워프 전환':'빨려 들어가듯 바뀜','조각 전환':'세로 조각으로 바뀜','페이지 넘김':'종이처럼 넘어감','회전 매치 컷':'차 중심으로 한 바퀴','좌우 회전 전환':'상자처럼 옆으로 돎','위아래 회전 전환':'상자처럼 위아래로 돎','차 주위 돌기':'카메라가 차를 도는 느낌',
'소용돌이':'가운데를 비틂','블랙홀':'가운데로 빨아들임','늘이기':'화면을 늘렸다 되돌림','젤리':'출렁거림','거울 터널':'화면 속에 화면','어안 렌즈':'가운데가 볼록함','물결':'물결처럼 휨','거울 타일':'거울처럼 이어 붙임','만화경':'여섯 조각 대칭 무늬','잔상':'이전 장면이 겹쳐 남음',
'비네팅':'가장자리를 어둡게','필름 그레인':'필름 입자','할레이션':'밝은 곳의 붉은 번짐','듀오톤 블루·레드':'파랑과 빨강 두 색','듀오톤 퍼플·옐로':'보라와 노랑 두 색','네온 컬러':'네온 불빛 색감','빛 번짐':'밝은 빛이 퍼짐','흑백 펄스':'박자에 흑백으로','색 전후':'회색에서 진한 색으로','빛 훑기':'비스듬한 빛이 지나감',
'VHS':'오래된 비디오 느낌','스톱모션':'뚝뚝 끊기는 움직임','그림 느낌':'일러스트처럼','실루엣':'그림자와 노을색','설계도 스캔':'설계도에서 실제로'}

def effect_table():
    out=''
    for group,names in value('effects.py','GROUPS_UI').items():
        cells=''
        for k in names:
            f=HERE/'images'/('fx_'+k.replace(' ','_').replace('·','_')+'.jpg')   # 새 효과라 그림이 없으면 이름만 나옵니다
            cells+=f'<div class="fx">{f"<img src={chr(34)}{f.as_uri()}{chr(34)}>" if f.is_file() else ""}<b>{k}</b><span>{ABOUT.get(k,"")}</span></div>'
        out+=f'<h3>{group}</h3><div class="grid">{cells}</div>'
    return out

def genre_table():
    yes=lambda v:'켬' if v else '끔'
    rows=[f'<tr><td>{k}</td><td>{v[0]}</td><td>{v[1]}박</td><td>{v[2]}%</td><td>{yes(v[3])}</td><td>{yes(v[4])}</td></tr>' for k,v in value('music.py','PRESETS').items()]
    head='<tr><th>장르</th><th>BPM</th><th>컷</th><th>줌</th><th>흔들림</th><th>플래시</th></tr>';half=(len(rows)+1)//2
    return '<div class="two">'+''.join(f'<table class="tight">{head}{"".join(r)}</table>' for r in (rows[:half],rows[half:]))+'</div>'

CSS='''@page{size:A4;margin:17mm 16mm 18mm;@bottom-left{content:"BeatCut 사용 설명서 · v%s";font:8pt "Malgun Gothic","Noto Sans CJK KR";color:#777}@bottom-right{content:counter(page);font:9pt "Malgun Gothic","Noto Sans CJK KR";color:#444}}
@page cover{margin:0;@bottom-left{content:""}@bottom-right{content:""}}
*{box-sizing:border-box}body{font:10.3pt/1.65 "Malgun Gothic","Noto Sans CJK KR",sans-serif;color:#1c232b;margin:0;word-break:keep-all;overflow-wrap:break-word;print-color-adjust:exact}
h1{font-size:20pt;margin:0 0 5mm;padding-bottom:2mm;border-bottom:2px solid #2e7d46;break-before:page;break-after:avoid;line-height:1.3}h1 em{font-style:normal;color:#2e7d46;margin-right:3mm}
h2{font-size:13.5pt;margin:7mm 0 2mm;break-after:avoid;color:#1f5c33}h3{font-size:11pt;margin:4mm 0 1.5mm;break-after:avoid}p{margin:1.5mm 0 2.5mm}ul,ol{margin:1.5mm 0 3mm;padding-left:6mm}li{margin:.8mm 0;break-inside:avoid}
.cover{page:cover;height:297mm;overflow:hidden;background:#101317;color:#f3f5f7;padding:75mm 24mm 0;break-after:page}.cover .brand{color:#a6f4a1;font-size:44pt;font-weight:700;letter-spacing:2px;line-height:1.2}.cover h1{border:0;font-size:28pt;break-before:auto;margin:0 0 6mm}.ver{margin:26mm 0 8mm;border-left:4px solid #a6f4a1;padding-left:6mm;font-size:14pt}.cover .small{color:#aab5c1;max-width:120mm}
.toc h1{break-before:auto}.toc a{display:flex;color:inherit;text-decoration:none;padding:1.6mm 0;border-bottom:1px solid #dde3e8;font-size:11.5pt}.toc a b{width:12mm;color:#2e7d46}.toc a span{flex:1}
.small{font-size:9pt;color:#55606b}a{color:#1f5c33}code{font:9pt Consolas,"DejaVu Sans Mono","Malgun Gothic","Noto Sans CJK KR",monospace;background:#eef2f0;padding:0 1mm;border-radius:2px;overflow-wrap:anywhere}pre{font:9pt/1.5 Consolas,"Noto Sans Mono CJK KR","Malgun Gothic",monospace;background:#eef2f0;padding:3mm 4mm;border-radius:3px;break-inside:avoid;white-space:pre}
kbd{font:9pt "Malgun Gothic","Noto Sans CJK KR";border:1px solid #9aa5af;border-radius:3px;padding:0 1.3mm;background:#f6f8f9;white-space:nowrap}
.note{background:#eaf6ec;border-left:4px solid #2e7d46;padding:2.5mm 4mm;margin:3mm 0;break-inside:avoid}
table{border-collapse:collapse;width:100%%;margin:2mm 0 4mm;font-size:9.6pt;line-height:1.5}th{background:#1f5c33;color:#fff;text-align:left;font-weight:600}th,td{border:1px solid #cfd7dd;padding:1.5mm 2.4mm;vertical-align:top}tr{break-inside:avoid}tr:first-child{break-after:avoid}.tight{font-size:9.2pt}.tight td,.tight th{padding:1.1mm 2mm}td:first-child{min-width:22mm}
.keys td{border-width:0 0 1px}.keys td:first-child{min-width:0;width:9mm;color:#2e7d46;font-weight:700}.keys td:nth-child(2){width:44mm}.keys{font-size:9.4pt}.keys td{padding:1mm 2mm}
figure{margin:3mm auto 4mm;break-inside:avoid;break-after:avoid}.shot{position:relative;line-height:0;border:1px solid #30363d}.shot img{width:100%%}.shot i{position:absolute;transform:translate(-35%%,-35%%);font:700 8pt/4.6mm "Malgun Gothic","Noto Sans CJK KR";width:4.6mm;height:4.6mm;text-align:center;border-radius:50%%;background:#ff5a36;color:#fff;box-shadow:0 0 0 1px #fff}figcaption{font-size:8.8pt;color:#55606b;text-align:center;margin-top:1mm}
.grid{display:grid;grid-template-columns:repeat(5,1fr);gap:2.5mm}.fx{break-inside:avoid;font-size:8pt;line-height:1.35}.fx img{width:100%%;height:36mm;object-fit:cover;display:block;margin-bottom:.8mm}.fx b{display:block;font-size:8.6pt}.fx span{color:#55606b}
.two{display:grid;grid-template-columns:1fr 1fr;gap:4mm}.two{align-items:start}.two table{font-size:8.1pt;white-space:nowrap}.two td,.two th{padding:.25mm 1.4mm}.two td:first-child{min-width:0}.check{list-style:none;padding-left:0}.check li:before{content:"☐  "}'''%VERSION

def chrome():
    found=[shutil.which(n) for n in ('google-chrome','chromium','chrome','msedge')]
    found+=[Path(os.environ.get(k,'C:/none'))/t for t in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe') for k in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA')]
    return next((str(p) for p in found if p and Path(p).is_file()),None) or sys.exit('Chrome이나 Edge가 필요합니다.')

def main():
    text=(HERE/'manual.html').read_text('utf-8');text=re.sub(r'<!--.*?-->','',text,flags=re.S);titles=[]
    def head(m):
        titles.append(m[1]);n=len(titles);return f'<h1 id="c{n}"><em>{n}</em>{m[1]}</h1>'
    text=re.sub(r'<h1>(.*?)</h1>',head,text);text=re.sub(r'\[\[그림 (.*?)\]\]',figure,text)
    text=text.replace('{{EFFECTS}}',effect_table()).replace('{{GENRES}}',genre_table()).replace('{{VERSION}}',VERSION).replace('{{DATE}}',DATE)
    page=HERE/'_page.html';out=HERE/f'BeatCut 사용 설명서 v{VERSION}.pdf';pages={}
    def draw():
        toc=''.join(f'<a href="#c{n}"><b>{n}</b><span>{t}</span>{pages.get(n,"")}</a>' for n,t in enumerate(titles,1))
        page.write_text(f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>BeatCut 사용 설명서 v{VERSION}</title><style>{CSS}</style></head><body>{text.replace("{{TOC}}",toc)}</body></html>','utf-8')
        subprocess.run([chrome(),'--headless=new','--no-sandbox','--disable-gpu','--no-pdf-header-footer','--generate-pdf-document-outline',f'--print-to-pdf={out}',page.as_uri()],check=True,stderr=subprocess.DEVNULL,timeout=120)
    draw()
    try:
        import pymupdf
        # PDF 책갈피에서 장이 시작되는 쪽을 찾아 차례에 넣고 한 번 더 만듭니다
        with pymupdf.open(out) as d:rows=[r for r in d.get_toc() if r[0]==1][2:]   # 표지와 차례는 뺍니다
        pages.update({n:r[2] for n,r in enumerate(rows,1)});draw()
        # Chrome은 책갈피 이름을 두 번 겹쳐 쓰는 일이 있어 이름을 다시 적습니다
        with pymupdf.open(out) as d:
            new=[];n=0
            for level,name,p in d.get_toc():
                if level==1 and p>2:n+=1;name=f'{n}. {titles[n-1]}'
                elif p==2:name='차례'
                new.append([level,name,p])
            d.set_toc(new);data=d.tobytes(garbage=3,deflate=True)
        out.write_bytes(data)
    except ImportError:print('pymupdf가 없어 차례에 쪽 번호를 넣지 못했습니다.')
    page.unlink();print(out,pages)
if __name__=='__main__':main()
