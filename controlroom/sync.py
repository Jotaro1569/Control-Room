"""Keeps your numbers fresh while the app is open. One worker per account, never two at once."""
import logging
import threading
import time

from . import instagram, youtube
from .net import ApiError

log = logging.getLogger("controlroom")
EVERY = 30 * 60
_live = {}
_lock = threading.RLock()

WORDS = {
    ("youtube", "expired"): "Your YouTube sign-in has ended. Reconnect this channel.",
    ("instagram", "expired"): "Your Instagram token has ended. Generate a new one and add it again.",
    ("youtube", "quota"): "YouTube's daily limit for your app is used up. It resets at midnight Pacific time. "
                          "The numbers below are from the last refresh.",
    ("instagram", "quota"): "Instagram asked the app to slow down. It tries again within the hour.",
    ("youtube", "disabled"): "One of the YouTube APIs isn't turned on in your Google project. Turn on the YouTube Data "
                             "API v3 and the YouTube Analytics API, then refresh.",
    ("youtube", "scope"): "This sign-in is missing a permission. Reconnect and leave every box ticked.",
    ("instagram", "scope"): "This token is missing a permission. Generate a new one with insights, comments and "
                            "publishing included.",
}


def explain(platform, e):
    return WORDS.get((platform, e.kind), e.message)


def live(account_id):
    return _live.get(account_id)


def start(db, account_id, wait=False):
    acc = db.one("SELECT * FROM accounts WHERE id=?", account_id)
    if not acc or db.workspace == "sample":
        return False
    with _lock:
        if account_id in _live:
            return False
        _live[account_id] = "Starting"
    t = threading.Thread(target=_run, args=(db, acc), daemon=True)
    t.start()
    if wait:
        t.join()
    return True


def _run(db, acc):
    aid = acc["id"]

    def progress(s):
        _live[aid] = s

    state, err = "ok", None
    try:
        (youtube if acc["platform"] == "youtube" else instagram).sync(db, acc, progress)
    except ApiError as e:
        state, err = e.kind, explain(acc["platform"], e)
        log.warning("refresh of %s stopped: %s", aid, e.kind)
    except Exception:
        state, err = "bad", "Something in the reply wasn't what this app expected. The last good numbers are kept."
        log.exception("refresh of %s failed", aid)
    finally:
        try:
            db.run("UPDATE accounts SET sync_state=?, sync_error=? WHERE id=?", state, err, aid)
        finally:
            _live.pop(aid, None)


def loop(db):
    while True:
        try:
            for a in db.all("SELECT id,synced_at,sync_state FROM accounts"):
                due = time.time() - (a["synced_at"] or 0) > EVERY
                if due and a["sync_state"] not in ("expired", "scope", "disabled"):
                    start(db, a["id"], wait=True)
            db.prune()
        except Exception:
            log.exception("background refresh")
        time.sleep(60)
