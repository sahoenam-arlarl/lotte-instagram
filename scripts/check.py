"""게시하지 않고 토큰, 계정, 발행 권한만 조회합니다."""
import re

import ig

EXPECTED = "lottegiants1991"


def shape_problem(value):
    """토큰 모양의 문제. 로그가 공개되므로 값이나 길이는 알리지 않습니다."""
    if re.fullmatch(r"[0-9a-f]{32}", value):
        return "토큰이 아니라 앱 시크릿 코드로 보입니다"
    if value.isdigit():
        return "토큰이 아니라 숫자로 된 ID로 보입니다"
    if value.startswith("EA"):
        return "페이스북 로그인 방식의 토큰으로 보입니다. Instagram 로그인 방식 토큰이 필요합니다"
    if re.search(r"\s", value):
        return "값 중간에 공백이나 줄바꿈이 있습니다"
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        return "토큰에 없는 기호(따옴표, =, 말줄임표 등)가 섞여 있습니다"
    if not value.startswith("IG"):
        return "IG로 시작하지 않습니다"
    if len(value) < 100:
        return "토큰이 중간에 잘린 것 같습니다"
    return None


try:
    me = ig.call("GET", "me", fields="user_id,username,account_type")
except ig.IGError as error:
    raise SystemExit(f"{error}\n값 모양: {shape_problem(ig.token()) or '이상 없음. 만료됐거나 취소된 토큰일 수 있습니다'}")
print(f"계정: {me['username']} ({me.get('account_type')})")
if me["username"] != EXPECTED:
    raise SystemExit(f"토큰이 {EXPECTED} 계정의 것이 아닙니다.")
limit = ig.call("GET", f"{me['user_id']}/content_publishing_limit", fields="quota_usage,config")
print(f"발행 한도 조회 성공: {limit['data']}")
