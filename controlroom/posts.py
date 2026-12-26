"""Drafts and posting.

The rule this file exists for: nothing is published unless the person presses confirm on the exact
preview. The preview carries a fingerprint of the video's bytes, every word and every setting. The
publish call must bring that fingerprint back, and it is worked out again from disk right before
sending. Claude's tools can write a draft through `save`; they have no route to `publish`.
"""
import hashlib
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone

from . import instagram, media, youtube
from .net import ApiError

_busy = set()
_lock = threading.RLock()
YT_FIELDS = {"title", "description", "tags", "category", "privacy", "publish_at", "made_for_kids", "ai_label"}
CATEGORIES = {"28", "2", "19", "20", "27", "24", "22", "26", "17", "10", "1"}
IG_FIELDS = {"caption", "share_to_feed", "cover_s", "ai_label", "public_url"}
CLAUDE_FIELDS = {"youtube": {"title", "description", "tags"}, "instagram": {"caption"}}


def _clean(body, accounts):
    out = {"targets": [], "youtube": {}, "instagram": {}}
    for a in body.get("targets") or []:
        if a in accounts and a not in out["targets"]:
            out["targets"].append(a)
    for plat, allowed in (("youtube", YT_FIELDS), ("instagram", IG_FIELDS)):
        for k, v in (body.get(plat) or {}).items():
            if k in allowed and isinstance(v, (str, int, float, bool, type(None))):
                out[plat][k] = v[:10000] if isinstance(v, str) else v
    return out


def save(db, post_id, body, media_id=None, author="you"):
    accounts = {a["id"]: a for a in db.all("SELECT * FROM accounts")}
    old = db.one("SELECT * FROM posts WHERE id=?", post_id) if post_id else None
    if old and old["state"] != "draft":
        raise ApiError("bad", "That post was already sent, so it can't be changed here.")
    body = _clean(body, accounts)
    if author == "claude":                    # Claude writes words; visibility and declarations stay yours
        base = old["body"] if old else {"targets": [], "youtube": {}, "instagram": {}}
        merged = {"targets": body["targets"] or base["targets"], "youtube": dict(base["youtube"]),
                  "instagram": dict(base["instagram"])}
        for plat, ok in CLAUDE_FIELDS.items():
            merged[plat].update({k: v for k, v in body[plat].items() if k in ok})
        body, media_id = merged, (old["media_id"] if old else None)
    if media_id and not db.one("SELECT id FROM media WHERE id=?", media_id):
        media_id = None
    now = time.time()
    row = {"id": old["id"] if old else uuid.uuid4().hex[:12], "author": old["author"] if old else author,
           "media_id": media_id, "body": body, "state": "draft", "results": {},
           "created_at": old["created_at"] if old else now, "updated_at": now}
    db.upsert("posts", row)
    return row["id"]


def delete(db, post_id):
    p = db.one("SELECT * FROM posts WHERE id=?", post_id)
    if p and p["state"] == "publishing":
        raise ApiError("bad", "This one is being sent right now.")
    db.run("DELETE FROM posts WHERE id=?", post_id)
    if p and p["media_id"] and not db.one("SELECT id FROM posts WHERE media_id=?", p["media_id"]):
        m = db.one("SELECT * FROM media WHERE id=?", p["media_id"])
        db.run("DELETE FROM media WHERE id=?", p["media_id"])
        try:
            os.unlink(m["path"])
        except (OSError, TypeError):
            pass


