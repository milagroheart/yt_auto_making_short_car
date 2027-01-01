"""도움말 창(help_ui.py)에 나오는 내용. 글을 고치거나 더할 때는 이 파일만 고칩니다.

AIS = 이 PC에서 쓰는 AI, PAID = 인터넷의 유료 AI, KEYS = 단축키, folders() = 폴더, CHANGES = 버전별 바뀐 점, SOURCES = 출처
새 버전을 만들면 version.py와 함께 CHANGES 맨 앞에 한 줄을 넣습니다.
"""
import carname,carzoom,car_ai,convert,hyper,link_save,local_song,plate,quality,sfx,shared,song
from music import DB,vault
from projects import ROOT
from tracks import BASE,MUSIC

INTRO=('AI 자동 완성은 대화형 AI가 아닙니다. 기본 설정(이 PC · 무료)에서는 MobileNetV2가 영상에 맞는 장르를 고르고 YOLO11n-seg가 차가 나오는 장면을 찾은 뒤, '
       '효과와 효과음, 제목은 BeatCut에 정해 둔 규칙으로 고릅니다. 구상하는 AI를 OpenAI나 Claude로 바꿨을 때만 외부 AI가 장르와 제목, 장면 순서를 제안합니다.')

def bytes_of(*paths):
    """파일이나 폴더가 실제로 차지하는 크기."""
    return sum(f.stat().st_size for p in paths for f in ([p] if p.is_file() else p.rglob('*') if p.is_dir() else ()) if f.is_file())

def one(path,need=''):
    """파일 하나로 된 AI의 (설치 여부, 차지하는 크기, 받을 크기, 위치)."""
    return path.is_file(),bytes_of(path),need,path

def qwen():
    """작사 AI는 4B, 8B, 14B 중 설치된 것만 셉니다."""
    have=[n for n in song.MODELS if song.available(n)]
    return bool(have),bytes_of(*map(song.model_path,have)),'',song.model_path('4B').parent,', '.join(have)

def gigas(n):return f'약 {n/1e9:.1f}GB'

# (이름, 하는 일, 쓰이는 곳, 설치 상태를 알아보는 함수, 없을 때 설명)
AUTO='처음 쓸 때 자동으로 받습니다.'
AIS=[
 ('MobileNetV2','영상 속 사물을 알아보고 차가 있는지 짐작합니다. 밝기와 움직임을 더해 어울리는 장르를 추천합니다.','장르 추천, 장면 배치의 AI 자동, AI 자동 완성',
  lambda:one(shared.find('models/mobilenetv2-7.onnx')),'없으면 밝기와 움직임만으로 추천합니다.'),
 ('YOLO11n-seg','화면에서 차 전체를 찾아 모양대로 오려 냅니다.','차가 나오는 장면 고르기, 차 확대 전환, 차 점프 전환, 배경 질주, 차 배경 반전, 바퀴 차 배경 점등, AI 자동 완성',lambda:one(carzoom.FILE),AUTO),
 ('BeatCut-CarParts-v1','헤드라이트, 후미등, 바퀴, 유리, 문 같은 차의 부품을 찾습니다.','AI 부품 자동 인식, 후미등 · 휠 전환, 바퀴 효과',
  lambda:(car_ai.MODEL.is_file(),bytes_of(car_ai.MODEL.parent),'',car_ai.MODEL),'자동으로 받지 않습니다. 아래 위치에 파일이 있어야 합니다.'),
 ('YOLOv9-t 번호판','번호판을 찾고, 차가 움직이면 따라갑니다.','타임라인 편집의 번호판 문구',lambda:one(plate.FILE,'약 8MB'),AUTO),
 ('Real-ESRGAN','작거나 흐린 영상을 크고 선명하게 만듭니다.','화질 보정의 AI 업스케일, 영상 변환',lambda:(quality.installed(),bytes_of(quality.HOME),'약 48MB',quality.HOME),'AI 업스케일이나 영상 변환을 쓸 때 설치합니다.'),
 ('RIFE','프레임 사이에 새 그림을 그려 넣어 움직임을 부드럽게 합니다(60fps, 120fps).','영상 변환',lambda:(convert.installed(),bytes_of(convert.HOME),'약 12MB',convert.HOME),'영상 변환에서 프레임을 늘릴 때 설치합니다.'),
 ('ACE-Step 1.5','가사가 있는 노래와 배경음악을 만듭니다.','노래 만들기',lambda:(local_song.installed(),bytes_of(local_song.HOME),gigas(local_song.need()),local_song.HOME),'노래 만들기 창에서 설치합니다.'),
 ('Qwen3 (4B · 8B · 14B)','노래 가사를 쓰고, 한국어로 적은 음악 요청을 영어로 번역합니다.','노래 만들기의 가사 창작과 추가 요청 번역, AI 자동 완성의 새 노래 가사',qwen,'자동으로 받지 않습니다. 아래 위치에 파일과 실행기가 있어야 합니다.'),
 ('Qwen3.5 9B','완성한 영상의 사진을 보고 차 이름을 알아냅니다.','업로드 문구의 차 이름 찾기',lambda:(carname.installed(),bytes_of(carname.HOME),gigas(carname.need()),carname.HOME),'업로드 문구 창의 단추로 설치합니다.'),
]
# (이름, 하는 일, 쓰이는 곳, API 키가 있는지)
PAID=[
 ('ElevenLabs','노래와 배경음악을 만들고, 목소리의 음색을 바꿉니다. 가사와 음악 설정을 보냅니다. 음색 변환에는 보컬 파일, 음색 등록에는 목소리 샘플, 들어 본 노래까지 넘기기에는 그 노래도 보냅니다.','음악의 ElevenLabs, AI 자동 완성의 새 노래',lambda:vault('eleven').exists() or DB.is_file()),
 ('OpenAI','영상의 작은 사진 최대 12장을 보고 장르, 제목, 장면 순서, 가사, 업로드 문구를 제안합니다.','AI 자동 완성과 업로드 문구에서 골랐을 때만',lambda:vault('openai').exists()),
 ('Claude','OpenAI와 같은 일을 합니다. 둘 중 하나를 고릅니다.','AI 자동 완성과 업로드 문구에서 골랐을 때만',lambda:vault('claude').exists()),
]

