import sqlite3

import pytest

from typingtester.engine import Result
from typingtester.storage import Storage, UserExists, ValidationError


@pytest.fixture
def db():
    s = Storage(":memory:", bcrypt_rounds=4)  # low cost: fast tests
    yield s
    s.close()


def make_result(wpm=50.0, acc=95.0, mode="time-30", keys=None):
    keys = keys or {"a": 10, "b": 10}
    return Result(
        mode=mode, duration=30, wpm=wpm, gross_wpm=wpm, accuracy=acc,
        points=round(wpm * acc / 100), chars_typed=100, correct_chars=95, errors=5,
        key_attempts=dict(keys), key_errors={"a": 2},
    )


def test_register_and_login(db):
    u = db.create_user("kelechi", "s3cret!")
    assert db.authenticate("kelechi", "s3cret!") == u
    assert db.authenticate("KELECHI", "s3cret!") == u  # usernames are case-insensitive
    assert db.authenticate("kelechi", "wrong") is None
    assert db.authenticate("nobody", "s3cret!") is None


def test_passwords_are_hashed_never_plaintext(db):
    db.create_user("ada_l", "hunter22")
    stored = db.db.execute("SELECT pw_hash FROM users").fetchone()[0]
    assert b"hunter22" not in stored
    assert stored.startswith(b"$2")  # bcrypt


def test_password_with_comma_works(db):
    db.create_user("comma", "a,b,c,d,e")  # broke the old CSV format
    assert db.authenticate("comma", "a,b,c,d,e")


def test_duplicate_and_invalid_users(db):
    db.create_user("sam", "password1")
    with pytest.raises(UserExists):
        db.create_user("SAM", "password2")
    for bad in ("", "ab", "has space", "x" * 21, "semi;colon"):
        with pytest.raises(ValidationError):
            db.create_user(bad, "password1")
    with pytest.raises(ValidationError):
        db.create_user("shortpw", "123")
    with pytest.raises(ValidationError):
        db.create_user("longpw", "x" * 73)


def test_save_history_and_totals(db):
    u = db.create_user("joanna", "password1")
    db.save_result(u.id, make_result(40, 90))
    db.save_result(u.id, make_result(60, 98))
    hist = db.history(u.id)
    assert [round(h["wpm"]) for h in hist] == [40, 60]  # oldest first
    t = db.totals(u.id)
    assert t["tests"] == 2 and t["best_wpm"] == 60 and t["avg_accuracy"] == 94.0
    assert t["level"] >= 1


def test_database_rejects_impossible_accuracy(db):
    u = db.create_user("joanna", "password1")
    with pytest.raises(sqlite3.IntegrityError):
        db.save_result(u.id, make_result(acc=150))


def test_leaderboard_is_ranked_by_points_then_wpm(db):
    a = db.create_user("alpha", "password1")
    b = db.create_user("bravo", "password1")
    c = db.create_user("charlie", "password1")
    db.save_result(a.id, make_result(50, 90))
    db.save_result(b.id, make_result(80, 99))
    db.save_result(b.id, make_result(10, 50))
    db.save_result(c.id, make_result(70, 99, mode="time-60"))
    board = db.leaderboard()
    assert [r["player"] for r in board] == ["bravo", "charlie", "alpha"]
    assert all(0 <= r["avg_accuracy"] <= 100 for r in board)
    assert [r["player"] for r in db.leaderboard(mode="time-60")] == ["charlie"]
    assert len(db.leaderboard(limit=1)) == 1


def test_key_stats_accumulate_and_rank(db):
    u = db.create_user("keys", "password1")
    db.save_result(u.id, make_result(keys={"a": 10, "b": 10}))
    db.save_result(u.id, make_result(keys={"a": 10, "b": 10}))
    stats = db.key_stats(u.id)
    assert stats[0]["key"] == "a" and stats[0]["attempts"] == 20 and stats[0]["errors"] == 4
    assert db.key_stats(u.id, min_attempts=100) == []


def test_users_are_isolated(db):
    a = db.create_user("alpha", "password1")
    b = db.create_user("bravo", "password1")
    db.save_result(a.id, make_result())
    assert db.history(b.id) == [] and db.totals(b.id)["tests"] == 0
