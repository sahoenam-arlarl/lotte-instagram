"""posts/<날짜>/<HH-주제>/ 가운데 아직 올리지 않은 오늘·어제 게시물을 인스타에 올립니다.

중복 방지: 최종 발행 직전에 git 태그 published/<날짜>/<HH-주제>를 만듭니다.
태그가 있으면 다시 올리지 않습니다.
"""
import datetime
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

import ig
import telegram

ROOT = Path(__file__).resolve().parent.parent
KST = datetime.timezone(datetime.timedelta(hours=9))
SLUG = re.compile(r"([01][0-9]|2[0-3])-[a-z0-9]+(-[a-z0-9]+)*")
MAX_BYTES = 8 * 1024 * 1024


def jpeg_size(path):
    """JPEG 헤더에서 (너비, 높이)를 읽습니다."""
    data = path.read_bytes()
    if data[:3] != b"\xff\xd8\xff":
        raise ValueError(f"{path.name}: JPEG가 아닙니다")
    pos = 2
    while pos + 9 <= len(data) and data[pos] == 0xFF:
        marker = data[pos + 1]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        pos += 2 + struct.unpack(">H", data[pos + 2:pos + 4])[0]
    raise ValueError(f"{path.name}: 크기를 읽을 수 없습니다")


def load_post(folder):
    """인스타 규격을 확인하고 (이미지 목록, 캡션)을 돌려줍니다."""
    images = sorted(folder.glob("*.jpg"))
    if [p.name for p in images] != [f"{i:02}.jpg" for i in range(1, len(images) + 1)]:
        raise ValueError("이미지 이름은 01.jpg부터 빠짐없이 이어져야 합니다")
    if not 2 <= len(images) <= 10:
        raise ValueError(f"이미지는 2~10장이어야 합니다 (지금 {len(images)}장)")
    sizes = {jpeg_size(p) for p in images}
    if len(sizes) != 1:
        raise ValueError("이미지 크기가 서로 다릅니다")
    width, height = sizes.pop()
    if not 0.8 <= width / height <= 1.91:
        raise ValueError(f"비율이 4:5~1.91:1을 벗어났습니다 ({width}x{height})")
    for path in images:
        if path.stat().st_size > MAX_BYTES:
            raise ValueError(f"{path.name}: 8MB를 넘습니다")
    caption = (folder / "caption.txt").read_text(encoding="utf-8").strip()
    if not caption:
        raise ValueError("캡션이 비어 있습니다")
    if len(caption) > 2200:
        raise ValueError(f"캡션이 2,200자를 넘습니다 ({len(caption)}자)")
    if len(re.findall(r"#\w+", caption)) > 30:
        raise ValueError("해시태그가 30개를 넘습니다")
    if len(re.findall(r"@\w+", caption)) > 20:
        raise ValueError("@ 표시가 20개를 넘습니다")
    return images, caption


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def published_tags():
    lines = git("ls-remote", "--tags", "origin", "refs/tags/published/*").splitlines()
    return {line.split("refs/tags/")[1] for line in lines}


def pending(today, tags):
    """오늘과 어제 날짜의 폴더 중 태그가 없는 것. 오래된 소식은 뒤늦게 올리지 않습니다."""
    found = []
    for day in (today - datetime.timedelta(days=1), today):
        base = ROOT / "posts" / day.isoformat()
        for folder in sorted(base.glob("*/")):
            if f"published/{day.isoformat()}/{folder.name}" not in tags:
                found.append(folder)
    return found


def wait_until_ready(container):
    for _ in range(30):
        status = ig.call("GET", container, fields="status_code,status")
        if status["status_code"] == "FINISHED":
            return
        if status["status_code"] != "IN_PROGRESS":
            raise ig.IGError(f"이미지 처리 실패: {status}")
        time.sleep(10)
    raise ig.IGError("이미지 처리가 5분 안에 끝나지 않았습니다")


def publish_post(folder, user_id, repo, sha):
    if not SLUG.fullmatch(folder.name):
        raise ValueError("폴더 이름은 HH-주제(영문 소문자, 숫자, 하이픈)여야 합니다")
    images, caption = load_post(folder)
    path = folder.relative_to(ROOT).as_posix()
    children = []
    for image in images:
        url = f"https://raw.githubusercontent.com/{repo}/{sha}/{path}/{image.name}"
        children.append(ig.call("POST", f"{user_id}/media", image_url=url, is_carousel_item="true")["id"])
    for child in children:
        wait_until_ready(child)
    carousel = ig.call("POST", f"{user_id}/media", media_type="CAROUSEL",
                       children=",".join(children), caption=caption)["id"]
    wait_until_ready(carousel)

    ref = f"refs/tags/published/{folder.parent.name}/{folder.name}"
    # 빈 lease는 태그가 아직 없을 때만 성공합니다. 다른 실행이 먼저 만들었으면 여기서 멈춥니다.
    git("push", f"--force-with-lease={ref}:", "origin", f"{sha}:{ref}")
    try:
        media = ig.call("POST", f"{user_id}/media_publish", creation_id=carousel)["id"]
    except ig.IGError:
        # 거절된 것이 확실하므로 다시 시도할 수 있게 태그를 지웁니다.
        git("push", "origin", f":{ref}")
        raise
    except ig.IGUnknown as error:
        raise ig.IGUnknown(f"{error}. 올라갔는지 인스타에서 확인하세요. 안 올라갔으면 태그 {ref}를 지우고 다시 실행하세요.") from None
    try:
        link = ig.call("GET", media, fields="permalink")["permalink"]
    except (ig.IGError, ig.IGUnknown):
        link = f"media id {media}"
    return link


def main():
    repo, sha = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    folders = pending(datetime.datetime.now(KST).date(), published_tags())
    if not folders:
        print("올릴 게시물이 없습니다.")
        return
    user_id = ig.call("GET", "me", fields="user_id")["user_id"]
    failed = False
    for folder in folders:
        name = f"{folder.parent.name}/{folder.name}"
        try:
            link = publish_post(folder, user_id, repo, sha)
            print(f"발행됨: {name} {link}")
            title = (folder / "caption.txt").read_text(encoding="utf-8").strip().splitlines()[0]
            telegram.notify(f"[롯데자이언츠] 인스타에 새 카드뉴스가 올라갔습니다.\n{title}\n{link}")
        except (ValueError, OSError, ig.IGError, ig.IGUnknown) as error:
            failed = True
            print(f"::error::{name}: {error}")
        except subprocess.CalledProcessError as error:
            failed = True
            print(f"::error::{name}: git 태그 처리 실패: {error.stderr.strip()}")
    sys.exit(failed)


if __name__ == "__main__":
    main()
