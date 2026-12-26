"""The local web server. It listens on 127.0.0.1 only and trusts nothing it didn't hand out itself.
Phones come in through a separate door with fewer rights: see phone.py.

Every request must carry this app's own address in Host (stops DNS-rebinding), and everything but the
start link needs a session cookie that exists only in memory and only in the browser this app opened.
Changes also need a matching Origin and a header that other websites can't add.
"""
import hmac
import json
import logging
import os
import re
import secrets
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import VERSION, chat, craft, demo, google_auth, insights, instagram, media, net, paths, posts, scripts, secretstore, sync, youtube
from .db import DB
from .net import ApiError

log = logging.getLogger("controlroom")
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
       "font-src 'self'; connect-src 'self'; frame-src https://www.youtube-nocookie.com; frame-ancestors 'none'; "
       "base-uri 'none'; form-action 'none'")
ROUTES = []


def route(method, pattern):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn))
        return fn
    return deco


class App:
    def __init__(self, port):
        self.port = port
        self.dbs = {"sample": DB("sample"), "mine": DB("mine")}
        demo.seed(self.dbs["sample"])
        posts.recover(self.dbs["mine"])
        posts.recover(self.dbs["sample"])
        self.session = secrets.token_urlsafe(32)
        self.csrf = secrets.token_urlsafe(24)
        self.keys = {}
        self.lock = threading.RLock()
        saved = self.dbs["mine"].setting("workspace")
        from .phone import Phones
        self.phones = Phones(self)
        self.workspace = saved or ("mine" if self.dbs["mine"].one("SELECT id FROM accounts") else "sample")

    @property
    def db(self):
        return self.dbs[self.workspace]

    @property
    def origin(self):
        return "http://127.0.0.1:%d" % self.port

    def start_link(self):
        with self.lock:
            now = time.time()
            self.keys = {k: t for k, t in self.keys.items() if t > now}
            k = secrets.token_urlsafe(24)
            self.keys[k] = now + 600
        return "%s/start?key=%s" % (self.origin, k)

    def use_key(self, k):
        with self.lock:
            return self.keys.pop(k, 0) > time.time()

    def open_browser(self):
        webbrowser.open(self.start_link())


APP = None


def brief(it):
    return {k: it[k] for k in ("id", "account_id", "platform", "title", "url", "published_at", "duration_s", "format",
                               "privacy", "views", "likes", "comments", "stats")}


def list_row(it, items):
    a = insights.analyse(it, items)
    pts = insights.curve(it)
    return {**brief(it), "index": a["index"], "hold3": a["hold3"], "verdict": a["verdict"], "young": a["young"], "tier": a["tier"],
            "curve": [round(insights.at(pts, it["duration_s"] * i / 40.0), 3) for i in range(1, 41)] if pts else None}


def items_of(db, aid):
    return db.all("SELECT * FROM items WHERE account_id=? ORDER BY published_at DESC", aid)


def account_json(db, a):
    ex = a["extra"] or {}
    return {**{k: a[k] for k in ("id", "platform", "name", "handle", "url", "followers", "total_views", "media_count",
                                 "login", "can_post", "synced_at", "sync_state", "sync_error")},
            "busy": sync.live(a["id"]), "has_avatar": bool(a["avatar"]), "reach_state": ex.get("reach_state"),
            "token_expires_at": ex.get("token_expires_at"), "category": category(db, a)}


def category(db, a):
    r = db.one("SELECT notes FROM items WHERE account_id=? ORDER BY published_at DESC LIMIT 1", a["id"])
    return ((r or {}).get("notes") or {}).get("category")


# ------------------------------------------------------------------ reading
@route("GET", "/api/state")
def _(h):
    db, mine = APP.db, APP.dbs["mine"]
    return {"version": VERSION, "workspace": APP.workspace,
            "accounts": [account_json(db, a) for a in db.all("SELECT * FROM accounts ORDER BY added_at, id")],
            "real_accounts": len(mine.all("SELECT id FROM accounts")), "google_client": google_auth.has_client(),
            "sending": bool(db.one("SELECT id FROM posts WHERE state='publishing'")),
            "drafts": len(db.all("SELECT id FROM posts WHERE state='draft'")), "scripts": len(db.all("SELECT id FROM scripts")), "secrets": secretstore.status(),
            "encrypted": secretstore.encrypted(), "phone": h.phone}


