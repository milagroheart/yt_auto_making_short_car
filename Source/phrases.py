"""추가 요청에 넣을 수 있는 영어 문장과 단어. 한국어는 뜻이고 영어가 AI에 보내집니다. 설명서 창은 phrase_ui.py입니다."""
from main_ui import small
from translate import korean

LIMIT=400
# 여러 표현을 묶은 문장. 하나만 넣어도 됩니다
EXAMPLES=[
 ('멜로디와 전개',[
  ('길게 이어지는 보컬 멜로디, 조용한 시작, 점점 고조, 강한 드롭, 후반부 변주','memorable 8-bar vocal melody, evolving chords, quiet intro, build-up, powerful drop, melodic variation in the second half'),
  ('묻고 답하듯 주고받는 두 멜로디','call and response between two melodies, each answer slightly different'),
  ('마지막에 한 음 높아지며 터지는 클라이맥스','key change up before the final drop, soaring climax'),
  ('귀에 맴도는 쉬운 후렴','simple catchy hook that is easy to hum, uplifting chorus')]),
 ('분위기',[
  ('성스럽고 웅장한 합창','ethereal choir, cathedral reverb, sacred atmosphere, slow majestic chords'),
  ('밤거리를 달리는 몽환적인 느낌','dreamy night drive, neon city mood, wide airy synth pads'),
  ('영화 예고편처럼 웅장하게','epic cinematic trailer, huge drums, rising strings and brass'),
  ('쓸쓸하고 감성적인 느낌','melancholic and emotional, soft piano, intimate breathy voice'),
  ('여름 해변처럼 밝고 시원하게','bright summer beach feeling, tropical plucks, happy and fresh')]),
 ('자동차 · 비트',[
  ('강한 저음과 묵직한 드롭','huge sub bass, hard hitting drop, punchy kick'),
  ('질주하는 긴장감','high speed chase tension, driving bassline, relentless rhythm'),
  ('카우벨이 들어간 거친 드리프트 느낌','gritty drift phonk, distorted 808, cowbell melody'),
  ('고급 세단처럼 세련되고 차분하게','luxury car commercial, sleek and elegant, minimal deep groove')]),
 ('색다른 악기',[
  ('가야금 같은 동양 현악기','plucked Asian zither accents, modern electronic beat'),
  ('바이올린과 전자음의 만남','expressive violin lead over electronic drums'),
  ('80년대 신스 복고풍','retro 80s synthwave, analog synths, gated reverb drums')])]

def joined(have,english,example):
    """New Korean and English texts after adding an example to what is already written."""
    have,english=have.strip(),english.strip()
    # A Korean request that is not translated yet must not be lost, so the English stays empty until it is translated.
    sent=english or ('' if korean(have) else have);ready=not have or bool(sent)
    return (have+', ' if have else '')+example[0],((sent+', ' if sent else '')+example[1]) if ready else ''

# 짧은 표현. 문장에 하나씩 더해 씁니다
WORDS=[
 ('힘 · 저음',[
  ('묵직한 킥','punchy kick'),('가슴을 울리는 깊은 저음','deep sub bass'),('길게 끄는 808 저음','long sustained 808 bass'),('찌그러진 거친 저음','distorted bass'),
  ('크고 꽉 찬 드럼','big hard-hitting drums'),('날카로운 스네어','sharp snare'),('빠른 하이햇','fast rolling hi-hats'),('갑자기 터지는 드롭','sudden heavy drop'),
  ('공격적이고 강렬하게','aggressive, high energy'),('두껍고 넓은 소리','thick wide wall of sound')]),
 ('전개',[
  ('조용한 시작','quiet intro'),('드럼 없는 시작','intro without drums'),('점점 고조','slow build-up'),('드롭 직전에 잠깐 멈춤','short silence before the drop'),
  ('중간에 쉬어 가는 부분','stripped-back breakdown'),('더 커지는 두 번째 드롭','bigger second drop'),('후반부 변주','melodic variation in the second half'),('깔끔하게 끝남','clean ending'),('점점 작아지며 끝남','fade out')]),
 ('분위기',[
  ('어둡게','dark'),('신비롭게','mysterious'),('긴장감 있게','tense, suspenseful'),('웅장하게','epic, cinematic'),('몽환적으로','dreamy, atmospheric'),
  ('신나게','uplifting, energetic'),('차분하게','calm, relaxed'),('쓸쓸하게','melancholic'),('고급스럽게','sleek, elegant'),('당당하게','confident, powerful')]),
 ('악기',[
  ('카우벨 멜로디','cowbell melody'),('피아노','soft piano'),('신스 리드','bright synth lead'),('넓게 깔리는 신스','wide airy synth pads'),('전자 기타','distorted electric guitar'),
  ('어쿠스틱 기타','acoustic guitar'),('현악기','soaring strings'),('브라스','bold brass hits'),('바이올린','expressive violin'),('종소리','dark bells'),('합창','ethereal choir')]),
 ('소리의 질감',[
  ('느리고 울리는 느낌','slowed and reverb'),('넓은 공간의 울림','large hall reverb'),('카세트처럼 낡은 소리','lo-fi tape texture'),('깨끗하고 또렷하게','clean, crisp mix'),
  ('양옆으로 넓게','wide stereo'),('킥에 맞춰 출렁이는 소리','sidechain pumping'),('테이프가 멈추는 효과','tape stop effect'),('올라가는 효과음','rising sweep before the drop')]),
 ('장르 색',[
  ('드리프트 퐁크','drift phonk'),('브라질리언 퐁크','Brazilian phonk'),('트랩','trap'),('하우스','deep house'),('테크노','driving techno'),('신스웨이브','80s synthwave'),('하드스타일','hardstyle'),('영화 예고편','cinematic trailer music')])]

# 설명서 위에 보이는 쓰는 법
TIPS=(
 '쉼표로 이어서 3~6개쯤 넣으세요. 앞에 적은 것이 중심이 되도록 중요한 것부터 넣습니다.',
 'calm과 aggressive처럼 반대되는 말은 함께 쓰지 마세요.',
 '장르, BPM, 길이, 목소리는 위의 곡 설정과 02에서 정합니다. 가수나 곡 이름은 적지 마세요.')

class Examples:
    """설명서를 여는 단추와 추가 요청을 비우는 단추."""
    def __init__(self,app,row,host):
        self.app=app;self.host=host
        small(row,'지우기',self.clear,size=11).pack(side='right')
        small(row,'영어 문구 설명서',self.open,'#a6f4a1',11,True).pack(side='right',padx=6)
    def open(self):
        from phrase_ui import Guide
        return Guide(self,self.host)
    def add(self,example):
        """고른 문구를 추가 요청 뒤에 붙입니다. 결과를 알려 주는 글을 돌려줍니다."""
        a=self.app;have=a.extra_en.get().strip() or a.extra.get().strip()
        if example[1].casefold() in [p.strip().casefold() for p in have.split(',')] or (',' in example[1] and example[1] in have):return '이미 들어 있는 문구입니다.'
        text,english=joined(a.extra.get(),a.extra_en.get(),example)
        if max(len(text),len(english))>LIMIT:return f'{LIMIT}자를 넘어서 넣지 않았습니다. 내용을 줄이거나 지우기를 눌러 주세요.'
        # Writing the Korean text clears the old English, so the English goes in second.
        a.extra.set(text);a.extra_en.set(english)
        return '넣었습니다 · '+example[1] if english else '한국어 칸에 넣었습니다. 먼저 적은 한국어가 있으니 영어로 번역하기를 눌러 주세요.'
    def clear(self):self.app.extra.set('');self.app.extra_en.set('')
