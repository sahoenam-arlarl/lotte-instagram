import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ig
import publish
import telegram
import token_reminder


def jpeg(width=1080, height=1350):
    return (b"\xff\xd8\xff\xe0\x00\x04\x00\x00\xff\xc0\x00\x0b\x08"
            + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x01\x01\x11\x00")


class PublishTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.root = base / "work"
        run = lambda *a: subprocess.run(a, check=True, capture_output=True)
        run("git", "init", "--bare", str(base / "origin.git"))
        run("git", "init", str(self.root))
        run("git", "-C", str(self.root), "remote", "add", "origin", str(base / "origin.git"))
        run("git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-m", "x")
        patcher = mock.patch.object(publish, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.sha = publish.git("rev-parse", "HEAD").strip()
        self.calls = []
        self.publish_error = None
        self.status_after = "FINISHED"
        self.recent = [{"permalink": "https://insta/other", "caption": "x"}]
        sleep = mock.patch.object(publish.time, "sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def post(self, day="2026-12-26", slug="13-topic", count=2, caption="안녕 #롯데", **size):
        folder = self.root / "posts" / day / slug
        folder.mkdir(parents=True)
        for i in range(1, count + 1):
            (folder / f"{i:02}.jpg").write_bytes(jpeg(**size))
        (folder / "caption.txt").write_text(caption, encoding="utf-8")
        return folder

    def fake_call(self, method, path, **params):
        self.calls.append((method, path, params))
        if path.endswith("media_publish") and self.publish_error:
            self.publish_failed = True
            raise self.publish_error
        if getattr(self, "publish_failed", False) and params.get("fields") == "status_code":
            if self.status_after is None:
                raise ig.IGUnknown("status")
            return {"status_code": self.status_after}
        if path == "U/media" and method == "GET":
            return {"data": self.recent}
        return {"id": str(len(self.calls)), "status_code": "FINISHED", "permalink": "https://insta/p"}

    def run_post(self, folder):
        with mock.patch.object(ig, "call", self.fake_call):
            return publish.publish_post(folder, "U", "o/r", self.sha)

    def test_publishes_carousel_and_records_tag(self):
        self.assertEqual(self.run_post(self.post()), "https://insta/p")
        self.assertEqual(self.calls[0][2]["image_url"],
                         f"https://raw.githubusercontent.com/o/r/{self.sha}/posts/2026-12-26/13-topic/01.jpg")
        carousel = next(c for c in self.calls if c[2].get("media_type") == "CAROUSEL")
        self.assertEqual(carousel[2]["children"], "1,2")
        self.assertEqual(publish.published_tags(), {"published/2026-12-26/13-topic"})

    def reel(self, slug="21-reel", boxes=(b"ftyp", b"moov", b"mdat"), **size):
        folder = self.root / "posts" / "2026-12-26" / slug
        folder.mkdir(parents=True)
        (folder / "reel.mp4").write_bytes(b"".join(b"\x00\x00\x00\x0c" + b + b"data" for b in boxes))
        (folder / "cover.jpg").write_bytes(jpeg(**{"width": 1080, "height": 1920, **size}))
        (folder / "caption.txt").write_text("릴스 #롯데", encoding="utf-8")
        return folder

    def test_publishes_reel(self):
        folder = self.reel()
        self.assertEqual(self.run_post(folder), "https://insta/p")
        method, path, params = self.calls[0]
        self.assertEqual((path, params["media_type"]), ("U/media", "REELS"))
        self.assertTrue(params["video_url"].endswith("/posts/2026-12-26/21-reel/reel.mp4"))
        self.assertTrue(params["cover_url"].endswith("/posts/2026-12-26/21-reel/cover.jpg"))
        self.assertEqual(publish.published_tags(), {"published/2026-12-26/21-reel"})

    def test_reel_audio(self):
        folder = self.reel()
        self.run_post(folder)
        self.assertNotIn("audio_configuration", self.calls[0][2])
        audio = {"audio_id": "123", "audio_volume": 80, "video_volume": 60}
        folder = self.reel(slug="21-audio")
        (folder / "audio.json").write_text(json.dumps(audio))
        self.calls = []
        self.run_post(folder)
        self.assertEqual(json.loads(self.calls[0][2]["audio_configuration"]), audio)
        for bad in ({"audio_id": "123"}, {**audio, "audio_id": 123}, {**audio, "audio_volume": 0}, []):
            (folder / "audio.json").write_text(json.dumps(bad))
            with self.subTest(bad), self.assertRaises(ValueError):
                publish.load_reel(folder)

    def test_failed_processing_does_not_publish(self):
        failed = mock.patch.object(publish, "wait_until_ready", side_effect=ig.IGError("no"))
        with failed, self.assertRaises(ig.IGError):
            self.run_post(self.reel())
        self.assertFalse([c for c in self.calls if c[1].endswith("media_publish")])
        self.assertEqual(publish.published_tags(), set())

    def test_reel_validation(self):
        bad = [dict(boxes=(b"ftyp", b"mdat", b"moov")), dict(boxes=(b"ftyp",)), dict(height=1350)]
        for i, options in enumerate(bad):
            with self.subTest(options), self.assertRaises(ValueError):
                publish.load_reel(self.reel(slug=f"21-r{i}", **options))

    def test_second_run_cannot_publish_again(self):
        folder = self.post()
        self.run_post(folder)
        # 다른 커밋에서 실행해도 막혀야 합니다.
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t",
                        "commit", "--allow-empty", "-m", "y"], check=True, capture_output=True)
        self.sha = publish.git("rev-parse", "HEAD").strip()
        self.calls = []
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_post(folder)
        self.assertFalse([c for c in self.calls if c[1].endswith("media_publish")])

    def test_rejected_publish_can_be_retried(self):
        self.publish_error = ig.IGError("no")
        with self.assertRaises(ig.IGError):
            self.run_post(self.post())
        self.assertEqual(publish.published_tags(), set())

    def test_error_but_published_is_success(self):
        found = [{"permalink": "https://insta/found", "caption": "안녕 #롯데"}]
        cases = [(ig.IGError("limit", 2207051), "FINISHED", found, "https://insta/found"),
                 (ig.IGUnknown("timeout"), None, found, "https://insta/found"),
                 (ig.IGError("limit"), "PUBLISHED", [], f"https://www.instagram.com/{ig.USERNAME}/")]
        for i, (error, status, recent, link) in enumerate(cases):
            with self.subTest(i):
                self.publish_error, self.status_after, self.recent = error, status, recent
                self.assertEqual(self.run_post(self.post(slug=f"13-p{i}")), link)
                self.assertIn(f"published/2026-12-26/13-p{i}", publish.published_tags())

    def test_maybe_published_error_keeps_tag(self):
        self.publish_error = ig.IGError("limit", 2207051)
        with self.assertRaises(ig.IGUnknown):
            self.run_post(self.post())
        self.assertEqual(publish.published_tags(), {"published/2026-12-26/13-topic"})

    def test_rejection_without_status_keeps_tag(self):
        self.publish_error, self.status_after = ig.IGError("limit"), None
        with self.assertRaises(ig.IGUnknown):
            self.run_post(self.post())
        self.assertEqual(publish.published_tags(), {"published/2026-12-26/13-topic"})

    def test_unknown_result_is_not_retried(self):
        self.publish_error = ig.IGUnknown("timeout")
        with self.assertRaises(ig.IGUnknown):
            self.run_post(self.post())
        self.assertEqual(publish.published_tags(), {"published/2026-12-26/13-topic"})

    def test_pending_only_recent_and_untagged(self):
        for day in ("2026-12-24", "2026-12-25", "2026-12-26", "2026-12-27"):
            self.post(day)
        found = publish.pending(datetime.date(2026, 12, 26), {"published/2026-12-25/13-topic"})
        self.assertEqual([f.parent.name for f in found], ["2026-12-26"])

    def test_validation(self):
        bad = [dict(count=1), dict(count=11), dict(width=1000), dict(caption=" "), dict(caption="a" * 2201)]
        for i, options in enumerate(bad):
            with self.subTest(options), self.assertRaises(ValueError):
                publish.load_post(self.post(slug=f"13-t{i}", **options))

    def run_main(self, env):
        env = {"GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": self.sha, **env}
        today = datetime.datetime.now(publish.KST).date().isoformat()
        self.post(today, caption="첫 줄\n둘째 줄")
        with mock.patch.dict(os.environ, env, clear=False), \
                mock.patch.object(ig, "call", self.fake_call), mock.patch.object(ig, "account_id", lambda: "U"), \
                mock.patch.object(telegram.urllib.request, "urlopen", side_effect=OSError("x")) as urlopen:
            with self.assertRaises(SystemExit) as done:
                publish.main()
        self.assertFalse(done.exception.code)
        self.assertEqual(len(publish.published_tags()), 1)
        return urlopen

    def test_publishes_without_telegram_secrets(self):
        self.run_main({"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""}).assert_not_called()

    def test_telegram_failure_does_not_fail_publish(self):
        urlopen = self.run_main({"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "1"})
        sent = telegram.urllib.parse.parse_qs(urlopen.call_args.kwargs["data"].decode())
        self.assertIn("첫 줄\nhttps://insta/p", sent["text"][0])

    def test_token_reminder(self):
        (self.root / "token-issued.txt").write_text("2026-12-26\n")
        day = datetime.date(2026, 12, 26)
        with mock.patch.object(ig, "account_id", return_value="U"):
            self.assertIsNone(token_reminder.message(day + datetime.timedelta(44)))
            self.assertIn("45일", token_reminder.message(day + datetime.timedelta(45)))
        with mock.patch.object(ig, "account_id", side_effect=ig.IGError("x")):
            self.assertIn("작동하지 않아", token_reminder.message(day))


if __name__ == "__main__":
    unittest.main()