@route("GET", "/api/claude")
def _(h):
    return chat.status(h.q.get("fresh") == "1")


@route("GET", r"/api/channel/([\w:.-]+)")
def _(h, aid):
    db = APP.db
    a = db.one("SELECT * FROM accounts WHERE id=?", aid)
    if not a:
        raise ApiError("gone", "That channel isn't connected any more.")
    items, ex = items_of(db, aid), a["extra"] or {}
    days_raw = db.all("SELECT day,metrics FROM days WHERE account_id=? ORDER BY day", aid)
    days = [{"day": d["day"], **d["metrics"]} for d in days_raw]
    leak = []
    for it in items:
        pts = insights.curve(it)
        if pts and len(leak) < 14:
            leak.append({"id": it["id"], "title": it["title"], "duration_s": it["duration_s"],
                         "lost": [round(max(0, insights.at(pts, it["duration_s"] * i / 24.0) -
                                            insights.at(pts, it["duration_s"] * (i + 1) / 24.0)), 4) for i in range(24)]})
    return {"account": account_json(db, a), "items": [list_row(i, items) for i in items], "days": days, "leak_map": leak,
            "pattern": insights.channel(items), "typical": insights.typical(items), "works": insights.works(items),
            "page": insights.page(a, items, days_raw, db.all("SELECT day,n FROM followers WHERE account_id=? ORDER BY day", aid)),
            "traffic": ex.get("traffic"), "countries": ex.get("countries"),
            "notes": ex.get("notes") or {}}


@route("GET", r"/api/video/([\w:.-]+)")
def _(h, vid):
    db = APP.db
    it = db.one("SELECT * FROM items WHERE id=?", vid)
    if not it:
        raise ApiError("gone", "That video isn't here. It may have been deleted, or it belongs to the other view.")
    items = items_of(db, it["account_id"])
    scr = db.one("SELECT id,body FROM scripts WHERE item_id=? ORDER BY updated_at DESC LIMIT 1", vid)
    snaps = db.all("SELECT ts,views FROM snapshots WHERE item_id=? AND views IS NOT NULL ORDER BY ts", vid)
    return {"item": {**brief(it), "caption": it["caption"], "ext_id": it["ext_id"], "traffic": it["traffic"],
                     "daily": it["daily"], "notes": it["notes"], "comment_sample": it["comment_sample"]},
            "curve": [[round(s, 2), v] for s, v in insights.curve(it)], "analysis": insights.analyse(it, items),
            "script": {"id": scr["id"], "hook": scr["body"]["hooks"][scr["body"]["pick"]]["say"]} if scr else None,
            "snapshots": [[s["ts"], s["views"]] for s in snaps][-200:],
            "others": [{"id": o["id"], "title": o["title"]} for o in items if o["id"] != vid and o["retention"]][:25],
            "account": account_json(db, db.one("SELECT * FROM accounts WHERE id=?", it["account_id"]))}


@route("GET", r"/api/curve/([\w:.-]+)")
def _(h, vid):
    it = APP.db.one("SELECT * FROM items WHERE id=?", vid)
    if not it:
        raise ApiError("gone", "That video isn't here.")
    return {"title": it["title"], "duration_s": it["duration_s"], "curve": [[round(s, 2), v] for s, v in insights.curve(it)]}


# ------------------------------------------------------------------ accounts
@route("POST", "/api/workspace")
def _(h):
    ws = h.json().get("workspace")
    if ws not in APP.dbs:
        raise ApiError("bad", "Unknown view.")
    APP.workspace = ws
    APP.dbs["mine"].set_setting("workspace", ws)
    return {}


