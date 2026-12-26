"""Instagram API(통합 로그인 방식) 호출 공통 코드. 표준 라이브러리만 씁니다."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://graph.facebook.com/v26.0"
USERNAME = "lottegiants1991"  # 이 계정이 아니면 발행하지 않습니다.


class IGError(Exception):
    """API가 요청을 거절함. 요청이 처리되지 않은 것이 확실합니다."""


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
        try:
            detail = json.loads(body)["error"]
            message = f"{detail.get('message')} (code {detail.get('code')}, subcode {detail.get('error_subcode')})"
        except (ValueError, KeyError, TypeError, AttributeError):
            message = "본문을 해석할 수 없는 오류"
        kind = IGUnknown if error.code >= 500 else IGError
        raise kind(f"{path}: HTTP {error.code} {message}") from None
    except (OSError, ValueError) as error:
        # 로그가 공개되므로 예외 원문 대신 종류만 남깁니다.
        raise IGUnknown(f"{path}: 응답을 받지 못함 ({type(error).__name__})") from None


def upload(container, path):
    """동영상 파일을 컨테이너에 직접 올립니다. 이 주소만 Bearer가 아니라 OAuth를 씁니다."""
    url = f"{BASE.replace('graph', 'rupload', 1).replace('.com/', '.com/ig-api-upload/', 1)}/{container}"
    data = path.read_bytes()
    headers = {"Authorization": f"OAuth {token()}", "offset": "0", "file_size": str(len(data)),
               "Content-Type": "application/octet-stream"}
    # 아직 발행 전이므로 어떤 실패든 처음부터 다시 해도 안전합니다.
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=600) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        try:
            detail = json.load(error)["debug_info"]
            message = f"{detail.get('type')}: {detail.get('message')}"
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            message = "본문을 해석할 수 없는 오류"
        raise IGError(f"동영상 전송: HTTP {error.code} {message}") from None
    except (OSError, ValueError) as error:
        raise IGError(f"동영상 전송 실패 ({type(error).__name__})") from None
    if not result.get("success"):
        raise IGError("동영상 전송이 거절됐습니다")


def account_id():
    """토큰으로 접근할 수 있는 계정 중 USERNAME의 ID를 돌려줍니다."""
    accounts = call("GET", "me/assigned_instagram_accounts", fields="id,username", limit=100)["data"]
    for account in accounts:
        if account.get("username", "").lower() == USERNAME:
            return account["id"]
    raise IGError(f"이 토큰으로 @{USERNAME} 계정에 접근할 수 없습니다 (접근 가능한 계정 {len(accounts)}개)")
