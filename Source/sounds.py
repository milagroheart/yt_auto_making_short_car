"""Sounds that take the lead in background music: voices, animals and sounds that do not exist.

The Korean name is shown and saved in the project, the English text goes to ACE-Step or ElevenLabs."""
import random

GENRE,NONE,NEW='장르에 맞춤','반주만','새로운 소리'
# English name and the syllables of a short repeated hook. The first three were always there and keep their request.
VOICES={'여성':('female',['Ah ah ah ah','Na na na na','Ah ah ah ah','Hey hey']),
 '남성':('male',['Oh oh oh oh','Hey hey','Oh oh oh oh','Hey hey']),
 '남녀':('female and male',['Hey hey hey hey','Oh oh oh oh','Na na na na','Oh oh oh oh']),
 '합창단':('epic choir',['Ah ah ah ah','Oh oh oh oh','Ah ah ah ah','Oh oh']),
 '오페라':('operatic soprano',['Ah ah ah ah','La la la la','Ah ah ah ah','Oh oh']),
 '로봇':('robotic vocoder',['Da da da da','Oh oh oh oh','Da da da da','Hey hey']),
 '속삭임':('breathy whispered',['Ha ha ha ha','Hoo hoo','Ha ha ha ha','Shh shh']),
 '저음 목노래':('Tuvan throat singing',['Ohm ohm ohm ohm','Oh oh oh oh','Ohm ohm ohm ohm','Uh uh']),
 '비트박스':('human beatbox',['Boom ka boom boom ka','Tss ka tss ka','Boom ka boom boom ka','Brr ka ka'])}
PLAIN=('여성','남성','남녀')
ANIMALS={'늑대':'wolf howls','고양이':'cat meows','강아지':'dog barks','사자':'lion roars','독수리':'eagle screeches','작은 새':'songbird chirps','부엉이':'owl hoots','고래':'whale songs','돌고래':'dolphin clicks and whistles','말':'horse neighs','코끼리':'elephant trumpeting','개구리':'frog croaks'}
# 기계음과 그 밖의 소리. 동물처럼 악기로 쓰이도록 AI에게 말로 설명합니다
MACHINES={'엔진':'roaring car engine revs','터보':'turbo spool and blow-off valve hiss','타이어':'screeching tires','로봇 기계음':'robotic servo motors and beeps','공장 기계':'heavy factory machine clanks','금속 타격':'metallic hammer hits','레이저':'laser zaps','사이렌':'wailing siren','기차':'steam train chugs and whistle','헬리콥터':'chopping helicopter rotor','오토바이':'motorcycle revs','옛날 게임기':'8-bit arcade game bleeps','시계':'ticking clockwork','전기 불꽃':'crackling electric sparks'}
OTHERS={'천둥':'thunder cracks','빗소리':'falling rain','파도':'crashing ocean waves','바람':'howling wind','불':'crackling fire','물방울':'echoing water drops','종소리':'ringing bells','심장 박동':'deep heartbeat','박수':'crowd hand claps','함성':'cheering stadium crowd','웃음소리':'human laughter','아기 웃음':'giggling baby','휘파람':'human whistling','매미':'buzzing cicadas'}
DESCRIBED={**ANIMALS,**MACHINES,**OTHERS}   # 영어 설명만으로 부탁하는 소리 전부
# A sound that does not exist: a living thing, a material and a way to change them. 12 x 12 x 10 = 1440 mixes.
LIVING={'늑대 울음':'a wolf howl','고래 노래':'a whale song','고양이 울음':'a cat meow','사자 포효':'a lion roar','돌고래 휘파람':'a dolphin whistle','부엉이 소리':'an owl hoot','매미 울음':'a cicada buzz','사람 숨소리':'a human breath','합창 목소리':'a choir voice','작은 발톱 소리':'tiny scurrying claws','벌 날갯짓':'bee wings','상상 속 공룡 소리':'an imagined dinosaur call'}
MATTER={'유리 종':'ringing glass bells','엔진 배기음':'a roaring car engine','번개':'crackling lightning','얼음 깨짐':'cracking ice','금속 스프링':'a bouncing metal spring','물방울':'water drops','첼로':'a bowed cello','레이저':'laser zaps','오래된 라디오':'old radio static','바람':'howling wind','자석 진동':'humming magnets','타이어 마찰음':'screeching tires'}
CHANGE={'거꾸로 재생':'played in reverse','아주 낮게':'pitched down very low','아주 높게':'pitched up very high','잘게 쪼개기':'granular and shattered','고무처럼 늘이기':'stretched and bending like rubber','로봇처럼':'robotic vocoder texture','물속처럼':'heard from under water','우주 메아리':'endless cosmic echo','떨림':'fast trembling pulses','거친 왜곡':'heavily distorted'}
PIECES=(LIVING,MATTER,CHANGE)
GROUPS={GENRE:[GENRE],'목소리':list(VOICES),'동물':list(ANIMALS),'기계음':list(MACHINES),'자연 · 기타':list(OTHERS),NEW:[NEW],NONE:[NONE]}
ALL=[GENRE,*PLAIN,NONE,*list(VOICES)[3:],*ANIMALS,NEW,*MACHINES,*OTHERS]

def group(name):return next((g for g,names in GROUPS.items() if name in names),GENRE)
def valid(recipe):
    p=recipe.split(' + ');return len(p)==3 and all(x in d for x,d in zip(p,PIECES))
def mix(old=''):
    """Another random recipe. It is saved as text, so the song that was heard and the paid one use the same sound."""
    while True:
        new=' + '.join(random.choice(list(d)) for d in PIECES)
        if new!=old:return new
def english(name,recipe=''):
    """Descriptions of an animal or a new sound."""
    if name in DESCRIBED:return [DESCRIBED[name]]
    a,b,c=(d[x] for x,d in zip((recipe if valid(recipe) else FIRST).split(' + '),PIECES))
    return [f'otherworldly creature sound made of {a} fused with {b}',c]
FIRST=' + '.join(next(iter(d)) for d in PIECES)
def lead(name,recipe,short):
    """How the sound is used in the music. It is played like an instrument, not left as background noise."""
    what=english(name,recipe)
    return what+[('this sound' if name==NEW else what[0])+' sampled and tuned as the lead instrument','short sliced hook of this sound repeated on the beat' if short else 'long flowing melody played with this sound']
