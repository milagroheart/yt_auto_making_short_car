"""'AI 자동 완성'의 효과 안내 창. 효과 세기(약 · 중 · 강 · 울트라강)마다 나올 수 있는 효과를 표로 보여 줍니다.

표의 칸은 손으로 적지 않고 실제로 효과를 고르는 코드(autopilot.LOOKS, impact.py, relation.py)에서 읽습니다. 그래서 그쪽을 고치면 표도 함께 바뀝니다.
새 효과를 AI 자동 완성에 넣을 때는 DOES에 설명만 한 줄 더하면 됩니다.
"""
import tkinter as tk
from tkinter import font as tkfont,ttk
import aefx,angel,autopilot,carzoom,cube,drive,effects,impact,negative,night,orbit,relation,spin,warps
from library_ui import center
from main_ui import BG,P,T,M,A,F,Choice,small

ALL,PICK,NO='●','선택','–'
GROUPS=('늘 깔리는 효과','박자 효과','큰 비트 충격','번쩍이는 효과','장면 전환','직접 골랐을 때만')
# 효과: (묶음, 화면을 만드는 방법, AI가 고르는 때)
DOES={
 '비네팅':(0,'화면 가장자리를 둥글게 어둡게 해 눈이 가운데로 가게 합니다.','모든 클립에 약하게(35)'),
 '할레이션':(0,'아주 밝은 불빛만 골라 흐린 뒤, 붉은빛으로 그 둘레에 더합니다.','모든 클립에 약하게(35)'),
 '필름 그레인':(0,'프레임마다 자리가 바뀌는 고운 알갱이 무늬를 겹칩니다.','모든 클립에 약하게(35)'),
 '카메라 흔들림':(1,'화면을 조금 키워 상하좌우로 빠르게 밀고 기울입니다. 곧 잦아듭니다.','움직임이 빠른 장면'),
 '충격파':(1,'가운데에서 둥근 물결이 퍼지며 지나는 자리를 밀어 휘게 합니다.','차가 크게 보이는 장면'),
 drive.RUSH:(1,'AI가 차를 찾아 또렷하게 두고 배경만 옆으로 길게 번지게 합니다.','차가 온전히 보이고 옆으로 움직이는 장면. 한 영상에 3번까지'),
 'RGB 분리':(1,'빨간색과 파란색을 서로 반대쪽으로 밀어 색이 갈라져 보이게 합니다.','색이 진한 장면'),
 '글리치':(1,'가로줄 여러 개를 옆으로 어긋나게 밀고 색 어긋남과 잡음 줄을 넣습니다.','어두운 장면'),
 '줌 블러':(1,'조금씩 더 키운 사본을 겹쳐 가운데에서 바깥으로 번지게 합니다.','앞뒤로 다가가거나 멀어지는 장면'),
 '방사형 블러':(1,'조금씩 돌린 사본을 겹쳐 가운데를 중심으로 둥글게 번지게 합니다.','차가 화면 가운데 있는 장면'),
 aefx.TILE:(1,'화면을 줄이고, 빈 둘레를 거울처럼 뒤집은 사본으로 채웁니다.','차의 일부만 보이는 장면'),
 '빛 번짐':(1,'밝은 부분만 뽑아 흐리게 한 뒤 원래 화면에 더합니다.','반짝이는 곳이 많은 장면'),
 '어안 렌즈':(1,'화면 가운데를 볼록 렌즈처럼 부풀립니다.','차 전체가 가운데 있는 장면'),
 '좌우 스윙':(1,'화면을 옆으로 밀었다가 되돌립니다. 박자마다 방향이 바뀝니다.','옆으로 움직이는 장면'),
 aefx.SWEEP:(1,'비스듬한 빛줄기가 약 0.4초 동안 지나갑니다. 밝은 도장과 크롬이 더 빛납니다.','음악이 약한 곳의 움직임이 적은 장면'),
 aefx.ECHO:(1,'바로 앞 약 0.3초의 화면을 밝은 부분만 겹쳐 꼬리를 남깁니다.','음악이 약한 곳의 움직임이 빠른 장면'),
 warps.SLAM:(2,'화면을 위나 아래로 내리꽂아 튕기게 하고, 처음에는 세로로 번지게 합니다.','저음이 갑자기 커지는 비트'),
 warps.RIPPLE:(2,'가로줄마다 다르게 밀어 화면 전체를 물결치게 하고 위아래로 들썩입니다.','저음이 갑자기 커지는 비트'),
 warps.STRETCH:(2,'가운데를 고무처럼 가로로, 다음 박자에는 세로로 늘입니다.','저음이 갑자기 커지는 비트'),
 warps.JELLY:(2,'화면을 젤리처럼 가로세로로 출렁이게 휘게 합니다.','저음이 갑자기 커지는 비트'),
 warps.SWIRL:(2,'가운데를 가장자리보다 많이 돌려 소용돌이로 만듭니다.','저음이 갑자기 커지는 비트'),
 '흑백 펄스':(2,'색을 순간 빼서 흑백으로 만든 뒤 되돌립니다.','저음이 갑자기 커지는 비트에 다른 충격과 함께'),
 '반전 플래시':(3,'밝기와 색을 뒤집은 그림으로 번쩍인 뒤 되돌립니다.','앞 장면과 밝기가 많이 다른 곳이나 큰 비트. 충격으로 쓸 때는 1초 넘게 띄움'),
 negative.MONO:(3,'당겨 둔 화면이 박자에 확 멀어지며 흑백이 되고, 다시 당겨지며 색이 돌아옵니다.','차 전체가 보이는 0.7초 이상의 클립'),
 negative.SWAP:(3,'AI로 차를 찾아 차 → 전체 → 배경 순서로 푸른 네거티브로 바꿉니다.','차가 온전히 보이는 비트. 다른 번쩍임과 1초 이상 띄움'),
 negative.ORDER:(3,'AI로 바퀴와 차를 찾아 바퀴는 하얗게 켜고, 차와 배경은 차례로 뒤집습니다.','차가 온전히 보이는 비트. 다른 번쩍임과 1초 이상 띄움'),
 negative.BLUE:(3,'어두운 곳은 하얗게, 밝은 곳은 짙은 파랑으로 바꿔 한 번 번쩍입니다.','다른 번쩍임과 1초 이상 떨어진 비트'),
 warps.BLINK:(3,'화면을 0.05초씩 두 번 껐다 켭니다.','음악이 가장 크게 터지기 바로 전. 한 영상에 2곳까지'),
 negative.REPLAY:(3,'다음 장면이 빛 속에서 나타나는 순간을 컷 앞에서 최대 세 번 되풀이합니다.','가장 크게 터지기 바로 전. 암전 깜빡임 대신 가끔'),
 '휩 팬':(4,'화면을 옆으로 빠르게 밀며 번지게 해 다음 장면으로 넘깁니다.','옆으로 움직이는 장면 뒤'),
 carzoom.NAME:(4,'AI로 다음 장면의 차를 오려 내 지금 화면 위에서 커지게 합니다.','다음 장면에 차 전체가 보이고 차 크기가 많이 다를 때'),
 warps.JUMP:(4,'장면이 빛줄기 속으로 빨려 들어가고 다음 장면이 거기서 나옵니다.','앞뒤로 움직이는 장면 뒤, 밝기가 많이 다를 때'),
 aefx.SLICE:(4,'다음 장면을 세로 조각으로 나눠 위아래에서 차례로 밀어 넣습니다.','두 장면이 많이 다르고 다음 음악이 셀 때'),
 aefx.PAGE:(4,'지금 장면을 종이처럼 오른쪽 아래부터 넘기면 다음 장면이 나옵니다.','두 장면이 많이 다를 때'),
 angel.WOMAN:(4,'차가 워프 속에서 검은 치마와 날개의 여성 다크엔젤로 변했다가 다음 장면의 차로 돌아옵니다.','AI가 고르지 않음. 클립에 직접 켬'),
 angel.MAN:(4,'차가 워프 속에서 대검을 든 남성 다크엔젤로 변했다가 다음 장면의 차로 돌아옵니다.','AI가 고르지 않음. 클립에 직접 켬'),
 '모션 블러':(4,'앞선 프레임을 겹쳐 움직이는 방향으로 부드럽게 번지게 합니다.','화면이 빠르게 움직일 때'),
 negative.BURST:(4,'장면이 옆으로 번지며 꺼지고, 다음 장면이 하얀 빛에서 터져 나옵니다.','음악이 커지는 컷'),
 negative.MELT:(4,'두 장면을 번지게 겹치고, 다음 장면이 커지며 또렷해집니다.','두 장면이 비슷할 때'),
 spin.NAME:(5,'화면이 차를 중심으로 한 바퀴 돌고, 도는 중간에 장면이 바뀝니다.','장면 연결에서 회전 매치 컷을 고르고 두 장면이 비슷할 때'),
 cube.SIDE:(5,'화면이 좌우로 입체 회전하며 다음 장면이 나옵니다.','장면 연결에서 좌우 회전을 고르고 두 장면이 비슷할 때'),
 cube.UP:(5,'화면이 위아래로 입체 회전하며 다음 장면이 나옵니다.','장면 연결에서 위아래 회전을 고르고 두 장면이 비슷할 때'),
 orbit.NAME:(5,'차를 같은 자리에 두고 기울이며, 다음 각도에서 찍은 장면을 겹쳐 잇습니다.','장면 연결에서 차 주위 돌기를 고르고 여러 각도의 장면이 있을 때'),
 night.NAME:(5,'하늘은 짙은 남색으로, 땅과 차는 어둡고 푸르게 바꾸고 불빛은 남깁니다.','시간대에서 밤처럼을 골랐을 때 모든 클립에'),
}
# 이름이 따로 저장되지 않는 기본 처리와 추가 장면. 네 가지 세기에서 똑같이 나옵니다.
BASIC=(('비트 줌',0,ALL,'박자마다 화면을 살짝 키웠다가 되돌립니다.','비트가 있는 클립. 메인 화면의 비트 줌보다 커지지 않음'),
 ('색 보정',0,ALL,'대비와 색을 진하게 합니다. 질주는 더 선명하게, 시네마는 더 따뜻하게 합니다.','모든 클립'),
 ('속도 변화',0,ALL,'같은 장면을 빠르게, 느리게 재생합니다. 시네마는 빠르게 시작하고, 나머지는 가운데를 느리게 합니다.','차가 잘 보이는 1.5초 넘는 클립'),
 ('엔딩 플래시',0,ALL,'마지막 박자에 화면을 하얗게 번쩍입니다.','엔딩 플래시가 켜진 장르나 설정'),
 ('제목 인트로',5,PICK,'오려 낸 차와 큰 제목을 움직이는 그래픽으로 그려 앞에 덮습니다.','추가 장면에서 골랐을 때'),
 ('3분할 화면',5,PICK,'영상에서 뽑은 사진 3장을 나눠 보여 줍니다.','추가 장면에서 골랐을 때. 음악이 크게 바뀌는 곳'),
 ('차 조준 그래픽',5,PICK,'AI로 찾은 차의 자리를 조준선이 따라갑니다.','추가 장면에서 골랐을 때. 차가 계속 잘 보이는 곳'),
 ('엔딩 글자',5,PICK,'마지막 글자를 움직이는 그래픽으로 그려 끝에 덮습니다.','추가 장면에서 골랐을 때'))

