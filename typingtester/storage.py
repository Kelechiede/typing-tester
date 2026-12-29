"""SQLite persistence with bcrypt-hashed passwords. No plaintext, no CSV."""
from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import bcrypt

from .engine import Result, level_for

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,20}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY,
    username   TEXT NOT NULL UNIQUE COLLATE NOCASE,
    pw_hash    BLOB NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    played_at   TEXT NOT NULL DEFAULT (datetime('now')),
    mode        TEXT NOT NULL,
    duration    REAL NOT NULL CHECK (duration >= 0),
    wpm         REAL NOT NULL CHECK (wpm >= 0),
    accuracy    REAL NOT NULL CHECK (accuracy BETWEEN 0 AND 100),
    points      INTEGER NOT NULL CHECK (points >= 0),
    chars_typed INTEGER NOT NULL,
    errors      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, played_at);
CREATE TABLE IF NOT EXISTS key_stats (
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    key      TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    errors   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, key)
);
"""


class ValidationError(ValueError):
    """Bad username or password."""


class UserExists(ValidationError):
    """Username already taken."""


@dataclass(frozen=True)
class User:
    id: int
    username: str


def default_db_path() -> Path:
    env = os.environ.get("TYPING_TESTER_DB")
    if env:
        return Path(env)
    folder = Path.home() / ".typing-tester"
    folder.mkdir(exist_ok=True)
    return folder / "typing.db"


class Storage:
    def __init__(self, path: str | Path = ":memory:", bcrypt_rounds: int = 12) -> None:
        self._rounds = bcrypt_rounds
        self.db = sqlite3.connect(str(path))
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    # -- accounts ---------------------------------------------------------
    def create_user(self, username: str, password: str) -> User:
        username = username.strip()
        if not USERNAME_RE.match(username):
            raise ValidationError("Username must be 3-20 letters, digits, '.', '_' or '-'.")
        if not 6 <= len(password) <= 72 or len(password.encode()) > 72:
            raise ValidationError("Password must be 6-72 characters.")
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt(self._rounds))
        try:
            with self.db:
                cur = self.db.execute(
                    "INSERT INTO users (username, pw_hash) VALUES (?, ?)", (username, hashed)
                )
        except sqlite3.IntegrityError:
            raise UserExists("That username is already taken.") from None
        return User(cur.lastrowid, username)

    def authenticate(self, username: str, password: str) -> User | None:
        row = self.db.execute(
            "SELECT id, username, pw_hash FROM users WHERE username = ?", (username.strip(),)
        ).fetchone()
        if row is None or len(password.encode()) > 72:
            return None
        if bcrypt.checkpw(password.encode(), row["pw_hash"]):
            return User(row["id"], row["username"])
        return None

    # -- results ----------------------------------------------------------
    def save_result(self, user_id: int, r: Result) -> int:
        with self.db:
            cur = self.db.execute(
                "INSERT INTO sessions (user_id, mode, duration, wpm, accuracy, points,"
                " chars_typed, errors) VALUES (?,?,?,?,?,?,?,?)",
                (user_id, r.mode, r.duration, r.wpm, r.accuracy, r.points, r.chars_typed, r.errors),
            )
            for key, attempts in r.key_attempts.items():
                self.db.execute(
                    "INSERT INTO key_stats (user_id, key, attempts, errors) VALUES (?,?,?,?)"
                    " ON CONFLICT(user_id, key) DO UPDATE SET"
                    " attempts = attempts + excluded.attempts, errors = errors + excluded.errors",
                    (user_id, key, attempts, r.key_errors.get(key, 0)),
                )
        return cur.lastrowid

    def history(self, user_id: int, limit: int = 50) -> list[sqlite3.Row]:
        """Most recent sessions, returned oldest-first (ready to plot)."""
        rows = self.db.execute(
            "SELECT * FROM sessions WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, limit)
        ).fetchall()
        return rows[::-1]

    def totals(self, user_id: int) -> dict:
        row = self.db.execute(
            "SELECT COUNT(*) AS tests, COALESCE(SUM(points),0) AS points,"
            " COALESCE(MAX(wpm),0) AS best_wpm, COALESCE(ROUND(AVG(accuracy),1),0) AS avg_accuracy"
            " FROM sessions WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        out = dict(row)
        out["level"] = level_for(out["points"])
        return out

    def leaderboard(self, limit: int = 10, mode: str | None = None) -> list[dict]:
        """Best result per player, ranked by best points, then best WPM."""
        sql = (
            "SELECT u.username AS player, MAX(s.points) AS best_points, MAX(s.wpm) AS best_wpm,"
            " ROUND(AVG(s.accuracy),1) AS avg_accuracy, COUNT(*) AS tests"
            " FROM sessions s JOIN users u ON u.id = s.user_id"
        )
        params: list = []
        if mode:
            sql += " WHERE s.mode = ?"
            params.append(mode)
        sql += " GROUP BY u.id ORDER BY best_points DESC, best_wpm DESC, player LIMIT ?"
        params.append(limit)
        return [dict(r) for r in self.db.execute(sql, params).fetchall()]

    def key_stats(self, user_id: int, min_attempts: int = 5) -> list[dict]:
        """Keys with the highest error rate first (needs a few attempts to count)."""
        rows = self.db.execute(
            "SELECT key, attempts, errors, 1.0 * errors / attempts AS error_rate"
            " FROM key_stats WHERE user_id = ? AND attempts >= ?"
            " ORDER BY error_rate DESC, attempts DESC",
            (user_id, min_attempts),
        ).fetchall()
        return [dict(r) for r in rows]
