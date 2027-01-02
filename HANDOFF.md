# BeatCut 인계문서

작성: 2026-12-27. 새 대화의 Claude가 이 문서만 읽고 이어서 작업할 수 있게 정리했습니다.
사용법과 기능 설명은 같은 폴더의 `README.md`에 있습니다. 전부 읽지 말고 필요한 제목만 찾아 읽으세요.

## 1. 한눈에 보기

- **무엇**: 자동차 영상을 넣으면 음악 박자에 맞춰 유튜브·틱톡용 세로 쇼츠(9:16 MP4)를 만드는 Windows 프로그램입니다. 유튜브 업로드와 예약은 v1.2.8부터 있고, 틱톡은 문구만 복사합니다.
- **구성**: Python 3.12, Tkinter 화면, OpenCV와 numpy, FFmpeg, PyInstaller. 화면 글자는 한국어입니다.
- **소스**: `D:\Working\Claude\BeatCut-Library\Source`
- **빌드**: BeatCut을 닫고 `Build_BeatCut_Claude.bat` 실행. 결과는 `dist\BeatCut\BeatCut.exe`입니다.
- **Git**: `https://github.com/milagroheart/yt_auto_making_short_car` 커밋은 사용자가 직접 합니다. 마지막 커밋 `64bb70d`에 지금까지의 소스가 모두 들어 있고, 확인할 때 커밋하지 않은 변경은 없었습니다.
- **진행 중인 작업은 없습니다.** 지금까지 요청받은 기능은 모두 소스에 들어갔습니다. 다음 요청을 기다리는 상태입니다.

## 2. 사용자의 작업 방식

사용자가 직접 정한 것:
- 수정하거나 추가한 소스에는 간단한 설명(주석)을 넣습니다.
- 사용량을 최대한 적게 씁니다.
- 답변은 간결하고 이해하기 쉽게 합니다.

지금까지의 방식:
- 대화는 한국어로 합니다. Claude가 소스를 고치고, 빌드와 Windows 확인은 사용자가 합니다. 고친 뒤에는 다시 빌드해야 한다고 알려 줍니다.
- 기능을 바꾸면 `README.md`의 해당 부분도 함께 고칩니다.
- PC에서는 허용받은 `BeatCut-Library` 폴더만 썼습니다. `BeatCut-Private`에는 API 키가 있어 내용을 출력하지 않았습니다. ElevenLabs는 유료라서 시험 요청을 보내지 않았습니다.
- 링크 저장에는 로그인이나 DRM을 우회하는 기능을 넣지 않았습니다.

## 3. 확인된 것과 아직 모르는 것

사용자 PC(RX 6600)에서 확인된 것:
- EXE 빌드가 됩니다. 마지막 빌드는 12월 27일이며 마지막 소스 수정 뒤에 만들어졌습니다.
- **4K 프레임 늘리기 오류가 해결됐습니다.** TEST05의 `Exports\영상 변환`에 2160×3840, 120fps, 1174프레임 영상이 만들어져 있습니다. 영상 내용이 보기 좋은지는 확인하지 않았습니다.
- 링크 저장으로 받은 영상이 TEST05에 있습니다.

