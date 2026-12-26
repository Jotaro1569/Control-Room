"""Sample data: invented channels and numbers, kept in their own file and labelled in the app."""
import hashlib
import math
import random
import time
from datetime import date, timedelta

from . import scripts

DAY = 86400
TECH = [  # title, age days, length s, views, first-3s loss, end hold, [(leak second, size)], replay second, share boost
    ("Why your phone screen is 60 tiny mirrors", .4, 34, 1240, None, None, [], None, 1),
    ("The keyboard key nobody presses anymore", 2.6, 41, 3120, .47, .18, [(17, .15)], None, .5),
    ("This fan spins backwards on purpose", 5, 29, 21400, .19, .46, [(24, .08)], 12, 2.4),
    ("How a barcode survives a scratch", 8, 38, 4810, .31, .29, [(26, .12)], None, 1.2),
    ("I counted every screw in a laptop", 11, 52, 2250, .44, .15, [(21, .13), (44, .06)], None, .4),
    ("Where deleted files actually go", 14, 33, 9630, .26, .37, [(27, .09)], 9, 1.9),
    ("Batteries hate this one temperature", 18, 36, 6120, .29, .33, [(15, .11)], None, 1.1),
    ("The sound a hard drive makes when it dies", 22, 27, 14800, .21, .44, [(22, .07)], 6, 2.0),
    ("Why chargers get warm", 26, 44, 3380, .36, .22, [(30, .14)], None, .8),
    ("One chip, two billion switches", 31, 39, 5440, .30, .30, [(19, .12)], None, 1.0),
    ("Your router talks all night", 36, 48, 2910, .39, .19, [(33, .12)], None, .7),
    ("What happens in a camera's first millisecond", 42, 31, 11900, .23, .41, [(25, .08)], 14, 1.7),
]
RIDE = [
    ("Cold start at 4 degrees", 1.1, 22, 860, None, None, [], None, 1),
    ("Two months, 3,000 km: what broke", 4, 46, 3950, .28, .31, [(31, .12)], None, 1.6),
    ("Fog road, no music", 9, 26, 1310, .41, .25, [(12, .13)], None, .8),
    ("Chain clean in 20 seconds", 15, 20, 2480, .24, .47, [(16, .07)], 8, 1.5),
    ("First ride to the river", 23, 37, 940, .46, .17, [(18, .14)], None, .5),
    ("Exhaust: stock or not?", 29, 24, 5210, .20, .45, [(20, .08)], 5, 2.1),
    ("Rain gloves that failed", 38, 33, 1120, .38, .22, [(22, .12)], None, .7),
    ("The loudest gear change", 47, 19, 1780, .27, .42, [(15, .08)], None, 1.1),
]
REELS = [  # title, age, length, views, skip, avg fraction, save+share boost
    ("Why your phone screen is 60 tiny mirrors", .4, 34, 610, None, None, 1),
    ("The keyboard key nobody presses anymore", 2.6, 41, 540, .58, .24, .5),
    ("This fan spins backwards on purpose", 5, 29, 4300, .33, .52, 2.3),
    ("How a barcode survives a scratch", 8, 38, 720, .47, .33, 1.1),
    ("I counted every screw in a laptop", 11, 52, 310, .61, .19, .4),
    ("Where deleted files actually go", 14, 33, 1890, .39, .44, 1.8),
    ("Batteries hate this one temperature", 18, 36, 980, .44, .38, 1.0),
    ("The sound a hard drive makes when it dies", 22, 27, 2760, .35, .55, 2.0),
    ("Why chargers get warm", 26, 44, 420, .52, .27, .7),
]
COMMENTS = ["Do one on mechanical switches next", "wait it goes BACKWARDS??", "Where do the files go on an SSD though",
            "Part 2 please", "Never thought about this", "Can you explain how a mouse sensor works"]


