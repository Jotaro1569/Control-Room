"""Turns raw numbers into 'why did they leave'.

Everything here is this app's own arithmetic on your numbers, compared only with your own videos on
the same channel. It is not a YouTube or Instagram metric, and the interface says so.
"""
import math
import time
from datetime import datetime
from statistics import median

DAY = 86400
GROWTH = {"youtube": 0.30, "instagram": 0.15}      # how view counts usually flatten with age
MIN_AGE_H = 48                                     # both platforms' deeper numbers lag up to 2-3 days


def med(xs):
    xs = [x for x in xs if x is not None]
    return median(xs) if xs else None


def clock(s):
    s = max(0, int(round(s)))
    return "%d:%02d" % (s // 60, s % 60)


def pct(x):
    return "%d%%" % round(x * 100)


def curve(it):
    """[(second, share still watching)], starting where YouTube's first point is."""
    if not it.get("retention") or not it.get("duration_s"):
        return []
    return [(p[0] * it["duration_s"], p[1]) for p in it["retention"] if p[1] is not None]


def at(points, sec):
    if not points:
        return None
    if sec <= points[0][0]:
        return points[0][1]
    for (a, x), (b, y) in zip(points, points[1:]):
        if a <= sec <= b:
            return x + (y - x) * ((sec - a) / (b - a) if b > a else 0)
    return points[-1][1]


def leaks(it, top=3):
    """The steepest falls in the curve: short windows that lose clearly more than the video's usual rate."""
    pts, dur = curve(it), it.get("duration_s") or 0
    if len(pts) < 20 or dur < 5:
        return []
    win = max(1.5, min(dur * 0.06, 12))
    total = max(pts[0][1] - pts[-1][1], 0.01)
    usual = total * win / dur
    cand, t = [], pts[0][0]
    while t + win <= dur:
        cand.append((at(pts, t) - at(pts, t + win), t))
        t += max(dur / 100.0, 0.25)
    out, back = [], [r["at_s"] for r in replays(it)]
    cand = [(l, t) for l, t in cand if not any(b - win * .3 <= t + win / 2 <= b + win * 1.8 for b in back)]
    for lost, t in sorted(cand, reverse=True):            # (settling after a rewatch isn't people leaving)
        if lost < max(0.03, usual * 1.4) or len(out) >= top:
            break
        if all(t + win <= o["from_s"] + 0.01 or t >= o["to_s"] - 0.01 for o in out):
            out.append({"from_s": round(t, 1), "to_s": round(t + win, 1), "lost": round(lost, 4),
                        "left": round(at(pts, t + win), 4)})
    return sorted(out, key=lambda o: o["from_s"])


def replays(it):
    """Places people rewatch: the curve climbs by 3 points or more."""
    pts, out, i = curve(it), [], 0
    while i < len(pts) - 1:
        j = i
        while j < len(pts) - 1 and pts[j + 1][1] > pts[j][1]:
            j += 1
        if pts[j][1] - pts[i][1] >= 0.03 and pts[i][0] > 1:
            out.append({"at_s": round(pts[j][0], 1), "gain": round(pts[j][1] - pts[i][1], 4)})
        i = max(j, i + 1)
    return sorted(out, key=lambda o: -o["gain"])[:2]


def hold3(it):
    pts = curve(it)
    if pts:
        return at(pts, 3.0)
    sk = (it.get("stats") or {}).get("skip_rate")
    return None if sk is None else 1 - sk


def share_rate(it):
    st = it.get("stats") or {}
    base = st.get("reach") or st.get("analytics_views")
    if not base:
        return None
    return ((st.get("saves") or 0) + (st.get("shares") or 0)) / base


def send_rate(it):
    """Shares on their own: someone put their name on it."""
    st = it.get("stats") or {}
    base = st.get("reach") or st.get("analytics_views")
    return None if not base or st.get("shares") is None else st["shares"] / base


def follow_rate(it):
    """New followers per view. YouTube reports this per video; Instagram doesn't for Reels."""
    st = it.get("stats") or {}
    base = st.get("analytics_views")
    return None if it.get("platform") != "youtube" or not base or st.get("follows") is None else st["follows"] / base


def like_rate(it):
    return (it["likes"] / it["views"]) if it.get("views") and it.get("likes") is not None else None


def age_h(it, now=None):
    return ((now or time.time()) - (it.get("published_at") or 0)) / 3600.0


def peers(it, items):
    return [o for o in items if o["id"] != it["id"] and o["format"] == it["format"] and o.get("published_at")
            and age_h(o) >= 24]


def index(it, items):
    """1.0 = what your other videos of this format would have had at this age."""
    if not it.get("views") and it.get("views") != 0 or not it.get("published_at"):
        return None
    b = GROWTH.get(it["platform"], 0.2)
    mine = max(age_h(it), 0.5) + 1
    exp = [o["views"] * (mine / (age_h(o) + 1)) ** b for o in peers(it, items) if o.get("views")]
    if len(exp) < 3:
        return None
    m = median(exp)
    return {"value": round(it["views"] / m, 2), "n": len(exp), "expected": round(m)} if m else None


def usual(it, items):
    ps = peers(it, items)
    ps = [p for p in ps if age_h(p) >= MIN_AGE_H]
    grid = [i / 50.0 for i in range(1, 51)]
    curves = [(p, curve(p)) for p in ps if p.get("retention")]
    line = []
    if len(curves) >= 3:
        line = [[g, round(median([at(c, g * p["duration_s"]) for p, c in curves]), 4)] for g in grid]
    return {"n": len(ps), "curve_n": len(curves), "curve": line,
            "hold3": med([hold3(p) for p in ps]), "avg_pct": med([(p.get("stats") or {}).get("avg_pct") for p in ps]),
            "avg_s": med([(p.get("stats") or {}).get("avg_s") for p in ps]),
            "share_rate": med([share_rate(p) for p in ps]), "send_rate": med([send_rate(p) for p in ps]),
            "follow_rate": med([follow_rate(p) for p in ps]), "like_rate": med([like_rate(p) for p in ps]),
            "engaged": med([engaged(p) for p in ps]), "length": med([p.get("duration_s") for p in ps]),
            "views": med([p.get("views") for p in ps])}


def engaged(it):
    st = it.get("stats") or {}
    if st.get("engaged_views") is None or not st.get("analytics_views"):
        return None
    return st["engaged_views"] / st["analytics_views"]


def analyse(it, items):
    u, idx, lk = usual(it, items), index(it, items), leaks(it)
    st, pts, dur = it.get("stats") or {}, curve(it), it.get("duration_s") or 0
    h3, F = hold3(it), []

    def add(level, title, detail, fix=None, strength=2):
        F.append({"level": level, "title": title, "detail": detail, "fix": fix, "strength": strength})

    young = age_h(it) < MIN_AGE_H
    enough = u["n"] >= 3
    if h3 is not None:
        gone = 1 - h3
        base = (" Your usual is %s." % pct(1 - u["hold3"])) if enough and u["hold3"] is not None else ""
        worse = enough and u["hold3"] is not None and h3 < u["hold3"] - 0.07
        better = enough and u["hold3"] is not None and h3 > u["hold3"] + 0.07
        if worse or (not enough and gone >= 0.4):
            add("bad", "The opening loses them", "%s of viewers were gone within 3 seconds.%s" % (pct(max(gone, 0)), base),
                "Put the result or the strangest shot in second one, and cut everything before it.", 3)
        elif better:
            add("good", "The opening works", "Only %s of viewers were gone within 3 seconds.%s" % (pct(max(gone, 0)), base),
                "Reuse this kind of first shot.", 2)
    late = [l for l in lk if l["from_s"] >= 3]
    for l in late[:2]:
        where = "near the end" if dur and l["from_s"] > dur * 0.85 else "in the middle"
        add("bad", "A drop at %s" % clock(l["from_s"]),
            "%s of viewers quit between %s and %s, %s." % (pct(l["lost"]), clock(l["from_s"]), clock(l["to_s"]), where),
            "Watch those seconds. A pause, a repeated point or a sign-off is the usual reason."
            if where == "in the middle" else "Stop talking the moment the payoff lands.", 2)
    for r in replays(it)[:1]:
        add("good", "They rewatch %s" % clock(r["at_s"]), "The line climbs there, so people go back to see it again.",
            "Make that moment the opening of the next one.", 1)
    ap = st.get("avg_pct")
    if ap is not None and enough and u["avg_pct"]:
        if ap < u["avg_pct"] * 0.8:
            add("bad", "Watched for less of its length",
                "Viewers saw %s of it on average. Your usual is %s." % (pct(ap), pct(u["avg_pct"])),
                "Try it %s shorter." % ("%d seconds" % max(3, round(dur * 0.25))) if dur else None, 2)
        elif ap > u["avg_pct"] * 1.2:
            add("good", "Held attention well",
                "Viewers saw %s of it on average. Your usual is %s." % (pct(ap), pct(u["avg_pct"])), None, 2)
    sr = share_rate(it)
    if sr is not None and enough and u["share_rate"]:
        if sr > u["share_rate"] * 1.6:
            add("good", "Worth passing on", "Saves and shares are %.1fx your usual rate." % (sr / u["share_rate"]),
                "Do a follow-up on this topic.", 2)
        elif sr < u["share_rate"] * 0.4 and (st.get("reach") or st.get("analytics_views") or 0) > 200:
            add("bad", "Few saves or shares", "The rate is %.1fx your usual." % (sr / u["share_rate"]),
                "Add one thing worth keeping: a number, a setting or a check they can do.", 1)
    fr = follow_rate(it)
    if (fr is not None and enough and u["follow_rate"] and idx and idx["value"] >= 1.3 and fr < u["follow_rate"] * 0.6
            and (st.get("analytics_views") or 0) >= 300):
        add("info", "Views, but few subscribers", "It did well and brought fewer subscribers per view than your usual.",
            "The video isn't the problem. Say what the channel is about near the end, and check your page.", 2)
    if idx and idx["value"] < 0.6 and not any(f["level"] == "bad" and f["strength"] >= 2 for f in F) and h3 is not None:
        add("info", "Shown to fewer people", "The people who saw it stayed about as long as usual, so the video wasn't "
            "the problem. It was shown to fewer people.", "Topic and timing are the things to change, not the edit.", 2)
    F.sort(key=lambda f: ({"bad": 0, "good": 1, "info": 2}[f["level"]], -f["strength"]))
    return {"index": idx, "usual": u, "leaks": lk, "replays": replays(it), "hold3": h3, "engaged": engaged(it),
            "tests": tests(it, u), "tier": tier(idx),
            "findings": F, "verdict": verdict(it, h3, lk, idx), "young": young,
            "confidence": "good" if enough and u["n"] >= 6 else "early" if enough else "thin"}


def verdict(it, h3, lk, idx):
    st, pts, dur = it.get("stats") or {}, curve(it), it.get("duration_s") or 0
    if pts and dur:
        half = next((s for s, v in pts if v < 0.5), None)
        big = max(lk, key=lambda l: l["lost"]) if lk else None
        if half is not None and half <= dur * 0.5:
            return "Half your viewers were gone by %s." % clock(half)
        if big and big["from_s"] < 1:
            return "The biggest drop is the opening: %s were gone within %d seconds." % (
                pct(1 - at(pts, 3)) if at(pts, 3) < 1 else pct(big["lost"]), 3 if at(pts, 3) < 1 else round(big["to_s"]))
        if big:
            return "The biggest drop is at %s, where %s of viewers quit." % (clock(big["from_s"]), pct(big["lost"]))
        return "%s were still watching at the end." % pct(pts[-1][1])
    if st.get("skip_rate") is not None:
        tail = ""
        if st.get("avg_s") and dur:
            tail = " On average people watched %d of its %d seconds." % (round(st["avg_s"]), round(dur))
        elif st.get("avg_s"):
            tail = " The average watch was %d seconds." % round(st["avg_s"])
        return "%s skipped in the first 3 seconds.%s" % (pct(st["skip_rate"]), tail)
    if st.get("avg_s"):
        return "The average watch was %d seconds%s." % (round(st["avg_s"]), " of %d" % round(dur) if dur else "")
    if age_h(it) < MIN_AGE_H and it.get("views") is not None:
        return "%s views so far. Watch data arrives in %s." % (
            format(it["views"], ","), "2 to 3 days" if it["platform"] == "youtube" else "up to 2 days")
    if idx:
        return "%s views, %.1fx what your videos usually have at this age." % (format(it["views"], ","), idx["value"])
    return "Not enough watch data to say why people leave this one."


def tier(idx):
    v = idx["value"] if idx else None
    return None if v is None else "hit" if v >= 3 else "good" if v >= 1.5 else "low" if v < 0.6 else "normal"


def tests(it, u):
    """Four questions, in the order they matter: did the hook hold, the middle, did they pass it on, did they follow."""
    st, dur, enough = it.get("stats") or {}, it.get("duration_s"), u["n"] >= 3
    rows = [("hook", "Did the hook hold them?", hold3(it), u["hold3"], 0.07, None),
            ("middle", "Did the middle hold them?", st.get("avg_pct"), u["avg_pct"], None, 0.15),
            ("sent", "Did they pass it on?", send_rate(it), u["send_rate"], None, 0.35),
            ("followed", "Did they follow?", follow_rate(it), u["follow_rate"], None, 0.35)]
    out = []
    for key, q, v, base, step, share in rows:
        g = None
        if v is not None and enough and base:
            gap = step if step is not None else base * share
            g = "better" if v > base + gap else "worse" if v < base - gap else "usual"
        out.append({"key": key, "question": q, "value": v, "usual": base if enough else None, "grade": g,
                    "avg_s": st.get("avg_s") if key == "middle" else None, "length_s": dur if key == "middle" else None})
    return out


PHASES = (("First 3 seconds", 0, 3), ("3 seconds to halfway", 3, None), ("Second half", None, None))


def channel(items):
    """The pattern across a channel: where the loss sits, and what the best and worst have in common."""
    ready = [i for i in items if age_h(i) >= MIN_AGE_H]
    with_curve = [i for i in ready if i.get("retention") and (i.get("duration_s") or 0) > 8]
    rows = {n: [] for n, _, _ in PHASES}
    for i in with_curve:
        p, d = curve(i), i["duration_s"]
        a, b, c = at(p, 3), at(p, max(d / 2, 3)), p[-1][1]
        rows["First 3 seconds"].append(max(0, 1 - a))
        rows["3 seconds to halfway"].append(max(0, a - b))
        rows["Second half"].append(max(0, b - c))
    skips = [i["stats"]["skip_rate"] for i in ready if (i.get("stats") or {}).get("skip_rate") is not None]
    out = {"curve_n": len(with_curve), "phases": [{"name": n, "lost": round(med(v), 4)} for n, v in rows.items() if v],
           "skip": med(skips), "skip_n": len(skips),
           "avg_pct": med([(i.get("stats") or {}).get("avg_pct") for i in ready]),
           "avg_s": med([(i.get("stats") or {}).get("avg_s") for i in ready]), "n": len(ready)}
    out["headline"] = _headline(out)
    return out


def typical(items):
    """The channel's usual curve and length, for the big graph on its page."""
    ready = [i for i in items if age_h(i) >= MIN_AGE_H and i.get("retention") and (i.get("duration_s") or 0) > 8]
    if len(ready) < 3:
        return None
    pts = [(curve(i), i["duration_s"]) for i in ready]
    return {"length": round(median(d for _, d in pts), 1),
            "curve": [[g / 100.0, round(median(at(p, g / 100.0 * d) for p, d in pts), 4)] for g in range(0, 101, 2)]}


def _headline(o):
    if o["curve_n"] >= 3:
        worst = max(o["phases"], key=lambda p: p["lost"])
        where = {"First 3 seconds": "in the first 3 seconds", "3 seconds to halfway": "between 3 seconds and halfway",
                 "Second half": "in the second half"}[worst["name"]]
        return "You lose the most viewers %s: %s of them on a typical video." % (where, pct(worst["lost"]))
    if o["skip_n"] >= 3:
        s = "On a typical Reel, %s skip in the first 3 seconds" % pct(o["skip"])
        if o["avg_pct"]:
            return s + ", and people see %s of it." % pct(o["avg_pct"])
        return s + "."
    return None


# ------------------------------------------------------------------ what works here
LENGTHS = ((0, 15, "Under 15 s"), (15, 30, "15 to 30 s"), (30, 45, "30 to 45 s"), (45, 60, "45 to 60 s"), (60, 10 ** 9, "Over a minute"))
PARTS = (("hold3", "stayed past 3 seconds", hold3), ("avg_pct", "of the video watched", lambda i: (i.get("stats") or {}).get("avg_pct")),
         ("send_rate", "shares per view", send_rate))


def works(items):
    """The best and weakest videos on one channel, and what separates them. Only judged against each other."""
    kind = "reel" if items and items[0]["platform"] == "instagram" else "short"
    pool = [i for i in items if i["format"] == kind and age_h(i) >= MIN_AGE_H]
    if len(pool) < 4 and any(i["format"] == "video" for i in items):
        pool = [i for i in items if i["format"] == "video" and age_h(i) >= MIN_AGE_H]
    rows = [(index(i, items), i) for i in pool]
    rows = sorted([(x["value"], i) for x, i in rows if x], key=lambda r: -r[0])
    n = len(rows)
    k = 0 if n < 4 else max(2, min(5, n // 3))
    top, low = rows[:k], rows[-k:] if k else []
    gaps = []
    for key, words, f in PARTS:
        a, b = med([f(i) for _, i in top]), med([f(i) for _, i in low])
        if a is not None and b is not None and max(a, b) > 0:
            gaps.append({"key": key, "words": words, "best": round(a, 4), "weakest": round(b, 4), "gap": round((a - b) / max(a, b), 3)})
    lens = []
    for lo, hi, name in LENGTHS:
        xs = [v for v, i in rows if i.get("duration_s") and lo <= i["duration_s"] < hi]
        if xs:
            lens.append({"name": name, "n": len(xs), "typical": round(med(xs), 2)})
    lead = max((g for g in gaps if g["key"] != "send_rate"), key=lambda g: g["gap"], default=None)
    headline = None
    if lead and lead["gap"] >= 0.12:
        if lead["key"] == "hold3":
            headline = "Your best videos win in the first 3 seconds: %s stay, against %s on your weakest." % (pct(lead["best"]), pct(lead["weakest"]))
        else:
            headline = "Your best videos hold people for longer: %s of the video, against %s on your weakest." % (pct(lead["best"]), pct(lead["weakest"]))
    elif gaps:
        headline = "Your best and weakest videos hold people about equally, so the topic matters more than the edit."
    return {"n": n, "k": k, "best": [{"id": i["id"], "title": i["title"], "x": v} for v, i in top],
            "weakest": [{"id": i["id"], "title": i["title"], "x": v} for v, i in reversed(low)], "gaps": gaps, "lengths": lens,
            "headline": headline, "sure": "good" if n >= 20 else "early" if n >= 8 else "weak",
            "average_leaves_s": med([(i.get("stats") or {}).get("avg_s") for _, i in rows])}


FOLLOW_LINE = 1.0             # followers per 1,000 views. This app's own cut-off, not an industry number.


def page(acc, items, days, history):
    """Does the page turn views into followers? Checks only what the platforms let an app see."""
    yt, p = acc["platform"] == "youtube", (acc.get("extra") or {}).get("page") or {}
    who, out = "subscribers" if yt else "followers", {"rate": None, "basis": None, "problem": False, "checks": [], "ready": bool(p)}
    views = gained = None
    if yt:
        last = [d["metrics"] for d in days[-28:]]
        views, gained = sum(m.get("views") or 0 for m in last), sum(m.get("subscribersGained") or 0 for m in last)
        out["basis"] = "%s new subscribers from %s views in the last 28 days with numbers." % (format(gained, ","), format(views, ","))
    elif acc.get("followers") is not None:
        views, gained = sum(i.get("views") or 0 for i in items), acc["followers"]
        out["basis"] = "%s followers in total, and %s views on the posts below." % (format(gained, ","), format(views, ","))
        if len(history) > 1:
            d = history[-1]["n"] - history[0]["n"]
            out["since"] = "%s%d followers since %s." % ("+" if d >= 0 else "", d, datetime.strptime(history[0]["day"], "%Y-%m-%d").strftime("%b %d").replace(" 0", " "))
    if views and views >= 500:
        out["rate"] = round(gained * 1000.0 / views, 2)
        out["problem"] = out["rate"] < FOLLOW_LINE
    if not p:
        return out

    def add(state, title, detail):
        out["checks"].append({"state": state, "title": title, "detail": detail})

    squash = lambda s: "".join(c for c in (s or "").lower() if c.isalnum())
    name, bio = (p.get("name") or "").strip(), (p.get("bio") or "").strip()
    if not yt:
        if not name:
            add("fix", "The name field is empty", "Instagram search reads it. Use your name plus what you make, in 30 characters.")
        elif squash(name) == squash(p.get("username")):
            add("look", "Your name only repeats your handle", "Instagram search reads this field. Add what you make, in 30 characters.")
        else:
            add("read", "Name: " + name, "Does it say what you make, in words people search for?")
    if not bio:
        add("fix", "The %s is empty" % ("channel description" if yt else "bio"), "Say who it's for and what they'll get, in the first line.")
    else:
        first = bio.split("\n")[0].strip()
        add("read", "First line: “%s”" % (first[:117] + "…" if len(first) > 118 else first), "It should say who this is for and what they get.")
    if not yt:
        add("ok", "There's a link", "One link that matches the bio is enough.") if p.get("link") else add(
            "look", "No link", "Your other channel is a good one to add.")
    if not p.get("picture"):
        add("fix", "No profile picture", "Pick one that still reads when it's tiny.")
    newest = max((i.get("published_at") or 0 for i in items), default=0)
    if newest:
        d = int((time.time() - newest) / DAY)
        add("ok" if d <= 7 else "look", "Last post: %s" % ("today" if d < 1 else "yesterday" if d == 1 else "%d days ago" % d),
            "A page looks alive with a post in the last week.")
    out["unseen"] = ("%s doesn't show apps your %s. Look at those yourself." % (
        ("YouTube", "links, layout or how the channel page looks") if yt else ("Instagram", "pinned posts, covers, highlights or stories")))
    out["who"] = who
    return out
