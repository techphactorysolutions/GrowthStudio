import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import autopilot
import cards
import engine
import imports
import openings


class Improvements(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for override in (patch.object(engine, "DATA", Path(temp.name)),
                         patch.dict(os.environ, {"CLOUDINARY_URL": ""})):
            override.start()
            self.addCleanup(override.stop)
        engine.init()
        self.plan = dict(mode="draft", hours=24, cards=False, goal="likes", topics="", faq="")

    def image(self):
        try:
            return cards.pillow()[0]
        except engine.Problem as exc:
            self.skipTest(str(exc))

    def jpeg(self):
        image = self.image()
        photo = image.new("RGB", (600, 450), "teal")
        exif = photo.getexif()
        exif[274] = 6
        exif[315] = "Private camera owner"
        data = io.BytesIO()
        photo.save(data, "JPEG", exif=exif)
        return data.getvalue()

    def receive(self, data, kind="Photo"):
        return imports.receive(io.BytesIO(data), len(data), kind, "Original test media")

    def connect(self):
        identity = {"user_id": "99", "username": "test_user", "followers_count": 10}
        with patch.object(engine, "identity", return_value=identity):
            engine.connect("test-token")

    def write_draft(self):
        def generate(request):
            self.assertIn(request["opening_style"], openings.ARMS)
            caption = "How is it made?" if request["opening_style"] == "question" else "The pour starts here."
            return {"caption": caption, "experiment": "Compare the opening."}
        with patch.object(engine, "generate", side_effect=generate):
            autopilot.cycle()
        return engine.state()["posts"][0]

    def test_photo_import_preserves_orientation_and_removes_metadata(self):
        data = self.jpeg()
        name = self.receive(data)
        original = engine.DATA / "cards" / name
        with self.image().open(original) as image:
            self.assertEqual((image.format, image.size), ("JPEG", (480, 600)))
            self.assertEqual(dict(image.getexif()), {})
        self.assertNotIn(b"Private camera owner", original.read_bytes())
        with self.assertRaisesRegex(engine.Problem, "already"):
            self.receive(data)
        imports.remove(autopilot.status()["assets"][0]["id"])
        self.assertFalse(original.exists())
        self.assertEqual(self.receive(data), name)

    def test_heic_import_prepares_a_viewable_jpeg(self):
        image = self.image()
        try:
            import pillow_heif
        except ImportError:
            if not shutil.which("heif-convert"):
                self.skipTest("HEIC decoder optional")
        data = (Path(__file__).parent / "fixtures" / "red-square.heic").read_bytes()
        name = self.receive(data)
        with image.open(engine.DATA / "cards" / name) as photo:
            self.assertEqual((photo.format, photo.size), ("JPEG", (64, 64)))
            red, green, blue = photo.getpixel((32, 32))
            self.assertGreater(red, 220)
            self.assertLess(max(green, blue), 25)

    def test_import_rejects_incomplete_files_wrong_media_and_oversize(self):
        with self.assertRaisesRegex(engine.Problem, "interrupted"):
            imports.receive(io.BytesIO(b"abc"), 9, "Photo", "Some image")
        with self.assertRaisesRegex(engine.Problem, "64 MiB"):
            imports.receive(io.BytesIO(), imports.MAX_BYTES + 1, "Reel", "Long video")
        with self.assertRaisesRegex(engine.Problem, "video"):
            self.receive(b"this is not a movie", "Reel")
        self.assertEqual(autopilot.status()["assets"], [])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools optional")
    def test_mov_keeps_footage_and_audio(self):
        source = engine.DATA / "source.mov"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=96x160",
                        "-f", "lavfi", "-i", "sine=frequency=440", "-t", "1", "-c:v", "mpeg4",
                        "-c:a", "pcm_s16le", str(source)], check=True)
        name = self.receive(source.read_bytes(), "Reel")
        output = engine.DATA / "cards" / name
        tracks = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                    "-of", "json", str(output)]))["streams"]
        self.assertEqual([t["codec_name"] for t in tracks], ["h264", "aac"])
        self.assertEqual((tracks[0]["width"], tracks[0]["height"]), (96, 160))
        self.assertGreater(float(tracks[1]["duration"]), .8)

    def test_local_draft_schedules_only_after_successful_upload(self):
        name = self.receive(self.jpeg())
        autopilot.start(self.plan)
        with patch.object(cards, "host_media", side_effect=AssertionError("Draft upload")):
            post = self.write_draft()
        self.assertEqual((post["url"], post["state"], post["post_card"]), ("", "Draft", name))
        autopilot.pause()
        self.connect()
        due = time.time() + 600
        with self.assertRaisesRegex(engine.Problem, "media host"):
            engine.schedule(post["id"], due)
        cards.save_host("cloudinary://123:fixture-secret@sample")
        with patch.object(cards, "host_media", side_effect=engine.Problem("Network unavailable")):
            with self.assertRaisesRegex(engine.Problem, "unavailable"):
                engine.schedule(post["id"], due)
        self.assertEqual(engine.state()["posts"][0]["state"], "Draft")
        url = "https://example.org/uploaded.jpg"
        with patch.object(cards, "host_media", return_value=url) as upload:
            engine.schedule(post["id"], due)
            upload.assert_called_once_with((engine.DATA / "cards" / name).read_bytes(), "Photo")
        self.assertEqual(engine.state()["posts"][0]["url"], url)
        self.assertEqual(autopilot.status()["opening_tests"][0]["basis"], "api")
        engine.cancel(post["id"])
        engine.mark_manual(post["id"])
        self.assertEqual(autopilot.status()["opening_tests"][0]["basis"], "manual")

    def test_live_import_uses_only_hosted_media_with_graph(self):
        name = self.receive(self.jpeg())
        self.connect()
        with self.assertRaisesRegex(engine.Problem, "host"):
            autopilot.start(dict(self.plan, mode="live"))
        cards.save_host("cloudinary://123:fixture-secret@sample")
        autopilot.start(dict(self.plan, mode="live"))
        url = "https://example.org/prepared.jpg"
        with patch.object(cards, "host_media", return_value=url) as upload:
            post = self.write_draft()
            upload.assert_called_once_with((engine.DATA / "cards" / name).read_bytes(), "Photo")
        self.assertEqual(post["state"], "Scheduled")
        with patch.object(engine, "graph", return_value={"id":"123"}) as graph:
            engine.tick()
            self.assertEqual(graph.call_args.args[1]["image_url"], url)

    def trial(self, kind="Photo", goal="likes", basis="manual", opening="question", caption="Why this grind?"):
        pid = engine.save(dict(brief="Coffee", kind=kind, goal=goal, caption=caption))
        with engine.database() as db:
            openings.register(db, pid, kind, goal, basis, opening, caption)
        return pid

    def value(self, pid):
        with engine.database() as db:
            return db.execute("SELECT value FROM opening_trials WHERE post_id=?", (pid,)).fetchone()[0]

    def test_manual_measurements_obey_both_window_boundaries(self):
        pid = self.trial()
        start = 100000
        with patch("time.time", return_value=start):
            engine.mark_manual(pid)
        for age, likes, expected in [(47,7,None), (48,0,0), (72,11,11), (73,17,11)]:
            with patch("time.time", return_value=start+age*3600):
                engine.log_likes(pid, likes)
            self.assertEqual(self.value(pid), expected)
        self.assertTrue(engine.state()["posts"][0]["manual_trial"])

    def test_changed_or_off_prompt_opening_is_excluded(self):
        for caption in ("A statement.", "Why this grind?"):
            pid = self.trial(caption=caption)
            if caption.startswith("Why"):
                engine.save(dict(id=pid, brief="Coffee", kind="Photo", goal="likes", caption="How is it brewed?"))
            engine.mark_manual(pid)
            when = time.time() + 50*3600
            with patch("time.time", return_value=when):
                engine.log_likes(pid, 30)
            self.assertIsNone(self.value(pid))
            self.assertFalse(engine.state()["posts"][0]["manual_trial"])

    def test_reel_follower_trial_freezes_first_coherent_distribution_rate(self):
        pid = self.trial(kind="Reel", goal="followers", basis="api")
        engine.post_state(pid, "Published", media="1234")
        record = dict(id="1234", caption="Why this grind? Details below.", kind="REELS",
                      published=0, measured=49*3600, shares=3, follows=45, reach=20)
        with engine.database() as db:
            for changes in (dict(id="other"),dict(caption="Other text?"),dict(kind="FEED"),
                            dict(measured=73*3600),dict(shares=None),dict(reach=0)):
                openings.capture_api(db, {**record, **changes})
            self.assertIsNone(db.execute("SELECT value FROM opening_trials").fetchone()[0])
            openings.capture_api(db, record)
            openings.capture_api(db, {**record, "shares":17})
            result = openings.summary(db, "Reel", "followers", "api")
        self.assertEqual(result["metric"], "shares")
        self.assertEqual(result["arms"]["question"], {"assigned":1, "scored":1, "median":150})

    def test_allocation_balances_assignments_then_keeps_exploring(self):
        with engine.database() as db:
            for i in range(8):
                arm = openings.choose(db, "Photo", "likes", "manual")
                caption = "Ready?" if arm=="question" else "Ready."
                openings.register(db, i+1, "Photo", "likes", "manual", arm, caption)
                db.execute("UPDATE opening_trials SET value=? WHERE post_id=?", (10 if arm=="question" else 2,i+1))
                if i<7:
                    self.assertIsNone(openings.summary(db, "Photo", "likes", "manual")["leader"])
            result = openings.summary(db, "Photo", "likes", "manual")
            self.assertEqual(result["leader"], "question")
            self.assertEqual(result["arms"]["statement"]["scored"], 4)
            self.assertIsNone(openings.summary(db, "Reel", "likes", "manual")["leader"])
            with patch.object(openings.random, "randrange", side_effect=range(4)):
                picks = [openings.choose(db, "Photo", "likes", "manual") for _ in range(4)]
            self.assertEqual(picks.count("question"), 3)
            db.execute("UPDATE opening_trials SET value=4")
            self.assertIsNone(openings.summary(db, "Photo", "likes", "manual")["leader"])


if __name__ == "__main__":
    unittest.main()
