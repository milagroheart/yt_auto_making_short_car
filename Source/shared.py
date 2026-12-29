"""여러 곳에서 쓰는 외부 도구와 AI 파일(SharedTools)을 찾습니다. 새로 내려받는 도구도 여기에 설치합니다 (place).

찾는 순서: 프로그램 폴더 안 → 작업 폴더(Projects, BeatCut-AI가 있는 곳) → E:/SharedTools.
앞의 두 곳에 두면 E 드라이브가 없는 PC에서도 쓸 수 있습니다. 파일마다 따로 찾으므로 일부만 옮겨도 됩니다.
"""
import sys
from pathlib import Path
import numpy as np,cv2 as cv
APP=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
BASE=APP.parent.parent if APP.parent.name.lower()=='dist' else APP.parent   # tracks.BASE와 같은 규칙
OLD=Path('E:/SharedTools')   # 원래 PC의 위치
PLACES=[APP/'SharedTools',BASE/'SharedTools',OLD]

def find(name):
    """SharedTools 안의 파일이나 폴더. 아무 데도 없으면 두어야 할 곳을 돌려주어 오류 안내에 나오게 합니다."""
    for p in PLACES:
        if (p/name).exists():return p/name
    return (OLD if OLD.is_dir() else BASE/'SharedTools')/name

def store():
    """새 도구를 설치할 공유 폴더. 프로그램 폴더 안은 다시 빌드하면 지워지므로 쓰지 않습니다."""
    return BASE/'SharedTools' if (BASE/'SharedTools').is_dir() or not OLD.is_dir() else OLD

def place(name,old,mark=''):
    """도구 폴더나 모델 파일의 위치. 공유 폴더 → 예전 위치(old) 순서로 찾고, 없으면 공유 폴더에 설치할 자리를 돌려줍니다.
    mark = 설치된 것인지 알아보는 파일의 이름 형식. 빈 폴더나 다른 파일만 있는 폴더를 고르지 않게 합니다."""
    for p in [*(p/name for p in PLACES),Path(old)]:
        if any(p.glob(mark)) if mark else p.is_file():return p
    return store()/name

def net(name):
    """OpenCV 모델. 없거나 읽을 수 없으면 None. 한글 폴더에서도 열리도록 내용을 먼저 읽어 넘깁니다."""
    try:return cv.dnn.readNetFromONNX(np.fromfile(str(find(name)),np.uint8))
    except (OSError,cv.error):return None
