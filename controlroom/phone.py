"""Control Room on your phone, over your own Wi-Fi. Off until you switch it on.

This is a second, separate door. The PC's own door stays on 127.0.0.1 and nothing here can reach it. What this one does:
 - listens on one private address of this PC, never on a public one, and only answers private addresses
 - speaks https only, with a certificate made on this PC (see cert.py)
 - gives an unpaired device one plain page that says it isn't paired, and nothing else
 - pairs a phone with a code shown on the PC: 3 minutes, one use, five wrong tries and it's gone
 - gives each paired phone its own long random key, and stores only a fingerprint of it, so removing one phone is instant
 - trusts a phone less than the PC: only the routes in ALLOWED work. Posting, connecting and pairing stay on the PC.
"""
import collections
import hashlib
import hmac
import ipaddress
import logging
import re
import secrets
import socket
import threading
import time
import urllib.parse

from . import cert, qr, secretstore, server
from .net import ApiError

log = logging.getLogger("controlroom")
PORT = 8378
PRIVATE = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
CODE_LIFE, TRIES, KEEP, MOST, EACH = 180, 5, 90 * 86400, 60, 20
PAUSED = ("Phone access is paused: this PC is on a different network from the one where "
          "you turned it on. Turn it on here only if you trust this network.")
OPEN_FILES = {"/pair.js", "/notice.css", "/fonts/monasans.woff2", "/fonts/archivo.woff2", "/icon.svg"}

# Everything a phone may ask for. A route that isn't here is refused, so a new one is closed until someone opens it.
ALLOWED = [(m, re.compile("^" + p + "$")) for m, p in (
    ("GET", r"/api/(state|claude|posts|hooks|scripts|chats)"),
    ("GET", r"/api/(channel|video|curve|post|script|chat|guide)/[\w:.-]+"),
    ("GET", r"/api/script/\w+/text"),
    ("POST", r"/api/(refresh|post|script|caption|chat|workspace)"),
    ("POST", r"/api/post/\w+/delete"),
    ("POST", r"/api/script/\w+(/undo|/post|/delete)?"),
    ("POST", r"/api/voice/[\w:.-]+"),
    ("POST", r"/api/chat/\w+/(stop|delete)"),
    ("POST", r"/api/phone/forget-me"),
)]


