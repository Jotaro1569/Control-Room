"""YouTube: read your own channel's numbers, and upload a video you confirmed."""
import csv
import io
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone

from . import google_auth, net, secretstore
from .net import ApiError

DATA = "https://www.googleapis.com/youtube/v3/"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
REPORTING = "https://youtubereporting.googleapis.com/v1/"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
SHORT_MAX = 180
DEEP = 25                       # newest videos that get retention, traffic and daily numbers
CHUNK = 8 * 1024 * 1024         # must be a multiple of 256 KB


def iso_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None


def seconds(iso):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso or "")
    if not m:
        return None
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def num(x):
    return int(x) if x is not None else None


def get(path, token, **params):
    return net.call("GET", DATA + path, params, token=token)


def report(token, channel, start, end, metrics, dimensions=None, filters=None, sort=None, limit=None):
    r = net.call("GET", ANALYTICS, {"ids": "channel==" + channel, "startDate": start, "endDate": end,
                                    "metrics": metrics, "dimensions": dimensions, "filters": filters,
                                    "sort": sort, "maxResults": limit}, token=token)
    heads = [h["name"] for h in r.get("columnHeaders", [])]
    return [dict(zip(heads, row)) for row in r.get("rows") or []]


def my_channels(token):
    return get("channels", token, part="snippet,statistics,contentDetails", mine="true").get("items", [])


def account_row(c, scopes):
    sn, st = c["snippet"], c.get("statistics", {})
    return {"id": "yt:" + c["id"], "platform": "youtube", "ext_id": c["id"], "name": sn.get("title") or "YouTube channel",
            "handle": sn.get("customUrl") or "", "avatar": (sn.get("thumbnails", {}).get("medium") or {}).get("url"),
            "url": "https://www.youtube.com/channel/" + c["id"],
            "followers": None if st.get("hiddenSubscriberCount") else num(st.get("subscriberCount")),
            "total_views": num(st.get("viewCount")), "media_count": num(st.get("videoCount")), "login": "google",
            "can_post": int(google_auth.UPLOAD in scopes)}


def connect(db, state, code):
    t = google_auth.finish(state, code)
    chans = my_channels(t["access_token"])
    if not chans:
        raise ApiError("bad", "That Google account has no YouTube channel. Sign in again and pick the account or "
                              "channel your videos are on.")
    row = account_row(chans[0], t["scopes"])
    secretstore.save(row["id"], t)
    db.upsert("accounts", {**row, "added_at": time.time(), "sync_state": "new", "sync_error": None})
    return row["id"]


def disconnect(db, account_id):
    warning = None
    try:
        google_auth.revoke(account_id)
    except (ApiError, OSError):
        warning = "Google didn't confirm the sign-out. Remove the app at myaccount.google.com/permissions too."
    secretstore.delete(account_id)
    db.forget_account(account_id)
    return warning


# ------------------------------------------------------------------ sync
def sync(db, acc, progress=lambda s: None):
    token = google_auth.access_token(acc["id"])
    t = secretstore.load(acc["id"]) or {}
    cid = acc["ext_id"]
    progress("Reading the channel")
    chans = [c for c in my_channels(token) if c["id"] == cid]
    if not chans:
        raise ApiError("expired", "This sign-in no longer covers the channel. Sign in again and pick it.")
    row = account_row(chans[0], t.get("scopes", []))
    uploads = chans[0]["contentDetails"]["relatedPlaylists"]["uploads"]

    ids, page = [], None
    while len(ids) < 200:
        try:
            r = get("playlistItems", token, part="contentDetails", playlistId=uploads, maxResults=50, pageToken=page)
        except ApiError as e:
            if e.kind == "gone":            # a channel with no uploads has no list yet
                break
            raise
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        page = r.get("nextPageToken")
        if not page:
            break
    vids = []
    for i in range(0, len(ids), 50):
        progress("Reading %d videos" % len(ids))
        vids += get("videos", token, part="snippet,contentDetails,statistics,status",
                    id=",".join(ids[i:i + 50])).get("items", [])

    now, today = time.time(), date.today()
    end, items = today.isoformat(), {}
    for v in vids:
        sn, st = v["snippet"], v.get("statistics", {})
        dur = seconds(v.get("contentDetails", {}).get("duration"))
        th = sn.get("thumbnails", {})
        items[v["id"]] = {
            "id": "yt:" + v["id"], "account_id": acc["id"], "platform": "youtube", "ext_id": v["id"],
            "title": sn.get("title", ""), "caption": sn.get("description", ""),
            "url": "https://www.youtube.com/watch?v=" + v["id"],
            "thumb": (th.get("medium") or th.get("high") or th.get("default") or {}).get("url"),
            "published_at": iso_ts(sn.get("publishedAt")), "duration_s": dur,
            "format": "short" if dur and dur <= SHORT_MAX else "video",
            "privacy": v.get("status", {}).get("privacyStatus"), "views": num(st.get("viewCount")),
            "likes": num(st.get("likeCount")), "comments": num(st.get("commentCount")), "stats": {},
            "retention": None, "traffic": None, "daily": None, "notes": {"category": sn.get("categoryId")},
            "fetched_at": now}

    extra, days = {"notes": {}}, []
    try:
        progress("Reading watch time")
        _analytics(token, cid, items, end, today, progress, extra, days)
    except ApiError as e:
        if e.kind in ("expired", "network"):
            raise
        extra["notes"]["analytics"] = {"kind": e.kind, "message": e.message}
        old = {r["id"]: r for r in db.all("SELECT * FROM items WHERE account_id=?", acc["id"])}
        for it in items.values():            # keep what we already had instead of blanking it
            o = old.get(it["id"])
            if o:
                for k in ("stats", "retention", "traffic", "daily"):
                    it[k] = it[k] or o[k]
    job = (acc.get("extra") or {}).get("reach_job")
    if job:
        extra["reach_job"] = job
        try:
            progress("Reading thumbnail numbers")
            extra["reach_state"] = _reach(token, job, items)
        except ApiError as e:
            extra["notes"]["reach"] = {"kind": e.kind, "message": e.message}

    with db.tx():
        gone = [r["id"] for r in db.all("SELECT id FROM items WHERE account_id=?", acc["id"])
                if r["id"][3:] not in items]
        for g in gone:
            db.run("DELETE FROM items WHERE id=?", g)
        for it in items.values():
            db.upsert("items", it)
            db.run("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?)", it["id"], now, it["views"], it["likes"],
                   it["comments"])
        if days:
            db.run("DELETE FROM days WHERE account_id=?", acc["id"])
            for d in days:
                db.upsert("days", {"account_id": acc["id"], "day": d.pop("day"), "metrics": d}, ("account_id", "day"))
        sn = chans[0].get("snippet") or {}
        extra["page"] = {"name": sn.get("title"), "username": sn.get("customUrl"), "bio": sn.get("description") or "",
                         "picture": bool(sn.get("thumbnails"))}
        db.upsert("accounts", {**row, "extra": extra, "synced_at": now})
        db.prune()