@route("POST", "/api/refresh")
def _(h):
    db, one = APP.db, h.json().get("account")
    if APP.workspace == "sample":
        return {"started": 0, "message": "Sample numbers don't refresh. Connect a channel to see live ones."}
    ids = [one] if one else [a["id"] for a in db.all("SELECT id FROM accounts")]
    return {"started": sum(bool(sync.start(db, i)) for i in ids)}


@route("POST", "/api/google/client")
def _(h):
    google_auth.save_client(h.body(200000).decode("utf-8", "replace"))
    return {}


@route("POST", "/api/google/start")
def _(h):
    return {"url": google_auth.start(APP.origin, bool(h.json().get("posting")))}


@route("POST", "/api/instagram/connect")
def _(h):
    db = APP.dbs["mine"]
    ids = instagram.connect(db, str(h.json().get("token") or ""))
    APP.workspace = "mine"
    db.set_setting("workspace", "mine")
    for i in ids:
        sync.start(db, i)
    return {"accounts": ids}


@route("POST", r"/api/account/([\w:.-]+)/disconnect")
def _(h, aid):
    db = APP.db
    if APP.workspace == "sample":
        raise ApiError("bad", "These are sample channels, so there is nothing to disconnect.")
    a = db.one("SELECT * FROM accounts WHERE id=?", aid)
    if not a:
        raise ApiError("gone", "That channel is already disconnected.")
    if sync.live(aid):
        raise ApiError("bad", "This channel is refreshing. Try again in a moment.")
    return {"message": (youtube if a["platform"] == "youtube" else instagram).disconnect(db, aid)}


@route("POST", r"/api/account/([\w:.-]+)/reach")
def _(h, aid):
    a = APP.db.one("SELECT * FROM accounts WHERE id=?", aid)
    if APP.workspace == "sample" or not a or a["platform"] != "youtube":
        raise ApiError("bad", "Thumbnail numbers are only for a connected YouTube channel.")
    youtube.create_reach_job(APP.db, a)
    return {}


# ------------------------------------------------------------------ posting
def post_json(db, p):
    m = db.one("SELECT * FROM media WHERE id=?", p["media_id"]) if p["media_id"] else None
    return {**{k: p[k] for k in ("id", "author", "body", "state", "results", "created_at", "updated_at")},
            "media": {"id": m["id"], "name": m["name"], "size": m["size"], "info": m["info"]} if m else None}


@route("GET", "/api/posts")
def _(h):
    db = APP.db
    return {"posts": [post_json(db, p) for p in db.all("SELECT * FROM posts ORDER BY updated_at DESC LIMIT 60")]}


@route("GET", r"/api/post/(\w+)")
def _(h, pid):
    p = APP.db.one("SELECT * FROM posts WHERE id=?", pid)
    if not p:
        raise ApiError("gone", "That draft no longer exists.")
    return post_json(APP.db, p)


@route("PUT", "/api/media")
def _(h):
    h.unread = 0
    try:
        m = media.save_stream(APP.db, h.q.get("name", ""), h.rfile, h.length())
    except ValueError as e:
        h.close_connection = True
        raise ApiError("bad", str(e))
    return {"id": m["id"], "name": m["name"], "size": m["size"], "info": m["info"]}


@route("POST", "/api/post")
def _(h):
    d = h.json()
    return {"id": posts.save(APP.db, d.get("id"), d.get("body") or {}, d.get("media_id"))}


@route("POST", r"/api/post/(\w+)/preview")
def _(h, pid):
    return posts.preview(APP.db, pid)


@route("POST", r"/api/post/(\w+)/publish")
def _(h, pid):
    d = h.json()
    posts.publish(APP.db, pid, d.get("target"), d.get("fingerprint"))
    return {}


@route("POST", r"/api/post/(\w+)/delete")
def _(h, pid):
    posts.delete(APP.db, pid)
    return {}


# ------------------------------------------------------------------ writing
@route("GET", "/api/hooks")
def _(h):
    return {"hooks": craft.hook_list(), "tested": craft.TESTED}


