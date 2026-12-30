"""Browser tests for the web version (web/index.html). Run: pytest tests_e2e -q"""
import json
import pathlib

import pytest

WEB = pathlib.Path(__file__).resolve().parent.parent / "web"
URL = (WEB / "index.html").as_uri()


@pytest.fixture
def app(page):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(URL)
    page.errors = errors
    return page


def type_target(page, delay=50):
    """Type the current target at a human speed (the app rejects > 300 WPM as non-human)."""
    for ch in page.evaluate("S.target"):
        if ch == "\n":
            page.keyboard.press("Enter")
        else:
            page.keyboard.type(ch, delay=delay)


def test_loads_without_errors(app):
    assert app.title().startswith("Typing Tester")
    assert app.locator("#words span").count() > 20
    assert app.errors == []


def test_word_test_shows_results_and_saves_history(app):
    app.click('[data-kind="words"]')
    type_target(app)
    assert app.is_visible("#results")
    assert int(app.inner_text("#rwpm")) > 0
    assert len(json.loads(app.evaluate("localStorage.getItem('tt2_history')"))) == 1


def test_mistakes_lower_accuracy(app):
    app.click('[data-kind="words"]')
    target = app.evaluate("S.target")
    for ch in target:
        app.keyboard.type("#" if ch == target[0] else ch, delay=50)
    assert float(app.inner_text("#racc").rstrip("%")) < 100


def test_theme_persists(app):
    app.click("#theme")
    theme = app.evaluate("document.documentElement.dataset.theme")
    assert theme != "dark"
    app.reload()
    assert app.evaluate("document.documentElement.dataset.theme") == theme


def test_daily_challenge_is_deterministic_and_counts_streak(app):
    app.click("#dailypill")
    first = app.evaluate("S.target")
    assert len(first.split()) == 30
    app.click("#dailypill")
    assert app.evaluate("S.target") == first
    type_target(app)
    assert "Streak: 1 day" in app.inner_text("#dmsg")
    assert "1" in app.inner_text("#dailypill")


def test_code_mode_accepts_enter_and_is_practice_only(app):
    app.click('[data-kind="code"]')
    assert "\n" in app.evaluate("S.target")
    type_target(app, delay=40)
    assert app.is_visible("#results")
    assert app.evaluate("localStorage.getItem('tt2_history')") is None


def test_custom_text_validation_and_run(app):
    app.click('[data-kind="custom"]')
    app.fill("#customtext", "short")
    app.click("#customgo")
    assert "at least 10" in app.inner_text("#customerr")
    app.fill("#customtext", "The quick brown fox jumps over the lazy dog.")
    app.click("#customgo")
    assert app.evaluate("S.target") == "The quick brown fox jumps over the lazy dog."
    type_target(app)
    assert app.is_visible("#results")
    assert app.evaluate("localStorage.getItem('tt2_history')") is None


def test_ghost_appears_after_a_saved_best(app):
    app.click("#dailypill")
    type_target(app)
    app.click("#ghostbtn")
    app.click("#dailypill")
    assert "racing your best run" in app.inner_text("#ghoststat")
    app.keyboard.type(app.evaluate("S.target")[0])
    app.wait_for_timeout(700)
    assert app.locator("#words span[data-g]").count() == 1


def test_implausible_speed_is_not_saved(app):
    app.click('[data-kind="words"]')
    app.keyboard.type(app.evaluate("S.target"), delay=0)
    assert "NOT SAVED" in app.inner_text("#rmeta")
    assert app.evaluate("localStorage.getItem('tt2_history')") is None


def test_save_image_downloads_a_png(app):
    app.click('[data-kind="words"]')
    type_target(app)
    with app.expect_download() as dl:
        app.click("#share")
    assert dl.value.suggested_filename.endswith(".png")


def test_sound_toggle_persists(app):
    assert app.inner_text("#sound") == "Sound: off"
    app.click("#sound")
    app.reload()
    assert app.inner_text("#sound") == "Sound: on"


def test_pwa_manifest_and_icons_exist():
    m = json.loads((WEB / "manifest.webmanifest").read_text())
    assert m["display"] == "standalone" and m["start_url"] == "/"
    for icon in m["icons"]:
        assert (WEB / icon["src"].lstrip("/")).exists(), icon["src"]
    assert (WEB / "sw.js").exists() and (WEB / "apple-touch-icon.png").exists()


def test_accessibility_basics(app):
    assert app.locator("main").count() == 1
    assert app.locator("h1").count() == 1
    assert app.get_attribute("#modes", "role") == "group"
    assert app.get_attribute('[data-kind="code"]', "aria-pressed") == "false"
    app.click('[data-kind="code"]')
    assert app.get_attribute('[data-kind="code"]', "aria-pressed") == "true"
    assert app.get_attribute("#results", "role") == "region"
    assert app.get_attribute("#announce", "aria-live") == "polite"
    app.click("#again") if app.is_visible("#again") else None


@pytest.mark.parametrize("theme", ["dark", "light", "terminal", "contrast"])
def test_axe_has_no_violations(app, theme):
    from axe_playwright_python.sync_playwright import Axe

    app.evaluate(f"setTheme('{theme}')")
    assert Axe().run(app).response["violations"] == []