아직 답이나 결과가 없는 것:
| 항목 | 상태 |
|---|---|
| 영상 변환의 **화질 개선** | 12월 27일 추가. PC에서 만든 결과 파일이 없습니다. 걸리는 시간도 모릅니다. |
| ElevenLabs **목소리 · 노래 방식**(12월 27일 추가) | 짧게 반복은 `song.chop_plan`(music_v1), 멜로디로 이어지게는 `song.melody_plan`(music_v2_5)입니다. 사용자가 짧게 반복은 단조롭다고 했습니다. 멜로디 쪽은 크레딧이 들어 보내는 내용만 확인했습니다. |
| 원본 장면 띠와 자동차 장면 찾기(12월 27일 추가) | `scenes.py`(찾기와 저장), `strip_ui.py`(띠), `sequence.arrange`. 리눅스에서 실제 모델로 시험했고 사용자의 자동차 영상으로는 확인하지 못했습니다. |
| 클립 간격 바꾸기(12월 27일 추가) | `timeline.py`의 `recut`, `even`, `faster`, `by_music`과 `timeline_ui.py`의 `pace`. 새 클립은 다른 영상(나누기 포함)은 `fresh`, `split_other`, `recut(other=)`. 리눅스 시험만 통과했습니다. |
| AI 자동 완성(12월 28일 추가) | `autopilot.py`(음악·컷·효과·장면 결정), `auto_ui.py`(창), `director.py`(선택할 때만 OpenAI·Claude에 장면 사진을 보내 구상을 받음. 모델과 단가는 `SERVICES`), `hyper.py`(HyperFrames 설치, 장면 HTML, 합치기). 결과는 `tl['films']`, 그림은 프로젝트의 `Timeline\film_*` 폴더(WebP). 리눅스에서 TEST05·TEST06의 영상으로 완성까지 확인했습니다. HyperFrames는 ffprobe가 없으면 바로 끝나므로 함께 설치합니다(처음 버전에는 빠져 있어 추가 장면이 나오지 않았습니다). Windows에서의 장면 렌더링과 OpenAI·Claude·ElevenLabs의 실제 응답은 아직 확인하지 못했습니다. 유료 호출은 가짜 응답으로 시험했습니다. 실패 기록은 `BeatCut-AI\scene-last-error.txt`입니다. |
| 비슷한 장면 잇기와 관계로 효과 고르기(12월 28일 추가) | `relation.py`(장면 측정, 비교 `compare`, 순서 `link`, 전환 `joins`, 박자 효과 `accents`), `spin.py`(회전 매치 컷), `cube.py`(좌우 · 위아래 회전), `orbit.py`(차 주위 돌기), `engine.py`의 `turned`와 `rolled`. 차의 각도는 `relation.view`가 차량 부품 모델로 어림하고 `relation.circle`이 순서를 만듭니다. 각도 범위는 TEST03 약 229도, TEST05 약 205도, TEST06 약 214도, 자동차 영상 00 약 237도였습니다. 장면 연결의 선택지는 `relation.WAYS`입니다. 사용자가 AI 자동 완성에 회전이 많으면 정신없다고 해서 AI가 판단에서는 회전을 빼고, 회전을 골라도 `ROW`, `REST`로 줄였습니다. 편집에서는 `timeline_ui.py`의 `turn_menu`로 고릅니다. 닮음 기준은 `ALIKE`입니다. 측정값은 `.cache\relations.json`에 남습니다. 리눅스에서 TEST06의 영상으로 확인했습니다. 결과가 마음에 드는지는 답이 없습니다. |
| 10단 이퀄라이저(12월 28일 추가) | `equalizer.py`(계산, 기본 설정 `PRESETS`), `eq_ui.py`(창). 설정은 `app.eq`이고 프로젝트에 저장됩니다. `engine.finish_audio`에서 적용하므로 미리보기와 출력이 같습니다. 리눅스에서 주파수별 수치와 완성 영상까지 확인했습니다. 소리가 마음에 드는지는 사용자의 의견이 필요합니다. |
| 로컬 AI 보컬 노래(12월 28일 추가) | `local_song.py`(설치 `FILES`, 요청 `request`, 만들기 `make`), `local_song_ui.py`(창). 가사와 목소리는 이 창 안의 `song_ui.py` 칸에서 정합니다. 보컬 노래와 배경음악은 `vocals['kind']`로 나누며, 실제로 쓸 설정은 항상 `song.effective`로 얻습니다. 배경음악의 가사 없는 목소리는 `chop`이고 로컬에는 `song.humming`이 음절을 만들어 보냅니다. 넣을 소리(목소리 · 동물 · 새로운 소리)의 목록과 영어 설명은 `sounds.py`에 있습니다. 동물과 새로운 소리는 음절 대신 `song.stages`의 구간 이름으로 보내고, 섞은 조합은 `vocals["recipe"]`에 저장합니다. 여성 · 남성 · 남녀 외의 소리는 ElevenLabs에서 항상 music_v2_5를 씁니다. 실제 소리는 아직 들어 보지 않았습니다. ACE-Step 1.5를 acestep.cpp(Vulkan)로 실행합니다. 순서는 `vocals['first']`이고 `BeatCut.local_first`가 유료 요청 전에 창을 엽니다. 넘길 때는 `music.upload`로 올리고 `song.guided`가 구간마다 `conditioning_ref`를 붙입니다. 사용자 PC에서 20초 곡이 1분 안에 만들어졌지만 첫 곡은 반주만 나왔습니다. 그래서 보컬 설명을 맨 앞에 두고 `use_cot_caption`을 껐습니다. 이 수정의 결과는 아직 모릅니다. 보낸 내용과 실행 기록은 `BeatCut-AI\song-last-run.txt`, 실패 기록은 `song-last-error.txt`입니다. ElevenLabs로 넘기기는 가짜 응답으로만 시험했습니다. 제작자가 실행 파일을 같은 주소에서 바꾸면 설치 검사에 걸리므로 `FILES`의 크기와 해시를 새로 적어야 합니다. |
| 90초가 넘는 영상(v1.2.4) | 리눅스에서 600초 영상을 240p, 24fps로 끝까지 만들었고 720컷 타임라인 편집과 AI 자동 완성(추가 장면 없이)도 확인했습니다. 1080p 60fps로 걸리는 시간, ElevenLabs와 로컬 AI로 만드는 긴 노래, Windows에서의 창 위치는 확인하지 못했습니다. |
| 번호판 문구(12월 27일 추가) | `plate.py`(찾기, 따라가기, 그리기), `plate_ui.py`(설정 줄), `engine.py`의 `plated`. 설정은 `tl['plate']`입니다. 모델은 공유 폴더의 `models/plate-yolov9t-640.onnx`(MIT)로 처음 쓸 때 받습니다. 리눅스에서 사진으로 만든 시험 영상만 확인했습니다. |
| 번호판 직접 놓기, 클립마다 끄기(1월 1일, 버전은 올리지 않음) | 번호판이 없는 차용. 창은 `plate_spot_ui.py`, 따라가기는 `plate.Hand`(모델 없이 무늬로, `HAND`초까지). 자리는 영상 기준으로 `tl['plate_at']`(file, frame, pts)에 저장해 다시 배치해도 남고, 클립 끄기는 `shot['plate_off']`. 번호판 자리는 `plate.track` 대신 `plate.find(tl, shot)`로, 설정은 `plate.active(tl, shot)`로 얻을 것. 리눅스에서 270101_GT3 RS의 P2, P12, P14, P15로 확인했고 Windows 화면은 확인하지 못함. 창의 번호판은 `solid`(가운데, 너비, 세 각도로 만든 입체 판)에 모서리로 끌어 벗어난 만큼 `rest`를 더한 것이고, 모서리나 저장된 자리에서 각도는 `pose_of`로 얻음. 저장은 전처럼 네 모서리이고 가로 ÷ 세로만 `shape`로 더함. 추가 장면의 사진에는 `plate.stamp`가 넣음(`autopilot.gather`의 오려 낸 차, `best_pictures`). 그래서 이미 만든 인트로는 `introcar.remake`로 다시 만들어야 함. AI 자동 완성에는 `o['plates']`로 넘김. 한 클립에 여러 장면을 맞출 수 있음(`plate.anchors`, `put(keys)`): `Hand`가 기준마다 앞뒤로 따라가 겹치는 구간을 섞고, 창은 `chase`가 뒤에서 같은 `Hand`를 돌려 장면을 옮길 때 보여 줌. 크게 찍힌 번호판은 보닛 반사를 피해 번호판 둘레만 원근까지 맞춤(`fit`의 `big`). 시험은 P6 클립 |
| Space로 멈춘 자리에 커서 두기(1월 1일, 버전은 올리지 않음) | `timeline_ui.py`의 `toggle`, `playhead`. 멈춘 자리는 `self.paused`(초)이고 `stop()`이 지움. 다시 Space를 누르면 그 자리부터 원래 끝(`self.reach`)까지 재생. 리눅스에서 실제 창으로 확인했습니다. |
| 실행 취소한 클립으로 이동, Ctrl+Y 다시 실행(1월 1일, 버전은 올리지 않음) | `steps.py`(어느 클립을 보여 줄지 `spot`), `timeline_ui.py`의 `undo_last`, `redo_last`, `step`. `state()`의 마지막 칸이 그때의 선택이라, 기록을 비교할 때는 `steps.same`을 쓸 것. `redo`는 편집 내용이 `mark`와 같을 때만 유효함. 리눅스에서 실제 창으로 확인했습니다. |
| 화질 옵션 3개(1월 1일, 버전은 올리지 않음) | 메인 화면 세부 설정의 `nograin`, `deepzoom`, `lightpack`(처음 값은 모두 켬, 예전 프로젝트도 켬). `engine.py`의 `clean`(그릴 때만 그레인 제외), `wide`(줌에 쓸 1.5배 그림, `motion`의 `ctx['big']`), `PACK`(crf). 모두 끄면 그림이 예전과 똑같습니다. 리눅스에서 GT3 RS 프로젝트의 일부 구간과 메인 화면만 확인했습니다. |
| 전체 보기 속도(1월 1일, 버전은 올리지 않음) | 4K 읽기가 느린 것이 원인. `preview_copy.py`(사본 만들기 `make`, 일꾼 `Maker`, `.cache/preview`). `timeline_ui.frames_for`만 `o['draft']`를 넣고 `engine.Composer.source`가 사본을 고름. 정지 화면과 출력은 원본. 바퀴 · 차량 부위 점등은 원본의 픽셀 위치를 쓰므로 원본을 읽음. 미리 그리기(`warm_up`)는 선택한 클립부터 하고 재생을 멈추면 이어서 함. 재생 시작은 `timeline_player.in_time`이 정함(뒤쪽만 덜 그렸으면 바로 시작). 리눅스에서 창까지 확인, Windows는 확인 필요 |
| 타임라인 클립 여러 개 선택(12월 27일 추가) | `timeline_ui.py`의 `many`, `share`, `band`. `share`가 바꾼 항목만 다른 클립에 옮깁니다. 리눅스 시험만 통과했습니다. |
| 영상 목록 두 번 클릭 재생 | `clip_player.py`. 리눅스 시험만 통과했습니다. |
| 비트 타코미터 끌어서 옮기기, 휠로 크기 바꾸기 | 리눅스 시험만 통과했습니다. |
| 보컬 반복 장르 18개(브라질리언 · 드리프트 퐁크 6개 포함)(12월 27일 추가)의 소리 | 계산으로 만든 목소리입니다. 수치로만 확인했고 사용자의 의견이 필요합니다. |
| 엔진 효과음 22개의 소리 | 수치로만 확인했습니다. Claude는 들을 수 없으므로 사용자의 의견이 필요합니다. |
| `aefx.py`의 효과 6개와 `titles.py`의 제목 효과(12월 27일 추가) | 사용자가 저장해 준 designerstory.tistory.com 글 5개(카메라, 손글씨, 라인따라 텍스트, 선을 따라가는 도형, 자주 쓰는 효과)와 잘 알려진 After Effects 기능에서 골랐습니다. 리눅스 시험만 통과했습니다. |
| 새로 만든 효과(설계도 스캔, 배경 질주, 비트 타코미터, 워프 등) | 어느 것이 마음에 드는지 답이 없습니다. |
| 후미등·휠 전환의 자동 위치 찾기 | 실제 부품 모델은 PC에만 있어 가짜 결과로 시험했습니다. |

## 4. 다음에 할 만한 일

요청받은 일이 아니라 제안입니다. 사용자가 원할 때만 하세요.
- 엔진 소리가 어색하다고 하면 실제 녹음으로 바꿉니다. 출처 표시가 필요 없는 CC0 녹음을 Freesound에서 확인해 두었습니다: 433584(시동과 가속), 432508(V8 공회전과 부웅), 213976(V8 공회전과 번아웃), 185152(V6 경주차), 185151(옛 경주차), 669622(미니 쿠퍼). 지난 작업 환경에서는 freesound.org가 막혀 내려받지 못했습니다. 사용자가 직접 받아 `BeatCut-Sounds` 폴더에 넣으면 프로그램 목록에 바로 나옵니다.
- 틱톡 자동 업로드. 개인용 도구는 틱톡 심사를 받을 수 없어 만들지 않았습니다. 문구를 복사해 TikTok Studio에서 예약합니다.

## 5. 폴더

