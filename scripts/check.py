"""게시하지 않고 토큰, 계정, 발행 권한만 조회합니다."""
import ig

EXPECTED = "lottegiants1991"

me = ig.call("GET", "me", fields="user_id,username,account_type")
print(f"계정: {me['username']} ({me.get('account_type')})")
if me["username"] != EXPECTED:
    raise SystemExit(f"토큰이 {EXPECTED} 계정의 것이 아닙니다.")
limit = ig.call("GET", f"{me['user_id']}/content_publishing_limit", fields="quota_usage,config")
print(f"발행 한도 조회 성공: {limit['data']}")
