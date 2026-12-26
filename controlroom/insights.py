"""Turns raw numbers into 'why did they leave'.

Everything here is this app's own arithmetic on your numbers, compared only with your own videos on
the same channel. It is not a YouTube or Instagram metric, and the interface says so.
"""
import math
import time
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
            "share_rate": med([share_rate(p) for p in ps]), "like_rate": med([like_rate(p) for p in ps]),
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
    if idx and idx["value"] < 0.6 and not any(f["level"] == "bad" and f["strength"] >= 2 for f in F) and h3 is not None:
        add("info", "Shown to fewer people", "The people who saw it stayed about as long as usual, so the video wasn't "
            "the problem. It was shown to fewer people.", "Topic and timing are the things to change, not the edit.", 2)
    F.sort(key=lambda f: ({"bad": 0, "good": 1, "info": 2}[f["level"]], -f["strength"]))
    return {"index": idx, "usual": u, "leaks": lk, "replays": replays(it), "hold3": h3, "engaged": engaged(it),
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
