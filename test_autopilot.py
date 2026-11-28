import datetime as dt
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

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import autopilot as a
import cards
import engine as e


class AutopilotTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for context in (patch.object(e,"DATA",Path(tmp.name)),patch.dict(os.environ,{"CLOUDINARY_URL":""})):
            context.start();self.addCleanup(context.stop)
        e.init()
        self.options={"mode":"draft","hours":24,"cards":False,"goal":"followers","topics":"Coffee","faq":""}
        self.media={"kind":"Reel","brief":"Coffee poured over ice","url":"https://example.org/ice.mp4"}
        self.identity={"user_id":"99","username":"brew","followers_count":15}
        self.generation=patch.object(e,"generate",return_value={"caption":"Coffee over ice.","experiment":"Try a different opening."})
        self.generation.start();self.addCleanup(self.generation.stop)
        identity=patch.object(e,"identity",return_value=self.identity)
        identity.start();self.addCleanup(identity.stop)

    def enable(self,mode="draft",**kwargs):
        if mode=="live":
            e.connect("test-token")
        a.add_asset(self.media)
        a.start({**self.options,"mode":mode,**kwargs})

    def due(self):
        with e.database() as db:
            e.update_config(db,pilot_next="0",pilot_comment_due="0")

    def test_off_by_default_and_live_requires_connection(self):
        a.cycle()
        self.assertEqual(a.status()["mode"],"off")
        a.add_asset(self.media)
        with self.assertRaises(e.Problem):
            a.start({**self.options,"mode":"live"})
        self.assertEqual(e.state()["posts"],[])

    def test_personal_automatic_drafts_are_persistent_and_use_media_once(self):
        self.enable()
        with patch.object(e,"graph",side_effect=AssertionError("Unexpected Instagram call")):
            a.cycle();a.cycle();e.init();a.cycle()
        self.assertEqual([(r["kind"],r["state"]) for r in e.state()["posts"]],[("Reel","Draft")])
        self.assertEqual(a.status()["assets"],[])
        self.due();a.cycle()
        self.assertIn("empty",a.status()["note"])
        self.assertEqual(len(e.state()["posts"]),1)

    def test_live_post_goes_through_single_publisher(self):
        self.enable("live")
        a.cycle()
        calls=[]
        def graph(path,params,**kwargs):
            calls.append(path)
            if path=="99/media":
                self.assertEqual(params["media_type"],"REELS")
                self.assertEqual(params["video_url"],self.media["url"])
                return {"id":"17"}
            if path=="17":
                return {"status_code":"FINISHED"}
            return {"id":"201"}
        with patch.object(e,"graph",graph):
            e.tick()
            with e.database() as db:
                db.execute("UPDATE posts SET next_check=0")
            e.tick();a.cycle();e.tick()
        self.assertEqual(calls,["99/media","17","99/media_publish"])
        self.assertEqual(a.status()["history"][0]["state"],"Published")

    def test_pause_does_not_cancel_manual_schedule(self):
        self.enable("live")
        manual=e.save(dict(self.media,caption="Manually chosen"))
        e.schedule(manual,time.time()+200)
        a.cycle();a.pause()
        self.assertEqual([p["state"] for p in e.state()["posts"]],["Draft","Scheduled"])
        self.assertEqual(a.status()["mode"],"off")

    def test_pause_during_generation_cannot_commit(self):
        self.enable("live")
        def interrupted(*args):
            a.pause()
            return {"caption":"Ready.","experiment":"Next."}
        with patch.object(e,"generate",side_effect=interrupted):
            a.cycle()
        self.assertEqual(e.state()["posts"],[])
        self.assertEqual(len(a.status()["assets"]),1)

    def test_repeat_caption_keeps_asset_available(self):
        self.enable();a.cycle()
        a.add_asset(dict(self.media,url="https://example.org/second.mp4"))
        self.due();a.cycle()
        self.assertEqual(len(e.state()["posts"]),1)
        self.assertEqual(len(a.status()["assets"]),1)
        self.assertIn("repeated",a.status()["note"])

    def test_faq_only_answers_new_exact_unanswered_questions_once(self):
        self.enable("live",faq="Do you use a paper filter? | Yes. I use a paper filter.")
        now=dt.datetime.now(dt.timezone.utc)
        def comment(cid,text,stamp=now,who="visitor"):
            return {"id":str(cid),"text":text,"timestamp":stamp.isoformat(),"from":{"username":who}}
        q="DO you use a paper FILTER!"
        batch=[comment(1,q),comment(2,"I wanted something else"),comment(3,q,who="brew"),
               comment(4,q,now-dt.timedelta(hours=1)),comment(5,q)]
        sends=[]
        def graph(path,*args,**kwargs):
            if path=="99/media":return {"data":[{"id":"15"}]}
            if path=="15/comments":return {"data":batch}
            if path=="5/replies":return {"data":[{"id":"100"}]}
            if path=="1/replies" and not kwargs.get("post"):return {"data":[]}
            if path=="1/replies":
                sends.append(args[0]["message"]);return {"id":"70"}
            self.fail(path)
        cfg=e.settings();plan=json.loads(cfg["pilot_plan"])
        with patch.object(e,"graph",graph):
            a.reply_questions(cfg,plan);a.reply_questions(cfg,plan)
        self.assertEqual(sends,["Yes. I use a paper filter."])

    def test_long_lived_token_renewal_keeps_owner_and_hides_secret(self):
        self.enable("live")
        with patch.object(e,"request_json",return_value={"access_token":"renewed-test-token","expires_in":5183944}):
            a.renew(e.settings())
        self.assertEqual((e.DATA/"token.txt").read_text(),"renewed-test-token")
        self.assertNotIn("renewed-test-token",json.dumps(a.status()))
        self.assertGreater(float(e.settings()["token_refresh_due"]),time.time()+28*86400)

    def test_generated_photo_draft_has_a_downloadable_jpeg(self):
        try:
            Image,_,_=cards.pillow()
        except e.Problem as exc:self.skipTest(str(exc))
        a.start({**self.options,"cards":True})
        with patch.object(e,"write_json",return_value=("qwen",{"title":"Try the same beans twice","body":"Compare the two cups side by side.","caption":"What changes when the grind is finer?"})),patch.object(cards,"host_media",side_effect=AssertionError("Draft uploaded")):
            a.cycle()
        post=e.state()["posts"][0]
        with Image.open(e.DATA/"cards"/post["post_card"]) as image:
            self.assertEqual((image.format,image.size),("JPEG",(1080,1350)))
        self.assertEqual(post["state"],"Draft")

    def test_signed_host_upload_uses_video_endpoint_and_excludes_secret(self):
        cards.save_host("cloudinary://123:test-secret@sample-cloud")
        captured=[]
        def upload(req,**kwargs):
            captured.append(req)
            return io.BytesIO(b'{"secure_url":"https://res.cloudinary.com/sample-cloud/video/upload/x.mp4"}')
        with patch.object(cards,"urlopen",upload):
            self.assertTrue(cards.host_media(b"fixture","Reel").endswith(".mp4"))
        self.assertEqual(captured[0].full_url,"https://api.cloudinary.com/v1_1/sample-cloud/video/upload")
        self.assertIn(b'name="signature"',captured[0].data)
        self.assertNotIn(b"test-secret",captured[0].data)
        self.assertNotIn("test-secret",json.dumps(a.status()))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools optional")
    def test_generated_reel_decodes_as_portrait_h264_and_aac(self):
        try: cards.pillow()
        except e.Problem as exc:self.skipTest(str(exc))
        a.start({**self.options,"cards":True,"format":"reel"})
        with patch.object(a,"plan_card",return_value=("Try a slow pour","Compare the first and last sip.","What changed in the cup?")):
            a.cycle()
        post=e.state()["posts"][0]
        self.assertEqual(post["kind"],"Reel")
        file=e.DATA/"cards"/post["post_card"]
        streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(file)]))["streams"]
        self.assertEqual((streams[0]["codec_name"],streams[0]["width"],streams[0]["height"]),("h264",1080,1920))
        self.assertEqual(streams[1]["codec_name"],"aac")
        self.assertGreater(float(streams[0]["duration"]),7)


if __name__=="__main__":
    unittest.main()
