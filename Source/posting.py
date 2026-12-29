"""완성한 쇼츠를 올릴 때 쓸 문구를 추천합니다: 틱톡 제목, 유튜브 제목 · 설명 · 해시태그 · 태그.

이 PC에서는 차 이름과 음악 장르에 맞춰 준비된 문구에서 고르고, OpenAI나 Claude를 고르면 장면 사진을 보고 새로 씁니다.
두 방법 모두 같은 모양의 결과(dict)를 돌려줍니다: tiktok, youtube(제목 후보 목록), about(설명), hashtags, tags
"""
import json,random,re
from pathlib import Path
import autopilot,director
from music import PRESETS

LANGS=('한국어','영어')
TITLE,ABOUT,TAGS,HASH=100,5000,500,5   # 유튜브 제목 · 설명 · 태그 칸의 최대 길이, 해시태그 수(틱톡은 한 게시물에 5개까지)
# 장르 이름에 든 말 -> 검색에 쓰는 영어 이름. 앞에 있는 것이 먼저입니다.
MUSIC=(('드리프트 퐁크','drift phonk'),('브라질리언 퐁크','brazilian phonk'),('퐁크','phonk'),('슬랩 하우스','slap house'),('딥 하우스','deep house'),('하우스','house music'),('테크노','techno'),('트랜스','trance'),('퓨처 베이스','future bass'),
 ('드럼앤베이스','drum and bass'),('트랩','trap'),('로파이','lofi'),('시네마틱','cinematic'),('힙합','hiphop'),('EDM','edm'),('록','rock'),('선셋','synthwave'),('앰비언트','ambient'),('칠','chill'),('레인','lofi'),('드림','chill'),('사이버','cyberpunk'))
# 차 이름에 이 말이 있으면 다른 언어의 이름도 태그에 넣습니다.
BRANDS=dict(bmw='비엠더블유',benz='벤츠',mercedes='벤츠',audi='아우디',porsche='포르쉐',ferrari='페라리',lamborghini='람보르기니',hyundai='현대차',kia='기아',genesis='제네시스',tesla='테슬라',toyota='토요타',nissan='닛산',honda='혼다',ford='포드',mustang='머스탱',volvo='볼보',mclaren='맥라렌',lexus='렉서스',mini='미니쿠퍼')
# {car}에는 차 이름이 들어갑니다. 영상에 없는 내용을 말하지 않도록 장소나 시간은 쓰지 않습니다.
TITLES={'한국어':{
  '질주':('{car}, 볼륨 키우고 보세요 🔊','눈 깜빡이면 놓치는 {car} 🔥','심장이 먼저 반응하는 {car}','{car}, 이 비트에 이 조합은 반칙','등장부터 분위기 끝난 {car}','{car} 좋아하면 끝까지 보게 됩니다'),
  '네온':('{car}, 리듬을 타기 시작했다 🎧','비트 위를 달리는 {car} ✨','{car} + 이 노래 = 무한 반복','이어폰 끼고 보는 {car} 🎧','{car}, 박자에 딱 맞는 순간들','한 번 보면 또 보게 되는 {car}'),
  '시네마':('{car}, 말없이 봐도 좋은 디자인','영화처럼 담은 {car} 🎬','{car}, 선 하나까지 예쁜 차','천천히 볼수록 빠져드는 {car}','{car}의 분위기를 그대로 담았습니다','오늘의 드림카, {car}')},
 '영어':{
  '질주':('{car}. Volume up 🔊','Blink and you miss it: {car} 🔥','{car} hits different on this beat','POV: your heart picked {car}','Wait for the drop 🔥 {car}','You will watch {car} twice'),
  '네온':('{car} riding the beat 🎧','{car} + this song = on repeat ✨','Headphones on for {car} 🎧','Every cut on beat: {car}','{car} in perfect rhythm','Just one more loop of {car}'),
  '시네마':('{car}. Design that speaks for itself','{car}, like a movie scene 🎬','Every line of {car}','The longer you look: {car}','The mood of {car}','Dream car of the day: {car}')}}

def genre_of(video,now=None):
    """영상을 만들 때 쓴 장르. 영상 옆의 기록(json)에서 읽고, 기록이 없으면 now입니다. 모르면 None입니다."""
    s=now
    try:s=json.loads(Path(video).with_suffix('.json').read_text(encoding='utf-8')).get('style',now) if video else now
    except (OSError,ValueError,AttributeError):pass
    return s if isinstance(s,str) and s in PRESETS else None

def line(v,most):return ' '.join(str(v or '').replace('<','').replace('>','').split())[:most].strip()   # 유튜브는 < > 를 받지 않습니다

def unique(rows):
    """대소문자만 다른 것도 같은 것으로 보고 한 번만 남깁니다."""
    seen={};[seen.setdefault(r.casefold(),r) for r in rows if r];return list(seen.values())

def hashtags(rows):return unique(re.sub(r'[^\w]','',str(r)) for r in rows)

def tags(rows):
    """유튜브 태그 칸에 넣을 글. 쉼표로 나누고 500자를 넘지 않습니다. 띄어쓰기가 있는 태그는 따옴표 2자를 더 셉니다."""
    out=[];size=0
    for r in unique(line(str(r).replace(',',' ').replace('#',' ').replace('"',''),60) for r in rows):
        need=len(r)+(2 if ' ' in r else 0)+(1 if out else 0)
        if size+need>TAGS:break
        out.append(r);size+=need
    return ', '.join(out)

