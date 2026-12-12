"""tiny sqlite key/value store for the last good response from each source"""
import json
import sqlite3
import threading
from datetime import datetime
from typing import Any

from app.config import get_settings


class Cache:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.conn.execute("create table if not exists cache (key text primary key, data text not null, fetched_at text not null)")
            self.conn.commit()

    def get(self, key: str) -> tuple[Any, datetime] | None:
        with self.lock:
            row = self.conn.execute("select data, fetched_at from cache where key = ?", (key,)).fetchone()
        if not row:
            return None
        return json.loads(row[0]), datetime.fromisoformat(row[1])

    def put(self, key: str, data: Any, fetched_at: datetime) -> None:
        with self.lock:
            self.conn.execute("insert or replace into cache (key, data, fetched_at) values (?, ?, ?)",
                              (key, json.dumps(data), fetched_at.isoformat()))
            self.conn.commit()


_cache: Cache | None = None


def get_cache() -> Cache:
    global _cache
    if _cache is None:
        _cache = Cache(get_settings().sqlite_path)
    return _cache


def reset_cache() -> None:
    global _cache
    _cache = None
