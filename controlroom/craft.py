"""The writing desk's checks: hooks, a timed script, and the caption.

Adapted from instagram-agent-skill by Jake Schincariol (MIT, see licenses/instagram-agent-skill-MIT.txt):
the 26 hook formulas, the word lists and the beat and caption rules. What this app changed on purpose:

- No score. The author tested the original hook scorer on 74 real hooks: it separated bad hooks from real
  ones well (AUC 0.83) and one creator's hits from their own misses barely at all (0.56, a coin flip is
  0.50). So this names problems and never says how a hook will do.
- Numbers are timed the way they are spoken ("50,000" is two words, "$18,000" three), and voice directions
  in [brackets] aren't counted as words.
"""
import json
import re
from pathlib import Path

DATA = json.loads((Path(__file__).with_name("playbook.json")).read_text(encoding="utf-8"))
HOOKS = {x["id"]: x for x in DATA["hooks"]}
_MATCH = [(i, re.compile(HOOKS[i]["match"], re.I)) for i in DATA["classify_order"]]
_STOCK = [(f, r, re.compile(r"(?<!\w)" + re.escape(f).replace("'", "['’]") + r"(?!\w)", re.I)) for f, r in DATA["stock"]]

PACE = 150                    # words a minute; a calm narrator. Yours can be set per script.
HOOK_S, BEAT_S, CARD_WORDS = 3.0, 4.0, 6
VISIBLE, CAPTION_MAX, TAGS_MAX = 125, 2200, 5
TESTED = "This catches common mistakes. It can't tell which good hook will do best."

WORD = re.compile(r"[A-Za-zÀ-ɏऀ-ॿ0-9$€£₹%'’.-]*[A-Za-zÀ-ɏऀ-ॿ0-9%][%'’]?")
NUMBER = re.compile(r"[$€£₹]?\s?\d[\d,]*(?:\.\d+)?")
NAME = re.compile(r"\b[A-Z]{2,}[a-z]?\d*\b|\b[A-Z]+\d+\w*\b|(?<![.!?]\s)(?<!^)\b[A-Z][a-z]{2,}(?:[A-Z][a-z]+)*\b|\b[A-Z][a-z]+[A-Z][a-z]+\b")
SPOKEN = set("zero two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty sixty seventy "
             "eighty ninety hundred thousand million billion trillion dozen half twice triple percent dollars bucks cents".split())
STAKES = set("stop never wrong mistake mistakes lost lose losing cost costs broke broken break breaks failed failure fail nobody "
             "no not don't doesn't didn't can't won't isn't shouldn't quit fired deleted delete killed kills kill dies dead "
             "replaced replaces beat free paid banned illegal worst hate wasted waste scam lie lied lying truth secret hidden "
             "hides hiding stole stolen steals spy spies spying before until instead but except unless problem risk danger "
             "warning regret should still already only without versus vs actually explodes blasts melts burns impossible "
             "backwards inside alone because yet".split())
WEAK = ["so", "ok", "okay", "hey", "hi", "hello", "guys", "yo", "alright", "welcome", "today", "basically", "honestly", "look",
        "listen", "um", "let's", "lets", "let me", "i wanted", "i want", "one of the", "have you ever", "did you know",
        "in this", "in today", "the thing", "a lot of", "there is", "there are", "you know"]
