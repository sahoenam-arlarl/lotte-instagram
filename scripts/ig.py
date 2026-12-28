"""Instagram API(통합 로그인 방식) 호출 공통 코드. 표준 라이브러리만 씁니다."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://graph.facebook.com/v26.0"
USERNAME = "lottegiants1991"  # 이 계정이 아니면 발행하지 않습니다.


class IGError(Exception):
    """API가 오류를 돌려줌. 보통 처리되지 않은 것이지만 media_publish는 예외가 있어 따로 확인합니다."""

    def __init__(self, message, subcode=None):
        super().__init__(message)
        self.subcode = subcode


class IGUnknown(Exception):
    """응답을 받지 못함. 요청이 처리됐는지 알 수 없습니다."""


def token():
    value = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    if not value:
        raise SystemExit("IG_ACCESS_TOKEN secret이 비어 있습니다. 저장소 Settings > Secrets and variables > Actions를 확인하세요.")
    return value


def call(method, path, **params):
    data = urllib.parse.urlencode(params)
    headers = {"Authorization": f"Bearer {token()}"}
    if method == "GET":
        request = urllib.request.Request(f"{BASE}/{path}?{data}", headers=headers)
    else:
        request = urllib.request.Request(f"{BASE}/{path}", data=data.encode(), headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode(errors="replace")
        subcode = None
        try:
            detail = json.loads(body)["error"]
            subcode = detail.get("error_subcode")
            message = f"{detail.get('message')} (code {detail.get('code')}, subcode {detail.get('error_subcode')})"
        except (ValueError, KeyError, TypeError, AttributeError):
            message = "본문을 해석할 수 없는 오류"
        text = f"{path}: HTTP {error.code} {message}"
        raise (IGUnknown(text) if error.code >= 500 else IGError(text, subcode)) from None
    except (OSError, ValueError) as error:
        # 로그가 공개되므로 예외 원문 대신 종류만 남깁니다.
        raise IGUnknown(f"{path}: 응답을 받지 못함 ({type(error).__name__})") from None


def account_id():
    """토큰으로 접근할 수 있는 계정 중 USERNAME의 ID를 돌려줍니다."""
    accounts = call("GET", "me/assigned_instagram_accounts", fields="id,username", limit=100)["data"]
    for account in accounts:
        if account.get("username", "").lower() == USERNAME:
            return account["id"]
    raise IGError(f"이 토큰으로 @{USERNAME} 계정에 접근할 수 없습니다 (접근 가능한 계정 {len(accounts)}개)")
