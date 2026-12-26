"""Instagram: read your own account's numbers, and post a Reel you confirmed. Official Meta API only."""
import json
import os
import time
from datetime import datetime, timezone

from . import net, secretstore
from .net import ApiError
from .youtube import Unconfirmed

VERSION = "v25.0"
HOSTS = {"instagram": "https://graph.instagram.com", "unified": "https://graph.facebook.com"}
FIELDS = ("id,caption,media_type,media_product_type,permalink,thumbnail_url,media_url,timestamp,"
          "like_count,comments_count")
REEL = ["views", "reach", "likes", "comments", "saved", "shares", "total_interactions", "reposts",
        "ig_reels_avg_watch_time", "ig_reels_video_view_total_time", "reels_skip_rate"]
FEED = ["views", "reach", "likes", "comments", "saved", "shares", "total_interactions", "follows",
        "profile_visits", "reposts"]
RENAME = {"saved": "saves", "ig_reels_avg_watch_time": "avg_ms", "ig_reels_video_view_total_time": "total_ms",
          "reels_skip_rate": "skip_rate"}


def ts(s):
    if not s:
        return None
    return datetime.strptime(s.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z").timestamp()


class Graph:
    def __init__(self, login, token):
        self.base, self.token = HOSTS[login] + "/" + VERSION + "/", token

    def get(self, path, **params):
        return net.call("GET", self.base + path, params, token=self.token)

    def post(self, path, **form):
        return net.call("POST", self.base + path, form=form, token=self.token, timeout=120)


def detect(token):
    """Meta has two kinds of token. Try both and list the accounts each one opens."""
    errs = []
    try:
        me = Graph("instagram", token).get("me", fields="user_id,username,account_type,followers_count,media_count")
        return "instagram", [{"id": str(me.get("user_id") or me["id"]), "username": me.get("username")}]
    except ApiError as e:
        if e.kind == "network":
            raise
        errs.append(e)
    try:
        r = Graph("unified", token).get("me/assigned_instagram_accounts", fields="id,username", limit=100)
        accts = [{"id": str(a["id"]), "username": a.get("username")} for a in r.get("data", [])]
    except ApiError as e:
        if e.kind == "network":
            raise
        raise ApiError("bad", "Meta didn't accept that token. Copy the whole token again, or generate a new one. "
                              "Meta said: " + e.message)
    if not accts:
        raise ApiError("bad", "The token works, but no Instagram account was shared with it. Generate it again and "
                              "tick your Instagram account.")
    return "unified", accts


def connect(db, token):
    token = token.strip()
    if len(token) < 20 or any(c.isspace() for c in token):
        raise ApiError("bad", "That doesn't look like a whole token. Copy it again from Meta's page.")
    login, accts = detect(token)
    out = []
    for a in accts:
        aid = "ig:" + a["id"]
        secretstore.save(aid, {"access_token": token, "login": login, "saved_at": time.time(),
                               "expires_at": time.time() + 60 * 86400 if login == "instagram" else None})
        db.upsert("accounts", {"id": aid, "platform": "instagram", "ext_id": a["id"], "login": login,
                               "name": a["username"] or "Instagram", "handle": "@" + (a["username"] or ""),
                               "url": "https://www.instagram.com/%s/" % (a["username"] or ""), "can_post": 1,
                               "added_at": time.time(), "sync_state": "new", "sync_error": None})
        out.append(aid)
    return out


def disconnect(db, account_id):
    secretstore.delete(account_id)
    db.forget_account(account_id)
    return ("The token is deleted from this PC. To cut it off at Meta too, remove the app in Instagram: Settings, "
            "Website permissions, Apps and websites.")


def _graph(acc):
    t = secretstore.load(acc["id"])
    if not t:
        raise ApiError("expired", "No saved token for this account.")
    if t["login"] == "instagram" and time.time() - t["saved_at"] > 7 * 86400:
        try:                                 # 60-day tokens renew while they are still alive
            r = net.call("GET", HOSTS["instagram"] + "/refresh_access_token", {"grant_type": "ig_refresh_token"},
                         token=t["access_token"])
            t.update(access_token=r["access_token"], saved_at=time.time(),
                     expires_at=time.time() + int(r.get("expires_in", 5184000)))
            secretstore.save(acc["id"], t)
        except ApiError as e:
            if e.kind == "expired":
                raise
    return Graph(t["login"], t["access_token"]), t


def _value(row):
    if "total_value" in row:
        return (row["total_value"] or {}).get("value")
    vals = row.get("values") or []
    return vals[-1].get("value") if vals else None


def normalize(rows):
    out = {}
    for r in rows:
        v = _value(r)
        if isinstance(v, (int, float)):
            out[RENAME.get(r["name"], r["name"])] = v
    if "skip_rate" in out:
        out["skip_rate"] = out["skip_rate"] / 100.0 if out["skip_rate"] > 1 else out["skip_rate"]
    if "avg_ms" in out:
        out["avg_s"] = out.pop("avg_ms") / 1000.0
    if "total_ms" in out:
        out["watch_min"] = out.pop("total_ms") / 60000.0
    return out


def _insights(g, m, skip):
    kind = "REELS" if m.get("media_product_type") == "REELS" else "FEED"
    names = [n for n in (REEL if kind == "REELS" else FEED) if n not in skip[kind]]
    try:
        return normalize(g.get(m["id"] + "/insights", metric=",".join(names)).get("data", []))
    except ApiError as e:
        if e.kind in ("expired", "quota", "network"):
            raise
    rows = []
    for n in names:                          # one name isn't offered for this post: find out which
        try:
            rows += g.get(m["id"] + "/insights", metric=n).get("data", [])
        except ApiError as e:
            if e.kind in ("expired", "quota", "network"):
                raise
            skip[kind].add(n)
    return normalize(rows)


def _duration(url):
    """Meta's API doesn't give a Reel's length, so read it from the first bytes of the file."""
    from . import media
    try:
        st, _, blob = net.raw("GET", url, {"Range": "bytes=0-1048575"}, images=True, timeout=30)
        return media.probe_bytes(blob).get("duration_s") if st in (200, 206) else None
    except (ApiError, ValueError):
        return None


def sync(db, acc, progress=lambda s: None):
    g, tok = _graph(acc)
    uid = acc["ext_id"]
    progress("Reading the account")
    me = g.get(uid, fields="username,name,followers_count,media_count,profile_picture_url")
    page = {"name": me.get("name"), "username": me.get("username"), "picture": bool(me.get("profile_picture_url"))}
    try:                                     # asked for on its own, so an account without these still refreshes
        more = g.get(uid, fields="biography,website")
        page.update(bio=more.get("biography") or "", link=more.get("website") or "")
    except ApiError as e:
        if e.kind in ("expired", "quota", "network"):
            raise
    raw, after = [], None
    while len(raw) < 100:
        r = g.get(uid + "/media", fields=FIELDS, limit=50, after=after)
        raw += r.get("data", [])
        after = ((r.get("paging") or {}).get("cursors") or {}).get("after")
        if not after or not (r.get("paging") or {}).get("next"):
            break
    old = {r["id"]: r for r in db.all("SELECT * FROM items WHERE account_id=?", acc["id"])}
    now, items, skip, notes = time.time(), [], {"REELS": set(), "FEED": set()}, {}
    for n, m in enumerate(raw, 1):
        progress("Reading post %d of %d" % (n, len(raw)))
        iid = "ig:" + m["id"]
        prev = old.get(iid) or {}
        cap = m.get("caption") or ""
        first = next((ln.strip() for ln in cap.splitlines() if ln.strip()), "Untitled post")
        kind = {"REELS": "reel"}.get(m.get("media_product_type")) or \
               {"CAROUSEL_ALBUM": "carousel", "VIDEO": "reel"}.get(m.get("media_type"), "image")
        st = _insights(g, m, skip) if n <= 60 else (prev.get("stats") or {})
        dur = prev.get("duration_s") or (_duration(m["media_url"]) if kind == "reel" and m.get("media_url") else None)
        if dur and st.get("avg_s"):
            st["avg_pct"] = st["avg_s"] / dur
        sample = prev.get("comment_sample")
        if m.get("comments_count"):
            try:
                sample = [{"text": (c.get("text") or "")[:300], "at": c.get("timestamp")} for c in
                          g.get(m["id"] + "/comments", fields="text,timestamp", limit=25).get("data", [])]
            except ApiError as e:
                if e.kind in ("expired", "quota", "network"):
                    raise
                notes["comments"] = {"kind": e.kind, "message": e.message}
        items.append({"id": iid, "account_id": acc["id"], "platform": "instagram", "ext_id": m["id"], "title": first[:160],
                      "caption": cap, "url": m.get("permalink"), "published_at": ts(m.get("timestamp")),
                      "thumb": m.get("thumbnail_url") or (m.get("media_url") if kind != "reel" else None),
                      "duration_s": dur, "format": kind, "privacy": "public", "views": st.get("views"),
                      "likes": st.get("likes", m.get("like_count")),
                      "comments": m.get("comments_count", st.get("comments")), "stats": st, "retention": None,
                      "traffic": None, "daily": None, "comment_sample": sample, "notes": {}, "fetched_at": now})
    if skip["REELS"]:
        notes["missing"] = {"kind": "bad", "message": ", ".join(sorted(skip["REELS"]))}
    days = {}
    try:
        until = int(now)
        r = g.get(uid + "/insights", metric="reach", period="day", metric_type="time_series",
                  since=until - 30 * 86400, until=until)
        for v in (r.get("data") or [{}])[0].get("values", []):
            days[v["end_time"][:10]] = {"reach": v.get("value")}
    except ApiError as e:
        if e.kind in ("expired", "quota", "network"):
            raise
        notes["reach"] = {"kind": e.kind, "message": e.message}
    with db.tx():
        keep = {i["id"] for i in items}
        for g_id in old:
            if g_id not in keep and len(raw) < 100:
                db.run("DELETE FROM items WHERE id=?", g_id)
        for it in items:
            db.upsert("items", it)
            db.run("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?)", it["id"], now, it["views"], it["likes"], it["comments"])
        for d, m in days.items():
            db.upsert("days", {"account_id": acc["id"], "day": d, "metrics": m}, ("account_id", "day"))
        db.upsert("accounts", {"id": acc["id"], "name": me.get("name") or me.get("username"),
                               "handle": "@" + me.get("username", ""), "avatar": me.get("profile_picture_url"),
                               "followers": me.get("followers_count"), "media_count": me.get("media_count"),
                               "extra": {"notes": notes, "token_expires_at": tok.get("expires_at"), "page": page}, "synced_at": now})
        db.count_followers(acc["id"], me.get("followers_count"))


# ------------------------------------------------------------------ posting (called only by posts.publish)
def publish_reel(acc, path, opts, progress=lambda f: None, wait=20, tries=30):
    """Container, media, processing, then one publish call. Nothing is public until that last call."""
    g, t = _graph(acc)
    uid = acc["ext_id"]
    lim = (g.get(uid + "/content_publishing_limit", fields="quota_usage,config").get("data") or [{}])[0]
    total = (lim.get("config") or {}).get("quota_total") or 50
    if (lim.get("quota_usage") or 0) >= total:
        raise ApiError("quota", "Instagram's posting limit for 24 hours is used up (%s). Nothing was posted." % total)
    form = {"media_type": "REELS", "caption": opts.get("caption") or "",
            "share_to_feed": "true" if opts.get("share_to_feed", True) else "false"}
    if opts.get("ai_label"):
        form["is_ai_generated"] = "true"
    if opts.get("cover_s") is not None:
        form["thumb_offset"] = int(float(opts["cover_s"]) * 1000)
    link = (opts.get("public_url") or "").strip()
    if link:
        form["video_url"] = link
    else:
        form["upload_type"] = "resumable"
    cid = g.post(uid + "/media", **form)["id"]
    progress(0.1)
    if not link:
        with open(path, "rb") as f:
            st, _, blob = net.raw("POST", "https://rupload.facebook.com/ig-api-upload/%s/%s" % (VERSION, cid),
                                  {"Authorization": "OAuth " + t["access_token"], "offset": "0",
                                   "file_size": str(os.path.getsize(path)),
                                   "Content-Type": "application/octet-stream"}, f.read(), timeout=900)
        try:
            res = json.loads(blob.decode("utf-8"))
        except ValueError:
            res = {}
        if st != 200 or not res.get("success"):
            raise ApiError("bad", "Meta refused the direct upload, so nothing was posted. Add a public link to the "
                                  "same video in this draft and try again. Meta said: " +
                           net.redact((res.get("debug_info") or {}).get("message") or res.get("message") or "HTTP %s" % st))
    progress(0.6)
    for i in range(tries):
        s = g.get(cid, fields="status_code,status")
        code = s.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise ApiError("bad", "Instagram couldn't process the video, so nothing was posted. " +
                           net.redact(s.get("status") or ""))
        progress(0.6 + 0.3 * i / tries)
        time.sleep(0 if net.TRANSPORT else wait)
    else:
        raise ApiError("bad", "Instagram is still processing the video, so nothing was posted. Try again in a few minutes.")
    try:
        mid = g.post(uid + "/media_publish", creation_id=cid)["id"]
    except ApiError as e:
        if e.kind == "network" or e.status >= 500:
            raise Unconfirmed()
        raise
    progress(1.0)
    url = None
    try:
        url = g.get(mid, fields="permalink").get("permalink")
    except ApiError:
        pass
    return {"id": mid, "url": url, "privacy": "public"}
