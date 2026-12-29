"""Pure typing-test logic: passages, metrics and a keystroke-driven session.

Nothing in this module touches the GUI, the database or the real clock
(the clock is injected), so every rule here is unit-tested.
"""
from __future__ import annotations

import math
import random
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

DATA_FILE = Path(__file__).parent / "data" / "sentences.txt"
MIN_SECONDS = 1.0  # avoids absurd WPM spikes from sub-second tests
MAX_REALISTIC_WPM = 300  # faster than this means pasted or scripted input: not saved


# --------------------------------------------------------------------------
# Passages
# --------------------------------------------------------------------------
def load_sentences(path: Path = DATA_FILE) -> list[str]:
    """Read sentences, skipping blank lines and '#' comments, removing duplicates."""
    lines = [ln.strip() for ln in Path(path).read_text(encoding="utf-8").splitlines()]
    return list(dict.fromkeys(ln for ln in lines if ln and not ln.startswith("#")))


def build_passage(sentences: list[str], min_chars: int, rng: random.Random | None = None) -> str:
    """Shuffle the sentences and join them until the passage is >= min_chars long."""
    pool = list(dict.fromkeys(sentences))
    if not pool:
        raise ValueError("no sentences available")
    rng = rng or random.Random()
    rng.shuffle(pool)
    out: list[str] = []
    total = i = 0
    while total < min_chars:
        if i >= len(pool):
            rng.shuffle(pool)
            i = 0
        out.append(pool[i])
        total += len(pool[i]) + 1
        i += 1
    return " ".join(out)


def build_word_passage(sentences: list[str], n_words: int, rng: random.Random | None = None) -> str:
    """A passage of exactly n_words words (for word-count mode)."""
    text = build_passage(sentences, n_words * 8, rng)
    words = text.split()
    while len(words) < n_words:  # extremely short sentence lists
        words += build_passage(sentences, n_words * 8, rng).split()
    return " ".join(words[:n_words])


# --------------------------------------------------------------------------
# Metrics (accuracy is ALWAYS 0-100)
# --------------------------------------------------------------------------
def count_correct(typed: str, target: str) -> int:
    return sum(1 for t, g in zip(typed, target) if t == g)


def accuracy(typed: str, target: str) -> float:
    if not typed:
        return 0.0
    return round(100.0 * count_correct(typed, target) / len(typed), 1)


def net_wpm(typed: str, target: str, seconds: float) -> float:
    """Net WPM = correct characters / 5 / minutes (the standard 5-char word)."""
    minutes = max(seconds, MIN_SECONDS) / 60.0
    return round(count_correct(typed, target) / 5.0 / minutes, 1)


def gross_wpm(typed: str, seconds: float) -> float:
    minutes = max(seconds, MIN_SECONDS) / 60.0
    return round(len(typed) / 5.0 / minutes, 1)


def points(wpm: float, acc: float) -> int:
    """Points for one test: net WPM scaled by accuracy (60 WPM at 95% = 57)."""
    return round(wpm * acc / 100.0)


def is_plausible(result: "Result") -> bool:
    return result.wpm <= MAX_REALISTIC_WPM


def level_for(total_points: int) -> int:
    """Level grows with the square root of lifetime points, so it never explodes."""
    return 1 + int(math.sqrt(max(total_points, 0) / 50.0))


# --------------------------------------------------------------------------
# Session
# --------------------------------------------------------------------------
@dataclass
class Result:
    mode: str
    duration: float
    wpm: float
    gross_wpm: float
    accuracy: float
    points: int
    chars_typed: int
    correct_chars: int
    errors: int
    key_attempts: dict[str, int] = field(default_factory=dict)
    key_errors: dict[str, int] = field(default_factory=dict)
    wpm_series: list[float] = field(default_factory=list)


class TypingSession:
    """One typing test. Feed it keystrokes; ask it for live stats or a Result."""

    def __init__(
        self,
        target: str,
        time_limit: float | None = None,
        mode: str = "free",
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not target:
            raise ValueError("target text must not be empty")
        self.target = target
        self.time_limit = time_limit
        self.mode = mode
        self._clock = clock
        self.typed: list[str] = []
        self.key_attempts: Counter[str] = Counter()
        self.key_errors: Counter[str] = Counter()
        self._started: float | None = None
        self._ended: float | None = None
        self._result: Result | None = None
        self._series: list[float] = []

    # -- state ------------------------------------------------------------
    @property
    def started(self) -> bool:
        return self._started is not None

    @property
    def typed_text(self) -> str:
        return "".join(self.typed)

    def _raw_elapsed(self) -> float:
        if self._started is None:
            return 0.0
        end = self._ended if self._ended is not None else self._clock()
        return end - self._started

    def elapsed(self) -> float:
        raw = self._raw_elapsed()
        return min(raw, self.time_limit) if self.time_limit else raw

    def time_left(self) -> float | None:
        if self.time_limit is None:
            return None
        return max(0.0, self.time_limit - self.elapsed())

    def is_over(self) -> bool:
        if self._result is not None:
            return True
        if len(self.typed) >= len(self.target):
            return True
        return bool(self.time_limit) and self.started and self._raw_elapsed() >= self.time_limit

    # -- input ------------------------------------------------------------
    def type_char(self, ch: str) -> bool:
        """Register one typed character. Returns False if it was ignored."""
        if self._result is not None or len(ch) != 1:
            return False
        if self._started is None:
            self._started = self._clock()
        if self.is_over():
            self.finish()
            return False
        expected = self.target[len(self.typed)]
        self.key_attempts[expected] += 1
        if ch != expected:
            self.key_errors[expected] += 1
        self.typed.append(ch)
        sec = int(self.elapsed())
        if sec > len(self._series):
            self._series.append(self.live_wpm())
        if len(self.typed) >= len(self.target):
            self.finish()
        return True

    def backspace(self) -> None:
        if self._result is None and self.typed:
            self.typed.pop()

    # -- live stats -------------------------------------------------------
    def live_wpm(self) -> float:
        return net_wpm(self.typed_text, self.target, self.elapsed()) if self.started else 0.0

    def live_accuracy(self) -> float:
        return accuracy(self.typed_text, self.target)

    def progress(self) -> float:
        """0..1 progress through the test (time-based if there is a limit)."""
        if self.time_limit:
            return min(1.0, self.elapsed() / self.time_limit)
        return len(self.typed) / len(self.target)

    # -- result -----------------------------------------------------------
    def finish(self) -> Result:
        """Finish the test. Safe to call more than once: it returns the same Result."""
        if self._result is not None:
            return self._result
        if self._started is not None and self._ended is None:
            self._ended = self._clock()
        typed = self.typed_text
        duration = self.elapsed()
        wpm = net_wpm(typed, self.target, duration) if typed else 0.0
        acc = accuracy(typed, self.target)
        correct = count_correct(typed, self.target)
        self._result = Result(
            mode=self.mode,
            duration=round(duration, 2),
            wpm=wpm,
            gross_wpm=gross_wpm(typed, duration) if typed else 0.0,
            accuracy=acc,
            points=points(wpm, acc),
            chars_typed=len(typed),
            correct_chars=correct,
            errors=len(typed) - correct,
            key_attempts=dict(self.key_attempts),
            key_errors=dict(self.key_errors),
            wpm_series=list(self._series),
        )
        return self._result