KEYS=[
 ('메인 화면',[('Ctrl+N','새 프로젝트'),('Ctrl+O','프로젝트 열기'),('Ctrl+S','저장'),('영상 더블클릭','소리와 함께 재생, 다시 더블클릭하면 정지'),('LED 그래프 더블클릭','이퀄라이저 열기'),('BEATCUT 더블클릭','이 도움말 열기')]),
 ('타임라인 편집',[('Space','재생 / 그 자리에서 멈춤'),('← →','앞뒤 클립으로 이동'),('Delete','선택한 클립 삭제'),('Ctrl+Z','실행 취소하고 그 클립으로 이동'),('Ctrl+Y','실행 취소한 것을 다시 실행'),('Ctrl+A','모든 클립 선택'),('Ctrl+클릭','클립을 하나씩 더하거나 빼기'),('Shift+클릭','그 사이의 클립 모두 선택'),('Esc','하나만 선택'),('F11','창 크기 바꾸기'),('효과음 더블클릭','그 소리 듣기'),('효과음 오른쪽 클릭','효과음 메뉴 열기'),('효과음 Ctrl · Shift+클릭','효과음 여러 개 선택'),('경계선 더블클릭','기본 크기로 되돌리기')]),
 ('이퀄라이저',[('Space','재생 / 정지'),('Ctrl+Z / Ctrl+Y','실행 취소 / 다시 실행'),('막대 더블클릭','0으로 되돌리기'),('Esc','닫기')]),
 ('음원 보관함 · 노래 만들기 · 이어 붙이기',[('더블클릭','재생'),('Delete','음원은 휴지통으로, 이어 붙이기에서는 목록에서만 빼기')]),
]

def folders():
    """(이름, 설명, 위치). 위치는 PC마다 다르므로 창을 열 때 알아봅니다."""
    return [('프로젝트','프로젝트마다 폴더가 하나씩 있고, 완성한 영상은 그 안의 Exports에 있습니다.',ROOT),
     ('음악','만든 노래와 배경음악이 모두 모입니다.',MUSIC),
     ('효과음','여기에 넣은 소리 파일은 효과음 목록에 나옵니다.',sfx.FOLDER),
     ('AI 변환 영상과 기록','AI로 키운 영상, 작업 중 임시 파일, 실패 기록이 있습니다.',quality.WORK),
     ('AI 파일과 도구','내려받은 AI와 도구를 두는 공유 폴더(SharedTools)입니다.',shared.store()),
     ('설정과 가사','프로그램 설정과 가사 보관함이 있습니다. 지우면 처음 상태로 돌아갑니다.',BASE/'BeatCut-Private'),
     ('API 키','암호화한 키가 있습니다. 다른 사람에게 보내지 마세요.',vault('eleven').parent)]

