"""실행 취소와 다시 실행 뒤에 어느 클립을 보여 줄지 정합니다. 화면은 timeline_ui.py에 있습니다.
기록 한 칸은 timeline_ui의 state()이고, 마지막 칸에는 그때 선택한 클립 (주 클립, 선택한 모두)이 들어 있습니다."""
import timeline

SEL=6   # 기록에서 선택한 클립이 든 자리. 그 앞까지가 편집 내용입니다.
TIMED=(('titles','a'),('films','a'),('sounds','at'))   # 시간 위치가 있는 줄과, 시작 프레임의 이름

def same(a,b):
    """선택만 다르고 편집 내용은 같은지"""
    return a[:SEL]==b[:SEL]

def changed(new,old):
    """old와 달라진 new의 클립 번호. 개수가 다르면 앞뒤의 같은 클립을 뺀 가운데입니다."""
    if len(new)==len(old):return [n for n,(a,b) in enumerate(zip(new,old)) if a!=b]
    least=min(len(new),len(old));lo=hi=0
    while lo<least and new[lo]==old[lo]:lo+=1
    while hi<least-lo and new[-1-hi]==old[-1-hi]:hi+=1
    return list(range(lo,len(new)-hi))

def moved(new,old,i):
    """old의 클립 i를 끌어 순서만 바꿨다면 new에서의 번호, 아니면 None. 박자 길이에 따라 구간은 조금 달라질 수 있습니다."""
    diff=changed(new,old)
    if len(new)!=len(old) or len(diff)<2 or i not in (diff[0],diff[-1]):return None
    j=diff[-1] if i==diff[0] else diff[0]
    key=lambda s:(s['file'],s['slots'],s.get('effects'),s.get('speed'));order=[key(s) for s in old];order.insert(j,order.pop(i))
    mid=lambda s:s['start']+s['frames']/2;far=lambda n:abs(mid(new[n])-mid(old[i]))
    if order!=[key(s) for s in new]:return None
    return j if key(new[i])!=key(old[i]) or far(j)<far(i) else None

def moment(new,old):
    """제목, 추가 장면, 효과음 가운데 달라진 줄의 시작 프레임, 없으면 None"""
    for k,at in TIMED:
        a,b=new.get(k,[]),old.get(k,[])
        for r in [r for r in a if r not in b]+[r for r in b if r not in a]:return r[at]
    return None

def spot(new,old,picked,redo=False):
    """old에서 new로 바꾼 뒤 선택할 (주 클립, 선택한 모두). picked는 그 편집을 할 때의 선택입니다. None이면 지금 선택을 둡니다."""
    a,b=new[0],old[0];i,many=picked;many=set(many);diff=changed(a,b);last=len(a)-1
    if a==b:
        k=moment(new[4],old[4])
        if k is not None:
            n=timeline.at(dict(new[4],shots=a),max(0,min(new[4]['marks'][-1]-1,k)));return n,{n}
        if new[1:5]==old[1:5]:return None   # 이퀄라이저처럼 클립과 관계없는 편집
    elif redo:
        j=moved(a,b,i)
        if j is not None:i=j;many={j}
        elif len(a)>len(b):i=diff[0];many=set(diff)          # 새로 나뉘거나 붙은 클립
        elif len(a)<len(b):                                  # 지운 자리의 클립
            gone=changed(b,a);i=min(many) if i in gone else gone[0];many={i}
        elif i not in diff:i=diff[0];many={i}
    elif diff and i not in diff:i=diff[0];many={i}           # 선택하지 않은 클립을 바꾼 편집
    i=max(0,min(last,i));return i,{n for n in many if n<=last}|{i}