CORE = ("views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
        "subscribersGained,subscribersLost,likes,shares,comments")


def _from(it):
    """YouTube counts days in Pacific time, so start a day early or the first hours go missing."""
    return (datetime.fromtimestamp(it["published_at"], timezone.utc).date() - timedelta(days=1)).isoformat()


def _analytics(token, cid, items, end, today, progress, extra, days):
    start = (today - timedelta(days=89)).isoformat()
    days += report(token, cid, start, end, "views,engagedViews,estimatedMinutesWatched,subscribersGained,subscribersLost",
                   "day", sort="day")
    if not items:
        return
    ids = list(items)
    first = min(_from(i) for i in items.values())
    for i in range(0, len(ids), 50):
        for r in report(token, cid, first, end, CORE, "video", "video==" + ",".join(ids[i:i + 50]), "-views", 200):
            it = items.get(r.pop("video"))
            if it:
                it["stats"] = {
                    "avg_s": r.get("averageViewDuration"),
                    "avg_pct": (r["averageViewPercentage"] / 100.0) if r.get("averageViewPercentage") is not None else None,
                    "analytics_views": r.get("views"), "engaged_views": r.get("engagedViews"),
                    "watch_min": r.get("estimatedMinutesWatched"), "follows": r.get("subscribersGained"),
                    "unfollows": r.get("subscribersLost"), "shares": r.get("shares")}
    try:                                     # YouTube's own word on which uploads are Shorts
        for r in report(token, cid, first, end, "views", "video,creatorContentType", None, "-views", 200):
            it = items.get(r["video"])
            kind = str(r["creatorContentType"]).lower().replace("_", "")
            if it and kind in ("shorts", "videoondemand", "livestream"):
                it["format"] = "short" if kind == "shorts" else "video"
    except ApiError as e:
        if e.kind in ("quota", "expired"):
            raise
    newest = sorted(items.values(), key=lambda x: -(x["published_at"] or 0))[:DEEP]
    for n, it in enumerate(newest, 1):
        progress("Reading retention %d of %d" % (n, len(newest)))
        pub = _from(it)
        flt = "video==" + it["ext_id"]
        try:
            rows = report(token, cid, pub, end, "audienceWatchRatio,relativeRetentionPerformance",
                          "elapsedVideoTimeRatio", flt)
            rows.sort(key=lambda r: r["elapsedVideoTimeRatio"])
            it["retention"] = [[r["elapsedVideoTimeRatio"], r["audienceWatchRatio"],
                                r.get("relativeRetentionPerformance")] for r in rows] or None
            it["traffic"] = {r["insightTrafficSourceType"]: r["views"] for r in
                             report(token, cid, pub, end, "views", "insightTrafficSourceType", flt)} or None
            it["daily"] = [[r["day"], r["views"]] for r in
                           report(token, cid, pub, end, "views", "day", flt, "day")] or None
        except ApiError as e:
            if e.kind in ("quota", "expired", "network"):
                raise
            it["notes"]["analytics"] = e.message
    d28 = (today - timedelta(days=27)).isoformat()
    extra["traffic"] = {r["insightTrafficSourceType"]: r["views"] for r in
                        report(token, cid, d28, end, "views", "insightTrafficSourceType")}
    extra["countries"] = [[r["country"], r["views"]] for r in
                          report(token, cid, d28, end, "views", "country", None, "-views", 10)]


