# lotte-instagram

롯데 팬 계정 [@lottegiants1991](https://www.instagram.com/lottegiants1991/)의 카드뉴스를 인스타그램에 자동으로 올립니다. 구단과 관계없는 비공식 계정입니다.

## 발행

1. 카드 폴더(`01.png`~, `caption.txt`)를 발행용으로 바꿉니다. PNG는 인스타 API가 받지 않아 JPEG로 변환합니다.
   `python3 scripts/prepare_post.py <카드 폴더> 2026-12-27 09-topic` (Pillow 필요)
2. `posts/2026-12-27/09-topic/`을 커밋해 `main`이나 `claude/`로 시작하는 브랜치에 푸시하면 **바로 발행됩니다**.

- 오늘과 어제(한국 시간) 날짜 폴더만 올립니다.
- 올린 게시물은 `published/<날짜>/<HH-주제>` 태그로 남고, 태그가 있으면 다시 올리지 않습니다.
- 실패하면 Actions에서 실패한 실행을 다시 돌립니다. "올라갔는지 확인하세요"라고 나오면 인스타를 먼저 확인합니다.
- 규격: 2~10장, 같은 크기, 비율 4:5~1.91:1, 장당 8MB 이하, 캡션 2,200자, 해시태그 30개 이하.

## Secrets (Settings > Secrets and variables > Actions)

| 이름 | 내용 |
| --- | --- |
| `IG_ACCESS_TOKEN` | Instagram 로그인 방식의 60일 토큰 |
| `GH_SECRETS_TOKEN` | 토큰 갱신용 GitHub fine-grained 토큰. 이 저장소만 선택하고 Repository permissions의 Secrets를 Read and write로 설정 |
| `TELEGRAM_BOT_TOKEN` | (선택) 발행 알림을 보낼 텔레그램 봇 토큰 |
| `TELEGRAM_CHAT_ID` | (선택) 알림을 받을 채팅 ID. 봇에게 먼저 말을 걸어 두어야 합니다 |

텔레그램 값이 없거나 알림이 실패해도 발행은 그대로 됩니다.

## 토큰 갱신

매달 2일과 16일에 토큰을 갱신해 secret에 다시 저장합니다. `GH_SECRETS_TOKEN`이 없거나 만료되면 실행이 실패합니다. 60일 안에 갱신하지 못하면 Meta 앱 화면에서 토큰을 새로 만들어 `IG_ACCESS_TOKEN`에 넣어야 합니다.

연결 상태는 Actions의 **연결 확인**으로 게시물 없이 점검합니다. 텔레그램에는 테스트 메시지가 갑니다.

테스트: `python3 -m unittest discover tests`