STOPS = [
    (re.compile(r"^\s*(?:hey|hi|hello|what['’]?s up|welcome|yo)\b", re.I), "It opens with a greeting", "Start at the first real sentence."),
    (re.compile(r"\b(?:in (?:this|today['’]?s) (?:video|reel|short)|i['’]?m going to (?:show|tell) you|i['’]?ll (?:show|tell) you)\b", re.I),
     "It announces the video", "Cut the announcement and open on the thing itself."),
    (re.compile(r"^\s*(?:stop scrolling|don['’]?t scroll|wait[,.]? don['’]?t scroll)", re.I), "It asks people to stop scrolling",
     "The claim has to do that. Say the claim."),
    (re.compile(r"(?:^|\s)#\w+"), "There's a hashtag in the hook", "Hashtags go at the end of the caption."),
]
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
QUESTION = re.compile(r"\?\s*$")
ASKS = [(re.compile(p, re.I), n) for p, n in (
    (r"\bcomment\b(?!s?\s+(?:section|below)?\s*(?:is|are|on))", "comment"), (r"\b(?:dm|message) me\b", "send a message"),
    (r"\bsave (?:this|it)\b", "save"), (r"\b(?:share|send) (?:this|it)\b", "share"),
    (r"\bfollow\b(?!\w)", "follow"), (r"\bsubscribe\b", "subscribe"), (r"\blink in (?:my |the )?bio\b", "open the link in bio"),
    (r"\btag (?:a|someone|your)\b", "tag someone"), (r"\blike (?:this|the) (?:video|reel|short|post)\b", "like"))]
FILLER = {"#viral", "#fyp", "#explore", "#explorepage", "#foryou", "#foryoupage", "#trending", "#instagood", "#love", "#follow",
          "#like4like", "#reels", "#reelsinstagram", "#viralreels", "#instadaily", "#reel", "#shorts", "#instagram"}
TAG = re.compile(r"(?<![\w&])#\w+")
LINK = re.compile(r"https?://\S+|\bwww\.\S+|\b[a-z0-9-]+\.(?:com|co|io|net|org|ai|app|in)/\S*", re.I)
PLAIN = set("the a an and or but if of to in on for with that this it is are was were be been you your i my me we our they them he "
            "she so just not no do did does have has had will can at as by from out up off one all what how why when who its it's "
            "into than then there here about over more most".split())


def spoken(text):
    """The words someone actually says, without [voice directions]."""
    return re.sub(r"\[[^\]\n]{0,60}\]", " ", text or "")


def _number_words(tok):
    m = re.match(r"([$€£₹]?)(\d+)(?:\.(\d+))?(.*)$", tok)
    if not m:
        return 1
    cur, whole, frac, tail = m.groups()
    n, words, year = int(whole[:15]), 0, len(whole) == 4 and not cur and whole[0] in "12"
    if year or (len(whole) == 4 and not cur and int(whole) % 1000):
        words = 2 if int(whole[2:]) in range(0, 20) or int(whole[2:]) % 10 == 0 else 3       # twenty twenty-six
    elif n == 0:
        words = 1
    else:
        while n:
            g = n % 1000
            if g:
                words += (2 if g >= 100 else 0) + (0 if g % 100 == 0 else 1 if g % 100 < 20 or g % 10 == 0 else 1.5)
            n //= 1000
            if n % 1000:
                words += 1
    if frac:
        words += 1 + len(frac)
    return words + (1 if cur else 0) + (1 if tail.startswith("%") else 0)


def count(text):
    """How many words this is out loud."""
    t = re.sub(r"(?<=\d),(?=\d)", "", spoken(text))
    return sum(_number_words(w) if re.match(r"[$€£₹]?\d", w) else 1 for w in WORD.findall(t))


def pauses(text):
    t = 0.0
    for tag in re.findall(r"\[([^\]\n]{0,60})\]", text or ""):
        if "pause" in tag.lower():
            t += 0.4 if "short" in tag.lower() else 1.3 if "long" in tag.lower() else 0.8
    return t


def pace(v):
    try:
        return max(90.0, min(240.0, float(v)))
    except (TypeError, ValueError):
        return float(PACE)


def length(text, wpm=PACE):
    return count(text) / (pace(wpm) / 60.0) + pauses(text)


def words(text):
    return [w.lower().replace("’", "'").strip("'.-") for w in WORD.findall(spoken(text))]


def concrete(text):
    """Numbers and names in a line: the things a viewer could check."""
    t = spoken(text)
    out = [n.strip() for n in NUMBER.findall(t) if n.strip()] + NAME.findall(t)
    return out + [w for w in words(t) if w in SPOKEN]


