"""카드 폴더(PNG + caption.txt)를 발행용 폴더(JPEG + caption.txt)로 바꿉니다.

사용법: python3 scripts/prepare_post.py <카드 폴더> <YYYY-MM-DD> <HH-주제>
주제는 영문 소문자, 숫자, 하이픈만 씁니다. 예: 13-driveline
"""
import shutil
import sys
from pathlib import Path

from PIL import Image

import publish


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    source, date, slug = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    target = publish.ROOT / "posts" / date / slug
    if target.exists():
        raise SystemExit(f"이미 있는 폴더입니다: {target}")
    images = sorted(source.glob("[0-9][0-9].png"))
    target.mkdir(parents=True)
    try:
        for path in images:
            with Image.open(path) as image:
                image.convert("RGB").save(target / f"{path.stem}.jpg", "JPEG", quality=92, subsampling=0)
        shutil.copyfile(source / "caption.txt", target / "caption.txt")
        publish.load_post(target)
    except BaseException:
        shutil.rmtree(target)
        raise
    print(f"준비됨: {target.relative_to(publish.ROOT)} ({len(images)}장)")


if __name__ == "__main__":
    main()