| 위치 | 내용 |
|---|---|
| `Source` | 소스 전체 |
| `Projects\이름\project.json` | 프로젝트. `Media`는 복사한 음악·효과음, `Exports`는 완성·변환·링크 저장 영상 |
| `Exports\music` | 모든 프로젝트의 음악(`tracks.MUSIC`). project.json의 `Exports/...`는 프로젝트 폴더, 이 폴더 순서로 찾습니다(`projects.paths`). 옮긴 기록은 `Exports\음악 옮긴 기록.csv` |
| `BeatCut-AI` | AI 변환 영상(`Videos`), 작업 중 임시 파일, 실패 기록. v1.1.0까지는 도구도 여기에 받았습니다 |
| `BeatCut-Tools` | v1.1.0까지 링크 저장과 추가 장면의 도구를 받던 곳. `Move_To_SharedTools.bat`으로 옮기면 없어집니다 |
| `SharedTools` | 내려받는 도구: `bin\realesrgan`, `bin\rife`, `bin\acestep`(약 8.2GB), `bin\link-tools`(yt-dlp, Deno), `bin\hyperframes`, `models\*.onnx`. 이 PC에서는 아래의 `E:\SharedTools`입니다 |
| `BeatCut-Private` | 설정과 API 키. 내용을 출력하지 마세요 |
| `BeatCut-Sounds` | 사용자가 만들면 그 안의 소리가 효과음 목록에 나옵니다. 아직 없습니다 |
| `E:\SharedTools` | FFmpeg, Python 패키지(`python\beatcut-py312`), onnxruntime(`python\ort-1.23.2-py312`), 차량 부품 모델(`models\BeatCut-CarParts-v1`). 프로그램은 `shared.py`의 순서로 찾습니다 |

`Build_BeatCut_Claude.bat`은 사용자가 관리하는 파일입니다. 최신은 `Build_BeatCut.bat`이 아니라 이 파일입니다.

## 6. 소스 지도

