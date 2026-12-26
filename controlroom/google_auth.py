"""Google sign-in for a personal desktop app: system browser, loopback address, PKCE."""
import base64
import hashlib
import json
import secrets
import threading
import time
import urllib.parse

from . import net, secretstore

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
READ = ["https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/yt-analytics.readonly"]
UPLOAD = "https://www.googleapis.com/auth/youtube.upload"

_pending = {}
_lock = threading.RLock()


def save_client(blob):
    """Accepts the JSON file Google gives for a 'Desktop app' client."""
    try:
        d = json.loads(blob)
        d = d.get("installed") or d
        cid, sec = d["client_id"], d.get("client_secret", "")
    except (ValueError, KeyError, AttributeError, TypeError):
        raise net.ApiError("bad", "That isn't Google's client file. It should be the JSON you downloaded after "
                                  "making a Desktop app client.")
    if "installed" not in json.loads(blob):
        raise net.ApiError("bad", "That client isn't a Desktop app. Make a new client and pick Desktop app.")
    if not str(cid).endswith(".apps.googleusercontent.com"):
        raise net.ApiError("bad", "The client ID in that file doesn't look like Google's.")
    secretstore.save("google_client", {"client_id": cid, "client_secret": sec})


def has_client():
    return secretstore._path("google_client").exists()


def start(redirect, posting):
    c = secretstore.load("google_client")
    if not c:
        raise net.ApiError("bad", "Add your Google client file first.")
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(24)
    with _lock:
        for k in [k for k, v in _pending.items() if v["at"] < time.time() - 900]:
            _pending.pop(k)
        _pending[state] = {"verifier": verifier, "redirect": redirect, "at": time.time(), "client": c}
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return AUTH + "?" + urllib.parse.urlencode({
        "client_id": c["client_id"], "redirect_uri": redirect, "response_type": "code",
        "scope": " ".join(READ + ([UPLOAD] if posting else [])), "access_type": "offline",
        "prompt": "consent select_account", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})


def finish(state, code):
    with _lock:
        p = _pending.pop(state or "", None)
    if not p or p["at"] < time.time() - 900:
        raise net.ApiError("bad", "That sign-in link was already used or timed out. Start again from Connections.")
    c = p["client"]
    r = net.call("POST", TOKEN, form={"code": code, "client_id": c["client_id"], "client_secret": c["client_secret"],
                                      "redirect_uri": p["redirect"], "grant_type": "authorization_code",
                                      "code_verifier": p["verifier"]})
    granted = (r.get("scope") or "").split()
    missing = [s for s in READ if s not in granted]
    if granted and missing:
        raise net.ApiError("scope", "Google didn't get every tick it needs. Sign in again and leave the boxes for "
                                    "viewing your YouTube account and its analytics ticked.")
    if not r.get("refresh_token"):
        raise net.ApiError("bad", "Google didn't return a lasting sign-in. Remove this app at "
                                  "myaccount.google.com/permissions, then sign in again.")
    return {"client": c, "refresh_token": r["refresh_token"], "access_token": r["access_token"],
            "expires_at": time.time() + int(r.get("expires_in", 3600)), "scopes": granted}


def access_token(account_id):
    with _lock:
        t = secretstore.load(account_id)
        if not t:
            raise net.ApiError("expired", "No saved sign-in for this channel.")
        if t.get("access_token") and t.get("expires_at", 0) > time.time() + 90:
            return t["access_token"]
        r = net.call("POST", TOKEN, form={"client_id": t["client"]["client_id"],
                                          "client_secret": t["client"]["client_secret"],
                                          "refresh_token": t["refresh_token"], "grant_type": "refresh_token"})
        t["access_token"] = r["access_token"]
        t["expires_at"] = time.time() + int(r.get("expires_in", 3600))
        secretstore.save(account_id, t)
        return t["access_token"]


def revoke(account_id):
    t = secretstore.load(account_id)
    if t:
        net.call("POST", REVOKE, form={"token": t["refresh_token"]})
