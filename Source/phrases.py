"""Example requests for ElevenLabs. The Korean text explains the feeling and the English text is what is sent."""
import tkinter as tk
from translate import korean

LIMIT=400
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

class Examples:
    """Menu button that puts an example into the request, and a button that clears it."""
    def __init__(self,app,row,small,say):
        self.app=app;self.say=say;f=('맑은 고딕',14)
        small(row,'지우기',self.clear).pack(side='right')
        b=tk.Menubutton(row,text='예제 문구 고르기  ▾',font=(*f,'bold'),bg='#2c343e',fg='#a6f4a1',activebackground='#385444',activeforeground='#a6f4a1',padx=11,pady=6,relief='flat',cursor='hand2');b.pack(side='right',padx=6)
        self.menu=b.menu=tk.Menu(b,tearoff=False,font=f);b.config(menu=self.menu)
        for title,rows in EXAMPLES:
            part=tk.Menu(self.menu,tearoff=False,font=f);self.menu.add_cascade(label=title,menu=part)
            for r in rows:part.add_command(label=r[0],command=lambda r=r:self.add(r))
    def add(self,example):
        a=self.app;text,english=joined(a.extra.get(),a.extra_en.get(),example)
        if max(len(text),len(english))>LIMIT:self.say(f'{LIMIT}자를 넘어서 넣지 않았습니다. 내용을 줄이거나 지우기를 눌러 주세요.');return
        # Writing the Korean text clears the old English, so the English goes in second.
        a.extra.set(text);a.extra_en.set(english)
    def clear(self):self.app.extra.set('');self.app.extra_en.set('')