def strikes(force):
    """이 세기에서 큰 비트에 겹칠 수 있는 충격 효과 (impact.strike). 메인 화면의 비트 줌과 흔들림을 켠 경우입니다."""
    if force<2:return set()
    out={warps.BLINK,negative.REPLAY}
    for pool,more in ((impact.SETS,0),(impact.DROP,1)):
        for row in pool:
            # 반전 플래시는 1초 안에 다시 나오면 빠지고 그다음 효과가 대신 나옵니다
            for names in (row,[q for q in row if q!=impact.FLASH]):out|=set(names[:impact.LAYERS[force]+more])
    return out

def found(force):
    """이 세기에서 AI가 스스로 고를 수 있는 효과 → 나오는 분위기들."""
    hard=strikes(force)|(set() if impact.GAP[force] is None else {negative.SWAP,negative.ORDER,negative.BLUE});out={}
    for name,look in autopilot.LOOKS.items():
        mine={q for part in ('tone','beat','calm','cut') for q in look[part]}
        if force<1:mine-={negative.MONO}   # 약에서는 RGB 분리로 바꿉니다 (autopilot.decorate)
        for q in mine|hard:out.setdefault(q,[]).append(name)
    return out

def table():
    """[(묶음, [(이름, 칸 4개, 만드는 방법, 고르는 때)])]"""
    got=[found(k) for k in range(len(impact.FORCES))];picked={night.NAME,*(v for v in relation.WAYS.values() if v)};rows=[[] for _ in GROUPS]
    for name,group,mark,how,when in BASIC:rows[group].append((name,[mark]*len(got),how,when))
    def cell(name,g):
        if name in picked:return PICK
        moods=g.get(name,());return NO if not moods else ALL if len(moods)==len(autopilot.LOOKS) else '·'.join(moods)
    for name in [*DOES,*(q for q in effects.NAMES if q not in DOES and any(q in g for g in got))]:   # 설명을 아직 쓰지 않은 효과도 표에는 나옵니다
        cells=[cell(name,g) for g in got];group,how,when=DOES.get(name,(1,'설명을 준비하고 있습니다.',''))
        if any(c!=NO for c in cells):rows[group].append((name,cells,how,when))
    return list(zip(GROUPS,rows))

