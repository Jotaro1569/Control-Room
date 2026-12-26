"""Scripts you write before you film. They stay in this app; nothing here can post."""
import time
import uuid

from . import craft, insights
from .net import ApiError

TEXT = {"title": 160, "idea": 1500, "fact": 1000, "caption": 3000, "search": 400, "notes": 3000}
EMPTY = {"title": "", "idea": "", "fact": "", "caption": "", "search": "", "notes": "", "pace": craft.PACE, "target": 30,
         "hooks": [{"formula": None, "say": "", "card": ""} for _ in range(3)], "pick": 0,
         "beats": [{"say": "", "card": "", "shot": ""}]}
VOICE = {"sounds": 600, "watching": 400, "never": 400, "signoff": 200}


def _s(v, n):
    return v[:n] if isinstance(v, str) else ""


def _num(v, lo, hi, other):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return other


def clean(body, base=None):
    """Takes only the fields it knows, at sane sizes. `base` keeps whatever the caller left out."""
    out = {**EMPTY, **(base or {})}
    body = body if isinstance(body, dict) else {}
    for k, n in TEXT.items():
        if k in body:
            out[k] = _s(body[k], n)
    if "pace" in body:
        out["pace"] = _num(body["pace"], 90, 240, craft.PACE)
    if "target" in body:
        out["target"] = _num(body["target"], 5, 180, 30)
    if isinstance(body.get("hooks"), list):
        hs = []
        for x in (body["hooks"] + [{}, {}, {}])[:3]:
            x = x if isinstance(x, dict) else {}
            f = x.get("formula")
            hs.append({"formula": f if isinstance(f, int) and f in craft.HOOKS else None, "say": _s(x.get("say"), 400), "card": _s(x.get("card"), 120)})
        out["hooks"] = hs
    if "pick" in body:
        out["pick"] = body["pick"] if body["pick"] in (0, 1, 2) else 0
    if isinstance(body.get("beats"), list):
        bs = [{k: _s(b.get(k), 600) for k in ("say", "card", "shot")} for b in body["beats"][:80] if isinstance(b, dict)]
        out["beats"] = bs or [{"say": "", "card": "", "shot": ""}]
    return out


def get(db, sid):
    s = db.one("SELECT * FROM scripts WHERE id=?", sid)
    if not s:
        raise ApiError("gone", "That script no longer exists.")
    return s


def save(db, sid, body, account=None, item=None, author="you", keep_item=True):
    old = get(db, sid) if sid else None
    acc = account if account is not None else (old or {}).get("account_id")
    if acc and not db.one("SELECT id FROM accounts WHERE id=?", acc):
        acc = None
    it = (old or {}).get("item_id") if keep_item else item
    if it and not db.one("SELECT id FROM items WHERE id=?", it):
        it = None
    new, now = clean(body, old["body"] if old else None), time.time()
    row = {"id": old["id"] if old else uuid.uuid4().hex[:12], "author": old["author"] if old else author, "account_id": acc,
           "item_id": it, "body": new, "previous": old["previous"] if old else None,
           "created_at": old["created_at"] if old else now, "updated_at": now}
    if author == "claude":
        row["claude_at"] = now
    if old and author == "claude" and new != old["body"]:
        row["previous"] = old["body"]          # so one press puts your words back
    db.upsert("scripts", row)
    return row["id"]


def undo(db, sid):
    s = get(db, sid)
    if s["previous"]:
        db.upsert("scripts", {"id": sid, "body": s["previous"], "previous": None, "updated_at": time.time()})


def usual_for(db, account_id):
    """When this channel's average viewer leaves, and its usual curve, to lay over a script."""
    a = db.one("SELECT * FROM accounts WHERE id=?", account_id) if account_id else None
    if not a:
        return {"leave_s": None, "curve": [], "n": 0}
    items = db.all("SELECT * FROM items WHERE account_id=? ORDER BY published_at DESC", account_id)
    u = insights.usual({"id": "", "format": "short" if a["platform"] == "youtube" else "reel"}, items)
    return {"leave_s": round(u["avg_s"], 1) if u["n"] >= 3 and u["avg_s"] else None, "curve": u["curve"], "n": u["n"],
            "hold3": u["hold3"] if u["n"] >= 3 else None}


def view(db, s):
    u = usual_for(db, s["account_id"])
    return {**{k: s[k] for k in ("id", "author", "account_id", "item_id", "body", "updated_at")}, "has_previous": bool(s["previous"]),
            "check": craft.review(s["body"], u["leave_s"]), "usual": u}


def hook_results(db, account_id=None):
    """Which hook each posted video opened with, for scripts linked to their video."""
    out = []
    for s in db.all("SELECT * FROM scripts WHERE item_id IS NOT NULL ORDER BY updated_at DESC LIMIT 60"):
        it = db.one("SELECT * FROM items WHERE id=?", s["item_id"])
        if not it or (account_id and it["account_id"] != account_id):
            continue
        items = db.all("SELECT * FROM items WHERE account_id=?", it["account_id"])
        h = s["body"]["hooks"][s["body"]["pick"]]
        f = craft.HOOKS.get(h.get("formula")) or craft.HOOKS.get((craft.formula(h["say"]) or {}).get("id"))
        x, h3 = insights.index(it, items), insights.hold3(it)
        out.append({"video": it["id"], "title": it["title"], "spoken": h["say"], "on_screen": h["card"], "formula": f["name"] if f else None,
                    "vs_usual_views": x["value"] if x else None, "stayed_past_3s": round(h3, 3) if h3 is not None else None})
    return out


def voice(db, account_id, new=None):
    key = "voice:" + account_id
    if new is not None:
        db.set_setting(key, {k: _s(new.get(k), n) for k, n in VOICE.items()})
    return {**{k: "" for k in VOICE}, **(db.setting(key) or {})}


def as_text(s):
    b = s["body"]
    lines = [b["title"] or "Untitled script", ""]
    whole = craft.full(b)
    lines += ["VOICE"] + [x["say"] for x in whole if x["say"]] + ["", "PICTURE"]
    for t, x in zip(craft.check_script(whole, b["pace"])["beats"], whole):
        if x["card"] or x["shot"]:
            lines.append("%s  %s%s" % (insights.clock(t["start"]), x["shot"], ("  [on screen: %s]" % x["card"]) if x["card"] else ""))
    if b["caption"]:
        lines += ["", "CAPTION", b["caption"]]
    return "\n".join(lines).strip() + "\n"
