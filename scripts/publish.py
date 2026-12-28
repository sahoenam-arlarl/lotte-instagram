"""posts/<날짜>/<HH-주제>/ 가운데 아직 올리지 않은 오늘·어제 게시물을 인스타에 올립니다.

중복 방지: 최종 발행 직전에 git 태그 published/<날짜>/<HH-주제>를 만듭니다.
태그가 있으면 다시 올리지 않습니다.
"""
import datetime
import json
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
MAYBE_PUBLISHED = 2207051  # 이 오류를 돌려주고도 실제로는 올라간 적이 있습니다 (2026-12-28)
MAX_BYTES = 8 * 1024 * 1024
MAX_VIDEO_BYTES = 95 * 1024 * 1024  # GitHub는 파일 하나를 100MB까지만 받습니다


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


def check_mp4(path):
    """MP4인지, 재생 정보(moov)가 영상 데이터(mdat)보다 앞에 있는지 확인합니다."""
    if path.stat().st_size > MAX_VIDEO_BYTES:
        raise ValueError(f"{path.name}: 95MB를 넘습니다")
    data = path.read_bytes()
    pos, boxes = 0, []
    while pos + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[pos:pos + 8])
        if size == 1 and pos + 16 <= len(data):
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
        boxes.append(kind)
        if size < 8:
            break
        pos += size
    if boxes[:1] != [b"ftyp"] or b"moov" not in boxes or b"mdat" not in boxes:
        raise ValueError(f"{path.name}: MP4가 아니거나 파일이 깨졌습니다")
    if boxes.index(b"moov") > boxes.index(b"mdat"):
        raise ValueError(f"{path.name}: moov가 파일 앞에 있어야 합니다 (ffmpeg -movflags +faststart)")


def load_reel(folder):
    """릴스 폴더(reel.mp4, cover.jpg, caption.txt, 선택 audio.json)를 확인하고 (캡션, 음원 설정)을 돌려줍니다."""
    video, cover = folder / "reel.mp4", folder / "cover.jpg"
    if {p.name for p in folder.iterdir()} - {"audio.json"} != {"caption.txt", "cover.jpg", "reel.mp4"}:
        raise ValueError("릴스 폴더에는 reel.mp4, cover.jpg, caption.txt와 선택 파일 audio.json만 있어야 합니다")
    check_mp4(video)
    width, height = jpeg_size(cover)
    if width * 16 != height * 9:
        raise ValueError(f"표지는 9:16이어야 합니다 ({width}x{height})")
    if cover.stat().st_size > MAX_BYTES:
        raise ValueError("cover.jpg: 8MB를 넘습니다")
    return load_caption(folder), load_audio(folder)


def load_audio(folder):
    """audio.json의 인스타 음원 설정. 파일이 없으면 None."""
    path = folder / "audio.json"
    if not path.exists():
        return None
    audio = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(audio, dict) or set(audio) != {"audio_id", "audio_volume", "video_volume"}:
        raise ValueError("audio.json에는 audio_id, audio_volume, video_volume이 있어야 합니다")
    if not isinstance(audio["audio_id"], str) or not audio["audio_id"].isdigit():
        raise ValueError("audio.json: audio_id는 따옴표로 감싼 숫자여야 합니다")
    for key in ("audio_volume", "video_volume"):
        if type(audio[key]) is not int or not 1 <= audio[key] <= 100:
            raise ValueError(f"audio.json: {key}는 1~100이어야 합니다")
    return audio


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
    return images, load_caption(folder)


def load_caption(folder):
    caption = (folder / "caption.txt").read_text(encoding="utf-8").strip()
    if not caption:
        raise ValueError("캡션이 비어 있습니다")
    if len(caption) > 2200:
        raise ValueError(f"캡션이 2,200자를 넘습니다 ({len(caption)}자)")
    if len(re.findall(r"#\w+", caption)) > 30:
        raise ValueError("해시태그가 30개를 넘습니다")
    if len(re.findall(r"@\w+", caption)) > 20:
        raise ValueError("@ 표시가 20개를 넘습니다")
    return caption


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
            raise ig.IGError(f"미디어 처리 실패: {status}")
        time.sleep(10)
    raise ig.IGError("미디어 처리가 5분 안에 끝나지 않았습니다")


def prepare_reel(folder, user_id, base_url):
    caption, audio = load_reel(folder)
    extra = {"audio_configuration": json.dumps(audio)} if audio else {}
    # 파일을 직접 보내는 방식(upload_type=resumable)은 이 앱에서 ProcessingFailedError로 거절됩니다.
    container = ig.call("POST", f"{user_id}/media", media_type="REELS", video_url=f"{base_url}/reel.mp4",
                        cover_url=f"{base_url}/cover.jpg", caption=caption, **extra)["id"]
    wait_until_ready(container)
    return container


