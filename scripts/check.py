"""게시하지 않고 토큰, 계정, 발행 권한만 조회합니다."""
import datetime

import ig


def day(timestamp):
    if not timestamp:
        return "없음"
    return datetime.datetime.fromtimestamp(timestamp, datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()


user_id = ig.account_id()
print(f"계정: {ig.USERNAME}")
limit = ig.call("GET", f"{user_id}/content_publishing_limit", fields="quota_usage,config")
print(f"발행 한도 조회 성공: {limit['data']}")
try:
    info = ig.call("GET", "debug_token", input_token=ig.token())["data"]
    print(f"토큰 만료일: {day(info.get('expires_at'))}, 데이터 접근 만료일: {day(info.get('data_access_expires_at'))}")
except (ig.IGError, ig.IGUnknown) as error:
    print(f"토큰 만료일을 확인하지 못했습니다: {error}")