def _curve(rng, n_s, loss, end, spots, replay):
    pts, v = [], 1.03 + rng.random() * .05
    after = v - loss - .03
    spot_total = sum(s for _, s in spots)
    slope = max(0.0, after - end - spot_total) / max(n_s - 3, 1)
    for i in range(1, 101):
        t = n_s * i / 100.0
        if t <= 3:
            y = v - (v - after) * (1 - math.exp(-2.2 * t / 3)) / (1 - math.exp(-2.2))
        else:
            y = after - slope * (t - 3) * (1.12 - .12 * (t / n_s))
            for s, size in spots:
                y -= size / (1 + math.exp(-(t - s) * 2.6))
            if replay:
                y += .075 * math.exp(-((t - replay) / 1.1) ** 2)
        pts.append([round(i / 100.0, 2), round(max(.02, y + rng.uniform(-.004, .004)), 4),
                    round(min(.97, max(.05, .5 + (end - .3) * 1.4 + rng.uniform(-.03, .03))), 3)])
    return pts


def _daily(rng, views, age):
    n = max(1, int(age) - 2)
    w = [math.exp(-i / 2.6) * rng.uniform(.8, 1.2) + .02 for i in range(n)]
    s = sum(w)
    start = date.today() - timedelta(days=int(age))
    return [[(start + timedelta(days=i)).isoformat(), int(views * x / s)] for i, x in enumerate(w)]


def seed(db):
    """Rebuilt on every start so the dates stay recent. Drafts and chats you made in sample mode are kept."""
    now, rng = time.time(), random.Random(7)
    _script(db, now)
    with db.tx() as cx:
        for t in ("accounts", "items", "days", "snapshots", "followers"):
            cx.execute("DELETE FROM " + t)
        for aid, name, handle, foll, plat, rows in (
                ("yt:sample-tech", "Sample Tech Shorts", "@sample-tech", 1840, "youtube", TECH),
                ("yt:sample-ride", "Sample Ride Shorts", "@sample-ride", 412, "youtube", RIDE),
                ("ig:sample-tech", "Sample Tech Reels", "@sample.tech", 236, "instagram", REELS)):
            tot = sum(r[3] for r in rows)
            db.upsert("accounts", {"id": aid, "platform": plat, "ext_id": aid[3:], "name": name, "handle": handle,
                                   "avatar": None, "url": None, "followers": foll, "total_views": tot if plat == "youtube" else None,
                                   "media_count": len(rows), "login": "sample", "can_post": 1, "added_at": now - (90 if "tech" in aid and plat == "youtube" else 80 if plat == "instagram" else 70) * DAY,
                                   "synced_at": now - 540, "sync_state": "ok",
                                   "extra": {**_extra(plat, tot), "page": PAGES[aid]}})
            if plat == "instagram":
                for i in range(12, -1, -3):
                    db.run("INSERT INTO followers VALUES(?,?,?)", aid, (date.today() - timedelta(days=i)).isoformat(), foll - i)
            per_day = {}
            for n, r in enumerate(rows):
                it = _yt(rng, aid, n, r, now) if plat == "youtube" else _ig(rng, aid, n, r, now)
                db.upsert("items", it)
                d = _daily(rng, it["views"], r[1]) if r[1] >= 3 else []
                for day, v in d:
                    per_day[day] = per_day.get(day, 0) + v
                for k in range(6):
                    f = 1 - math.exp(-(k + 1) / 2.2)
                    db.run("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?)", it["id"], now - (5 - k) * 4 * 3600,
                           int(it["views"] * (f if r[1] < 2 else 1 - (5 - k) * .002)), it["likes"], it["comments"])
            for i in range(57, 2, -1):
                day = (date.today() - timedelta(days=i)).isoformat()
                v = per_day.get(day, 0) + int(rng.uniform(40, 130))
                m = {"reach": int(v * .88)} if plat == "instagram" else {
                    "views": v, "engagedViews": int(v * .74), "estimatedMinutesWatched": int(v * .27),
                    "subscribersGained": int(v / 420 + rng.random()), "subscribersLost": int(rng.random() * 1.3)}
                if plat == "youtube" or i <= 30:
                    db.upsert("days", {"account_id": aid, "day": day, "metrics": m}, ("account_id", "day"))