# ------------------------------------------------------------------ thumbnail reach (Reporting API)
def create_reach_job(db, acc):
    token = google_auth.access_token(acc["id"])
    jobs = net.call("GET", REPORTING + "jobs", token=token).get("jobs", [])
    job = next((j for j in jobs if j.get("reportTypeId") == "channel_reach_basic_a1"), None)
    if not job:
        job = net.call("POST", REPORTING + "jobs", token=token,
                       data={"reportTypeId": "channel_reach_basic_a1", "name": "Control Room thumbnails"})
    extra = dict(acc.get("extra") or {}, reach_job=job["id"], reach_state="waiting")
    db.upsert("accounts", {"id": acc["id"], "extra": extra})


def _reach(token, job, items):
    reps = net.call("GET", REPORTING + "jobs/%s/reports" % job, token=token).get("reports", [])
    latest = {}
    for r in reps:                           # YouTube re-issues a day's file; the newest one wins
        k = r.get("startTime")
        if k not in latest or r.get("createTime", "") > latest[k].get("createTime", ""):
            latest[k] = r
    agg = {}
    for r in sorted(latest.values(), key=lambda r: r.get("startTime", ""))[-60:]:
        st, _, blob = net.raw("GET", r["downloadUrl"], {"Authorization": "Bearer " + token})
        if st != 200:
            continue
        for row in csv.DictReader(io.StringIO(blob.decode("utf-8", "replace"))):
            imp = float(row.get("video_thumbnail_impressions") or 0)
            ctr = float(row.get("video_thumbnail_impressions_ctr") or 0)
            a = agg.setdefault(row.get("video_id"), [0.0, 0.0])
            a[0] += imp
            a[1] += imp * ctr
    for vid, (imp, clicks) in agg.items():
        if vid in items and imp:
            items[vid]["stats"].update(impressions=int(imp), ctr=clicks / imp)
    return "ready" if agg else "waiting"


# ------------------------------------------------------------------ upload (called only by posts.publish)
def upload(account_id, path, body, progress=lambda f: None):
    """Resumable upload. Returns {id, privacy, url}. Raises Unconfirmed when the end state is unknown."""
    token = google_auth.access_token(account_id)
    size = os.path.getsize(path)
    status, hdrs, blob = net.raw(
        "POST", UPLOAD + "?uploadType=resumable&part=snippet,status",
        {"Authorization": "Bearer " + token, "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/*"},
        json.dumps(body, ensure_ascii=False).encode("utf-8"))
    loc = {k.lower(): v for k, v in hdrs.items()}.get("location")
    if status != 200 or not loc:
        raise net.classify(status, _json(blob), "www.googleapis.com")
    sent, fails = 0, 0
    with open(path, "rb") as f:
        while True:
            f.seek(sent)
            chunk = f.read(CHUNK)
            last = sent + len(chunk) >= size
            hd = {"Authorization": "Bearer " + token, "Content-Length": str(len(chunk)),
                  "Content-Range": "bytes %d-%d/%d" % (sent, sent + len(chunk) - 1, size)}
            try:
                status, hdrs, blob = net.raw("PUT", loc, hd, chunk, timeout=300)
            except ApiError:
                status, hdrs, blob = 0, {}, b""
            if status in (200, 201):
                break
            if status == 308:
                sent, fails = _received(hdrs), 0
                progress(sent / size)
                continue
            if status and status < 500:
                raise net.classify(status, _json(blob), "www.googleapis.com")
            fails += 1                       # ask YouTube how much arrived; this never uploads twice
            if fails > 5:
                raise Unconfirmed() if last else ApiError("network", "The upload kept dropping out. Nothing was posted.")
            time.sleep(0 if net.TRANSPORT else 2 ** fails)
            try:
                status, hdrs, blob = net.raw("PUT", loc, {"Authorization": "Bearer " + token, "Content-Length": "0",
                                                          "Content-Range": "bytes */%d" % size}, b"")
            except ApiError:
                continue
            if status in (200, 201):
                break
            if status == 308:
                sent = _received(hdrs)
            elif status and status < 500:
                raise net.classify(status, _json(blob), "www.googleapis.com")
    progress(1.0)
    v = _json(blob)
    if not v.get("id"):
        raise Unconfirmed()
    return {"id": v["id"], "privacy": v.get("status", {}).get("privacyStatus"),
            "publish_at": v.get("status", {}).get("publishAt"), "url": "https://www.youtube.com/watch?v=" + v["id"]}


class Unconfirmed(Exception):
    """The platform may or may not have published. Never retried automatically."""


def _received(hdrs):
    rng = {k.lower(): v for k, v in hdrs.items()}.get("range")
    return int(rng.rsplit("-", 1)[1]) + 1 if rng else 0


def _json(blob):
    try:
        return json.loads(blob.decode("utf-8"))
    except (ValueError, AttributeError):
        return {}