def stock(text):
    """Phrases that sound written by a machine or a brand. Returns [phrase, plainer words]."""
    out, t = [], spoken(text)
    for f, r, rx in _STOCK:
        if rx.search(t):
            out.append([f, r])
            t = rx.sub(" ", t)
    return out


def formula(text):
    """Which of the 26 shapes a line has, or None."""
    t = spoken(text).strip()
    for i, rx in _MATCH:
        if t and rx.search(t):
            return {"id": i, "name": HOOKS[i]["name"]}
    return None


def opening(text):
    """The first sentence: that's the hook, even when more follows in the same breath."""
    parts = [x for x in re.findall(r"(?:\[[^\]\n]*\]|\d\.\d|[^.!?…])+[.!?…]*", text or "") if words(x)]
    if not parts:
        return text or ""
    return parts[0] if len(words(parts[0])) > 2 or len(parts) == 1 else parts[0] + parts[1]


def _hook_time(say, wpm):
    secs = length(opening(say), wpm)
    if secs <= HOOK_S + 0.3:
        return secs, []
    return secs, [_p("fix" if secs > 4 else "look", "The hook takes %.1f seconds to say" % secs,
                     "About %d words lands before people decide." % int(HOOK_S * pace(wpm) / 60))]


def _p(level, title, detail):
    return {"level": level, "title": title, "detail": detail}


def check_hook(say, card="", wpm=PACE):
    """Problems with a first line. 'fix' costs you viewers for sure; 'look' is worth a second thought."""
    say, card, out = (say or "").strip(), (card or "").strip(), []
    if not say and not card:
        return {"empty": True, "seconds": 0, "words": 0, "problems": [], "formula": None}
    (secs, slow), ws = _hook_time(say, wpm), words(say)
    if say:
        for rx, title, fix in STOPS:
            if rx.search(say):
                out.append(_p("fix", title, fix))
        out += slow
        hit = next((i for i, w in enumerate(ws) if w in STAKES), None)
        if hit is None and not concrete(say):
            out.append(_p("look", "Nothing strange or specific yet", "Say what shouldn't be happening, or add a number or a name."))
        first = next((i for i, w in enumerate(WORD.findall(spoken(say))) if w.lower() in STAKES | SPOKEN or
                      re.match(r"[$€£₹]?\d", w) or NAME.match(w)), None)
        if first is not None and first > 6:
            out.append(_p("look", "The interesting word comes late", "It's word %d. Move it to the front." % (first + 1)))
        if not any(p["level"] == "fix" for p in out):
            low = " ".join(ws)
            w = next((x for x in WEAK if low == x or low.startswith(x + " ")), None)
            if w:
                out.append(_p("look", "It warms up first", "“%s” spends the first second on nothing. Try it without." % w))
    n = len(words(card))
    if n > CARD_WORDS:
        out.append(_p("fix", "The on-screen line has %d words" % n, "Six or fewer. It's read before it's heard."))
    if card and EMOJI.search(card):
        out.append(_p("look", "Emoji in the on-screen line", "At that size there's room for words or an emoji, not both."))
    if say and card and words(say) == words(card):
        out.append(_p("look", "Both lines say the same", "Let the on-screen line be the blunter, shorter one."))
    if say and not card:
        out.append(_p("look", "No on-screen line yet", "Most people see the first frame before they hear it."))
    return {"empty": False, "seconds": round(secs, 1), "words": round(count(say)), "problems": out, "formula": formula(say)}


def split(text, wpm=PACE):
    """One line is one beat. A long paragraph is cut at its sentences."""
    out = []
    for line in (x.strip() for x in (text or "").splitlines()):
        if not line:
            continue
        if length(line, wpm) <= BEAT_S * 1.5:
            out.append(line)
            continue
        buf = ""
        for part in (p.strip() for p in re.findall(r"[^.!?]+[.!?]*", line)):
            if not part:
                continue
            if buf and length(buf + " " + part, wpm) > BEAT_S:
                out.append(buf)
                buf = part
            else:
                buf = (buf + " " + part).strip()
        if buf:
            out.append(buf)
    return out


