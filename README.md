# lotte-instagram

롯데 팬 계정 [@lottegiants1991](https://www.instagram.com/lottegiants1991/)의 카드뉴스와 릴스를 인스타그램에 자동으로 올립니다. 구단과 관계없는 비공식 계정입니다.

## 발행

1. 카드 폴더(`01.png`~, `caption.txt`)를 발행용으로 바꿉니다. PNG는 인스타 API가 받지 않아 JPEG로 변환합니다.
   `python3 scripts/prepare_post.py <카드 폴더> 2026-12-27 09-topic` (Pillow 필요)
2. `posts/2026-12-27/09-topic/`을 커밋해 `main`이나 `claude/`로 시작하는 브랜치에 푸시하면 **바로 발행됩니다**.

- 오늘과 어제(한국 시간) 날짜 폴더만 올립니다.
- 올린 게시물은 `published/<날짜>/<HH-주제>` 태그로 남고, 태그가 있으면 다시 올리지 않습니다.
- 실패하면 Actions에서 실패한 실행을 다시 돌립니다. "올라갔는지 확인하세요"라고 나오면 인스타를 먼저 확인합니다.
- 규격: 2~10장, 같은 크기, 비율 4:5~1.91:1, 장당 8MB 이하, 캡션 2,200자, 해시태그 30개 이하.

### 릴스

`posts/<날짜>/<HH-주제>/`에 아래 파일만 넣고 푸시하면 카드뉴스 대신 릴스로 **바로 발행됩니다**. `prepare_post.py`는 쓰지 않습니다.

- `reel.mp4`: 95MB 이하(GitHub 파일 제한), 3초~15분, 9:16 권장, H.264 또는 HEVC 영상과 AAC 48kHz 이하 음성. ffmpeg로 만들 때 `-movflags +faststart -use_editlist 0`을 붙입니다.
- `cover.jpg`: 9:16 JPEG, 8MB 이하
- `caption.txt`: 카드뉴스와 같은 제한
- `audio.json` (선택): 인스타 음원을 붙입니다. 예: `{"audio_id": "123", "audio_volume": 80, "video_volume": 60}`. 음량은 1~100이고, `audio_id`는 Instagram API의 `ig_audio` 검색으로 찾습니다.

발행 전에 파일 구성, 동영상 크기와 구조, 표지, 캡션을 검사합니다. 길이와 코덱은 검사하지 않습니다.

## Secrets (Settings > Secrets and variables > Actions)

| 이름 | 내용 |
| --- | --- |
| `IG_ACCESS_TOKEN` | Meta 앱의 **API setup with Unified login**에서 만든 토큰 (`EA`로 시작) |
| `TELEGRAM_BOT_TOKEN` | (선택) 발행 알림을 보낼 텔레그램 봇 토큰 |
| `TELEGRAM_CHAT_ID` | (선택) 알림을 받을 채팅 ID. 봇에게 먼저 말을 걸어 두어야 합니다 |

텔레그램 값이 없거나 알림이 실패해도 발행은 그대로 됩니다.

## 토큰 교체

토큰 만료일은 API로 조회되지 않아 60일로 봅니다. 매주 월요일에 점검해, 토큰이 안 되거나 넣은 지 45일이 지나면 텔레그램으로 알립니다. 알림이 오면 토큰을 새로 만들어 `IG_ACCESS_TOKEN`에 넣고 `token-issued.txt`를 그날 날짜로 바꿉니다.

연결 상태는 Actions의 **연결 확인**으로 게시물 없이 점검합니다. 텔레그램에는 테스트 메시지가 갑니다.

테스트: `python3 -m unittest discover tests`
