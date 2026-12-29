import random

import pytest

from typingtester import engine
from typingtester.engine import TypingSession


class FakeClock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


def type_all(session, text):
    for ch in text:
        session.type_char(ch)


# ---- metrics -------------------------------------------------------------
def test_accuracy_is_always_percent():
    assert engine.accuracy("abc", "abc") == 100.0
    assert engine.accuracy("abx", "abc") == pytest.approx(66.7)
    assert engine.accuracy("", "abc") == 0.0
    assert 0 <= engine.accuracy("zzzz", "abcd") <= 100


def test_net_wpm_uses_five_chars_per_word():
    text = "a" * 300  # 300 correct chars = 60 words
    assert engine.net_wpm(text, text, 60) == 60.0
    assert engine.net_wpm(text, text, 30) == 120.0


def test_net_wpm_ignores_wrong_characters():
    assert engine.net_wpm("a" * 100 + "x" * 100, "a" * 200, 60) == 20.0


def test_short_durations_do_not_explode():
    assert engine.net_wpm("abcde", "abcde", 0.0) == 60.0  # clamped to a 1-second minimum, not infinity


def test_points_and_levels_are_sane():
    assert engine.points(60, 95) == 57
    assert engine.points(0, 100) == 0
    assert engine.level_for(0) == 1
    assert engine.level_for(57) == 2
    assert engine.level_for(10_000) < 30  # the old app reached level 575
    assert engine.level_for(100) <= engine.level_for(5000)


# ---- passages -----------------------------------------------------------
def test_bundled_sentences_are_clean():
    s = engine.load_sentences()
    assert len(s) >= 80
    assert len(s) == len(set(s)), "duplicate sentences"
    assert all(x == x.strip() and 20 <= len(x) <= 130 for x in s)
    assert all(x[-1] in ".!?" for x in s)


def test_passage_length_and_shuffle():
    s = engine.load_sentences()
    p1 = engine.build_passage(s, 500, random.Random(1))
    p2 = engine.build_passage(s, 500, random.Random(2))
    assert len(p1) >= 500
    assert p1 != p2


def test_passage_reuses_sentences_when_pool_is_small():
    p = engine.build_passage(["Hello there."], 100)
    assert len(p) >= 100


def test_word_passage_has_exact_word_count():
    assert len(engine.build_word_passage(engine.load_sentences(), 25).split()) == 25


def test_empty_pool_raises():
    with pytest.raises(ValueError):
        engine.build_passage([], 10)


# ---- session ------------------------------------------------------------
def test_perfect_run():
    clock = FakeClock()
    target = "hello world"
    s = TypingSession(target, mode="words-2", clock=clock)
    type_all(s, "hello")
    clock.advance(6)
    type_all(s, " world")
    r = s.finish()
    assert r.accuracy == 100.0 and r.errors == 0 and r.chars_typed == 11
    assert r.wpm == pytest.approx(11 / 5 / (6 / 60), abs=0.1)
    assert s.is_over()


def test_errors_and_backspace():
    clock = FakeClock()
    s = TypingSession("cat", clock=clock)
    s.type_char("x")
    s.backspace()
    s.type_char("c")
    assert s.typed_text == "c"
    assert s.key_errors["c"] == 1 and s.key_attempts["c"] == 2


def test_time_limit_ends_the_test_and_ignores_late_keys():
    clock = FakeClock()
    s = TypingSession("a" * 500, time_limit=15, clock=clock)
    type_all(s, "aaaa")
    clock.advance(20)
    assert s.is_over()
    assert s.type_char("a") is False
    r = s.finish()
    assert r.duration == 15 and r.chars_typed == 4


def test_finish_is_idempotent_so_results_never_duplicate():
    clock = FakeClock()
    s = TypingSession("ab", clock=clock)
    type_all(s, "ab")
    first = s.finish()
    clock.advance(30)
    assert s.finish() is first


def test_nothing_typed_gives_zero_result():
    r = TypingSession("abc").finish()
    assert r.wpm == 0 and r.accuracy == 0 and r.points == 0


def test_typing_past_the_end_is_ignored():
    s = TypingSession("ab")
    type_all(s, "abcd")
    assert s.typed_text == "ab"


def test_wpm_series_has_one_sample_per_second():
    clock = FakeClock()
    s = TypingSession("a" * 200, time_limit=60, clock=clock)
    for _ in range(5):
        type_all(s, "aaaa")
        clock.advance(1)
    assert len(s.finish().wpm_series) >= 4


def test_empty_target_rejected():
    with pytest.raises(ValueError):
        TypingSession("")


def test_unrealistic_speed_is_flagged():
    clock = FakeClock()
    s = TypingSession("a" * 200, clock=clock)
    type_all(s, "a" * 200)  # 200 chars in zero time (a paste or a script)
    assert not engine.is_plausible(s.finish())
    clock2 = FakeClock()
    s2 = TypingSession("a" * 100, clock=clock2)
    type_all(s2, "a" * 50)
    clock2.advance(30)
    type_all(s2, "a" * 50)
    assert engine.is_plausible(s2.finish())
