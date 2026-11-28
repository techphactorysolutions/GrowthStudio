"""Start the private desktop dashboard with python studio.py."""
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, unquote

import engine as e
import autopilot
import cards
import imports

HOST = "127.0.0.1"
PORT = int(os.environ.get("STUDIO_PORT", "8765"))
ORIGIN = f"http://{HOST}:{PORT}"
SESSION = secrets.token_urlsafe(32)
STATUS = {"syncing":False}
sync_start = threading.Lock()


def start_sync():
    with e.account_lock, sync_start:
        if STATUS["syncing"]:
            return
        epoch = e.connection_epoch
        STATUS["syncing"] = True
    def run():
        message = None
        try:
            e.sync(epoch)
        except Exception as exc:
            message = str(exc) if isinstance(exc, e.Problem) else "Update interrupted. Try syncing again."
        finally:
            try:
                with e.account_lock:
                    if epoch == e.connection_epoch:
                        with e.database() as db:
                            e.update_config(db,sync_attempt=str(time.time()))
                            if message:
                                e.update_config(db,sync_note=message)
            finally:
                with sync_start:
                    STATUS["syncing"] = False
    threading.Thread(target=run,daemon=True).start()


def autopilot_worker():
    while True:
        try:
            autopilot.cycle()
        except Exception:
            print("Autopilot could not complete its cycle. Check the dashboard.",file=sys.stderr)
        time.sleep(15)


def work():
    while True:
        try:
            e.tick()
            cfg = e.settings()
            if (e.DATA/"token.txt").exists() and time.time()-float(cfg.get("sync_attempt","0")) >= 12*3600:
                start_sync()
        except Exception:
            print("Worker was interrupted. Check the post queue.", file=sys.stderr)
        time.sleep(3)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, mime):
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def result(self, data, code=200):
        self.send(code,json.dumps(data,allow_nan=False).encode(),"application/json")

    def trusted(self):
        return self.headers.get("Host") == f"{HOST}:{PORT}"

    def do_GET(self):
        if not self.trusted():
            return self.result({"error":"Use the local dashboard address."},403)
        path = urlsplit(self.path).path
        if path == "/api/state":
            return self.result({**e.state(),**STATUS,"session":SESSION,"pilot":autopilot.status()})
        if re.fullmatch(r"/cards/[a-f0-9]{64}\.(?:jpg|mp4)",path):
            file=e.DATA/"cards"/path.rsplit("/",1)[1]
            if file.is_file():
                return self.send(200,file.read_bytes(),"video/mp4" if file.suffix==".mp4" else "image/jpeg")
            return self.result({"error":"Image not found."},404)
        files = {"/":"index.html","/app.css":"app.css","/app.js":"app.js"}
        if path not in files:
            return self.result({"error":"Page not found."},404)
        file = e.ROOT/"web"/files[path]
        self.send(200,file.read_bytes(),{".html":"text/html",".css":"text/css",".js":"text/javascript"}[file.suffix] + "; charset=utf-8")

    def do_POST(self):
        if (not self.trusted() or self.headers.get("Origin") != ORIGIN
                or self.headers.get("X-Studio-Session") != SESSION):
            return self.result({"error":"Reopen the local dashboard."},403)
        try:
            size = int(self.headers.get("Content-Length","0"))
            if urlsplit(self.path).path=="/api/pilot-file":
                name=imports.receive(self.rfile,size,self.headers.get("X-Asset-Kind"),
                                     unquote(self.headers.get("X-Asset-Brief","")))
                return self.result({"file":name})
            if not 0 < size < 65536:
                raise e.Problem("Invalid request length.")
            p = json.loads(self.rfile.read(size))
            if not isinstance(p,dict):
                raise e.Problem("Invalid request.")
            route = urlsplit(self.path).path
            pid = p.get("id")
            if pid is not None and (type(pid) is not int or pid <= 0):
                raise e.Problem("Choose a saved draft.")
            if route=="/api/pilot-start":
                autopilot.start(p)
            elif route=="/api/pilot-pause":
                autopilot.pause()
            elif route=="/api/pilot-asset":
                autopilot.add_asset(p)
            elif route=="/api/pilot-remove":
                imports.remove(pid)
            elif route=="/api/pilot-host":
                cards.save_host(p.get("host"))
            elif route=="/api/connect":
                e.connect(p.get("token"))
                start_sync()
            elif route=="/api/disconnect":
                e.disconnect()
            elif route=="/api/settings":
                e.profile(p)
            elif route=="/api/save":
                return self.result(e.save(p,receipt=True))
            elif route=="/api/generate":
                return self.result(e.generate(p))
            elif route=="/api/models":
                return self.result({"models":e.models()})
            elif route=="/api/posted":
                e.mark_manual(pid,p.get("revision"))
            elif route=="/api/likes":
                e.log_likes(pid,p.get("count"))
            elif route=="/api/followers":
                e.log_followers(p.get("count"))
            elif route=="/api/schedule":
                e.schedule(pid,p.get("due"),p.get("revision"))
            elif route=="/api/cancel":
                e.cancel(pid)
            elif route=="/api/verify":
                e.verify(pid)
            elif route=="/api/sync":
                if not (e.DATA/"token.txt").exists():
                    raise e.Problem("Connect Instagram in Setup first.")
                start_sync()
            else:
                return self.result({"error":"Unknown action."},404)
            self.result({"ok":True})
        except (e.Problem,ValueError,TypeError) as exc:
            self.result({"error":str(exc)},400)
        except Exception:
            self.result({"error":"Local operation failed. Check available disk space and reopen the dashboard."},500)


def main():
    # Bind first so a second launch cannot run recovery on a live publisher.
    try:
        server = ThreadingHTTPServer((HOST,PORT),Handler)
    except OSError:
        sys.exit(f"The dashboard port is busy. If Growth Studio is already running, open {ORIGIN}.")
    e.DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = sqlite3.connect(e.DATA / "workspace-lock.db", timeout=0)
    try:
        lock.execute("BEGIN EXCLUSIVE")
    except sqlite3.OperationalError:
        server.server_close()
        lock.close()
        sys.exit("This data folder is already in use. Open the running studio.")
    e.init()
    threading.Thread(target=work,daemon=True).start()
    threading.Thread(target=autopilot_worker,daemon=True).start()
    print(f"Growth Studio is running at {ORIGIN}. Leave this window open for scheduled posts.",flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(ORIGIN)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        lock.close()


if __name__=="__main__":
    main()