| 하려는 일 | 파일 |
|---|---|
| 메인 화면, 전체 흐름 | `BeatCut.py`, `main_ui.py`, 원본 영상 재생 `clip_player.py` |
| 앞뒤 붙이기 · 자르기 | `ends.py`(음악·박자·클립 계산), `ends_ui.py`(창). 길이도 실행 취소에 포함됨 |
| 로컬 AI 노래, ElevenLabs로 넘기기 | `local_song.py`, `local_song_ui.py`, `music.upload`, `song.guided` |
| 가사 있는 ElevenLabs 곡 | `song.py`의 `lyric_plan`. 한 구간에 짧은 가사를 넣으면 60초 곡이 중간에 끝났다 다시 시작해서 절·후렴으로 나눔. 실제 요청은 시험하지 않음. `chop_plan`은 아직 `music_v1`이고 이 모델은 2027년 1월 31일에 없어질 예정 |
| 장면 관계, 회전 매치 컷 | `relation.py`, `spin.py`, `cube.py`, `orbit.py` |
| 추가 장면 디자인 | `designs.py`(디자인 묶음 `SETS`, 분위기별 후보 `FITS`, 최근 사용 기록은 `BeatCut-AI\designs.json`) |
| AI 자동 완성, 추가 장면 | `autopilot.py`(분위기표 `LOOKS`, 장르 묶음 `FAMILY`), `auto_ui.py`, `director.py`(외부 AI, 장면 순서 `arrange`), `hyper.py`(장면 종류 `KINDS`) |
| 자동 컷 배치, 영상 출력 | `sequence.py`, `engine.py`(`plan`, `Composer`, `run`, `load_audio`) |
| 타임라인 자료와 화면 | `timeline.py`(자료 검사 `clean`), `timeline_ui.py`(화면), `timeline_player.py`(재생) |
| 효과 이름·묶음·계산 | `effects.py`, 고르는 화면 `effect_picker.py`(`Board`가 창 너비에 맞춰 `STACKS`와 줄 수 중 가장 낮은 배치를 고름), 구간별 `range_ui.py` |
| 창작·전환 효과 | `carzoom.py`(차 확대), `partcut.py`와 `spot_ui.py`(후미등·휠), `reveal.py`(색 전후, 설계도), `drive.py`(배경 질주, 타코미터), `warps.py`(워프), `aefx.py`(After Effects 방식: 거울 타일, 만화경, 빛 훑기, 잔상, 조각 전환, 페이지 넘김) |
| 차량 부위 점등 | `parts.py`, `part_ui.py`, `pulse.py`, `car_ai.py` |
| 자동 작곡과 장르 | `music.py`(장르표 `PRESETS`), `cyber.py`, `calm.py`, `vocal.py`(목소리 반복), `tune.py`, `recommend.py` |
| 이퀄라이저 | `equalizer.py`, `eq_ui.py` |
| 여러 음악, 효과음 | `layers.py`, `music_ui.py`, `sfx.py`, `sfx_ui.py` |
| 제목, 속도·색 | `titles.py`, `title_ui.py`, `curve_ui.py`, `grade_ui.py`. 여러 줄 제목(12월 31일)은 `titles.art`가 줄 위치를 돌려주고 `titles.each`가 글자 효과를 줄마다 적용합니다. 한 줄이면 전과 똑같이 그립니다. 리눅스 시험만 통과했습니다. |
| 영상 변환, 화질 보정 | `convert.py`, `convert_ui.py`, `quality.py`, `quality_ui.py` |
| 링크 저장 | `link_save.py`, `link_ui.py` |
| 프로그램 아이콘 | `Source\BeatCut.ico`(그림은 `make_icon.py`로 다시 만듦). 빌드 파일의 `--icon`이 EXE에, `BeatCut.py`의 `iconbitmap`이 창에 넣음 |
| 완성한 쇼츠 이어 붙이기(v1.2.1) | `stitch.py`(형식 맞추기, 붙이기), `stitch_ui.py`(순서 정하는 창). 결과는 프로젝트의 `Exports\이어 붙인 영상` |
| 음원 삭제 · 길이, 경과 시간(v1.2.7) | 음원 보관함은 `library_ui.py`의 `delete`, `show_lengths`(길이는 뒤에서 읽어 채움)와 `tracks.py`의 `seconds`, `users`(쓰는 프로젝트 찾기), `trash`(Windows 휴지통, 실제 Windows에서는 아직 확인 못 함). 경과 시간은 `BeatCut.py`의 `show_clock` |
| 위치 지정 창의 도형 옮기기와 크기 바꾸기(2027-01-01, 버전은 올리지 않음) | `spot_ui.py`의 `grip`(잡은 곳), `moved`, `resized`, `scaled`. 도형 안을 끌면 옮기고, 흰 손잡이 8개나 마우스 휠로 크기를 바꿈. 바깥을 끌면 새로 그림. 후미등 · 휠 전환의 위치 지정과 바퀴 위치가 함께 씀. 리눅스에서 실제 창으로 시험함 |
| 휠 클로즈업(2027-01-01, 버전은 올리지 않음) | 사용자가 보낸 참고 영상의 첫 장면. `wheels.py`의 `CLOSE`: `closing`(차가 다 보이는 박자), `closeup`(뒤집힘과 각도), `close`(정면으로 펴서 키우기), `chosen`(바퀴 고르기), 연결은 `engine.Composer.close_up`. 클립 첫머리에서 휠이 좌우로 뒤집히며 돌다가 그 휠이 달린 차로 빠짐. 뒤집힘은 많아야 두 번 오가고 밝기는 한 번만 밝아짐. 클립 전체에만 켤 수 있고(`CUT_ONLY`) AI 자동 완성은 고르지 않음. 비스듬한 바퀴는 살 무늬를 맞췄을 때만 자동으로 씀. 리눅스에서 사진으로 만든 영상과 직접 그린 위치로만 시험했고, 부품 모델의 자동 찾기와 화면의 체크 칸은 확인하지 못함 |
| 휠 계속 회전, 차 점프 전환(v1.2.6) | 휠은 `wheels.py`의 `ROLL`, `roll`(속도 `SPEED`, 방향은 차를 본 각도로 정한 `Track.way`). 점프는 `carjump.py`(`cut` 오려 내기, `path` 나는 길, `fly` 그리기, `land` 착지 흔들림과 `dust` 먼지)와 `engine.Composer.jump_car`. 사용자가 보내 준 영상처럼 다음 클립의 차가 지금 차 뒤에서 솟았다가 떨어지며 컷이 바뀜. 화면 끝에서 잘린 차는 그 끝에 붙여 띄우고, 좌우가 모두 잘리거나 밑이 잘린 차는 착지 효과만 나옴. 리눅스에서만 확인함 |
| 바퀴 리듬 회전, 앞바퀴 조향(v1.2.5) | `wheels.py`. `boxed`가 바퀴를 찾고, `refine`이 휠 살의 되풀이(5~8)로 정면 모양을 맞추고, `Track`이 클립 끝까지 따라감. `spin`은 휠만 돌리고, `steer`는 앞바퀴를 꺾은 모습으로 그림. 움직임은 `swing`, 앞바퀴 고르기는 `fronts`(차를 본 각도를 모르면 가장 큰 바퀴), 최대 각도는 `TURN`과 `LOCK`. 연결은 `engine.Composer.wheeled`. 자동이 틀리면 비트 상자의 '바퀴 위치'로 직접 그리고 `shot['spot']`에 저장됨(`partcut.SPOTS`). 리눅스에서 사용자의 파란 차 영상으로 확인했지만, 부품 모델은 공개된 비슷한 모델로 대신했으므로 사용자 PC의 모델로는 확인이 필요함. 구르는 바퀴는 구분하지 않음 |
| 여러 코어로 나누어 읽고 그리기(v1.2.3) | `frames.py`. `Reader`는 이어서 읽기, `each`는 분석을 영상마다 나누기, `ordered`는 출력을 구간마다 나누기(`engine.Composer.all_frames`). 일꾼 수는 코어 4개마다 하나, 최대 4이고 메모리가 부족하면 줄어듦. 부품 자동 점등이나 번호판 문구가 있으면 출력은 예전처럼 한 줄로 그림. 그리는 코드에 프레임 사이에 이어지는 값을 새로 넣으면 `Composer.twin`에서 따로 가지게 해야 함 |
| 음원 보관함의 다중 선택, F2 이름 변경, 볼륨(12월 31일, 버전은 올리지 않음) | `library_ui.py`의 `press`, `drag`, `every`(선택), `edit`, `follow`, `finish`(목록 안에서 이름 고치기), `reconnect`(지금 작업의 연결). `tracks.py`의 `rename`(가사 · 설정 파일도 함께, 실패하면 되돌림), `split`과 `TAILS`(이름 끝의 종류 표시는 남김), `relink`(다른 프로젝트의 project.json), `keep_paid`(로컬 노래와 ElevenLabs 노래의 연결을 .song.json의 `paid`에 남김, `local_song.paid`가 읽음). 프로젝트에 음원 경로를 새로 저장하면 `reconnect`도 확인할 것. `discard`는 목록도 받고 보낸 파일 목록을 돌려줌. 볼륨은 메인 화면과 같은 `loud`. 리눅스 화면 시험만 함. 설명서에는 아직 없음 |
| 창 중앙 배치, 제목 눌러 정렬, 최대 600초(v1.2.4) | `library_ui.py`의 `center`(완성된 창을 화면 한가운데에 보여 줌)와 `place`(자리만 정함). 새 창은 내용을 다 만든 뒤 `center`를 부르고 그다음에 `grab_set`을 부름. 메인 창은 `BeatCut.py` 맨 끝에서 숨긴 채 만들고 다 된 뒤 보여 줌(v1.2.20). 정렬은 `main_ui.Sorter`이고 메인 영상 목록과 이어 붙이기 목록은 실제 순서도 바뀜(`apply`). 길이 범위는 `music.SHORTEST`, `music.LONGEST` 한 곳에서 정함. 90초가 넘으면 무료 작곡은 75초 안팎의 반복 곡을 이어 붙이고(`music.compose`), ElevenLabs와 로컬 AI는 구간을 더 나눔(`song.parts`, `lyric_plan`, `chop_plan`). 편집 미리보기 화면은 90초 분량이 넘으면 임시 파일에 둠(`timeline_player.Store`) |
| 업로드 문구 추천(v1.2.2) | `posting.py`(준비된 문구, 외부 AI 요청, 사이트별 길이 제한), `posting_ui.py`(창). 창을 세로로 키우면 설명 칸만 늘어남. 외부 AI의 실제 응답은 시험하지 않음. 유튜브 업로드는 아래 줄 |
| 유튜브 업로드 · 예약(v1.2.8) | `youtube.py`(Google 로그인, 나누어 올리기, 올린 기록), `youtube_ui.py`(창), 업로드 문구 창의 단추에서 엶. 키는 사용자가 Google Cloud 개인 모드로 만든 데스크톱 앱 키이고 `BeatCut-Private\youtube.dpapi`에 암호화해 저장, 올린 기록은 `youtube-uploads.json`. 공개 방식은 꼭 보내야 함(비우면 전체 공개). 사용자가 실제 업로드에 성공함(12월 31일). 재생목록(v1.2.24): 올릴 때 고르기와 이미 올린 영상 바꾸기(`youtube_ui.Edit`, `youtube.edit`, `youtube.move`). 유튜브는 수정할 때 보내지 않은 항목을 지우므로 `edit`가 방금 읽은 값을 함께 보냄. 권한이 늘어 예전 로그인은 다시 로그인해야 하고(`lists` 값으로 구분), 재생목록은 가짜 서버로만 시험함. 설명서와 README에는 아직 없음 |
| 프로젝트의 유튜브 링크(v1.2.24) | `links_ui.py`(메인 화면 위쪽 줄), `youtube.links` · `keep_link`. 프로젝트 폴더의 `youtube-links.json`에 저장(project.json과 별개). 링크 저장 전에 올린 영상은 `youtube-uploads.json` 기록의 파일 이름이 프로젝트 `Exports`에 있으면 보여 줌 |
| 워프 전환 화질(v1.2.10) | `warps.py`의 `jump`, `stars`, `edge`. 줄이지 않고 실제 크기로 그리고, 번짐은 가장자리에만, 번쩍임은 흰색을 덮지 않고 밝기를 곱함. 그리는 시간은 1080×1920 한 장에 약 0.06초에서 0.1초로 늘어남(리눅스). 설명서와 README에는 아직 없음 |
| 블랙홀 전환(v1.2.13) | 효과 이름 `블랙홀 전환`(전환 묶음, `warps.FALL`). `warps.py`의 `collapse`(그리기), `pick`(줄어든 자리를 자글거리지 않게 읽기), 길이는 `FALL_OUT`(컷 앞 0.6초), `FALL_INN`(컷 뒤 0.5초), 클립이 짧으면 절반까지. 연결은 `engine.Composer.fall`. 박자에 맞춰 나오는 기존 `블랙홀` 효과는 그대로 둠. 1080×1920 한 장에 약 0.16초(리눅스). AI 자동 완성은 아직 이 전환을 고르지 않음. 설명서와 README에는 아직 없음 |
| 블랙홀 이름 구분과 미리보기(v1.2.17) | 사용자가 워프의 `블랙홀`(박자마다 휘는 효과)을 전환으로 알고 켠 일이 있어, 화면에서만 `블랙홀 휘기`로 보여 줌(`effects.LABELS`, 저장되는 이름은 `블랙홀` 그대로). `블랙홀 전환`을 켠 클립의 미리보기는 다음 장면이 다 나올 때까지 이어서 재생함(`timeline_ui.play`). 동작은 바꾸지 않음. 리눅스에서 사용자 프로젝트의 클립으로 확인, Windows 화면은 확인하지 못함 |
| 도움말 창(v1.2.18) | 메인 화면의 BEATCUT 글자를 더블클릭하면 열림(`BeatCut.py`의 `help`). 창은 `help_ui.py`(항목은 `PAGES`), 글과 설치 확인은 `help_info.py`. **새 버전을 만들면 `CHANGES` 맨 앞에 한 줄을 넣고, AI · 단축키 · 폴더를 바꾸면 `AIS` · `PAID` · `KEYS` · `folders` · `SOURCES`도 고침.** 리눅스에서만 시험함. 설명서와 README에는 아직 없음 |
| AI 목소리 저장(v1.2.21) | `ai_voices.py`, 창은 `local_song_ui.py`의 `fill_voices`~`play_voice`. 가사 없는 배경음악의 목소리를 `BeatCut-Private\AI-Voices`에 번호.json(이름, 소리 종류, 시드)과 번호.wav(목소리 높이가 두드러진 30초)로 저장함. 고른 번호는 `vocals['ai_voice']`. `local_song.make`가 그 wav를 `ace-synth --ref-audio`로 넘기고 같은 시드를 씀. **음색이 비슷해질 뿐 똑같은 목소리는 아님.** v1.2.21부터 만든 노래의 .song.json에는 `seed`도 남음. ElevenLabs 음색 보관함(`voice_bank.py`)과는 별개임. 리눅스에서 실제 모델로 시험함, Windows와 그래픽카드에서는 아직 확인하지 못함 |
| 노래 만들기 창의 넣을 소리와 볼륨(12월 31일) | 종류 단추는 `app.sound`, 고른 소리는 `app.chop`으로 메인 화면과 같은 변수. 소리 크기는 `vocals['size']`이고 `song.mixed`가 `SIZES`의 말을 로컬 AI와 ElevenLabs 요청에 더함(보통은 요청이 전과 같음). 한 번에 섞여 만들어지므로 소리만 따로 줄이는 기능은 없음. 볼륨은 `app.loud`(듣기), `app.vol`(완성 영상). |
| 구간별 박자와 소리, 녹음된 소리 얹기(12월 31일) | 노래 만들기 창의 06, 07. 화면은 `segment_ui.py`, 계산은 `segments.py`(구간)와 `overlay.py`(얹기). 값은 `vocals['parts']`와 `vocals['lays']`에 `dict(on, rows)`로 저장. 로컬 AI에는 가운데 BPM(`source_bpm`)과 거기에 맞춘 길이로 부탁하고, `segments.shape`가 음 높이는 두고 늦추고 당김. 계산한 박자는 .song.json의 `beats`, `length`에 남고 `music.known_beats`가 읽어 영상 컷이 따라감. 구간의 소리는 배경음악에서만 쓰고 `local_song.request`의 `stages` 갈래가 부탁함. 얹은 노래는 `…_Mix시분초_LocalAI.mp3`로 따로 저장. 구간을 나눈 노래와 얹은 노래는 ElevenLabs로 넘기지 못하게 막음. 화면이 좁으면 `turn` 단추로 04·05와 06·07을 바꿔 봄. 기계음과 자연 · 기타 소리는 `sounds.py`의 `MACHINES`, `OTHERS`. 리눅스에서 가짜 AI로만 시험했고 실제 ACE-Step의 결과는 확인하지 못함 |
| 노래 만들기 창 하나로 합치기(12월 30일) | 가사 · 보컬 창, 설정의 추가 요청, 노래 만들기 창을 `local_song_ui.LocalSong` 하나로 합침(사용자 선택). `song_ui.Lyrics`는 그 안의 02 칸이고 `OWN`의 값만 `store`로 `app.vocals`에 바로 넣음(적용 단추 없음). `enabled`는 가사가 있으면 켜짐. 종류를 바꾸면 `show_kind`가 칸을 바꿈. EQ는 `equalize`가 `eq_ui.Equalizer`를 열고 `app.eq`를 함께 씀. 추가 요청의 영어 문구는 `phrases.py`의 `WORDS`, `EXAMPLES`이고 설명서 창은 `phrase_ui.py`. API 키, 음량, 음악 끊기는 설정 창에 남음. 리눅스 화면 시험만 통과. |
| 노래 만들기 창의 곡 설정(12월 30일) | 장르, BPM, 길이는 `app.song_set`에 따로 저장(빈 값이면 메인 화면 값을 씀). 검사는 `local_song.own_set`, 화면은 `local_song_ui.py`의 `set`, `changed`, `order`. 프로젝트에는 `preferences.py`가 `song_set`으로 저장. 분위기 · 넣을 소리 · 노래 방식 · 소리 시작은 메인 화면과 같은 변수라 함께 바뀜. 이 창에서 연 가사 창도 노래 창의 값으로 작사함. 바로 ElevenLabs는 메인 화면 값을 씀. 리눅스에서만 시험함 |
| 노래 만들기 · 듣기 창의 길이와 삭제(v1.2.12) | `local_song_ui.py`의 `measure`, `lengths`, `delete`. 삭제 확인은 음원 보관함과 `library_ui.discard`를 함께 쓰고, 길이도 `Library.LENGTHS`를 나눠 씀. 로컬 노래를 지워도 ElevenLabs 노래는 목록에 남고(`local_song.takes`), 가사와 설정 파일은 지우지 않아 휴지통에서 되돌리면 다시 나옴. 리눅스에서만 시험함. 설명서와 README에는 아직 없음 |
| 노래 목록 더블클릭 재생(12월 31일, 버전은 올리지 않음) | `local_song_ui.py`의 `play_row`. 듣던 노래를 멈추고 누른 노래를 처음부터 틂. 노래를 만드는 중에도 들을 수 있음 |
| 듣는 중에 EQ 설정 열기(12월 31일, 버전은 올리지 않음) | 노래 만들기 창만. `local_song_ui.equalize`가 `live`를 넘기면 `eq_ui.join`이 듣던 소리를 이어받고, 설정을 바꾸면 `swap`이 같은 자리에서 새 소리로 바꿈. 창을 닫아도 계속 들림. 메인 화면과 편집 창의 EQ는 전처럼 멈춤 |
| 작업 완료 알림음(12월 31일, 버전은 올리지 않음) | `chime.py`. 오래 걸리는 작업을 새로 만들면 성공했을 때 화면 쪽(`poll`, `pump`)에서 `chime.ring()`을 부를 것. 취소, 실패, 프로그램이 스스로 시작한 작업에서는 울리지 않음. 듣던 노래와 겹쳐 나도록 `winsound` 대신 MCI로 틀고, 음량은 `app.loud`를 따름. Windows에서 실제로 들어 보지는 못함 |
| 노래 만들기 창의 정지 단추(12월 31일, 버전은 올리지 않음) | `local_song_ui.py`의 `lamps`. **■ 정지**는 듣던 소리만, **작업 중지**는 만들기 · 가사 창작 등 작업만 멈춤. ▶ 듣기는 늘 처음부터 틂 |
| AI 자동 완성의 효과음 고르기(v1.2.11) | `soundplan.py`. 소리 목록과 성격은 `VOICES`, 어울리는 자리는 `SUITS`, 추가 장면의 짧은 소리는 `HITS`와 `CALM`, 끝부분 소리는 `ending`(v1.2.19, 조용함 기준 `QUIET`, 넣을 확률 `OFTEN`), 직전 영상 기록은 `BeatCut-AI\sounds.json`. `autopilot.run`에서 `plan`을 부름. 리눅스에서만 시험했고 Claude는 소리를 들을 수 없어 사용자의 의견이 필요함 |
| 실제 엔진 녹음(v1.2.14) | `BeatCut-Sounds\녹음`의 ogg 68개(CC0, 출처는 `출처.txt`. 자동차 22개, v1.2.23에서 오토바이 12, 전투기 8, 자연 26 추가. 추가한 46개는 `soundplan.VOICES`에 넣지 않아 자동 완성에서는 쓰지 않음). Freesound가 막혀 있어 FSD50K 사본(huggingface Fhrozen/FSD50k)에서 받아 잘라 음량을 맞춤. `sfx.py`의 `TAPES`, `tape`, `ready`, 자동 완성에서의 성격과 우선 점수는 `soundplan.py`의 `VOICES`, `REAL`. 새 녹음은 파일을 넣고 두 표에 이름을 추가함 |
| 재생 시간, 10단 LED, L · R 막대(v1.2.15, v1.2.16에서 고침) | `soundmeter.py`. **소리를 트는 곳은 모두 `soundmeter.play`와 `stop`을 씁니다**(`winsound`를 직접 부르면 LED가 움직이지 않음). `spot`(지금 위치와 전체 길이), `bands`(10개 주파수), `sides`(L · R), `Columns`(메인 화면, 주파수가 가로로 놓임)와 `Rows`(L · R), `Seeker`(재생 위치 막대: 음원 보관함, 노래 만들기 창, 메인 화면의 음악 `seeker`와 원본 영상 `clip_seek`. 메인은 항상 보이고 `BeatCut.show_spot`이 움직임. 영상은 `ClipPlayer.seek`이 FFmpeg를 그 자리부터 다시 실행)와 `seek`(winsound는 중간부터 틀 수 없어 그 뒤만 담은 wav를 새로 만들어 틈). 메인 화면은 가운데 창에 가려지지 않게 왼쪽 아래 `self.leds`, 편집 창은 미리보기 아래. 재생 시간은 `library_ui.py`의 `time`, `local_song_ui.py`의 `heard`. 음원 보관함도 곡 전체(최대 `LONGEST`)를 이퀄라이저를 적용해 들려줌. 메인 화면의 이퀄라이저 단추는 없애고 그래프나 오른쪽의 `eq_state`(EQ ON/OFF)를 더블클릭해 엶. 편집 창의 단추는 남김. 리눅스에서만 시험함. 설명서와 README에는 아직 없음 |
| 듣는 음량과 영상 재생 단추 | `soundmeter.Volume`(세로 막대)과 `soundmeter.volume`. 메인 화면 LED 왼쪽과 편집 창 L · R 왼쪽에 있고 `app.loud` 하나를 같이 씀. Windows `waveOutSetVolume`으로 **듣는 소리만** 바꿈. 완성 영상의 음량은 설정 창의 `app.vol`. `loud`는 프로그램을 켤 때만 되살림. 메인 화면 원본 영상의 재생 · 일시정지 · 정지는 `clip_player.Controls`와 `ClipPlayer.pause`/`resume`(`held`: 멈춘 자리). 실제 Windows 소리는 시험하지 못함 |
| 배경음악 시작 위치(v1.2.21에 포함, 버전은 올리지 않음) | **내 음악**: 설정 `begin`(초). `music.begin(o)`가 읽고 `music.decode(path,d,at)`가 앞을 건너뜀. 자동 배치(`engine.plan`), 미리 듣기, `pulse.render`, 앞뒤 화면(`ends.longer_song`)이 모두 이 값을 씀. 노래를 새로 풀 때는 꼭 `music.begin`을 함께 넘길 것. 화면은 `BeatCut.py`의 `begin_row`, `set_begin`. 이미 배치된 편집에는 다시 자동 배치해야 들어감. 배치할 때 쓴 위치는 타임라인의 `begin`에 남고, 지금 고른 위치와 다르면 출력 전에 `BeatCut.moved`가 알려 줌. **새 배경음악**: `vocals['enter']`(목소리 · 동물 소리가 나오는 때, 기본 5초 후). `song.entrance`가 마디에 맞추고 곡의 40%를 넘기지 않음. AI는 대략만 따름. 리눅스에서만 시험함 |
| 노래 지연(v1.2.21에 포함, 버전은 올리지 않음) | 영상이 먼저 나오고 노래가 뒤에 들어옴. 설정 `wait`('없음', '0.5초'~'3초'), `music.wait(o)`와 `music.later(x,beats,s)`가 소리와 박자를 함께 늦춤. `engine.plan`과 `pulse.render`에서 씀. 노래가 들어오는 첫 박자에 컷이 바뀜(`engine.plan`의 `first`, `autopilot.pace`의 `lead`). 배치할 때 쓴 값은 타임라인의 `wait`에 남음. 화면은 화질 줄의 `quality_and_wait`. 메인 화면의 듣기는 지연 없이 노래만 들려줌 |
| AI 자동 완성의 비트 줌(v1.2.21에 포함) | `autopilot.steady`. 메인 화면의 비트 줌(`amount`)이 클립 줌의 최댓값이 되고, 0이면 줌도 0이며 화면이 튀는 효과(`JUMPY`)를 쓰지 않음. 흔들림을 끄면 `SHAKY`를 쓰지 않음. AI가 장르를 바꿔도 두 값은 사용자가 고른 대로 남음(`BeatCut.keep_auto`) |
| 4K 출력(12월 30일 추가) | 화질 선택의 `2160`. 작은 원본은 `engine.corrected`에서 키우고 선명하게 함(1080 이하 결과는 예전과 같음). AI 사본은 `quality.copy_of(…, side)`로 4K용(`-4k`)을 따로 두고, 가로 영상은 1080용을 같이 씀. 추가 장면은 1080으로 그림(`autopilot.films`). 4K에서 일꾼 수는 `frames.workers(size)`가 메모리에 맞춰 줄임. 리눅스에서 실제 4K 원본으로 5초 영상까지 확인. Windows에서의 시간과 실제 AI 변환은 확인하지 못함 |
| AI 자동 완성의 효과 세기(12월 31일, 버전은 올리지 않음) | `impact.py`. 약 · 중 · 강(기본) · 울트라강, 창은 `auto_ui.py`의 `force`. 중은 예전과 같음. 강부터 큰 비트(저음이 갑자기 커지는 곳)마다 충격 효과 묶음(`SETS`, 가장 크게 터지는 곳은 `DROP`)을 0.45초 이하의 `ranges`로 겹쳐 넣고, 터지기 직전에 암전 깜빡임을 넣음. 비율 · 간격 · 겹치는 수 · 세기는 `SHARE`, `REST`, `LAYERS`, `POWER`. 저음이 약한 음악은 한 단계 낮춤(`LOW`, 사용자 노래와 참고 영상 약 20곡으로 정함). 비트 줌 0이나 흔들림 끔 설정은 그대로 지킴(`steady`의 `out`). 반전 플래시는 1초 안에 다시 넣지 않음. 새 효과 화면 강타, 암전 깜빡임은 `warps.py`의 `slam`, `blink`. 리눅스에서만 시험함 |
| AI 자동 완성의 효과 안내(2027-01-01, 버전은 올리지 않음) | `effect_guide.py`. 표의 칸은 `autopilot.LOOKS`와 `impact.py`, `relation.WAYS`에서 읽으므로 그쪽을 고치면 함께 바뀜. 설명은 `DOES`에 손으로 적으므로 새 효과를 AI 자동 완성에 넣으면 한 줄 더할 것. `decorate`의 세기 계산식을 바꾸면 `levels`도, 효과를 바꿔 넣는 규칙을 바꾸면 `found`와 `strikes`도 고칠 것. 리눅스에서만 시험함 |
| AI 자동 완성의 비트 구간(v1.2.21에 포함) | `autopilot.drums`가 클립마다 드럼과 저음 비트가 있는지 찾음(30~130Hz, 기준 0.48은 사용자 노래 26곡으로 정함). 비트가 없는 클립은 줌 0, 흔들림 0, 튀는 효과와 크게 튀는 전환(`LEAP`) 없음. 장면 연결을 직접 고르면 전환은 그대로 둠. AI 자동 완성에만 적용 |
| 참고 영상에서 가져온 효과 일곱 가지(2027-01-01, 버전은 올리지 않음) | `negative.py`. 차 배경 반전 · 푸른 네거티브 · 흑백 줌 점프 · 빛 폭발 전환 · 바퀴 차 배경 점등 · 흐림 겹침 전환 · 등장 반복. 차 배경 반전의 단계와 차 마스크는 `engine.Composer.swapped`가 정해 `ctx['swap']`으로 넘기고(마스크는 `motion`에서 줌을 따라감), 마스크는 배경 질주와 `car_mask`를 함께 씀. 번쩍임은 `often`으로 1초에 세 번까지 제한(박자 간격 `ctx['period']`). 흑백 줌 점프는 비트가 없는 프레임에도 당긴 화면을 유지해야 해서 `ALWAYS`. 바퀴 마스크는 `engine.Composer.wheel_mask`(`wheels.boxed`). AI 자동 완성: 전환과 흑백 줌 점프는 `autopilot.LOOKS`와 `relation`의 점수로, 번쩍이는 세 효과는 `impact.spark`가 다른 번쩍임과 `CALM`초 넘게 떨어진 비트에, 등장 반복은 `impact.strike`가 가장 크게 터지기 직전에 넣음. 번쩍이는 효과를 새로 만들면 `impact.flashes`에도 넣을 것. 리눅스에서만 시험했고, 부품 모델이 없어 바퀴 인식은 실제 모델로 시험하지 못함 |
| 다크엔젤 전환(2027-01-02, 버전은 올리지 않음) | `angel.py`와 `engine.Composer.angelic`(`jump`의 가장 안쪽). 천사는 Blender로 미리 그린 투명 그림 `dark_angel.zip`(`f`, `m` 폴더에 WebP 48장씩)이라 PC에 Blender가 필요 없음. **두 Build 파일의 `--add-data`에서 빼면 효과가 나오지 않음**(로그에 안내가 남음). 차 마스크는 `car_mask`, 못 찾으면 가운데 타원. 시간은 `OUT`, `INN`, 색은 `LOOK`. AI 자동 완성에는 넣지 않음. 남성은 사용자의 대검 그림을 입체 메시에 입힌 것(`Art\relief.py`), 여성은 전부 모델링한 것. Blender 파일과 코드는 `D:\Working\Claude\Blender-3D\Models\DarkAngel`에 있음. 리눅스에서만 시험함 |
| 느리게(Slowed) 단추(v1.2.22 이후 추가, 버전은 올리지 않음) | 노래 만들기 창 02의 단추. `local_song.slowed`가 FFmpeg `asetrate`로 속도와 음을 같은 비율로 낮춘 새 파일 `…_Slowed75_LocalAI.mp3`를 만들고, .song.json에 늦춘 `bpm`, `duration`, `slowed`를 남김. 비율은 `SLOW`, 늦춘 뒤 70 BPM 아래와 이미 늦춘 노래는 막음. 리눅스에서만 시험함. 설명서에는 아직 없음 |
| 비슷하게 다시 단추(12월 31일, 버전은 올리지 않음) | 노래 만들기 창 04. `local_song.make`의 `near`(경로, 설정, `ALIKE`), 창은 `local_song_ui.again`. **시드만으로는 비슷해지지 않음**: `ace-lm`은 요청의 `seed`를 쓰지 않고 멜로디를 늘 새로 뽑고, `seed`는 `ace-synth`에만 쓰임(song-last-run.txt에서 두 시드가 다름). **분위기만**은 `--ref-audio`(30초), 저장된 시드, 조(`keyscale`)를 넘기고 구상은 새로 함. **흐름까지**(`cover` 1.0)와 **멜로디까지**(`cover-nofsq` 0.5)는 `TASKS`에 있고, 노래 전체를 `--src-audio`로 넘기며 `ace-lm`은 건너뜀. 길이 · BPM · 구간 박자는 고른 노래를 따름(`alike`). 조를 넘기지 않으면 음 높이가 달라짐. 새 노래는 .song.json의 `key`에 조를 남기고, 없으면 `key_of`가 소리에서 찾음(장조와 단조를 혼동할 수 있음). 비슷하게 만들 때는 저장한 목소리(02)를 쓰지 않음. .song.json에 `near`를 남겨 목록에 비슷하게로 표시. 리눅스 CPU에서 실제 모델로 22:20 곡 앞 15초만 비교함(바꾼 가사: 분위기만은 또렷함, 흐름까지는 일부, 멜로디까지는 거의 못 알아들음. 멜로디까지 1.0은 원래 가사를 그대로 부름). 전체 길이와 Windows 그래픽카드에서는 확인하지 못함 |
| 장면 배치 창의 미리보기와 다중 선택(12월 31일, 버전은 올리지 않음) | `BeatCut.sequencing`. 목록에서 영상을 누르면(`choose`, `look`) 메인 화면 목록의 같은 영상을 골라 메인 미리보기에 장면이 나오고, 두 번 누르면 `start_clip`으로 재생함. Ctrl, Shift, 끌기, 전체 선택으로 여러 개를 골라 비중을 한 번에 바꿈. 창은 화면 한가운데에 열고(사용자 요청, 미리보기 일부가 가려짐) 창을 늘리면 목록이 함께 커짐. 목록의 높이 설정은 6줄로 두고 창 크기로 키워야 창을 줄여도 아래 단추가 잘리지 않음. 리눅스 화면 시험만 함. 설명서와 README에는 아직 없음 |
| BPM은 못 찾을 때만 묻기(v1.2.22 이후 추가, 버전은 올리지 않음) | 내 음악과 영상 소리에서는 `BeatCut.lock_bpm`이 기준 BPM 칸을 '자동'으로 잠금. `music.find_beats`가 쓸 부분에서 박자를 못 찾으면 60초까지 들어 보고, 그래도 없으면 `engine.plan`이 `ask`로 물어봄(창은 `bpm_ui.py`, 작업 스레드는 답을 기다림). 새로 만드는 음악은 정한 BPM을 쓰고 묻지 않음 |
| 절반으로 잡힌 노래 속도(v1.2.21에 포함) | `music.analyze`가 150 BPM을 75로 잡는 노래가 있음. `autopilot.halved`가 박자 한가운데의 드럼을 보고 타임라인에 `double`을 남기면, `timeline.pulses`가 줌과 박자 효과를 두 배로 뛰게 함. 클립을 나누는 `beats`와 `marks`는 그대로임. 줌이 뛰는 자리는 `beat_grid`가 아니라 `pulses`를 쓸 것 |
| 차 이름 자동 인식(v1.2.9) | `carname.py`(사진 고르기, 모델 설치 `FILES`, 두 번 묻고 견주기 `verdict`), `posting_ui.py`의 `look`, `named`. 실행기는 `bin\llama-b13604-vulkan`의 `llama-mtmd-cli.exe`, 모델은 공유 폴더의 `models\Qwen3.5-9B`(약 6.6GB, 단추를 누르면 받음). 두 답이 같은 데까지만 이름으로 씀. 세부 등급은 자주 틀려서 묻지 않음(`ASK`). 리눅스에서 사용자가 만든 영상 8편으로 시험: 한 번 물었을 때 7편이 맞고 효과가 강한 노란 차(TEST07) 1편이 틀림. 두 번 물으면 BMW M2가 M2와 M4로 갈려 BMW까지만 채움. Windows와 그래픽카드에서는 아직 실행하지 않음. 실패 기록은 `BeatCut-AI\car-last-error.txt` |
| 음악 종류 단추(v1.2.23 이후 추가, 버전은 올리지 않음) | `BeatCut.pick_source`가 내 음악은 음원 보관함, ElevenLabs는 노래 만들기 창을 엶(따로 있던 두 단추는 사용자 요청으로 삭제). `video_sound`가 영상 소리에 쓰는 첫 영상의 정보를 보여 줌. 자동 추천이 어두운 자동차 영상마다 사이버펑크만 골라, `autopilot.vary`로 비슷한 장르까지 바꿔 가며 고르고 추천 창은 `autopilot.widen`으로 넓힘. 리눅스 화면 시험만 함 |
| 안 쓰는 파일 정리(v1.2.22 이후 추가, 버전은 올리지 않음) | 프로젝트 메뉴에서 엶. `cleanup.py`(찾기 `find`, 휴지통 `remove`), 창은 `cleanup_ui.py`. project.json과 지금 화면의 설정에 있는 글자를 모두 경로로 보고 견주므로 새 기능의 파일도 '쓰는 중'으로 남음. 대상은 Media, Timeline의 `track_*.wav` · `film_*`, Exports의 `BeatCut_*.mp4`(같은 이름의 json 포함)뿐이고, 완성 영상은 처음에 골라 두지 않음. 가사, 링크 저장, 공용 음악은 대상이 아님. 리눅스에서만 시험함(휴지통은 가짜로 대신함). 설명서와 README에는 아직 없음 |
| AI 자동 완성 예상 시간(v1.2.22 이후 추가, 버전은 올리지 않음) | `eta.py`. 단계(song, look, films, export)별 기본 시간에 최근 기록 5개의 가운데 값을 곱함. 기록은 `.cache\ai-times.json`에 완성했을 때만 남김. `autopilot.run`이 `stage`로 단계를 알리고, 영상 출력 중에는 실제 속도로 계산함. 선택 창은 `auto_ui.py`의 `show_guess`, 진행 중 글은 `BeatCut.py`의 `show_clock`. 단계를 새로 만들거나 순서를 바꾸면 `Track.stage`도 확인할 것 |
| 밤 분위기(12월 31일 추가, 버전은 올리지 않음) | `night.py`. 낮 장면을 밤처럼 바꾸는 색감 효과. 하늘은 색과 매끈함으로 찾고(`survey`), 땅과 차는 `tone`. 세기 60에서 완전한 밤, 그 위는 더 어두움. 어두운 장면은 거의 그대로 둠. `effects.apply`에서 가장 먼저 그림. 전환에 보이는 다음 장면은 `engine.opening`에서 따로 남겨 줌. AI 자동 완성의 '시간대 · 밤처럼'은 모든 클립에 넣음(`autopilot.decorate`). 설명서와 README에는 아직 없음 |
| 인트로의 차·배경색(12월 31일 추가, 버전은 올리지 않음) | `introcar.py`(색, 기록, `remake`), `intro_ui.py`(고르는 줄, 차 사진 창, 인트로 바꾸기 창). 사진과 색 준비는 `autopilot.gather`, 바탕색은 `look['back']`(비어 있으면 예전 그대로). 장면 폴더의 `recipe.json`에 글자와 색을 남겨 다시 만들 때 씀. 그 전에 만든 장면은 기록이 없어 제목을 다시 적어야 함. 새 디자인을 만들 때는 `designs.base`를 바탕색으로 쓸 것 |
| 비주얼라이저(2027-01-02, 버전은 올리지 않음) | `visualizer.py`(소리 듣기 `listen`, 그리기 `Painter`, 저장 `make`, 타임라인에 넣기 `put`), 창은 `visual_ui.py`, 여는 곳은 `timeline_ui.add_visual`. 추가 장면의 한 종류(`visual`)라 켜고 끄기, 출력, 안 쓰는 파일 정리가 다른 추가 장면과 같음. 미리 그려 두므로 음악이 바뀌면 다시 넣어야 함. 번쩍임을 막으려고 소리를 천천히 내려오게 따라감(`follow`). 천사가 사라지는 장면은 사용자가 다크엔젤 3D가 완성된 뒤에 넣기로 함(예시 코드는 프로젝트 파일 `auto-shorts/visualizer/Source`). 리눅스에서만 시험함 |
| 가사·보컬 | `song.py`, `song_ui.py`, `translate.py`, 영어 문구 `phrases.py`, `phrase_ui.py`, `voice_bank.py`, `voice_ui.py`, `mix_voice.py`, `lyric_archive.py` |
| 프로젝트·설정·음원 보관함 | `projects.py`, `preferences.py`, `tracks.py`, `library_ui.py` |