def check_script(beats, wpm=PACE, target=None, leave_s=None):
    """Times each beat and looks for the places people leave. `leave_s` is when this channel's average viewer stops."""
    rows, t, notes = [], 0.0, []
    beats = [b if isinstance(b, dict) else {"say": str(b)} for b in beats or []]
    for i, b in enumerate(beats):
        d = length(b.get("say"), wpm)
        if not words(b.get("say") or ""):
            d = max(d, 1.5 if (b.get("card") or b.get("shot")) else 0)       # a silent shot still takes time
        r = {"n": i + 1, "start": round(t, 2), "s": round(d, 2), "words": round(count(b.get("say"))), "flags": []}
        if i == 0:
            r["flags"] += _hook_time(b.get("say") or "", wpm)[1]
        if d > BEAT_S * 1.5 or d > BEAT_S + 0.3 and i and not (b.get("shot") or "").strip():
            r["flags"].append(_p("look", "%.1f seconds on one line" % d, "Split it, or change the picture halfway."))
        n = len(words(b.get("card") or ""))
        if n > CARD_WORDS:
            r["flags"].append(_p("look", "%d words on screen" % n, "Six or fewer."))
        rows.append(r)
        t += d
    said = [(i, b.get("say") or "") for i, b in enumerate(beats) if words(b.get("say") or "")]
    if len(said) >= 3:
        run = []
        for i, s in said:
            run = run + [i + 1] if not concrete(s) else []
            if len(run) == 4:
                notes.append(_p("look", "Lines %d to %d have no number or name" % (run[0], run[-1]),
                                "One real detail there keeps it from drifting."))
        qs = [i for i, s in said if "?" in s]
        if qs and qs[0] == said[-1][0] and qs[0] > 0:
            notes.append(_p("look", "Your question comes last", "People who already left never hear it. Try it in the middle."))
        a = {w for w in words(said[0][1]) if w not in PLAIN and len(w) > 2}
        z = {w for w in words(said[-1][1]) if w not in PLAIN and len(w) > 2}
        if not a & z:
            notes.append(_p("look", "The end doesn't point back to the start",
                            "Repeat one word from the hook in the last line, so a replay feels natural."))
        n = sorted({name for _, s in said for rx, name in ASKS if rx.search(s)})
        if len(n) > 1:
            notes.append(_p("look", "It asks for %d things" % len(n), "You ask people to %s. Pick one." % " and ".join(n)))
    st = stock(" \n".join(s for _, s in said))
    if st:
        notes.append(_p("look", "Stock phrases", "; ".join("“%s”%s" % (f, ", say “%s”" % r if r else ", cut it") for f, r in st[:4]) + "."))
    if target and said:
        if t > target * 1.1:
            notes.append(_p("look", "%d seconds over" % round(t - target), "Cut about %d words." % round((t - target) * pace(wpm) / 60)))
        elif t < target * 0.75:
            notes.append(_p("info", "%d seconds short of your target" % round(target - t), "Short is usually fine."))
    heard = None
    if leave_s and rows and t > leave_s:
        heard = next((r["n"] for r in reversed(rows) if r["start"] < leave_s), 1)
    return {"seconds": round(t, 1), "words": round(sum(count(b.get("say")) for b in beats)), "beats": rows, "notes": notes,
            "average_leaves_s": leave_s, "average_hears_beat": heard}


