# Typing Tester v2

[![CI](https://github.com/Kelechiede/typing-tester/actions/workflows/ci.yml/badge.svg)](https://github.com/Kelechiede/typing-tester/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A fast, clean typing test with live WPM and accuracy, a per-key error breakdown and a progress trend. It comes as a **desktop app** (Python and Tkinter, accounts and a leaderboard in SQLite) and a **web version** (one HTML file, no dependencies).

![Demo](docs/demo.gif)

**Try it in your browser:** `https://typing.kelechiede.dev` &nbsp;|&nbsp; **Windows download:** see [Releases](../../releases)

It started as a 2023 coursework project at OsloMet. This v2 is a ground-up rewrite: the typing logic was separated from the GUI, the metrics were corrected and the whole thing is now tested.

## Features

- **Modes:** 15, 30 or 60 seconds, or a 25-word sprint. Passages are shuffled from 100+ original sentences.
- **Live feedback:** correct letters turn green, mistakes turn red, and WPM, accuracy, a timer and a progress bar update as you type.
- **Honest metrics:** net WPM, character-level accuracy (always 0 to 100) and a points and level system that does not run away.
- **Insight, not just a score:** a WPM-over-time curve for every test, a trend across your last tests and a **per-key error ranking** that shows which keys slow you down.
- **Practise your weak keys:** a mode that builds words around the letters you miss most.
- **Share and personalise (web):** save your result as an image, and pick a Light, Terminal or High-contrast theme.
- **Daily challenge and streak**: the same 30-word text for everyone each day, with a streak counter.
- **Code mode**: type original Python, SQL and JavaScript snippets (practice only).
- **Ghost racer**: race a replay of your own best run for the same mode.
- **Custom text, sounds and confetti**: practise your own text, optional typing sounds, a celebration on a personal best.
- **Installable and accessible**: works offline as an installable app (PWA), checked with automated accessibility scans on all four themes.
- **Browser tests in CI**: 17 Playwright tests run on every push to the web files.
- **Accounts and leaderboard (desktop):** bcrypt-hashed passwords in SQLite and a best-result-per-player ranking.
- **Private by design (web):** results live in your browser's `localStorage`. Nothing is uploaded.
- **Pasted or scripted input is rejected:** results above 300 WPM are not saved.

| Desktop: test | Desktop: results |
|---|---|
| ![test](docs/screenshots/desktop-test.png) | ![results](docs/screenshots/desktop-results.png) |
| **Desktop: stats** | **Web: progress and key heatmap** |
| ![stats](docs/screenshots/desktop-stats.png) | ![web](docs/screenshots/web-progress.png) |

## What changed from v1

The original worked, but reviewing it with fresh eyes turned up real problems. Each one is now fixed and covered by a test.

| v1 problem | v2 fix |
|---|---|
| Every other sentence was skipped, and the last one crashed (`pop()` called twice) | One pure `build_passage()` that shuffles and never runs out |
| Sentence-count setting was read but never applied | Explicit modes with a fixed length or time limit |
| Same sentences in the same order for everyone | Shuffled on every test |
| Points formula produced 57,000 points and Level 575 | `points = net WPM x accuracy`, level grows with the square root of points |
| Leaderboard mixed accuracy scales (0.5 vs 100) and sorted by WPM only | Accuracy is always 0 to 100 (enforced by a database `CHECK`), ranked by points then WPM |
| Passwords in a plain CSV, and a comma in a password broke login | bcrypt hashes in SQLite, any characters allowed |
| Test could save twice when the timer and the last keystroke both fired | `finish()` is idempotent |
| Typing before a test started crashed the app | The input handler ignores keys without an active session |
| All logic mixed into one 800-line GUI class | `engine.py` (pure logic), `storage.py` (SQLite), `ui.py` (drawing only) |
| No tests | 28 tests, run in CI on every push |

## How it is built

```mermaid
flowchart LR
  UI[ui.py Tkinter] --> E[engine.py]
  UI --> S[storage.py]
  S --> DB[(SQLite)]
  WEB[web/index.html] -.same rules.-> E
```

- `engine.py` has no GUI, database or real clock. The clock is injected, so tests can fast-forward time.
- `storage.py` owns all SQL. Constraints (`accuracy BETWEEN 0 AND 100`, foreign keys, unique usernames) live in the schema, not just in code.
- `ui.py` only draws and forwards keystrokes.
- `web/index.html` re-implements the same rules in JavaScript. `tools/build_web.py` embeds the shared sentence list.

### Metrics

| Metric | Definition |
|---|---|
| Net WPM | correct characters / 5 / minutes (minimum 1 second, to avoid spikes) |
| Accuracy | correct characters / characters typed, as a percentage |
| Points | net WPM x accuracy / 100 |
| Level | 1 + floor(sqrt(total points / 50)) |

## Run it

**Desktop (Windows, macOS, Linux; Python 3.10+, Tkinter included with the standard installer):**

```bash
git clone https://github.com/Kelechiede/typing-tester.git
cd typing-tester
python -m venv .venv
source .venv/bin/activate        # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
python run_app.py
```

Create an account on the first screen. Data is stored in `~/.typing-tester/typing.db` (override with the `TYPING_TESTER_DB` environment variable).

**Web:** open `web/index.html` in any browser, or host the `web/` folder anywhere static (GitHub Pages, Vercel, Netlify).

## Test

```bash
pip install -r requirements-dev.txt
pytest -q
```

The tests cover the metrics, the passage builder, the session state machine (time limit, backspace, double finish, paste detection) and storage (hashing, validation, constraints, ranking, per-key stats).

## Build a Windows executable

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name TypingTester --add-data "typingtester/data;typingtester/data" run_app.py
```

Releases are built automatically: pushing a tag such as `v2.0.0` makes GitHub Actions run the tests, build `TypingTester.exe` and attach it to a release.

Building by hand gives `dist/TypingTester.exe`. On macOS or Linux, use `:` instead of `;` in `--add-data`.

## Project layout

```
typingtester/   engine.py  storage.py  ui.py  data/sentences.txt
tests/          test_engine.py  test_storage.py
web/            template.html  index.html (generated)
tools/          build_web.py
```

After editing `typingtester/data/sentences.txt`, run `python tools/build_web.py` to refresh the web version.

## Roadmap

- Selectable categories (code, prose, numbers and punctuation)
- Export history to CSV
- Optional text-to-speech practice mode (it existed in v1)
- Shared online leaderboard for the web version

## Licence

MIT. See [LICENSE](LICENSE). All practice sentences were written for this project.