CHANGES=[
 ('1.2.25','기본 줌, 흔들림, 효과와 차량 조명의 세기를 300까지, 새 효과 차 배경 반전 · 푸른 네거티브 · 흑백 줌 점프 · 빛 폭발 전환 · 바퀴 차 배경 점등 · 흐림 겹침 전환 · 등장 반복 (AI 자동 완성도 골라 씀), 효과음 여러 개를 골라 음량을 한꺼번에 바꾸기'),
 ('1.2.24','유튜브에 올릴 때 재생목록 고르기, 이미 올린 영상의 제목 · 설명 · 태그 · 예약 · 아동용 · 재생목록 바꾸기, 프로젝트를 열면 그 프로젝트에서 유튜브에 올린 영상의 링크 보기'),
 ('1.2.21','노래 만들기 · 듣기에서 마음에 드는 AI 목소리를 저장하고 다음 노래에 다시 쓰기'),
 ('1.2.20','처음 실행할 때 왼쪽 위에 작은 창이 먼저 보이지 않게 수정'),
 ('1.2.18','BEATCUT 글자를 더블클릭하면 열리는 도움말'),
 ('1.2.17','박자 효과 블랙홀의 이름을 블랙홀 휘기로 구분, 블랙홀 전환 미리보기를 끝까지 재생'),
 ('1.2.16','메인 화면의 LED를 주파수 그래프로 바꾸고 더블클릭으로 이퀄라이저 열기'),
 ('1.2.15','재생 시간과 LED 음량 막대'),
 ('1.2.14','실제 자동차 엔진 녹음 22개'),
 ('1.2.13','블랙홀 전환'),
 ('1.2.12','노래 만들기 창에 곡 길이와 삭제'),
 ('1.2.11','AI 자동 완성이 효과음을 더 다양하게 고름'),
 ('1.2.10','워프 전환을 더 선명하게'),
 ('1.2.9','사진을 보고 차 이름 자동 인식'),
 ('1.2.8','유튜브 업로드와 예약'),
 ('1.2.7','음원 삭제와 길이 표시, 작업 경과 시간'),
 ('1.2.6','휠 계속 회전, 차 점프 전환'),
 ('1.2.5','바퀴 리듬 회전, 앞바퀴 조향'),
 ('1.2.4','창을 화면 가운데에 배치, 제목을 눌러 정렬, 최대 10분 영상'),
 ('1.2.3','여러 코어로 나누어 분석과 출력 속도 개선'),
 ('1.2.2','틱톡 · 유튜브 업로드 문구 추천'),
 ('1.2.1','완성한 쇼츠 이어 붙이기'),
 ('1.2.0','내려받는 도구를 공유 폴더에 모음'),
 ('1.1.0','버전 표시와 사용 설명서'),
]

# (이름, 사용 조건, 주소). 조건은 README, 소스, 공개한 곳의 안내에서 옮겼습니다.
SOURCES=[
 ('AI',[
  ('MobileNetV2 (ONNX Model Zoo)','Apache 2.0','https://github.com/onnx/models'),
  ('YOLO11n-seg','AGPL-3.0. 프로그램을 배포하거나 팔 때는 조건을 확인하세요.','https://github.com/ultralytics/assets'),
  ('BeatCut-CarParts-v1 (DamageLens)','AGPL-3.0. 프로그램을 배포하거나 팔 때는 조건을 확인하세요.','https://huggingface.co/tommy33355/damagelens-onnx'),
  ('YOLOv9-t 번호판 (open-image-models)','MIT','https://github.com/ankandrew/open-image-models'),
  ('Real-ESRGAN','프로그램 MIT, 모델 BSD 3-Clause','https://github.com/xinntao/Real-ESRGAN'),
  ('RIFE ncnn Vulkan','MIT','https://github.com/nihui/rife-ncnn-vulkan'),
  ('ACE-Step 1.5, acestep.cpp','MIT','https://github.com/ace-step/ACE-Step-1.5'),
  ('Qwen3','Apache 2.0','https://huggingface.co/Qwen'),
  ('Qwen3.5 9B','Apache 2.0','https://huggingface.co/unsloth/Qwen3.5-9B-GGUF')]),
 ('소리',[
  ('무료 자동 작곡, 기본 효과음 22개','BeatCut이 계산으로 만든 소리입니다. 수익 영상에도 출처 표시 없이 쓸 수 있습니다.',''),
  ('실제 자동차 녹음 22개','Freesound의 CC0 녹음입니다. 출처 표시 없이 쓸 수 있고, 녹음한 사람은 BeatCut-Sounds의 녹음 폴더에 있는 출처.txt에 있습니다.','https://freesound.org'),
  ('직접 넣은 음악과 소리','받은 곳의 사용 조건을 따릅니다.','')]),
 ('도구',[
  ('FFmpeg','영상과 소리를 읽고 저장합니다. 사용 조건은 ffmpeg.exe -L로 볼 수 있습니다.','https://ffmpeg.org'),
  ('HyperFrames','AI 자동 완성의 추가 장면을 그립니다. AI는 아닙니다.',''),
  ('yt-dlp, Deno','링크의 영상을 저장합니다.','')]),
]
