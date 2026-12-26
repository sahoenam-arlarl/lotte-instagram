"""임시 진단: 토큰을 Facebook 로그인 방식으로 쓸 수 있는지 조회만 합니다. 로그가 공개되므로 다른 계정 이름은 찍지 않습니다."""
import json, os, time, urllib.error, urllib.parse, urllib.request
T = os.environ["IG_ACCESS_TOKEN"].strip()
def get(path, **p):
    p["access_token"] = T
    try:
        with urllib.request.urlopen(f"https://graph.facebook.com/v26.0/{path}?{urllib.parse.urlencode(p)}", timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try: d = json.load(e)["error"]
        except Exception: d = {}
        print(f"진단 {path.split('/')[-1]}: HTTP {e.code} code={d.get('code')} subcode={d.get('error_subcode')} type={d.get('type')}")
    except Exception as e:
        print(f"진단 {path.split('/')[-1]}: {type(e).__name__}")
me = get("me", fields="id")
print("진단 토큰 유효:", bool(me))
d = (get("debug_token", input_token=T) or {}).get("data", {})
exp = d.get("expires_at")
print("진단 종류:", d.get("type"), "남은 시간(시간):", "만료 없음" if exp == 0 else exp and round((exp - time.time()) / 3600, 1))
perms = get("me/permissions") or {}
print("진단 허용된 권한:", sorted(x["permission"] for x in perms.get("data", []) if x["status"] == "granted"))
pages = (get("me/accounts", fields="instagram_business_account{id,username}", limit=100) or {}).get("data", [])
ig = [p["instagram_business_account"] for p in pages if "instagram_business_account" in p]
hit = [a for a in ig if a.get("username") == "lottegiants1991"]
print("진단 페이지 수:", len(pages), "인스타 연결 수:", len(ig), "lottegiants1991 연결:", bool(hit))
if hit:
    print("진단 발행 한도 조회:", (get(f"{hit[0]['id']}/content_publishing_limit") or {}).get("data"))