def check(db, p):
    """Problems stop the post. Warnings don't."""
    errs, warns, b = [], [], p["body"]
    m = db.one("SELECT * FROM media WHERE id=?", p["media_id"]) if p["media_id"] else None
    info = (m or {}).get("info") or {}
    if not m:
        errs.append(["video", "Add the video file."])
    elif not os.path.exists(m["path"]):
        errs.append(["video", "The video file is no longer in the app. Add it again."])
    if not b["targets"]:
        errs.append(["targets", "Pick where to post it."])
    for tid in b["targets"]:
        acc = db.one("SELECT * FROM accounts WHERE id=?", tid)
        if not acc["can_post"]:
            errs.append(["targets", "%s is connected for reading only. Reconnect it with posting turned on." % acc["name"]])
        if acc["platform"] == "youtube":
            y = b["youtube"]
            t = (y.get("title") or "").strip()
            if not t:
                errs.append(["title", "Write a YouTube title."])
            if len(t) > 100:
                errs.append(["title", "The YouTube title is %d characters. The limit is 100." % len(t)])
            if re.search(r"[<>]", t + (y.get("description") or "")):
                errs.append(["title", "YouTube doesn't allow < or > in the title or description."])
            if len((y.get("description") or "").encode("utf-8")) > 5000:
                errs.append(["description", "The YouTube description is too long. The limit is 5,000 bytes."])
            if sum(len(x) + (2 if " " in x else 0) + 1 for x in tags(y)) > 501:
                errs.append(["tags", "The tags are too long together. The limit is 500 characters."])
            if y.get("privacy") not in ("public", "unlisted", "private"):
                errs.append(["privacy", "Choose who can see it on YouTube."])
            if y.get("made_for_kids") not in (True, False):
                errs.append(["made_for_kids", "Say whether it's made for kids. YouTube requires your answer."])
            if y.get("publish_at"):
                when = _when(y["publish_at"])
                if not when:
                    errs.append(["publish_at", "That publish time isn't valid."])
                elif when < time.time() + 900:
                    errs.append(["publish_at", "Pick a publish time at least 15 minutes from now."])
                elif y.get("privacy") != "public":
                    errs.append(["publish_at", "A scheduled video goes public at that time, so choose Public."])
            if info.get("duration_s") and info["duration_s"] > SHORT_MAX and info.get("height", 0) > info.get("width", 0):
                warns.append("It's longer than 3 minutes, so YouTube won't treat it as a Short.")
        else:
            i = b["instagram"]
            c = i.get("caption") or ""
            if len(c) > 2200:
                errs.append(["caption", "The Instagram caption is %d characters. The limit is 2,200." % len(c)])
            n = len(re.findall(r"(?<![\w&])#\w+", c))
            if n > 5:
                errs.append(["caption", "The caption has %d hashtags. Instagram allows 5." % n])
            if len(re.findall(r"(?<![\w.])@[\w.]+", c)) > 20:
                errs.append(["caption", "Instagram allows 20 @mentions."])
            if i.get("public_url") and not str(i["public_url"]).startswith("https://"):
                errs.append(["public_url", "The public link has to start with https://."])
            if acc["login"] == "instagram" and not i.get("public_url"):
                errs.append(["public_url", "This type of Instagram sign-in can only fetch a video from a public link. "
                                           "Add a link to the same file."])
            if i.get("cover_s") is not None and info.get("duration_s") and not 0 <= float(i["cover_s"]) <= info["duration_s"]:
                errs.append(["cover_s", "The cover moment is outside the video."])
            if m:
                d, fps = info.get("duration_s") or 0, info.get("fps")
                if not 3 <= d <= 900:
                    errs.append(["video", "Reels have to be between 3 seconds and 15 minutes. This is %d seconds." % d])
                if m["size"] > 300 * 1000 * 1000:
                    errs.append(["video", "Reels can be up to 300 MB. This is %d MB." % (m["size"] / 1e6)])
                if (info.get("vcodec") or "") not in ("avc1", "avc3", "hvc1", "hev1"):
                    errs.append(["video", "Instagram needs H.264 or HEVC video. Export the file as H.264."])
                if info.get("acodec") and info["acodec"] != "mp4a":
                    errs.append(["video", "Instagram needs AAC sound. Export the file with AAC."])
                if info.get("index_first") is False:
                    errs.append(["video", "The file's index is at the end, and Instagram needs it at the start. "
                                          "Export with fast start (web optimized) turned on."])
                if fps and not 22.9 <= fps <= 60.5:
                    errs.append(["video", "Instagram takes 23 to 60 frames per second. This is %g." % fps])
                if (info.get("width") or 0) > 1920:
                    errs.append(["video", "Instagram takes videos up to 1920 pixels wide. This is %d." % info["width"]])
    if info.get("width") and info.get("height") and abs(info["width"] / info["height"] - 9 / 16) > 0.02:
        warns.append("It's %d by %d. Shorts and Reels fill the screen at 1080 by 1920." % (info["width"], info["height"]))
    if m:
        for o in db.all("SELECT p.* FROM posts p JOIN media m ON m.id=p.media_id WHERE m.sha256=? AND p.id<>?", m["sha256"], p["id"]):
            for tid, r in o["results"].items():
                if tid in b["targets"] and r.get("state") in ("done", "check"):
                    errs.append(["targets", "This exact video was already sent to %s from this app." % r.get("name", "that account")])
    return errs, warns


SHORT_MAX = youtube.SHORT_MAX


def tags(y):
    return [t.strip() for t in (y.get("tags") or "").split(",") if t.strip()]