def levels():
    """세기마다 달라지는 값 [(이름, 칸 4개, 설명)]. impact.py의 값을 그대로 씁니다."""
    n=range(len(impact.FORCES));usual=[[int((45+35*e)*(.65 if k<1 else 1)) for e in (0,1)] for k in n]   # autopilot.decorate와 같은 계산
    def zoom(k):v=sorted({impact.zoom(k,soft,e) for soft in (True,False) for e in (0,1)});return f'{v[0]}~{v[-1]}' if len(v)>1 else str(v[0])
    def on(k,text):return text if k>1 else NO
    return [('AI가 고를 수 있는 효과',[f'{len(found(k))}가지' for k in n],'직접 고르는 것과 기본 처리는 빼고 센 수입니다. 한 영상에 모두 나오지는 않습니다.'),
     ('박자 효과 세기',[f'{a}~{b}' for a,b in usual],'음악이 셀수록 큰 값을 씁니다.'),
     ('장면 전환 세기',[f'{min(100,a+15)}~{min(100,b+15)}' for a,b in usual],'세기가 강할수록 전환도 더 자주 넣습니다.'),
     ('비트 줌',[zoom(k) for k in n],'메인 화면의 비트 줌이 더 작으면 그 값까지만 씁니다.'),
     ('충격을 넣는 비트',[on(k,f'최대 {impact.SHARE[k]:.0%}') for k in n],'저음이 갑자기 커지는 비트부터 고릅니다.'),
     ('겹치는 충격 수',[on(k,f'{impact.LAYERS[k]}~{impact.LAYERS[k]+1}개') for k in n],'음악이 가장 크게 터지는 곳(최대 2곳)에서 하나 더 겹칩니다.'),
     ('충격 세기',[f'최대 {impact.POWER[k][1]}' if k>1 else NO for k in n],f'한 번에 {impact.LONG}초를 넘지 않습니다. 거울 타일은 차를 알아볼 수 있게 {impact.MILD[aefx.TILE]}까지만 씁니다.'),
     ('번쩍이는 효과 간격',[NO if v is None else f'{v:g}초 이상' for v in impact.GAP],'차 배경 반전, 바퀴 차 배경 점등, 푸른 네거티브 사이의 시간입니다.')]