def prepare_carousel(folder, user_id, base_url):
    images, caption = load_post(folder)
    children = []
    for image in images:
        children.append(ig.call("POST", f"{user_id}/media", image_url=f"{base_url}/{image.name}",
                                is_carousel_item="true")["id"])
    for child in children:
        wait_until_ready(child)
    carousel = ig.call("POST", f"{user_id}/media", media_type="CAROUSEL",
                       children=",".join(children), caption=caption)["id"]
    wait_until_ready(carousel)
    return carousel


def is_reel(folder):
    return (folder / "reel.mp4").exists()


def publish_post(folder, user_id, repo, sha):
    if not SLUG.fullmatch(folder.name):
        raise ValueError("폴더 이름은 HH-주제(영문 소문자, 숫자, 하이픈)여야 합니다")
    base_url = f"https://raw.githubusercontent.com/{repo}/{sha}/{folder.relative_to(ROOT).as_posix()}"
    container = (prepare_reel if is_reel(folder) else prepare_carousel)(folder, user_id, base_url)

    ref = f"refs/tags/published/{folder.parent.name}/{folder.name}"
    # 빈 lease는 태그가 아직 없을 때만 성공합니다. 다른 실행이 먼저 만들었으면 여기서 멈춥니다.
    git("push", f"--force-with-lease={ref}:", "origin", f"{sha}:{ref}")
    try:
        media = ig.call("POST", f"{user_id}/media_publish", creation_id=container)["id"]
    except (ig.IGError, ig.IGUnknown) as error:
        # 오류를 돌려주고도 올라가는 경우가 있어 컨테이너 상태와 최근 게시물로 확인합니다.
        status, link = confirm_published(container, user_id, load_caption(folder))
        if link:
            print(f"::warning::{folder.name}: 오류가 났지만 게시된 것을 확인했습니다: {error}")
            return link
        rejected = isinstance(error, ig.IGError) and error.subcode != MAYBE_PUBLISHED
        if rejected and status in ("FINISHED", "ERROR", "EXPIRED"):
            # 올라가지 않은 것이 확실하므로 다시 시도할 수 있게 태그를 지웁니다.
            git("push", "origin", f":{ref}")
            raise
        raise ig.IGUnknown(f"{error}. 올라갔는지 인스타에서 확인하세요. 안 올라갔으면 태그 {ref}를 지우고 다시 실행하세요.") from None
    try:
        return ig.call("GET", media, fields="permalink")["permalink"]
    except (ig.IGError, ig.IGUnknown):
        return f"media id {media}"


def confirm_published(container, user_id, caption):
    """발행 오류 뒤에 실제로 올라갔는지 40초 동안 확인해 (마지막 컨테이너 상태, 주소)를 돌려줍니다.

    올라간 것을 확인하지 못하면 주소는 None, 상태를 조회하지 못하면 상태는 None입니다.
    """
    status = None
    for _ in range(4):
        time.sleep(10)
        try:
            for media in ig.call("GET", f"{user_id}/media", fields="permalink,caption", limit=5)["data"]:
                if (media.get("caption") or "").strip() == caption:
                    return "PUBLISHED", media["permalink"]
            status = ig.call("GET", container, fields="status_code")["status_code"]
        except (ig.IGError, ig.IGUnknown):
            status = None
    if status == "PUBLISHED":
        return status, f"https://www.instagram.com/{ig.USERNAME}/"
    return status, None


def main():
    repo, sha = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    folders = pending(datetime.datetime.now(KST).date(), published_tags())
    if not folders:
        print("올릴 게시물이 없습니다.")
        return
    user_id = ig.account_id()
    failed = False
    for folder in folders:
        name = f"{folder.parent.name}/{folder.name}"
        try:
            link = publish_post(folder, user_id, repo, sha)
            print(f"발행됨: {name} {link}")
            title = (folder / "caption.txt").read_text(encoding="utf-8").strip().splitlines()[0]
            kind = "릴스가" if is_reel(folder) else "카드뉴스가"
            telegram.notify(f"[롯데자이언츠] 인스타에 새 {kind} 올라갔습니다.\n{title}\n{link}")
        except (ValueError, OSError, ig.IGError, ig.IGUnknown) as error:
            failed = True
            print(f"::error::{name}: {error}")
        except subprocess.CalledProcessError as error:
            failed = True
            print(f"::error::{name}: git 태그 처리 실패: {error.stderr.strip()}")
    sys.exit(failed)


if __name__ == "__main__":
    main()