**버전과 설명서**(12월 29일 추가)
- `shared.py`(v1.1.0): SharedTools의 AI 파일을 프로그램 폴더 → 작업 폴더 → `E:/SharedTools` 순서로 찾습니다. AI 파일 경로를 새로 쓸 때는 `shared.find`, OpenCV 모델은 `shared.net`을 씁니다. v1.2.0부터 새로 내려받는 도구의 위치는 `shared.place(새 이름, 예전 위치, 설치 확인 파일)`로 정합니다(사용자 요청: 외부에서 받는 것은 모두 공유 폴더에). BeatCut의 임시 파일과 기록은 공유 폴더에 두지 않고 `quality.WORK`에 둡니다. 리눅스에서만 시험했고 E 드라이브가 없는 Windows PC에서는 확인하지 못했습니다.
- `version.py`: 버전 번호와 날짜. 메인 화면, 창 제목, 설명서가 모두 이 값을 읽습니다. 사용자가 직접 고치므로 건드리지 않습니다.
- `move_tools.py`, `Move_To_SharedTools.bat`: 예전 위치의 도구를 공유 폴더로 한 번 옮깁니다. 리눅스에서만 시험했고 사용자 PC에서 실행했는지는 확인이 필요합니다.
- `Manual\manual.html`: 설명서 본문. **사용자가 요청하기 전에는 고치지 않습니다**(12월 29일). v1.2.1의 쇼츠 이어 붙이기와 v1.2.2의 업로드 문구, v1.2.3의 속도 개선, v1.2.4의 창 배치 · 정렬 · 600초, v1.2.5의 바퀴 효과, v1.2.6의 휠 계속 회전과 차 점프 전환, v1.2.7의 음원 삭제 · 길이와 경과 시간은 설명서와 README에 아직 없습니다. 요청을 받으면 해당 부분과 맨 끝의 버전 정보를 고치고 `Manual\make_manual.py`를 실행하면 새 PDF가 나옵니다(Chrome이나 Edge 필요). 화면이 바뀌면 `Manual\images`의 그림도 바꿉니다.
- 설명서의 화면은 리눅스 시험 환경에서 찍었습니다. Windows에서 버전 표시와 `make_manual.py`, 새 PC 설치는 아직 확인하지 못했습니다.