ORDER=(
 ('AI가 효과를 고르는 순서',None),
 ('1. 분위기를 정합니다','고른 장르(또는 영상을 보고 추천한 장르)에 따라 질주, 네온, 시네마 중 하나가 됩니다. 분위기마다 쓸 수 있는 효과가 다릅니다. 퐁크, 트랩, 록 같은 장르는 질주, 하우스와 사이버는 네온, 로파이와 시네마틱은 시네마입니다.'),
 ('2. 음악을 잽니다','클립마다 소리 크기와 저음 비트가 있는지 잽니다. 소리가 센 클립에는 박자 효과를, 약한 클립에는 빛 훑기 같은 조용한 효과를 넣거나 비워 둡니다. 비트가 없는 구간에는 줌과 흔들림도 넣지 않습니다.'),
 ('3. 장면을 잽니다','이 PC의 AI가 차의 자리와 크기, 차 전체가 보이는지를 찾습니다. 화면이 움직이는 방향과 빠르기, 밝기, 색도 함께 잽니다.'),
 ('4. 점수가 가장 높은 효과를 씁니다','효과마다 어울리는 장면에 점수를 줍니다. 예를 들어 옆으로 빨리 움직이면 배경 질주와 휩 팬의 점수가 올라갑니다. 방금 썼거나 많이 쓴 효과는 점수를 깎아 같은 효과가 되풀이되지 않게 합니다.'),
 ('5. 컷 사이의 전환을 정합니다','앞뒤 두 장면이 얼마나 비슷한지, 음악이 커지는지를 보고 점수를 매깁니다. 점수가 낮으면 전환 없이 바로 자릅니다. 전환 다음 컷은 대개 비워 둡니다.'),
 ('6. 강과 울트라강은 큰 비트에 충격을 더합니다','저음이 갑자기 커지는 비트를 찾아 어울리는 충격 묶음 중 하나를 무작위로 골라 짧게 겹칩니다. 직전에 쓴 묶음은 피합니다.'),
 ('7. 번쩍임을 정리합니다','눈이 아프지 않게 번쩍이는 효과가 너무 가까우면 빼거나 간격을 둡니다.'),
 ('알아 두면 좋은 점',None),
 ('음악이 잔잔하면 한 단계 낮춥니다','저음이 약한 음악에서는 강은 중으로, 울트라강은 강으로 만듭니다. 완성 안내에 표시합니다.'),
 ('메인 화면 설정을 지킵니다','흔들림을 끄면 카메라 흔들림, 좌우 스윙, 충격파, 화면 강타를 쓰지 않습니다. 비트 줌이 0이면 화면이 튀거나 번쩍이는 박자 효과를 모두 뺍니다. 빠진 자리에는 흑백 펄스나 빛 번짐처럼 조용한 효과가 대신 나올 수 있습니다.'),
 ('OpenAI나 Claude를 골라도 효과는 이 규칙으로 정합니다','외부 AI는 장르, 문구, 장면 순서, 가사만 정합니다.'),
 ('만드는 방법','효과는 미리 만든 영상을 붙이는 것이 아니라, 원본 프레임의 점 위치와 밝기, 색을 한 장씩 계산해 그립니다. 완성한 뒤 타임라인 편집에서 클립마다 바꾸거나 지울 수 있습니다.'))