def check_caption(text, phrases=()):
    """What shows before 'more', and the few caption rules that are worth checking."""
    t, out = (text or "").strip(), []
    if not t:
        return {"empty": True, "visible": "", "cut": False, "checks": [], "characters": 0, "hashtags": 0}
    first, seen, tags = t.split("\n")[0].strip(), t[:VISIBLE], TAG.findall(t)
    if len(t) > CAPTION_MAX:
        out.append(_p("fix", "Too long", "%d characters. The limit is 2,200." % len(t)))
    if first[:1] in "#@":
        out.append(_p("fix", "It opens on a %s" % ("hashtag" if first[0] == "#" else "mention"), "That's the one line everybody sees. Give it a sentence."))
    if not concrete(seen) and not any(w in STAKES for w in words(seen)):
        out.append(_p("look", "No number or name before “more”", "Put the number or the name in the first line."))
    if len(tags) > TAGS_MAX:
        out.append(_p("fix", "%d hashtags" % len(tags), "Instagram allows 5."))
    gen = [x for x in tags if x.lower() in FILLER]
    if gen:
        out.append(_p("look", "Hashtags that say nothing", "%s could be on any video. Use the topic instead." % " ".join(gen[:3])))
    if len(t) > VISIBLE and tags and len(tags) <= TAGS_MAX and TAG.search(seen) and first[:1] != "#":
        out.append(_p("look", "A hashtag sits before “more”", "Move hashtags to the last line."))
    if LINK.search(t):
        out.append(_p("look", "A link that can't be tapped", "Instagram doesn't make caption links clickable. Put it in your bio."))
    asks = [n for rx, n in ASKS if rx.search(t)]
    if len(asks) > 1:
        out.append(_p("look", "%d things to do" % len(asks), "It asks people to %s. One ask works better." % " and ".join(asks)))
    elif not asks and "?" not in t:
        out.append(_p("look", "Nothing to do next", "End with one ask: a question, a save or a follow."))
    if len(EMOJI.findall(t)) * 100 / len(t) > 4:
        out.append(_p("look", "A lot of emoji", "They read as decoration."))
    ph = [p.strip() for p in phrases or [] if p and p.strip()]
    miss = [p for p in ph if p.lower() not in t.lower()]
    if miss:
        out.append(_p("look", "Search words missing", "Work in “%s” as part of a normal sentence." % "”, “".join(miss[:3])))
    st = stock(t)
    if st:
        out.append(_p("look", "Stock phrases", "; ".join("“%s”%s" % (f, ", say “%s”" % r if r else ", cut it") for f, r in st[:4]) + "."))
    return {"empty": False, "visible": seen, "cut": len(t) > VISIBLE, "checks": out, "characters": len(t), "hashtags": len(tags)}


def full(body):
    """The whole video: the hook you picked, then the lines after it."""
    hs = body.get("hooks") or [{}]
    h = hs[min(body.get("pick") or 0, len(hs) - 1)]
    return [{"say": h.get("say") or "", "card": h.get("card") or "", "shot": ""}] + list(body.get("beats") or [])


def review(body, leave_s=None):
    """Everything the writing desk shows about one script."""
    wpm = pace(body.get("pace"))
    hooks = [check_hook(x.get("say"), x.get("card"), wpm) for x in body.get("hooks") or []]
    sc = check_script(full(body), wpm, body.get("target"), leave_s)
    cap = check_caption(body.get("caption"), re.split(r"[,\n]", body.get("search") or ""))
    used = [x["formula"]["id"] for x in hooks if x.get("formula")]
    return {"pace": wpm, "hooks": hooks, "script": sc, "caption": cap, "same_shape": len(used) == 3 and len(set(used)) == 1}


# ------------------------------------------------------------------ the guide Claude reads
def hook_list():
    return [{"id": x["id"], "name": x["name"], "shape": x["template"], "example": x["example"], "on_screen": x["on_screen"],
             "good_for": x["best_for"], "trap": x["trap"], "needs_their_own_story": x["own_story"],
             "fits_explainers": x["id"] in DATA["fits_explainers"]} for x in DATA["hooks"]]


