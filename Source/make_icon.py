"""BeatCut.ico를 그립니다: 스포츠카 옆모습과 그 위의 음악 막대. 모양을 바꾸려면 이 파일을 고쳐 다시 실행하세요. (Pillow 필요)
실행: python make_icon.py  ->  같은 폴더에 BeatCut.ico"""
from pathlib import Path
from PIL import Image,ImageDraw

BG='#101317';CAR='#a6f4a1';GLASS='#101317';BARS=('#38d6e8','#5fe3cd','#a6f4a1')   # 프로그램 화면과 같은 색
SIZES=(16,20,24,32,40,48,64,128,256)

def curve(points,n=14):
    """점들을 부드럽게 잇습니다 (Catmull-Rom)."""
    p=[points[0],*points,points[-1]];out=[]
    for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
        for i in range(n):
            t=i/n;out.append(tuple(.5*(2*b[k]+(c[k]-a[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t*t+(3*b[k]-a[k]-3*c[k]+d[k])*t**3) for k in (0,1)))
    return out+[points[-1]]

def draw(size):
    """작은 크기는 막대 수를 줄이고 창문과 휠 장식을 빼서 알아보기 쉽게 그립니다."""
    small=size<=24;q=8 if size<=64 else 4;k=size*q/256
    im=Image.new('RGBA',(size*q,size*q));d=ImageDraw.Draw(im)
    s=lambda pts:[(x*k,y*k) for x,y in pts]
    d.rounded_rectangle((0,0,size*q-1,size*q-1),54*k,fill=BG)
    # 음악 막대
    bars=[(52,40),(94,82),(136,58),(178,96)] if small else [(40,30),(66,58),(92,88),(118,62),(144,100),(170,74),(196,44)]
    w=26 if small else 16;floor=126
    for i,(x,h) in enumerate(bars):
        d.rounded_rectangle((x*k,(floor-h)*k,(x+w)*k,floor*k),w/2*k,fill=BARS[min(2,i*3//len(bars))])
    # 차체: 뒤(왼쪽)에서 앞(오른쪽)으로
    roof=curve([(16,172),(22,157),(52,151),(84,133),(118,127),(150,134),(180,154),(222,163),(240,177),(241,196)])
    d.line(s(roof),fill=BG,width=int(14*k),joint='curve')   # 막대와 차 사이의 틈
    d.polygon(s([*roof,(238,204),(18,204),(14,190)]),fill=CAR)
    if not small:
        d.polygon(s([*curve([(72,154),(92,142),(114,138)]),(114,156)]),fill=GLASS)
        d.polygon(s([(122,138),*curve([(122,138),(144,143),(166,157)]),(122,156)]),fill=GLASS)
    # 바퀴
    for x in (68,190):
        r=31 if small else 30
        d.ellipse(s([(x-r,204-r),(x+r,204+r)]),fill=BG)
        r=22;d.ellipse(s([(x-r,204-r),(x+r,204+r)]),fill=CAR if small else '#f3f5f7')
        r=9 if small else 14;d.ellipse(s([(x-r,204-r),(x+r,204+r)]),fill=BG)
        if not small:r=5;d.ellipse(s([(x-r,204-r),(x+r,204+r)]),fill=CAR)
    return im.resize((size,size),Image.LANCZOS)

if __name__=='__main__':
    images=[draw(n) for n in SIZES]
    images[-1].save(Path(__file__).with_name('BeatCut.ico'),format='ICO',sizes=[(n,n) for n in SIZES],append_images=images[:-1])