TABLE,HOW='세기별 효과 표','AI가 고르는 방법'
class Guide:
 def __init__(self,win):
  self.parent=win;w=self.w=tk.Toplevel(win);w.title('BeatCut   /   AI 자동 완성 효과 안내');w.configure(bg=P,padx=20,pady=16);w.transient(win)
  self.page=tk.StringVar(value=TABLE);Choice(w,self.page,[(k,k) for k in (TABLE,HOW)],size=13).pack(anchor='w')
  self.note=tk.Label(w,font=(F,11),bg=P,fg=M,anchor='w',justify='left');self.note.pack(fill='x',pady=(8,6))
  small(w,'닫기',self.close).pack(side='bottom',anchor='e',pady=(10,0))
  # 글자 크기는 화면 배율에 따라 달라지므로 칸 너비를 글자로 재서 정합니다
  wide=lambda s,size=12,weight='bold':tkfont.Font(root=w,family=F,size=size,weight=weight).measure(s);first=wide('AI가 고를 수 있는 효과')+18;cell=wide('질주·네온')+22
  tabs=[];x=first
  for _ in impact.FORCES:tabs+=[x+cell//2,'center'];x+=cell
  self.x=x+12;tabs+=[self.x,'left'];box=tk.Frame(w,bg=BG);box.pack(fill='both',expand=True)
  base=dict(font=(F,12),bg=BG,fg=T,relief='flat',bd=0,padx=14,wrap='word',cursor='arrow',highlightthickness=0,tabs=tuple(tabs),width=1)
  # 스크롤해도 세기 이름이 보이도록 제목 줄은 따로 둡니다
  bar=ttk.Scrollbar(box);bar.pack(side='right',fill='y');self.head=tk.Text(box,height=1,pady=8,**base);self.head.insert('1.0','\t'.join(('효과',*impact.FORCES,'화면을 만드는 방법')));self.head.config(font=(F,12,'bold'),fg=A,state='disabled')
  t=self.t=tk.Text(box,height=24,pady=6,yscrollcommand=bar.set,**base);bar.config(command=t.yview);t.pack(side='bottom',fill='both',expand=True)
  for tag,o in dict(group=dict(font=(F,14,'bold'),foreground=A,spacing1=14,spacing3=6),row=dict(lmargin2=self.x,spacing1=5,spacing3=1),when=dict(lmargin2=self.x,foreground=M,font=(F,11),spacing3=5),odd=dict(background='#171c22'),
   name=dict(font=(F,12,'bold')),on=dict(foreground=A),some=dict(foreground='#ffc46b'),pick=dict(foreground='#7fd4ff'),no=dict(foreground='#5a6672'),title=dict(font=(F,13,'bold'),spacing1=10,spacing3=2),body=dict(spacing3=4)).items():t.tag_configure(tag,**o)
  box.config(width=self.x+wide('가'*38,12,'normal')+50,height=t.winfo_reqheight()+self.head.winfo_reqheight());box.pack_propagate(False)
  self.page.trace_add('write',lambda *_:self.show());w.bind('<Escape>',lambda e:self.close());w.protocol('WM_DELETE_WINDOW',self.close);self.show();center(w,win);w.grab_set();w.focus_set()
 def close(self):self.w.destroy();self.parent.grab_set();self.parent.focus_set()
 def show(self):
  t=self.t;t.config(state='normal');t.delete('1.0','end');on=self.page.get()==TABLE
  if on:self.head.pack(side='top',fill='x',before=t);self.rows()
  else:self.head.pack_forget();self.order()
  self.note.config(text=f'{ALL} 모든 분위기에서 나올 수 있음     질주 · 네온 · 시네마  장르가 그 분위기일 때만     {PICK}  직접 골랐을 때만     {NO} 나오지 않음' if on else '효과는 정해 둔 규칙으로 이 PC에서 고릅니다.')
  t.config(state='disabled');t.yview_moveto(0)
 def line(self,n,name,cells,how,when=''):
  """표의 한 줄. 긴 설명은 마지막 칸 안에서 줄을 바꿉니다."""
  t=self.t;odd=('odd',) if n%2 else ();t.insert('end',name,('row','name',*odd))
  for c in cells:t.insert('end','\t',('row',*odd));t.insert('end',c,('row',{ALL:'on',NO:'no',PICK:'pick'}.get(c,'some'),*odd))
  t.insert('end','\t'+how+'\n',('row',*odd))
  if when:t.insert('end','\t'*(len(cells)+1)+'고르는 때: '+when+'\n',('when',*odd))
 def rows(self):
  self.t.insert('end','세기마다 달라지는 것\n','group')
  for n,r in enumerate(levels()):self.line(n,*r)
  for group,rows in table():
   self.t.insert('end',group+'\n','group')
   for n,r in enumerate(rows):self.line(n,*r)
 def order(self):
  for name,text in ORDER:
   self.t.insert('end',name+'\n','title' if text else 'group')
   if text:self.t.insert('end',text+'\n','body')