GUIDE = {
    "hooks": "Write three hooks from three different formulas, never three rewrites of one. Each has two lines: what is said (about 8 "
             "words, under 3 seconds) and what is on screen at the first frame (6 words or fewer, blunter). Open on the sentence you "
             "would normally reach at second six: no greeting, no announcement. Put the strange thing or the number in the first four "
             "words. Say what only this video can say. Formulas marked needs_their_own_story are only for something that really "
             "happened to the user: ask, never invent. The first frame moves.",
    "script": "0 to 2 s: the hook. 2 to 7 s: why it matters to the viewer, one line. Then one idea per beat, and the picture changes on "
              "every beat, at the latest every 4 seconds. Something concrete at least every third line. Pay off what the hook promised "
              "before halfway, and place the strongest moment before the second where this channel's average viewer leaves. If there is a "
              "question for the comments, put it mid-video. The last line repeats a word from the hook. One ask in total. One idea per "
              "video: two ideas are two videos. Short spoken lines with contractions. Numbers instead of adjectives. On-screen text stays "
              "roughly between y 270 and 1400 and x 70 and 850 on a 1080 by 1920 frame, because buttons and the caption cover the rest.",
    "caption": "The video already has the hook, so the caption carries the context, the words people search for and one ask. About 125 "
               "characters show before 'more', and that part has to stand alone. Put two or three phrases people really type into normal "
               "sentences. Up to 5 specific hashtags on the last line, or none; generic ones do nothing. Links in captions can't be tapped.",
    "reading_results": "Judge a video against this channel's own usual, never by raw views. 3x or more is a hit worth copying, 1.5x is good, "
                       "under that is a normal day. Then in this order: lost in the first 3 seconds grades the hook; average watch grades the "
                       "middle; shares per view or per account reached is the strongest sign people valued it; followers per view grades the "
                       "page. Day and time come last and are almost never the cause. Good views with few follows is a page problem, not a "
                       "failed video. Few views with a weak opening is a hook problem. With fewer than 8 videos, call any pattern weak.",
    "page": "The page answers one question for someone who came from one video: is there more of this, and is it for me? Fix in this order: "
            "the name field (30 characters on Instagram, and search reads it, so use the name plus what the channel is about), the first line "
            "of the bio (who it's for and what they get), three pinned videos (the best one, the clearest one, the best introduction), readable "
            "covers, one link. The app can see the name, bio, link and how recently they posted. It can't see pinned videos, covers, highlights "
            "or stories: ask the user about those.",
    "week": "Three to five videos a week, never two of the same kind in a row: something that happened with a number, something useful to know, "
            "an opinion that could annoy someone, a story. Give an angle for each, not a topic. Build at least half from what already worked here.",
    "reuse": "From one long source take what stands alone: claims, numbers, stories, how-it-really-works moments, mistakes. Each becomes its own "
             "video with a different hook formula. Never 'as I said in my last video'. If there is footage, use the real clip.",
    "carousel": "For ideas with steps that people re-read. 6 to 10 slides at 1080 by 1350: a cover of 6 words or fewer, why it matters, one idea "
                "per slide (25 words at most), a recap people screenshot, one ask. This app posts videos only, so the user uploads slides themselves.",
    "stories": "For people who already follow. 3 to 7 frames: something happening today, the content, one sticker around frame 4, the outcome. "
               "Answers in a question box are hooks in the audience's own words. This app can't post stories.",
}


def rank_examples(rows):
    """Videos from other channels, as the user typed them in: how far each beat that channel's own usual."""
    out = []
    for r in rows[:60]:
        v, m = float(r.get("views") or 0), float(r.get("usual_views") or 0)
        if v <= 0 or m <= 0:
            continue
        h = str(r.get("hook") or "")[:300]
        out.append({"channel": str(r.get("channel") or "")[:80], "hook": h, "views": int(v), "times_usual": round(v / m, 1),
                    "formula": formula(h), "signal": "hit" if v / m >= 3 else "good" if v / m >= 1.5 else "normal day"})
    return sorted(out, key=lambda x: -x["times_usual"])
