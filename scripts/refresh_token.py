"""60일 토큰을 갱신하고, 새 토큰을 IG_ACCESS_TOKEN secret에 저장합니다.

secret을 고치려면 이 저장소의 Secrets 쓰기 권한이 있는 GH_SECRETS_TOKEN이 필요합니다.
"""
import os
import subprocess

import ig

if not os.environ.get("GH_TOKEN"):
    raise SystemExit("GH_SECRETS_TOKEN secret이 없어 토큰을 갱신할 수 없습니다. README의 '토큰 갱신'을 확인하세요.")
result = ig.call("GET", "refresh_access_token", versioned=False, grant_type="ig_refresh_token")
print(f"::add-mask::{result['access_token']}", flush=True)
subprocess.run(["gh", "secret", "set", "IG_ACCESS_TOKEN", "--repo", os.environ["GITHUB_REPOSITORY"]],
               input=result["access_token"], text=True, check=True)
print(f"갱신됨. 남은 기간: {result['expires_in'] // 86400}일")
