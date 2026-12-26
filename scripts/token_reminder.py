"""토큰이 안 되거나 넣은 지 45일이 지나면 텔레그램으로 알립니다. 통합 로그인 토큰은 만료일을 조회할 수 없어 60일로 봅니다."""
import datetime

import ig
import publish
import telegram

REMIND_AFTER = 45
GUIDE = ("Meta 앱의 'API setup with Unified login'에서 lottegiants1991 토큰을 새로 만들어 GitHub secret IG_ACCESS_TOKEN에 넣고, "
         "저장소의 token-issued.txt를 그날 날짜로 바꿔 주세요.")


def message(today):
    try:
        ig.account_id()
    except ig.IGError as error:
        return f"[롯데자이언츠] 인스타 토큰이 작동하지 않아 카드뉴스가 올라가지 않습니다.\n{error}\n{GUIDE}"
    issued = datetime.date.fromisoformat((publish.ROOT / "token-issued.txt").read_text().strip())
    days = (today - issued).days
    if days >= REMIND_AFTER:
        return f"[롯데자이언츠] 인스타 토큰을 넣은 지 {days}일이 됐습니다. 60일째부터 막힐 수 있습니다.\n{GUIDE}"
    return None


if __name__ == "__main__":
    text = message(datetime.datetime.now(publish.KST).date())
    print(text or "토큰 정상")
    if text and not telegram.notify(text):
        raise SystemExit(1)