PAGES = {
    "yt:sample-tech": {"name": "Sample Tech Shorts", "username": "@sample-tech", "picture": True,
                       "bio": "How the things on your desk really work, in 40 seconds.\nNew Short every few days."},
    "yt:sample-ride": {"name": "Sample Ride Shorts", "username": "@sample-ride", "picture": True, "bio": ""},
    "ig:sample-tech": {"name": "Sample Tech", "username": "sample.tech", "picture": True, "bio": "Tech, explained.", "link": ""}}
SCRIPT = {
    "title": "The part of your fridge that heats the kitchen", "idea": "A fridge doesn't make cold. It moves heat out of the box and into the room.",
    "fact": "Any physics textbook on heat pumps covers this. Check the exact figures before filming.", "target": 30, "pace": 150, "pick": 1,
    "search": "how a fridge works, why is my fridge hot",
    "hooks": [{"formula": 3, "say": "Nobody tells you your fridge is a heater.", "card": "YOUR FRIDGE IS A HEATER"},
              {"formula": 22, "say": "Your fridge has never made anything cold.", "card": "IT MAKES NO COLD"},
              {"formula": 18, "say": "Watch what happens when I put my hand behind a fridge, right here on this black grille.", "card": "FEEL THIS"}],
    "beats": [{"say": "Put your hand behind it. That warm air is your food's heat.", "card": "THAT'S YOUR FOOD'S HEAT", "shot": "Hand moves behind the fridge, warm glow on the coils"},
              {"say": "A pump squeezes a gas until it's hotter than the room.", "card": "SQUEEZED = HOT", "shot": "Cutaway of the pump, gas turns orange"},
              {"say": "The coils on the back dump that heat into your kitchen, and the gas cools down and turns back into a liquid.", "card": "", "shot": "Slow pan along the coils"},
              {"say": "Then it rushes through a tiny hole and gets freezing.", "card": "MINUS 25 °C", "shot": "Gas turns blue as it expands inside the wall"},
              {"say": "It soaks up heat from your milk. And round it goes.", "card": "", "shot": "The loop closes, seen from above"},
              {"say": "So if you leave the door open, does the kitchen get colder?", "card": "DOOR OPEN: COLDER?", "shot": "Door swings open, thermometer appears"}],
    "caption": "Your fridge is a heat mover, not a cold maker. Here's how a fridge works, in 30 seconds.\n\nSo what happens if you leave the door open all day?\n\n#fridge #howitworks #physics"}


def _script(db, now):
    """One finished example, once. If you delete it, it stays deleted."""
    if not db.setting("sample_script"):
        db.set_setting("sample_script", True)
        db.upsert("scripts", {"id": "samplescript", "author": "you", "account_id": "ig:sample-tech", "item_id": None,
                              "body": {**scripts.EMPTY, **SCRIPT}, "previous": None, "created_at": now, "updated_at": now})


def _extra(plat, tot):
    if plat == "instagram":
        return {"notes": {}, "token_expires_at": time.time() + 41 * DAY}
    return {"notes": {}, "traffic": {"SHORTS": int(tot * .71), "YT_SEARCH": int(tot * .09), "YT_CHANNEL": int(tot * .06),
                                     "SUBSCRIBER": int(tot * .05), "EXT_URL": int(tot * .03), "RELATED_VIDEO": int(tot * .02)},
            "countries": [["IN", int(tot * .46)], ["US", int(tot * .17)], ["PH", int(tot * .07)], ["GB", int(tot * .05)],
                          ["ID", int(tot * .04)]]}


def _base(aid, n, title, age, dur, views, now, plat, rng):
    return {"id": "%s-%02d" % (aid, n), "account_id": aid, "platform": plat, "ext_id": "sample-%02d" % n, "title": title,
            "caption": title + "\n\nSample description. Nothing here is real.", "url": None, "thumb": "sample",
            "published_at": now - age * DAY, "duration_s": dur, "format": "short" if plat == "youtube" else "reel",
            "privacy": "public", "views": views, "likes": int(views * rng.uniform(.018, .045)),
            "comments": int(views * rng.uniform(.0006, .003)), "notes": {}, "fetched_at": now - 540}