def private(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.version == 4 and any(a in n for n in PRIVATE)


def addresses():
    """This PC's private addresses, the one it uses for the internet first. Nothing is sent to find out."""
    out = []
    for probe in ("192.0.2.1", "10.255.255.254"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((probe, 9))
            out.append(s.getsockname()[0])
        except OSError:
            pass
        finally:
            s.close()
    try:
        out += [r[4][0] for r in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    return [ip for ip in dict.fromkeys(out) if private(ip)]


def near(a, b):
    return bool(a and b) and a.rsplit(".", 1)[0] == b.rsplit(".", 1)[0]


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def kind_of(agent):
    for word, name in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android phone"), ("Windows", "Windows browser"),
                       ("Macintosh", "Mac browser")):
        if word in agent:
            return name
    return "Browser"


class Phones:
    """The switch, the pairing code and the list of paired phones."""

    def __init__(self, app):
        self.app, self.lock = app, threading.RLock()
        self.srv = self.ip = self.want = self.note = None
        self.port, self.code, self.knocked, self.lines = PORT, None, 0, collections.Counter()
        try:
            saved = secretstore.load("phones") or {}
        except Exception:                       # another Windows account, or a damaged file: start again, paired with nobody
            log.exception("phones")
            saved = {}
        self.phones, self.where = saved.get("phones", {}), saved.get("where")
        self.port = saved.get("port") or PORT

    def store(self):
        secretstore.save("phones", {"phones": self.phones, "where": self.where, "port": self.port})

    # ---- the switch
    def resume(self):
        """At start: come back on only if this PC is still on the network where you switched it on."""
        if self.where:
            self.look()
        threading.Thread(target=self.watch, daemon=True).start()

    def turn_on(self, ip=None):
        with self.lock:
            have = addresses()
            ip = ip if ip in have else have[0] if have else None
            if not ip:
                raise ApiError("bad", "This PC isn't on a private network right now. Connect it to your Wi-Fi, then try again.")
            self.stop()
            cx = cert.context(ip)
            for port in [self.port] + [p for p in range(PORT, PORT + 10) if p != self.port]:
                try:
                    self.srv = Door((ip, port), Phone)
                    break
                except OSError:
                    continue
            if not self.srv:
                raise ApiError("bad", "Couldn't open a port on this network. Restart the app and try again.")
            self.srv.phones, self.srv.tls = self, cx
            self.ip, self.port, self.where, self.note, self.knocked = ip, self.srv.server_address[1], ip, None, 0
            threading.Thread(target=self.srv.serve_forever, args=(0.3,), daemon=True).start()
            self.store()
            log.info("phone access on")

    def stop(self):
        srv, self.srv, self.ip, self.code = self.srv, None, None, None
        if srv:
            srv.shutdown()
            srv.server_close()
            log.info("phone access off")

    def turn_off(self):
        with self.lock:
            self.stop()
            self.where = self.note = None
            self.store()

    def watch(self):
        while True:
            time.sleep(10)
            try:
                self.look()
            except Exception:
                log.exception("phone watch")

    def look(self):
        """The router can hand this PC a new address, and a laptop can move to another network."""
        with self.lock:
            if not self.where:
                return
            have = addresses()
            if self.srv and self.ip in have:
                return
            now = next((ip for ip in have if near(ip, self.where)), None)
            if now:
                same = now == self.where
                self.turn_on(now)
                self.note = None if same else "Your PC has a new address, so scan a new code on each phone that stopped working."
            else:
                self.stop()
                self.note = PAUSED if have else "This PC isn't on Wi-Fi. Phone access comes back by itself when the same network does."

    # ---- pairing
    @property
    def origin(self):
        return "https://%s:%d" % (self.ip, self.port)

    def new_code(self):
        with self.lock:
            if not self.srv:
                raise ApiError("bad", "Turn on phone access first.")
            self.knocked = 0
            self.code = {"short": "%06d" % secrets.randbelow(10 ** 6), "long": secrets.token_urlsafe(16),
                         "until": time.time() + CODE_LIFE, "left": TRIES}

    def live_code(self):
        if self.code and self.code["until"] < time.time():
            self.code = None
        return self.code

    def pair(self, given, agent):
        """Returns (id, key) once. Every wrong answer costs one of five tries, whoever sent it."""
        with self.lock:
            c = self.live_code()
            if not c:
                raise ApiError("code", "That code has run out. On your PC, press Pair a phone for a new one.")
            given = given if isinstance(given, str) else ""
            short = re.sub(r"[^0-9]", "", given) if len(given) < 12 else ""
            if not (hmac.compare_digest(short, c["short"]) or hmac.compare_digest(given.encode(), c["long"].encode())):
                c["left"] -= 1
                if c["left"] <= 0:
                    self.code = None
                    self.note = "A device tried five wrong codes, so that code was cancelled. Make a new one if that was you."
                    raise ApiError("code", "Too many wrong tries, so that code was cancelled. Make a new one on your PC.")
                raise ApiError("code", "That isn't the code on your PC. Check the six numbers and try again.")
            self.code = self.note = None
            pid, key = secrets.token_hex(6), secrets.token_urlsafe(32)
            self.phones[pid] = {"key": digest(key), "name": kind_of(agent), "added": time.time(), "seen": time.time()}
            self.store()
            log.info("phone paired")
            return pid, key

    def who(self, cookie):
        m = re.search(r"(?:^|;\s*)cr_phone=([0-9a-f]{12})\.([\w-]{20,64})(?:;|$)", cookie or "")
        with self.lock:
            p = self.phones.get(m.group(1)) if m else None
            if not p or not hmac.compare_digest(p["key"], digest(m.group(2))):
                return None
            now = time.time()
            if now - p["seen"] > KEEP:                                    # not used for 90 days: pair it again
                self.remove(m.group(1))
                return None
            if now - p["seen"] > 60:
                p["seen"] = now
                self.store()
            return m.group(1)

    def remove(self, pid):
        with self.lock:
            if self.phones.pop(pid, None):
                self.store()
                log.info("phone removed")

    def csrf(self, pid):
        """Tied to the phone's key, so a page left open keeps working after the PC restarts."""
        p = self.phones.get(pid)
        return hmac.new(p["key"].encode(), b"page token", "sha256").hexdigest() if p else ""

    def state(self):
        with self.lock:
            c, have = self.live_code(), addresses()
            out = {"on": bool(self.srv), "paused": bool(self.where and not self.srv), "note": self.note, "addresses": have, "address": self.ip, "url": self.origin if self.srv else None,
                   "phones": [{"id": k, "name": p["name"], "added": p["added"], "seen": p["seen"]} for k, p in self.phones.items()],
                   "knocked": bool(self.knocked), "code": None}
            if c:
                out["code"] = {"short": c["short"], "seconds": max(0, int(c["until"] - time.time())),
                               "qr": ["".join(map(str, r)) for r in qr.make(self.origin + "/#" + c["long"])]}
            return out


class Door(server.Server):
    phones = tls = None
    request_queue_size = 32

    def verify_request(self, request, client_address):
        return private(client_address[0])

    def process_request(self, request, client_address):
        n, ip = self.phones.lines, client_address[0]
        with self.phones.lock:                                    # one device can't use up the PC's threads
            full = n[ip] >= EACH or sum(n.values()) >= MOST
            n[ip] += not full
        if full:
            return self.shutdown_request(request)
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self.phones.lock:
                self.phones.lines[client_address[0]] -= 1
                self.phones.lines += collections.Counter()


class Phone(server.Handler):
    """Answers phones. Same screens as the PC, fewer rights."""
    phone = True

    def setup(self):
        raw = self.request
        raw.settimeout(10)
        first = raw.recv(1, socket.MSG_PEEK)
        if first and first != b"\x16":                            # typed without https: point to the right address, say nothing more
            raw.recv(4096)
            raw.sendall(("HTTP/1.1 308 Permanent Redirect\r\nLocation: %s/\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                         % self.server.phones.origin).encode())
            raise ConnectionAbortedError("not https")
        self.request = self.server.tls.wrap_socket(raw, server_side=True)
        self.request.settimeout(40)
        super().setup()

    def finish(self):
        try:
            super().finish()
        finally:
            self.connection.close()

    def _go(self):
        ph, path, m = self.server.phones, urllib.parse.unquote(urllib.parse.urlsplit(self.path).path), self.command
        self.q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
        if self.headers.get("Host") != "%s:%d" % (ph.ip, ph.port):
            self.close_connection = True
            return self.reply(421, b"", "text/plain")
        ph.knocked = 1
        if m not in ("GET", "HEAD", "POST"):
            return self.reply(405, b"", "text/plain")
        if m == "POST" and self.headers.get("Origin") != ph.origin:
            return self.fail(403, "blocked", "That request didn't come from this app's own page. Reload the page.")
        if m == "GET" and path in OPEN_FILES:
            return self.static(path)
        if m == "POST" and path == "/pair":
            return self.pair(ph)
        self.pid = ph.who(self.headers.get("Cookie"))
        if not self.pid:
            if path.startswith("/api/"):
                return self.fail(401, "unpaired", "This phone isn't paired any more. Pair it again from your PC.")
            return self.static("/pair.html") if m == "GET" else self.reply(401, b"", "text/plain")
        if m == "POST" and not hmac.compare_digest((self.headers.get("X-CSRF") or "").encode(), ph.csrf(self.pid).encode()):
            return self.fail(403, "blocked", "That request didn't come from this app's own page. Reload the page.")
        if path.startswith("/api/"):
            if not any(m == a and rx.match(path) for a, rx in ALLOWED):
                return self.fail(403, "pc", "That's done on your PC, not on the phone.")
            return self.api(m, path)
        return self.files(path)

    def pair(self, ph):
        if self.length() > 500:
            self.close_connection = True
            return self.fail(400, "bad", "That's too large.")
        try:
            pid, key = ph.pair(self.json().get("code"), self.headers.get("User-Agent") or "")
        except ApiError as e:
            time.sleep(0.4)
            return self.fail(400, e.kind, e.message)
        return self.reply(200, b"{}", headers=[self.cookie(pid + "." + key, KEEP)])

    @staticmethod
    def cookie(value, age):
        return "Set-Cookie", "cr_phone=%s; Max-Age=%d; Path=/; Secure; HttpOnly; SameSite=Strict" % (value, age)

    def more_headers(self, path):
        """Every visit moves the 90 days on, in the browser as well as here."""
        c = re.search(r"cr_phone=([\w.-]+)", self.headers.get("Cookie") or "")
        return [self.cookie(c.group(1), KEEP)] if path == "/index.html" and c else []

    def still_in(self):
        return self.pid in self.server.phones.phones and self.server.phones.srv is self.server

    def page_token(self):
        return self.server.phones.csrf(self.pid) if getattr(self, "pid", None) else ""


# ------------------------------------------------------------------ the PC's side of it. None of this is open to a phone.
@server.route("GET", "/api/phone")
def _(h):
    return server.APP.phones.state()


@server.route("POST", "/api/phone/(on|off|code|cancel)")
def _(h, what):
    ph = server.APP.phones
    if what == "on":
        ph.turn_on(h.json().get("address"))
    elif what == "off":
        ph.turn_off()
    elif what == "code":
        ph.new_code()
    else:
        ph.code = None
    return ph.state()


@server.route("POST", r"/api/phone/remove/(\w+)")
def _(h, pid):
    server.APP.phones.remove(pid)
    return server.APP.phones.state()


@server.route("POST", "/api/phone/forget-me")
def _(h):
    """The one phone route a phone has: it can take itself off the list."""
    if h.phone:
        h.server.phones.remove(h.pid)
    return {}