## 7. 고칠 때 꼭 알아 둘 점

- **한글 경로**: Windows에서 `cv.imwrite`와 `cv.imread`는 한글 폴더에서 오류 없이 실패합니다. `quality.save`와 `quality.load`를 쓰세요. "새 프레임을 만들지 못했습니다" 오류의 원인이었습니다.
- **효과의 세기**(12월 31일): 화면과 저장에는 `effects.power`(5~300), 그릴 때는 `effects.strong`(100이면 160, 300이면 480)을 씁니다. 80까지는 같고 그 위만 커집니다(`KNEE`, `EXTRA`). 100을 넘긴 값(v1.2.25)은 `surge.py`의 `ease`와 `over`로 누그러뜨리며, 100까지의 그림은 바뀌지 않아야 합니다. 효과별 최댓값은 `effects.LIMIT`. 섞는 비율로 쓰는 값은 1을 넘지 않게 막아야 합니다.
- **새 효과 추가**: `effects.py`의 `NAMES`(그리는 순서이자 저장되는 이름), `GROUPS_UI`(화면 묶음)에 넣습니다. 박자와 무관하면 `ALWAYS`, 클립 전체용이라 구간에 못 쓰면 `CUT_ONLY`에도 넣습니다.
- **워터마크 기본값**: `mark_store.py`가 `BeatCut-Private\watermark-default.json`에 저장하고 로고는 `BeatCut-Private\Watermark`에 복사합니다. 새 프로젝트에만 씁니다. `watermark.DEFAULT`는 예전 프로젝트의 빠진 값을 채우므로 사용자 기본값으로 바꾸지 마세요.
- **미리보기 갱신**: 클립 그림에 영향을 주는 값을 새로 만들면 `timeline_ui.signatures()`에도 넣어야 화면이 다시 그려집니다.
- **전환 효과**는 컷 앞의 클립에 저장됩니다. 마지막 클립에서는 보이지 않습니다.
- **타임라인에 새 자료 추가**: `timeline.clean`에서 검사해 남기고, 파일 경로가 있으면 `projects.py`에서도 처리합니다. 다시 자동 배치해도 남아야 하면 `BeatCut.py`에서 옮겨 줍니다.
- **새 장르**는 `PRESETS` 맨 끝에만 추가합니다. 앞쪽 순서를 추천과 작곡 코드가 번호로 사용합니다.
- **추가한 음악의 위치**는 `layers.py`의 `start`(프레임)입니다. 0보다 작으면 노래 앞부분을 그만큼 건너뜁니다. 소리는 `layers.source`로 읽고, 앞뒤 붙이기·자르기(`ends.py`)에서도 함께 옮깁니다.
- **취소 처리**: `InterruptedError`는 `OSError`의 한 종류입니다. `except OSError`보다 먼저 다시 던져야 취소가 오류로 바뀌지 않습니다.
- **영상 변환**은 원본보다 작은 크기를 골라도 줄이지 않습니다. 새 프레임은 전체 화면으로 먼저 만들고, 실패하면 2, 4, 8조각으로 나눕니다. 화질 개선은 짧은 변 1080(강하게는 720)으로 줄인 뒤 AI로 다시 키웁니다.
- **줄바꿈**: `BeatCut.py`와 `projects.py`는 LF입니다. `car_ai.py`, `library_ui.py`, `sequence.py`, `voice_bank.py`, `voice_ui.py`, `watermark.py`는 LF가 대부분이고 CRLF가 몇 줄 섞여 있습니다. 나머지 소스와 README는 CRLF입니다. 그대로 유지해야 Git 변경 내역이 커지지 않습니다.
- 클래식 10곡과 `classic.py`는 사용자 요청으로 지웠습니다. 필요하면 Git 커밋 `7c05a2d`에 있습니다.
- 효과음과 반복 보컬은 녹음을 가져온 것이 아니라 코드로 계산한 소리입니다. 그래서 출처 표시가 필요 없다고 안내했습니다.

