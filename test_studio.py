"""Offline regression tests. Run with python -m unittest discover -s tests -v."""
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine
import studio


class StudioTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        location = patch.object(engine, "DATA", Path(directory.name))
        location.start()
        self.addCleanup(location.stop)
        engine.init()
        self.owner = {"user_id": "321", "username": "example", "followers_count": 23}
        self.metrics = {"reach": 200, "shares": 8, "saved": 3, "follows": 2}
        self.items = [{"id": "44", "media_product_type": "FEED", "like_count": 16,
                       "timestamp": "2024-01-15T18:30:00+0000", "caption": "On the trail"}]
        self.draft = {"brief": "Birds on a trail", "kind": "Photo", "caption": "Two birds at dawn.",
                      "url": "https://example.org/trail.jpg"}

    def graph(self, path, params=None, **kwargs):
        if path == "me":
            return self.owner
        if path == "321/media" and not kwargs.get("post"):
            return {"data": self.items}
        if path.endswith("/insights"):
            return {"data": [{"name": k, "values": [{"value": v}]} for k, v in self.metrics.items()]}
        self.fail("Unexpected request " + path)

    def connect(self):
        with patch.object(engine, "graph", self.graph):
            engine.connect("test-token")

    def test_personal_workflow_survives_restart(self):
        p = engine.save({**self.draft, "url": ""})
        engine.mark_manual(p)
        engine.mark_manual(p)
        engine.log_likes(p, 0)
        engine.log_followers(10)
        engine.log_followers(13)
        engine.init()
        result = engine.state()
        self.assertEqual(result["posts"][0]["manual_likes"], 0)
        self.assertEqual(result["baseline"]["followers"], 10)
        self.assertEqual(result["settings"]["followers"], "13")
        self.assertFalse(result["connected"])

    def test_partial_insights_preserve_last_comparable_measurement(self):
        self.connect()
        with patch.object(engine, "graph", self.graph):
            engine.sync()
            previous = engine.state()["media"][0]
            del self.metrics["shares"]
            self.metrics["reach"] = 400
            engine.sync()
            current = engine.state()["media"][0]
            self.assertEqual((current["reach"], current["shares"], current["measured"]),
                             (previous["reach"], previous["shares"], previous["measured"]))
            self.assertTrue(engine.settings()["sync_note"])
            self.metrics["shares"] = 0
            engine.sync()
            self.assertEqual(engine.state()["media"][0]["shares"], 0)
            self.assertEqual(engine.state()["media"][0]["reach"], 400)

    def test_failed_sync_does_not_commit_partial_batch(self):
        self.connect()
        self.items.append(dict(self.items[0], id="45"))
        def graph(path, *args, **kwargs):
            if path == "45/insights":
                raise engine.ServiceError("Retry later", 4)
            return self.graph(path, *args, **kwargs)
        with patch.object(engine, "graph", graph), self.assertRaises(engine.ServiceError):
            engine.sync()
        self.assertEqual(engine.state()["media"], [])

    def test_disconnected_sync_cannot_override_manual_follower_count(self):
        self.connect()
        entered, release = threading.Event(), threading.Event()
        def graph(path, *args, **kwargs):
            if path.endswith("/insights"):
                entered.set()
                if not release.wait(4):
                    raise RuntimeError("Test sync timed out")
            return self.graph(path, *args, **kwargs)
        failures = []
        def run():
            try:
                engine.sync()
            except engine.Problem:
                pass
            except Exception as exc:
                failures.append(exc)
        with patch.object(engine, "graph", graph):
            thread = threading.Thread(target=run)
            thread.start()
            try:
                self.assertTrue(entered.wait(3))
                engine.disconnect()
                engine.log_followers(34)
            finally:
                release.set()
                thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertFalse(failures)
        self.assertEqual(engine.settings()["followers"], "34")
        self.assertEqual(engine.state()["media"], [])

    def test_an_early_measurement_never_matures_by_sitting_on_disk(self):
        day = 86400
        now = time.time()
        row = {"kind":"REELS", "published":now-5*day, "measured":now-5*day+200,
               "likes":4, "reach":20, "caption":"Birds"}
        self.assertEqual(engine.evidence([row], "REELS", "likes")["count"], 0)
        row["measured"] = row["published"] + 2*day
        self.assertEqual(engine.evidence([row], "REELS", "likes")["count"], 1)

    def test_stale_draft_edit_and_schedule_are_rejected(self):
        self.connect()
        pid = engine.save(self.draft)
        previous = engine.state()["posts"][0]["revision"]
        engine.save({**self.draft, "id":pid, "caption":"Changed", "revision":previous})
        with self.assertRaises(engine.Problem):
            engine.save({**self.draft, "id":pid, "revision":previous})
        with self.assertRaises(engine.Problem):
            engine.schedule(pid, time.time()+600, revision=previous)
        self.assertEqual(engine.state()["posts"][0]["caption"], "Changed")
        self.assertEqual(engine.state()["posts"][0]["state"], "Draft")

    def test_retried_creation_returns_same_draft(self):
        body = {**self.draft, "draft_key":"d932953d-271d-4dca-a006-7a6923d873ea"}
        self.assertEqual(engine.save(body), engine.save(body))
        self.assertEqual(len(engine.state()["posts"]), 1)

    def test_temporary_status_failure_reuses_the_container(self):
        self.connect()
        pid = engine.save(self.draft)
        engine.schedule(pid, time.time())
        calls = []
        def graph(path, *args, **kwargs):
            calls.append(path)
            if path == "321/media":
                return {"id":"77"}
            if path == "77" and calls.count(path) == 1:
                raise engine.ServiceError("Temporary connection failure", retryable=True)
            if path == "77":
                return {"status_code":"FINISHED"}
            if path == "321/media_publish":
                return {"id":"88"}
            self.fail(path)
        with patch.object(engine, "graph", graph):
            for _ in range(3):
                with engine.database() as db:
                    db.execute("UPDATE posts SET next_check=0 WHERE id=?", (pid,))
                engine.tick()
        self.assertEqual(calls, ["321/media","77","77","321/media_publish"])
        self.assertEqual(engine.state()["posts"][0]["state"],"Published")

    def test_ambiguous_publication_is_never_replayed(self):
        self.connect()
        pid = engine.save(self.draft)
        engine.schedule(pid, time.time())
        calls=[]
        def graph(path, *args, **kwargs):
            calls.append(path)
            if path == "321/media":
                return {"id":"77"}
            if path == "321/media_publish":
                raise engine.ServiceError("Response lost")
            return {"status_code": "PUBLISHED" if "321/media_publish" in calls else "FINISHED"}
        with patch.object(engine, "graph", graph):
            engine.tick()
            with engine.database() as db:
                db.execute("UPDATE posts SET next_check=0 WHERE id=?", (pid,))
            engine.tick()
            self.assertEqual(engine.state()["posts"][0]["state"],"Verify")
            engine.init()
            engine.tick()
            engine.verify(pid)
        self.assertEqual(calls.count("321/media_publish"),1)
        self.assertEqual(engine.state()["posts"][0]["state"],"Published")

    def test_concurrent_create_retries_share_one_draft(self):
        from concurrent.futures import ThreadPoolExecutor
        body = {**self.draft, "draft_key":"c0481132-012c-4c93-a92e-af45fba757a7"}
        gate = threading.Barrier(4)
        def save():
            gate.wait(3)
            return engine.save(body, receipt=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = [f.result() for f in [pool.submit(save) for _ in range(4)]]
        self.assertEqual(results, [results[0]]*4)
        self.assertEqual(len(engine.state()["posts"]), 1)

    def test_invalid_account_token_preserves_existing_connection(self):
        self.connect()
        with patch.object(engine, "graph", return_value={"user_id":"654","username":"other"}):
            with self.assertRaises(engine.Problem):
                engine.connect("wrong-account-token")
        self.assertEqual((engine.DATA/"token.txt").read_text(),"test-token")
        self.assertEqual(engine.settings()["owner"], "321")

    def test_past_due_posts_and_cancellations_do_not_publish(self):
        self.connect()
        pid = engine.save(self.draft)
        engine.schedule(pid,time.time()+3600)
        engine.cancel(pid)
        engine.schedule(pid,time.time())
        with engine.database() as db:
            db.execute("UPDATE posts SET due=? WHERE id=?", (time.time()-3600,pid))
        with patch.object(engine,"graph",side_effect=AssertionError("Unexpected network call")):
            engine.tick()
        self.assertEqual(engine.state()["posts"][0]["state"], "Draft")
        self.assertIn("Missed",engine.state()["posts"][0]["note"])

    def test_local_model_http_contract_and_malformed_output(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        bodies = []
        class OllamaFixture(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def answer(self,obj):
                raw=json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Length",str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                if self.path!="/api/tags":
                    return self.send_error(404)
                self.answer({"models":[{"name":"local-chat"},{"name":"nomic-embed-text"}]})
            def do_POST(self):
                if self.path!="/api/chat":
                    return self.send_error(404)
                bodies.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                answer = json.dumps({"caption":"Two birds at dawn.","experiment":"Start with the close-up."})
                self.answer({"message":{"content": answer if len(bodies)==1 else "invalid JSON"}})
        server = ThreadingHTTPServer(("127.0.0.1",0),OllamaFixture)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with patch.object(engine,"OLLAMA",f"http://127.0.0.1:{server.server_port}"):
                engine.profile({"niche":"Bird photography","audience":"Local birders","voice":"Conversational"})
                self.assertEqual(engine.models(),["local-chat"])
                result=engine.generate({**self.draft,"goal":"likes"})
                self.assertEqual(result["caption"],"Two birds at dawn.")
                self.assertEqual(bodies[0]["model"],"local-chat")
                self.assertEqual(bodies[0]["stream"],False)
                prompt=json.loads(bodies[0]["messages"][1]["content"])
                self.assertEqual(prompt["account_focus"],"Bird photography")
                with self.assertRaisesRegex(engine.Problem,"usable draft"):
                    engine.generate({**self.draft,"goal":"likes"})
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_legacy_drafts_migrate_without_data_loss(self):
        with engine.database() as db:
            db.execute("DROP TABLE posts")
            db.execute("""CREATE TABLE posts(id INTEGER PRIMARY KEY,brief TEXT,kind TEXT,
                 caption TEXT,url TEXT,state TEXT DEFAULT 'Draft',due REAL,owner TEXT,container TEXT,
                 media TEXT,next_check REAL,attempts INTEGER,note TEXT,created REAL,goal TEXT,experiment TEXT)""")
            db.execute("""INSERT INTO posts(id,brief,kind,caption,url,goal,experiment)
                 VALUES (5,'Birds','Photo','Original caption','','likes','First test')""")
        engine.init()
        engine.init()
        row=engine.state()["posts"][0]
        self.assertEqual((row["caption"],row["experiment"],row["revision"]),("Original caption","First test",1))
        receipt=engine.save({**self.draft,"id":5,"revision":1},receipt=True)
        self.assertEqual(receipt,{"id":5,"revision":2})

    def test_http_updates_and_local_assets(self):
        server = studio.ThreadingHTTPServer(("127.0.0.1",0),studio.Handler)
        port = server.server_port
        origin = f"http://127.0.0.1:{port}"
        with patch.object(studio,"PORT",port), patch.object(studio,"ORIGIN",origin):
            thread = threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                for path in ("/","/app.js","/app.css"):
                    with urlopen(origin+path) as response:
                        self.assertEqual(response.status,200)
                with urlopen(origin+"/api/state") as response:
                    token=json.load(response)["session"]
                headers={"Origin":origin,"X-Studio-Session":token,"Content-Type":"application/json"}
                def change(path,body):
                    req=Request(origin+"/api/"+path,data=json.dumps(body).encode(),headers=headers)
                    with urlopen(req) as response:
                        return json.load(response)
                pid=change("save",self.draft)["id"]
                change("posted",{"id":pid})
                change("likes",{"id":pid,"count":5})
                change("followers",{"count":40})
                with self.assertRaises(HTTPError) as caught:
                    change("likes",{"id":pid,"count":-1})
                self.assertEqual(caught.exception.code,400)
            finally:
                server.shutdown()
                thread.join()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