def words(car,topic,genre,lang):
    """차 이름, 내용, 장르에서 만든 (해시태그, 태그). 앞에 있을수록 중요합니다."""
    english=next((e for k,e in MUSIC if genre and k in genre),'');topics=[t.strip() for t in re.split(r'[,·/\n]',topic) if t.strip()]
    # Mercedes-AMG처럼 붙임표로 이어진 이름에서도 브랜드를 찾습니다.
    parts=car.split();known=[b for k,b in BRANDS.items() if k in re.split(r'[\s-]+',car.casefold())] if lang==LANGS[0] else []
    ko=lang==LANGS[0]
    first=[car,parts[0] if len(parts)>1 else '']
    hash_=[*first,'자동차' if ko else 'cars',english or 'caredit',*[t for t in topics if len(t)<=15],'caredit','드림카' if ko else 'carsoftiktok','carlover']
    many=[*first,*known,*([f'{car} 영상',f'{car} 쇼츠'] if ko and car else [f'{car} edit',f'{car} shorts'] if car else []),*topics,*(['자동차','자동차 쇼츠','자동차 영상','자동차 편집','드림카','차스타그램'] if ko else []),
          'car edit','car shorts','cars','car video','dream car',*([english,f'{english} car edit'] if english else []),'car music video']
    return hash_,many

def suggest(car,topic,genre,lang,rng=random):
    """이 PC에서 만드는 추천. 외부로 아무것도 보내지 않습니다."""
    ko=lang==LANGS[0];name=car or ('이 차' if ko else 'this car');sets=TITLES[lang];rows=list(sets[autopilot.mood(genre)] if genre else sum(sets.values(),()));rng.shuffle(rows)
    titles=[t.format(car=name) for t in rows];titles=[t[:1].upper()+t[1:] for t in titles];kind=genre.split(' (')[0] if genre else '';english=next((e for k,e in MUSIC if genre and k in genre),'')
    tail=(f' | {kind} 자동차 쇼츠' if kind else ' | 자동차 쇼츠') if ko else f' | {english} car edit' if english else ' | car edit'
    if ko:about=f"{car or '자동차'} 영상을 {kind+' ' if kind else ''}음악에 맞춰 편집했습니다.\n"+(topic+'\n' if topic else '')+'\n마음에 드셨다면 좋아요와 구독 부탁드립니다.\n다음에 보고 싶은 차는 댓글로 알려 주세요.'
    else:about=f"{car or 'Cars'}, cut to the beat{' of '+english if english else ''}.\n"+(topic+'\n' if topic else '')+'\nLike and subscribe if you enjoyed it.\nWhich car should be next? Tell me in the comments.'
    h,t=words(car,topic,genre,lang);return tidy(dict(tiktok=titles,youtube=[x+tail for x in titles],about=about,hashtags=h,tags=t))

def tidy(d):
    """추천을 각 사이트의 제한에 맞춥니다. 비어 있으면 KeyError나 ValueError가 납니다."""
    out=dict(tiktok=unique(line(x,150) for x in d['tiktok']),youtube=unique(line(x,TITLE) for x in d['youtube']),about=str(d['about']).replace('<','').replace('>','').strip()[:1500],hashtags=hashtags(d['hashtags']),tags=tags(d['tags']))
    if not all(out.values()):raise ValueError('추천을 읽지 못했습니다. 다시 시도하세요.')
    return out

def boxes(d,n):
    """화면의 네 칸에 들어갈 글. n = 몇 번째 제목 후보인지"""
    mine=[h for h in d['hashtags'] if h.casefold()!='shorts'];mark=lambda rows:' '.join('#'+h for h in rows)
    return dict(tiktok=d['tiktok'][n%len(d['tiktok'])]+'\n'+mark(mine[:HASH]),youtube=d['youtube'][n%len(d['youtube'])],about=d['about']+'\n\n'+mark(mine[:HASH-1]+['shorts']),tags=d['tags'])   # 유튜브 해시태그는 설명 끝에 씁니다

def advise(name,video,info,car,topic,genre,lang):
    """외부 AI에 영상 사진을 보내고 추천을 받습니다. (추천, 요금 달러)를 돌려줍니다."""
    pics=[r[2] for r in director.pictures([video],info)];many=dict(type='array',items=dict(type='string'))
    fields=dict(tiktok=many,youtube=many,about=dict(type='string'),hashtags=many,tags=many)
    text=(f'The {len(pics)} numbered pictures are moments of one finished short car video for TikTok and YouTube Shorts. Suggest the texts for uploading it. Write in {"Korean" if lang==LANGS[0] else "English"}.\n'
      'tiktok: four different titles of at most 60 characters that make people watch to the end. No hashtags in them.\n'
      'youtube: four different titles of at most 70 characters with the words people search for near the beginning. No hashtags in them.\n'
      'about: a YouTube description of 2 to 4 short lines, with a natural question for the comments. No hashtags and no links.\n'
      f'hashtags: exactly {HASH} single hashtags without #, the most specific first, a mix of Korean and English when writing Korean.\n'
      'tags: 12 to 18 search terms for the separate tag field of YouTube, the most specific first.\n'
      'Say only what is visible or given below. Do not promise what the video does not show. Never write number plates or names of people. '
      +('' if car else 'Do not name a car model unless you are sure. ')
      +(f'\nCar, given by the user: {car[:80]}' if car else '')+(f'\nAbout the video, given by the user: {topic[:350]}' if topic else '')+(f'\nMusic: {PRESETS[genre][-1]}' if genre else ''))
    d,cost=director.request(name,text,pics,dict(type='object',properties=fields,required=list(fields),additionalProperties=False))
    try:return tidy(d),cost
    except (KeyError,TypeError):raise ValueError(f'{name}의 답을 읽지 못했습니다. 다시 시도하세요.') from None