@route("GET", "/api/scripts")
def _(h):
    db, out = APP.db, []
    for s in db.all("SELECT * FROM scripts ORDER BY updated_at DESC LIMIT 100"):
        b = s["body"]
        out.append({"id": s["id"], "author": s["author"], "account_id": s["account_id"], "updated_at": s["updated_at"],
                    "title": b["title"], "hook": b["hooks"][b["pick"]]["say"],
                    "seconds": craft.check_script(craft.full(b), b["pace"])["seconds"], "posted": bool(s["item_id"])})
    return {"scripts": out}


@route("POST", "/api/script")
def _(h):
    d = h.json()
    return {"id": scripts.save(APP.db, None, d.get("body") or {}, account=d.get("account"))}


@route("GET", r"/api/script/(\w+)")
def _(h, sid):
    db, s = APP.db, scripts.get(APP.db, sid)
    vids = db.all("SELECT id,title,published_at FROM items WHERE account_id=? ORDER BY published_at DESC LIMIT 40", s["account_id"] or "")
    return {**scripts.view(db, s), "videos": vids, "voice": scripts.voice(db, s["account_id"]) if s["account_id"] else None}


@route("POST", r"/api/script/(\w+)")
def _(h, sid):
    d, db = h.json(), APP.db
    if (scripts.get(db, sid)["claude_at"] or 0) > float(d.get("seen") or 0):      # Claude wrote while this page was open
        raise ApiError("newer", "Claude just changed this script, so here is the new version.")
    scripts.save(db, sid, d.get("body") or {}, account=d.get("account") or "", item=d.get("item"), keep_item="item" not in d)
    return scripts.view(db, scripts.get(db, sid))


@route("POST", r"/api/script/(\w+)/undo")
def _(h, sid):
    scripts.undo(APP.db, sid)
    return {}


@route("GET", r"/api/script/(\w+)/text")
def _(h, sid):
    return {"text": scripts.as_text(scripts.get(APP.db, sid))}


@route("POST", r"/api/script/(\w+)/post")
def _(h, sid):
    """Carries the words into a draft. It isn't posted: that still takes the video, the preview and your press."""
    db, s = APP.db, scripts.get(APP.db, sid)
    b = s["body"]
    line = b["title"] or b["hooks"][b["pick"]]["say"]
    return {"id": posts.save(db, None, {"targets": [s["account_id"]] if s["account_id"] else [],
                                        "youtube": {"title": line[:100], "description": b["caption"]}, "instagram": {"caption": b["caption"]}})}


@route("POST", r"/api/script/(\w+)/delete")
def _(h, sid):
    APP.db.run("DELETE FROM scripts WHERE id=?", sid)
    return {}


@route("POST", r"/api/voice/([\w:.-]+)")
def _(h, aid):
    if not APP.db.one("SELECT id FROM accounts WHERE id=?", aid):
        raise ApiError("gone", "That channel isn't connected any more.")
    return scripts.voice(APP.db, aid, h.json())


@route("POST", "/api/caption")
def _(h):
    return craft.check_caption(str(h.json().get("text") or "")[:3000])


# ------------------------------------------------------------------ chat
@route("GET", "/api/chats")
def _(h):
    return {"chats": APP.db.all("SELECT id,title,updated_at FROM chats ORDER BY updated_at DESC LIMIT 40")}


@route("GET", r"/api/chat/(\w+)")
def _(h, cid):
    return {"messages": APP.db.all("SELECT role,text,meta,ts FROM messages WHERE chat_id=? ORDER BY id", cid)}


@route("POST", r"/api/chat/(\w+)/stop")
def _(h, cid):
    return {"stopped": chat.stop(cid)}


@route("POST", r"/api/chat/(\w+)/delete")
def _(h, cid):
    chat.stop(cid)
    APP.db.run("DELETE FROM messages WHERE chat_id=?", cid)
    APP.db.run("DELETE FROM chats WHERE id=?", cid)
    return {}