## 8. 시험 방법

지금까지는 클라우드 리눅스에서 소스를 복사해 시험했습니다. Windows EXE와 그래픽카드 실행은 여기서 확인할 수 없습니다.
- 화면 시험은 가상 화면(`xvfb-run`)에서 실제 창을 열고 단추를 누르는 스크립트로 했습니다. `winsound`는 가짜 모듈로 바꿨습니다.
- 스크립트는 이 문서를 만든 이전 Claude 프로젝트의 파일 `beatcut-timeline/tests`에 보관했습니다. 경로가 당시 환경(`/home/user/...`)에 맞춰져 있고 시험 영상은 들어 있지 않아, 그대로는 실행되지 않습니다. 참고용입니다.
- 사용량을 아끼려면 고친 기능에 관련된 시험만 하고, 최소한 문법 검사는 하세요.
- **버전 번호는 사용자가 직접 고칩니다.** 소스를 바꿔도 `version.py`는 건드리지 않습니다(2026-12-30 요청).
- PC 파일에 쓰기 전에는 사용자가 그사이 고친 것이 없는지 확인하고, 쓴 뒤에는 내용이 같은지 확인합니다.

## 9. 새 대화를 시작할 때 붙여 넣을 말

> `D:\Working\Claude\BeatCut-Library` 폴더의 `HANDOFF.md`를 먼저 읽고 이어서 작업해 줘. 수정한 소스에는 간단한 설명을 넣고, 사용량은 적게, 답변은 간결하고 쉽게 해 줘.
