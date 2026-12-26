"""텔레그램 알림. secret이 없으면 건너뛰고, 실패해도 발행에는 영향을 주지 않습니다."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request


def call(method, **params):
    """TELEGRAM_CHAT_ID의 채팅에 요청합니다. secret이 없으면 None, 있으면 성공 여부를 돌려줍니다."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        print("텔레그램: TELEGRAM_BOT_TOKEN이나 TELEGRAM_CHAT_ID가 없어 건너뜁니다.")
        return None
    data = urllib.parse.urlencode({"chat_id": chat, **params}).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{method}", data=data, timeout=30):
            return True
    except urllib.error.HTTPError as error:
        try:
            reason = json.load(error)["description"]
        except (ValueError, KeyError, TypeError):
            reason = "이유를 읽을 수 없음"
        print(f"::warning::텔레그램 실패: HTTP {error.code} {reason}")
    except Exception as error:  # 알림 문제로 발행 실행이 실패하면 안 됩니다.
        # 예외 원문에 주소(토큰 포함)가 섞이지 않도록 종류만 남깁니다.
        print(f"::warning::텔레그램 실패: {type(error).__name__}")
    return False


def notify(text):
    return call("sendMessage", text=text)


if __name__ == "__main__":
    # 메시지를 보내지 않고 봇과 채팅 연결만 확인합니다.
    result = call("getChat")
    if result:
        print("텔레그램: 봇이 채팅을 찾았습니다.")
    raise SystemExit(result is False)