def screen_note(db, s):
    """Built here from ids, so page text can't smuggle words into Claude's context."""
    s = s if isinstance(s, dict) else {}
    out = ["Data shown: " + ("sample (invented) channels." if db.workspace == "sample" else "the user's real channels.")]
    v = db.one("SELECT id,title FROM items WHERE id=?", str(s.get("video") or ""))
    a = db.one("SELECT id,name FROM accounts WHERE id=?", str(s.get("channel") or ""))
    if a:
        out.append("Channel on screen: id %s, name %s." % (a["id"], json.dumps(a["name"], ensure_ascii=False)))
    if v:
        out.append("Video on screen: id %s, title %s." % (v["id"], json.dumps(v["title"].replace("<", "‹"), ensure_ascii=False)))
    if s.get("post") and db.one("SELECT id FROM posts WHERE id=?", str(s["post"])):
        out.append("Draft on screen: id %s." % s["post"])
    if s.get("script") and db.one("SELECT id FROM scripts WHERE id=?", str(s["script"])):
        out.append("Script on screen: id %s." % s["script"])
    return " ".join(out)


@route("POST", "/api/chat")
def _(h):
    d, db = h.json(), APP.db
    h.send_response(200)
    h.common("text/event-stream; charset=utf-8")
    h.send_header("Cache-Control", "no-store")
    h.send_header("Connection", "close")
    h.end_headers()
    h.close_connection = True
    gen = chat.send(db, d.get("chat"), str(d.get("text") or ""), screen_note(db, d.get("screen")))
    cid = None
    try:
        for ev in gen:
            cid = ev.get("chat") or cid
            if not h.still_in():        # this phone was removed while Claude was answering
                raise OSError
            h.wfile.write(("data: " + json.dumps(ev, ensure_ascii=False) + "\n\n").encode("utf-8"))
            h.wfile.flush()
    except OSError:                 # the page was closed: stop Claude too
        if cid:
            chat.stop(cid)
        gen.close()
    return None


@route("GET", "/api/mcp")
def _(h):
    e = chat.mcp_entry("mine")
    q = lambda s: '"%s"' % s if " " in s else s
    env = " ".join("--env %s" % q("%s=%s" % kv) for kv in e["env"].items())
    return {"command": "claude mcp add --scope user control-room %s -- %s %s" % (env, q(e["command"]), " ".join(e["args"]))}


GUIDES = {"instagram": "connect-instagram.md", "youtube": "connect-youtube.md", "phone": "use-on-your-phone.md"}


@route("GET", r"/api/guide/(\w+)")
def _(h, name):
    """The same pages as in the project's docs folder, so they work with no internet and before the project is public."""
    if name not in GUIDES:
        raise ApiError("gone", "There's no guide by that name.")
    return {"text": (paths.DOCS_DIR / GUIDES[name]).read_text(encoding="utf-8"), "link": paths.REPO + GUIDES[name]}


@route("POST", "/api/quit")
def _(h):
    threading.Timer(0.4, lambda: os._exit(0)).start()
    return {}