def _yt(rng, aid, n, r, now):
    title, age, dur, views, loss, end, spots, rep, boost = r
    it = _base(aid, n, title, age, dur, views, now, "youtube", rng)
    if loss is None:
        return {**it, "stats": {}, "retention": None, "traffic": None, "daily": None}
    ret = _curve(rng, dur, loss, end, spots, rep)
    avg = min(1.2, sum(p[1] for p in ret) / 100.0)
    av = int(views * .97)
    it["stats"] = {"avg_s": round(avg * dur, 1), "avg_pct": round(avg, 3), "analytics_views": av,
                   "engaged_views": int(av * (1 - loss * .72)), "watch_min": int(av * avg * dur / 60),
                   "follows": int(av * .0021 * boost), "unfollows": int(av * .0002), "shares": int(av * .006 * boost)}
    feed = .62 + (1 - loss) * .16
    it["traffic"] = {"SHORTS": int(av * feed), "YT_SEARCH": int(av * .09), "YT_CHANNEL": int(av * .06),
                     "SUBSCRIBER": int(av * .05), "EXT_URL": int(av * .02)}
    it["retention"], it["daily"] = ret, _daily(rng, av, age)
    return it


def _ig(rng, aid, n, r, now):
    title, age, dur, views, skip, frac, boost = r
    it = _base(aid, n, title, age, dur, views, now, "instagram", rng)
    if skip is None:
        return {**it, "stats": {}, "retention": None, "traffic": None, "daily": None}
    reach = int(views * .87)
    it["stats"] = {"views": views, "reach": reach, "skip_rate": skip, "avg_s": round(frac * dur, 1), "avg_pct": frac,
                   "watch_min": int(views * frac * dur / 60), "saves": int(reach * .009 * boost),
                   "shares": int(reach * .005 * boost), "reposts": int(reach * .001 * boost)}
    it["comment_sample"] = [{"text": c, "at": None} for c in rng.sample(COMMENTS, 2)]
    return {**it, "retention": None, "traffic": None, "daily": None}


def art(item_id):
    """A quiet abstract cover for each sample video."""
    h = hashlib.sha256(item_id[3:].encode()).digest()
    sets = [("#12333c", "#2b7a78", "#f0a53a"), ("#2a1f36", "#8a4f7d", "#f3b562"), ("#10283f", "#2f6f9f", "#9bd1c5"),
            ("#33211a", "#a4552f", "#f2c078"), ("#18302a", "#4f8a5b", "#e9d8a6"), ("#24264a", "#5b67b7", "#f08a6b")]
    bg, mid, hi = sets[h[0] % len(sets)]
    kind, x, y = h[1] % 4, 60 + h[2] % 60, 110 + h[3] % 90
    if kind == 0:
        art_ = "".join('<circle cx="%d" cy="%d" r="%d" fill="none" stroke="%s" stroke-width="9"/>' %
                       (x, y, 18 + i * 22, hi if i == 1 else mid) for i in range(5))
    elif kind == 1:
        art_ = "".join('<rect x="%d" y="%d" width="15" height="%d" rx="3" fill="%s"/>' %
                       (18 + i * 21, 230 - (h[4 + i] % 150), 20 + h[4 + i] % 150, hi if i == h[9] % 7 else mid) for i in range(7))
    elif kind == 2:
        art_ = "".join('<path d="M%d %d l54 -31 l54 31 l-54 31z" fill="%s"/>' %
                       (36, 90 + i * 34, hi if i == 0 else mid) for i in range(4))
    else:
        art_ = '<circle cx="%d" cy="%d" r="46" fill="%s"/>' % (x, y, hi) + "".join(
            '<path d="M0 %d q45 %d 90 0 t90 0" stroke="%s" stroke-width="8" fill="none"/>' % (215 + i * 26, -26, mid) for i in range(4))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 320"><rect width="180" height="320" fill="%s"/>%s</svg>'
            % (bg, art_)).encode()
