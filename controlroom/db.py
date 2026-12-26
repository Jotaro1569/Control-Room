"""SQLite storage. Sample data and real data live in two separate files so they can never mix."""
import json
import sqlite3
import threading
import time
from contextlib import contextmanager

from . import paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
  id TEXT PRIMARY KEY, platform TEXT, ext_id TEXT, name TEXT, handle TEXT, avatar TEXT, url TEXT,
  followers INTEGER, total_views INTEGER, media_count INTEGER, login TEXT, can_post INTEGER DEFAULT 0,
  added_at REAL, synced_at REAL, sync_state TEXT DEFAULT 'new', sync_error TEXT, extra TEXT DEFAULT '{}');
CREATE TABLE IF NOT EXISTS items(
  id TEXT PRIMARY KEY, account_id TEXT, platform TEXT, ext_id TEXT, title TEXT, caption TEXT, url TEXT,
  thumb TEXT, published_at REAL, duration_s REAL, format TEXT, privacy TEXT, views INTEGER, likes INTEGER,
  comments INTEGER, stats TEXT DEFAULT '{}', retention TEXT, traffic TEXT, daily TEXT, comment_sample TEXT,
  notes TEXT DEFAULT '{}', fetched_at REAL);
CREATE INDEX IF NOT EXISTS items_acc ON items(account_id, published_at DESC);
CREATE TABLE IF NOT EXISTS snapshots(item_id TEXT, ts REAL, views INTEGER, likes INTEGER, comments INTEGER,
  PRIMARY KEY(item_id, ts));
CREATE TABLE IF NOT EXISTS days(account_id TEXT, day TEXT, metrics TEXT, PRIMARY KEY(account_id, day));
CREATE TABLE IF NOT EXISTS media(
  id TEXT PRIMARY KEY, name TEXT, path TEXT, size INTEGER, sha256 TEXT, info TEXT, added_at REAL);
CREATE TABLE IF NOT EXISTS posts(
  id TEXT PRIMARY KEY, author TEXT, media_id TEXT, body TEXT, state TEXT, results TEXT DEFAULT '{}',
  created_at REAL, updated_at REAL);
CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, title TEXT, session TEXT, created_at REAL, updated_at REAL);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT, role TEXT, text TEXT, meta TEXT DEFAULT '{}', ts REAL);
CREATE TABLE IF NOT EXISTS scripts(
  id TEXT PRIMARY KEY, author TEXT, account_id TEXT, item_id TEXT, body TEXT, previous TEXT, created_at REAL,
  updated_at REAL, claude_at REAL);
CREATE TABLE IF NOT EXISTS followers(account_id TEXT, day TEXT, n INTEGER, PRIMARY KEY(account_id, day));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
"""
JSON_COLS = {"extra", "stats", "retention", "traffic", "daily", "comment_sample", "notes", "metrics", "info",
             "body", "results", "meta", "previous"}


class DB:
    def __init__(self, workspace):
        self.workspace = workspace
        self.path = paths.home() / ("sample.db" if workspace == "sample" else "channels.db")
        self.lock = threading.RLock()
        self.cx = sqlite3.connect(str(self.path), check_same_thread=False, timeout=15)
        self.cx.row_factory = sqlite3.Row
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute("PRAGMA secure_delete=ON")
        self.cx.executescript(SCHEMA)
        self.cx.commit()

    @contextmanager
    def tx(self):
        with self.lock:
            try:
                yield self.cx
                self.cx.commit()
            except BaseException:
                self.cx.rollback()
                raise

    @staticmethod
    def _row(r):
        d = dict(r)
        for k in JSON_COLS & d.keys():
            if d[k] is not None:
                d[k] = json.loads(d[k])
        return d

    def all(self, sql, *args):
        with self.lock:
            return [self._row(r) for r in self.cx.execute(sql, args).fetchall()]

    def one(self, sql, *args):
        rows = self.all(sql, *args)
        return rows[0] if rows else None

    def run(self, sql, *args):
        with self.tx() as cx:
            return cx.execute(sql, args)

    def upsert(self, table, row, key="id"):
        keys = key if isinstance(key, tuple) else (key,)
        row = {k: json.dumps(v, ensure_ascii=False) if k in JSON_COLS and v is not None else v
               for k, v in row.items()}
        cols = list(row)
        sets = ",".join("%s=excluded.%s" % (c, c) for c in cols if c not in keys)
        sql = "INSERT INTO %s(%s) VALUES(%s) ON CONFLICT(%s) DO %s" % (
            table, ",".join(cols), ",".join("?" * len(cols)), ",".join(keys),
            "UPDATE SET " + sets if sets else "NOTHING")
        with self.tx() as cx:
            cx.execute(sql, [row[c] for c in cols])

    def setting(self, key, default=None):
        r = self.one("SELECT value FROM settings WHERE key=?", key)
        return json.loads(r["value"]) if r else default

    def set_setting(self, key, value):
        self.run("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 key, json.dumps(value))

    def forget_account(self, account_id):
        """Everything the app holds about one account, gone in one step."""
        with self.tx() as cx:
            cx.execute("DELETE FROM snapshots WHERE item_id IN (SELECT id FROM items WHERE account_id=?)", (account_id,))
            for t in ("items", "days", "followers"):
                cx.execute("DELETE FROM %s WHERE account_id=?" % t, (account_id,))
            cx.execute("UPDATE scripts SET item_id=NULL WHERE item_id NOT IN (SELECT id FROM items)")
            cx.execute("DELETE FROM settings WHERE key=?", ("voice:" + account_id,))
            cx.execute("DELETE FROM accounts WHERE id=?", (account_id,))

    def count_followers(self, account_id, n):
        """One count a day, kept on this PC. Instagram doesn't say which Reel a follower came from."""
        if n is not None:
            self.run("INSERT INTO followers VALUES(?,?,?) ON CONFLICT(account_id,day) DO UPDATE SET n=excluded.n",
                     account_id, time.strftime("%Y-%m-%d"), int(n))

    def prune(self, days=30):
        """YouTube's API rules: copies of its data are refreshed or deleted within 30 days."""
        cut = time.time() - days * 86400
        with self.tx() as cx:
            cx.execute("DELETE FROM snapshots WHERE ts<? AND item_id LIKE 'yt:%'", (cut,))
            cx.execute("DELETE FROM items WHERE platform='youtube' AND fetched_at<?", (cut,))
            cx.execute("DELETE FROM days WHERE account_id IN (SELECT id FROM accounts WHERE platform='youtube' "
                       "AND synced_at<?)", (cut,))