# ------------------------------------------------------------------ plumbing
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    phone = False
    server_version, sys_version = "ControlRoom", ""

    def log_message(self, *a):
        pass

    def length(self):
        try:
            return max(0, int(self.headers.get("Content-Length") or 0))
        except ValueError:
            return 0

    def body(self, limit=1 << 20):
        n = self.length()
        if n > limit:
            self.close_connection = True
            raise ApiError("bad", "That's too large.")
        self.unread = 0
        return self.rfile.read(n)

    def json(self):
        try:
            d = json.loads(self.body().decode("utf-8") or "{}")
            return d if isinstance(d, dict) else {}
        except ValueError:
            raise ApiError("bad", "The page sent something unreadable. Reload it.")

    def common(self, ctype):
        self.send_header("Content-Type", ctype)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")   # YouTube's player needs an origin
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")

    def reply(self, status, blob, ctype="application/json; charset=utf-8", headers=()):
        self.send_response(status)
        self.common(ctype)
        self.send_header("Content-Length", str(len(blob)))
        for k, v in headers:
            self.send_header(k, v)
        if not any(k == "Cache-Control" for k, _ in headers):
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(blob)

    def fail(self, status, kind, msg):
        self.reply(status, json.dumps({"error": {"kind": kind, "message": msg}}).encode("utf-8"))

    def page(self, status, title, text, headers=()):
        t = (paths.WEB_DIR / "notice.html").read_text(encoding="utf-8")
        esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
        self.reply(status, t.replace("{{title}}", esc(title)).replace("{{text}}", esc(text)).encode("utf-8"),
                   "text/html; charset=utf-8", headers)

    def cookie_ok(self):
        m = re.search(r"(?:^|;\s*)cr_session=([\w-]+)", self.headers.get("Cookie") or "")
        return bool(m) and hmac.compare_digest(m.group(1), APP.session)

    def go(self):
        self.unread = self.length()
        try:
            self._go()
            if self.unread and not self.close_connection:   # leftovers would be read as the next request
                if self.unread > 1 << 20:
                    self.close_connection = True
                else:
                    self.rfile.read(self.unread)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True

    do_GET = do_POST = do_PUT = do_HEAD = go

    def _go(self):
        u = urllib.parse.urlsplit(self.path)
        self.q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        path, m = urllib.parse.unquote(u.path), self.command
        if self.headers.get("Host") != "127.0.0.1:%d" % APP.port:
            self.close_connection = True
            return self.reply(421, b"", "text/plain")
        if m == "POST" and path == "/internal/open":        # a second double-click: show the window again
            if self.headers.get("Origin") or self.headers.get("X-Control-Room") != "open":
                return self.reply(403, b"", "text/plain")
            APP.open_browser()
            return self.reply(200, b"ok", "text/plain")
        if m == "GET" and path == "/internal/ping":
            return self.reply(200, b"control-room", "text/plain")
        if m == "GET" and path == "/start":
            if not APP.use_key(self.q.get("key", "")):
                return self.page(403, "That link was already used", "Double-click Start Control Room again to open a fresh one.")
            return self.reply(303, b"", "text/plain", [
                ("Location", "/"), ("Set-Cookie", "cr_session=%s; HttpOnly; SameSite=Strict; Path=/" % APP.session)])
        if m == "GET" and path == "/" and self.q.get("state") and (self.q.get("code") or self.q.get("error")):
            return self.google_return()
        if m == "GET" and path in ("/notice.css", "/fonts/archivo.woff2"):
            return self.static(path)
        if not self.cookie_ok():
            if path.startswith("/api/"):
                self.close_connection = True
                return self.fail(401, "session", "The app was restarted. Open it again from Start Control Room.")
            return self.page(401, "Open it from the start file", "Double-click Start Control Room in the app's folder. "
                             "Only the browser window it opens can see your data.")
        if m in ("POST", "PUT"):
            if self.headers.get("Origin") != APP.origin or not hmac.compare_digest(self.headers.get("X-CSRF") or "", APP.csrf):
                self.close_connection = True
                return self.fail(403, "blocked", "That request didn't come from this app's own page. Reload the page.")
        return self.api(m, path) if path.startswith("/api/") else self.files(path)

    def api(self, m, path):
        for meth, rx, fn in ROUTES:
            hit = rx.match(path)
            if hit and meth == m:
                try:
                    out = fn(self, *hit.groups())
                except ApiError as e:
                    return self.fail(404 if e.kind == "gone" else 400, e.kind, e.message)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    raise
                except Exception:
                    log.exception("%s %s", m, path)
                    return self.fail(500, "bug", "Something went wrong inside the app. The details are in its log file.")
                if out is not None:
                    self.reply(200, json.dumps(out, ensure_ascii=False).encode("utf-8"))
                return None
        return self.fail(404, "gone", "Nothing here.")

    def still_in(self):
        return True

    def more_headers(self, path):
        return []

    def page_token(self):
        return APP.csrf

    def files(self, path):
        if path.startswith("/thumb/"):
            return self.thumb(path[7:])
        if path.startswith("/media/"):
            return self.media_file(path[7:])
        if path.startswith("/pictures/") and re.match(r"/pictures/[\w-]+\.svg$", path):
            return self.static(path[10:], paths.DOCS_DIR / "pictures")
        return self.static(path)

    def google_return(self):
        """Google sends the browser back here. The one-time `state` proves this app asked."""
        if self.q.get("error"):
            return self.page(200, "Not connected", "Google didn't grant access. Go back to the app and try again when you're ready.")
        db = APP.dbs["mine"]
        try:
            aid = youtube.connect(db, self.q["state"], self.q["code"])
        except ApiError as e:
            return self.page(400, "Not connected yet", sync.explain("youtube", e) if e.kind == "disabled" else e.message)
        APP.workspace = "mine"
        db.set_setting("workspace", "mine")
        sync.start(db, aid)
        name = db.one("SELECT name FROM accounts WHERE id=?", aid)["name"]
        return self.page(200, name + " is connected", "Your numbers are loading. You can close this tab and go back to Control Room.")

    def static(self, path, root=paths.WEB_DIR):
        path = "/index.html" if path == "/" else path
        root = root.resolve()
        f = (root / path.lstrip("/")).resolve()
        if root not in f.parents or not f.is_file():
            return self.page(404, "Nothing here", "Go back to the app.")
        blob = f.read_bytes()
        if f.name == "index.html":
            blob = blob.replace(b"{{csrf}}", self.page_token().encode()).replace(b"{{place}}", b"phone" if self.phone else b"pc")
        types = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".html": "text/html; charset=utf-8",
                 ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png"}
        return self.reply(200, blob, types.get(f.suffix, "application/octet-stream"),
                          [("Cache-Control", "no-cache")] + self.more_headers(path))

    def thumb(self, iid):
        db = APP.db
        if iid.startswith("avatar/"):
            r = db.one("SELECT avatar AS thumb FROM accounts WHERE id=?", iid[7:])
        else:
            r = db.one("SELECT thumb FROM items WHERE id=?", iid)
        if not r or not r["thumb"]:
            return self.reply(404, b"", "text/plain")
        if r["thumb"] == "sample":
            return self.reply(200, demo.art(iid), "image/svg+xml", [("Cache-Control", "max-age=3600")])
        import hashlib
        f = paths.sub("thumbs") / hashlib.sha256((iid + r["thumb"].split("?")[0]).encode()).hexdigest()[:32]
        if not f.exists() or time.time() - f.stat().st_mtime > 25 * 86400:
            try:
                st, hd, blob = net.raw("GET", r["thumb"], images=True, timeout=20)
            except ApiError:
                st, blob = 0, b""
            if st != 200 or not blob or len(blob) > 5_000_000 or not sniff(blob):
                return self.reply(404, b"", "text/plain")
            f.write_bytes(blob)
        blob = f.read_bytes()
        return self.reply(200, blob, sniff(blob) or "application/octet-stream", [("Cache-Control", "max-age=3600")])

    def media_file(self, mid):
        m = APP.db.one("SELECT * FROM media WHERE id=?", mid)
        if not m or not os.path.exists(m["path"]):
            return self.reply(404, b"", "text/plain")
        size, a, z, status = m["size"], 0, m["size"] - 1, 200
        rng = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")
        if rng and (rng.group(1) or rng.group(2)):
            status = 206
            if rng.group(1):
                a = int(rng.group(1))
                z = min(int(rng.group(2) or z), z)
            else:
                a = max(0, size - int(rng.group(2)))
            if a > z:
                return self.reply(416, b"", "text/plain", [("Content-Range", "bytes */%d" % size)])
        self.send_response(status)
        self.common("video/quicktime" if m["path"].endswith(".mov") else "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(z - a + 1))
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (a, z, size))
        self.end_headers()
        if self.command == "HEAD":
            return None
        with open(m["path"], "rb") as f:
            f.seek(a)
            left = z - a + 1
            while left > 0:
                c = f.read(min(1 << 18, left))
                if not c:
                    self.close_connection = True
                    break
                self.wfile.write(c)
                left -= len(c)
        return None


def sniff(b):
    if b[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    return None


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"      # on Windows this flag would let another program share the port

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            log.exception("connection")


def make(port):
    global APP
    srv = Server(("127.0.0.1", port), Handler)
    APP = App(srv.server_address[1])
    return srv, APP