def _when(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d.timestamp() if d.tzinfo else None
    except ValueError:
        return None


def _utc(s):
    return datetime.fromtimestamp(_when(s), timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def yt_body(y):
    status = {"privacyStatus": "private" if y.get("publish_at") else y["privacy"],
              "selfDeclaredMadeForKids": y["made_for_kids"], "containsSyntheticMedia": bool(y.get("ai_label"))}
    if y.get("publish_at"):
        status["publishAt"] = _utc(y["publish_at"])
    sn = {"title": y["title"].strip(), "description": y.get("description") or "", "categoryId": y["category"] if y.get("category") in CATEGORIES else "28"}
    if tags(y):
        sn["tags"] = tags(y)
    return {"snippet": sn, "status": status}


def fingerprint(db, p, target):
    """Changes if one byte of the video, one character or one setting changes."""
    m = db.one("SELECT * FROM media WHERE id=?", p["media_id"])
    acc = db.one("SELECT id,platform,handle FROM accounts WHERE id=?", target)
    core = {"post": p["id"], "target": acc, "video": media.file_sha(m["path"]), "what": p["body"][acc["platform"]]}
    return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def preview(db, post_id):
    p = db.one("SELECT * FROM posts WHERE id=?", post_id)
    if not p:
        raise ApiError("gone", "That draft no longer exists.")
    errs, warns = check(db, p)
    out = {"id": p["id"], "errors": errs, "warnings": warns, "targets": []}
    if not errs:
        for tid in p["body"]["targets"]:
            out["targets"].append({"id": tid, "fingerprint": fingerprint(db, p, tid)})
    return out


def publish(db, post_id, target, mark, background=True):
    """The only path to going public. `mark` must be the fingerprint of the preview the person confirmed."""
    p = db.one("SELECT * FROM posts WHERE id=?", post_id)
    if not p:
        raise ApiError("gone", "That draft no longer exists.")
    if target not in p["body"]["targets"]:
        raise ApiError("bad", "That account isn't on this post.")
    if (p["results"].get(target) or {}).get("state") in ("sending", "done", "check"):
        raise ApiError("bad", "This was already sent there.")
    errs, _ = check(db, p)
    if errs:
        raise ApiError("bad", errs[0][1])
    if not mark or mark != fingerprint(db, p, target):
        raise ApiError("bad", "Something changed after you saw the preview, so nothing was posted. Check it again.")
    key = (db.workspace, post_id, target)
    with _lock:
        if key in _busy:
            raise ApiError("bad", "This is already being sent.")
        _busy.add(key)
    acc = db.one("SELECT * FROM accounts WHERE id=?", target)
    _result(db, post_id, target, state="sending", name=acc["name"], progress=0, at=time.time())
    job = threading.Thread(target=_send, args=(db, p, acc, key), daemon=True)
    if background:
        job.start()
    else:
        job.run()


def _result(db, post_id, target, **kw):
    with db.tx():
        p = db.one("SELECT * FROM posts WHERE id=?", post_id)
        r = p["results"]
        r[target] = {**(r.get(target) or {}), **kw}
        states = {x.get("state") for x in r.values()}
        state = ("publishing" if "sending" in states else "draft" if states == {"failed"} else "sent")
        db.upsert("posts", {"id": post_id, "results": r, "state": state, "updated_at": time.time()})


def _send(db, p, acc, key):
    pid, last = p["id"], [0.0]

    def progress(f):
        if f - last[0] >= 0.02 or f >= 1:
            last[0] = f
            _result(db, pid, acc["id"], progress=round(f, 3))

    try:
        m = db.one("SELECT * FROM media WHERE id=?", p["media_id"])
        if db.workspace == "sample":
            for i in range(1, 11):
                time.sleep(0.15)
                progress(i / 10)
            _result(db, pid, acc["id"], state="done", sample=True, progress=1,
                    message="Practice run finished. Nothing was posted, because this is sample data.")
            return
        if acc["platform"] == "youtube":
            r = youtube.upload(acc["id"], m["path"], yt_body(p["body"]["youtube"]), progress)
            want = "private" if p["body"]["youtube"].get("publish_at") else p["body"]["youtube"]["privacy"]
            msg = None
            if r["privacy"] and r["privacy"] != want:
                msg = "YouTube set it to %s instead of %s. Check it in YouTube Studio." % (r["privacy"], want)
            _result(db, pid, acc["id"], state="done", progress=1, url=r["url"], privacy=r["privacy"], message=msg)
        else:
            r = instagram.publish_reel(acc, m["path"], p["body"]["instagram"], progress)
            _result(db, pid, acc["id"], state="done", progress=1, url=r["url"], privacy="public")
    except youtube.Unconfirmed:
        _result(db, pid, acc["id"], state="check", message="The connection dropped at the last step, so it may or may not "
                "be up. Look at the channel before you try again.")
    except ApiError as e:
        _result(db, pid, acc["id"], state="failed", kind=e.kind, message=explain(e, acc))
    except Exception:                                     # never leave a post stuck on "sending"
        _result(db, pid, acc["id"], state="check", message="The app hit an unexpected problem while sending. Look at the "
                "channel before you try again.")
        raise
    finally:
        with _lock:
            _busy.discard(key)


def explain(e, acc):
    yt = acc["platform"] == "youtube"
    if e.kind == "expired":
        return "Your %s sign-in has ended, so nothing was posted. Reconnect it in Connections." % ("YouTube" if yt else "Instagram")
    if e.kind == "quota":
        return ("YouTube's daily upload limit for your app is used up. It resets at midnight Pacific time. Nothing was posted."
                if yt else e.message)
    if e.kind == "scope":
        return "This sign-in isn't allowed to post, so nothing was posted. Reconnect it with posting turned on."
    return e.message


def recover(db):
    """If the app closed mid-send, say so honestly instead of retrying."""
    for p in db.all("SELECT * FROM posts WHERE state='publishing'"):
        for tid, r in p["results"].items():
            if r.get("state") == "sending":
                _result(db, p["id"], tid, state="check", message="The app closed while this was being sent. Look at the "
                        "channel before you try again.")
