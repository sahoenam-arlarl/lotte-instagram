"""Instagram API(Instagram 로그인 방식) 호출 공통 코드. 표준 라이브러리만 씁니다."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

HOST = "https://graph.instagram.com"
VERSION = "v26.0"


class IGError(Exception):
    """API가 요청을 거절함. 요청이 처리되지 않은 것이 확실합니다."""


class IGUnknown(Exception):
    """응답을 받지 못함. 요청이 처리됐는지 알 수 없습니다."""


def token():
    value = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    if not value:
        raise SystemExit("IG_ACCESS_TOKEN secret이 비어 있습니다. 저장소 Settings > Secrets and variables > Actions를 확인하세요.")
    return value


def call(method, path, versioned=True, **params):
    params["access_token"] = token()
    data = urllib.parse.urlencode(params)
    url = f"{HOST}/{VERSION}/{path}" if versioned else f"{HOST}/{path}"
    if method == "GET":
        request = urllib.request.Request(f"{url}?{data}")
    else:
        request = urllib.request.Request(url, data=data.encode(), method=method)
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
        # 예외 원문에 주소(토큰 포함)가 섞이지 않도록 종류만 남깁니다.
        raise IGUnknown(f"{path}: 응답을 받지 못함 ({type(error).__name__})") from None
