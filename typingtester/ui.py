"""Tkinter front-end. All typing rules live in engine.py; this file only draws."""
from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk

from . import engine
from .storage import Storage, ValidationError

# ---- theme ---------------------------------------------------------------
BG = "#0f1419"
PANEL = "#18202a"
PANEL_HI = "#223041"
TEXT = "#e6edf3"
DIM = "#6b7785"
GOOD = "#3ddc97"
BAD = "#ff5d73"
BAD_BG = "#4a1d28"
ACCENT = "#4cc9f0"
WARN = "#ffb454"

UI_FONT = "Segoe UI"
MONO_FONT = "Consolas"

MODES = [("15 seconds", "time", 15), ("30 seconds", "time", 30),
         ("60 seconds", "time", 60), ("25 words", "words", 25)]


def make_button(parent, text, command, primary=False, width=16):
    bg, fg = (ACCENT, "#06202b") if primary else (PANEL_HI, TEXT)
    btn = tk.Button(
        parent, text=text, command=command, width=width, relief="flat", bd=0,
        bg=bg, fg=fg, activebackground=ACCENT if primary else "#2d4157",
        activeforeground="#06202b" if primary else TEXT,
        font=(UI_FONT, 11, "bold"), cursor="hand2", pady=9,
    )
    return btn


def label(parent, text, size=11, color=TEXT, bold=False, **kw):
    return tk.Label(parent, text=text, bg=kw.pop("bg", BG), fg=color,
                    font=(UI_FONT, size, "bold" if bold else "normal"), **kw)


def key_name(k: str) -> str:
    return "space" if k == " " else k


class App(tk.Tk):
    def __init__(self, storage: Storage, sentences: list[str] | None = None) -> None:
        super().__init__()
        self.storage = storage
        self.sentences = sentences or engine.load_sentences()
        self.user = None
        self.session: engine.TypingSession | None = None
        self.mode_key = ("time", 30)
        self._tick_id = None
        self._best_before = 0.0
        self._top_line = 0

        self.title("Typing Tester v2")
        self.geometry("1000x680")
        self.minsize(860, 600)
        self.configure(bg=BG)
        self._style()
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=36, pady=26)
        self.show_login()

    # ---- plumbing -------------------------------------------------------
    def _style(self) -> None:
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT,
                     rowheight=34, borderwidth=0, font=(UI_FONT, 11))
        st.configure("Treeview.Heading", background=PANEL_HI, foreground=TEXT,
                     font=(UI_FONT, 10, "bold"), borderwidth=0, relief="flat")
        st.map("Treeview", background=[("selected", PANEL_HI)])

    def _clear(self) -> None:
        if self._tick_id is not None:
            self.after_cancel(self._tick_id)
            self._tick_id = None
        self.unbind("<Key>")
        for w in self.body.winfo_children():
            w.destroy()

    def _card(self, parent, title, value, color=TEXT):
        card = tk.Frame(parent, bg=PANEL, padx=18, pady=12)
        label(card, title.upper(), 9, DIM, True, bg=PANEL).pack(anchor="w")
        label(card, value, 24, color, True, bg=PANEL).pack(anchor="w")
        return card

    # ---- login ----------------------------------------------------------
    def show_login(self) -> None:
        self._clear()
        box = tk.Frame(self.body, bg=BG)
        box.place(relx=0.5, rely=0.46, anchor="center")
        label(box, "Typing Tester", 34, TEXT, True).pack()
        label(box, "Type faster. Type cleaner. See the numbers.", 12, DIM).pack(pady=(2, 26))

        self.f_user = self._entry(box, "Username")
        self.f_pass = self._entry(box, "Password", show="\u2022")
        self.msg = label(box, "", 10, BAD)
        self.msg.pack(pady=(8, 4))
        row = tk.Frame(box, bg=BG)
        row.pack(pady=6)
        make_button(row, "Log in", self._do_login, primary=True, width=14).pack(side="left", padx=5)
        make_button(row, "Create account", self._do_register, width=16).pack(side="left", padx=5)
        self.f_user.focus_set()
        self.bind("<Return>", lambda e: self._do_login())

    def _entry(self, parent, caption, show=""):
        label(parent, caption, 10, DIM).pack(anchor="w")
        e = tk.Entry(parent, width=32, show=show, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                     relief="flat", font=(UI_FONT, 13), highlightthickness=1,
                     highlightbackground=PANEL_HI, highlightcolor=ACCENT)
        e.pack(pady=(2, 12), ipady=7)
        return e

    def _do_login(self) -> None:
        user = self.storage.authenticate(self.f_user.get(), self.f_pass.get())
        if user is None:
            self.msg.config(text="Wrong username or password.")
            return
        self.user = user
        self.unbind("<Return>")
        self.show_home()

    def _do_register(self) -> None:
        try:
            self.storage.create_user(self.f_user.get(), self.f_pass.get())
        except ValidationError as exc:
            self.msg.config(text=str(exc))
            return
        self._do_login()

    # ---- home -----------------------------------------------------------
    def show_home(self) -> None:
        self._clear()
        t = self.storage.totals(self.user.id)
        head = tk.Frame(self.body, bg=BG)
        head.pack(fill="x")
        label(head, f"Hello, {self.user.username}", 22, TEXT, True).pack(side="left")
        label(head, f"Level {t['level']}", 12, ACCENT, True).pack(side="right")

        cards = tk.Frame(self.body, bg=BG)
        cards.pack(fill="x", pady=(22, 8))
        for i, (title, value, color) in enumerate([
            ("Tests", str(t["tests"]), TEXT), ("Best WPM", f"{t['best_wpm']:.0f}", GOOD),
            ("Avg accuracy", f"{t['avg_accuracy']:.1f}%", ACCENT), ("Points", f"{t['points']:,}", WARN),
        ]):
            self._card(cards, title, value, color).grid(row=0, column=i, padx=(0 if i == 0 else 10, 0), sticky="ew")
            cards.columnconfigure(i, weight=1)

        label(self.body, "Choose a test", 13, DIM, True).pack(anchor="w", pady=(26, 8))
        row = tk.Frame(self.body, bg=BG)
        row.pack(anchor="w")
        for title, kind, n in MODES:
            make_button(row, title, lambda k=kind, n=n: self.start_test(k, n), primary=True, width=15).pack(side="left", padx=(0, 10))

        label(self.body, "Backspace fixes a mistake. Esc leaves a test without saving.", 10, DIM).pack(anchor="w", pady=(14, 0))

        nav = tk.Frame(self.body, bg=BG)
        nav.pack(side="bottom", anchor="w")
        make_button(nav, "My stats", self.show_stats, width=14).pack(side="left", padx=(0, 10))
        make_button(nav, "Leaderboard", self.show_leaderboard, width=14).pack(side="left", padx=(0, 10))
        make_button(nav, "Log out", self._logout, width=14).pack(side="left")

    def _logout(self) -> None:
        self.user = None
        self.show_login()

    # ---- test -----------------------------------------------------------
    def start_test(self, kind: str, n: int) -> None:
        self.mode_key = (kind, n)
        if kind == "time":
            target = engine.build_passage(self.sentences, n * 12)  # room for ~144 WPM
            self.session = engine.TypingSession(target, time_limit=n, mode=f"time-{n}")
        else:
            target = engine.build_word_passage(self.sentences, n)
            self.session = engine.TypingSession(target, mode=f"words-{n}")
        self._best_before = self.storage.totals(self.user.id)["best_wpm"]
        self.show_test()

    def show_test(self) -> None:
        self._clear()
        s = self.session
        self._top_line = 0
        top = tk.Frame(self.body, bg=BG)
        top.pack(fill="x")
        label(top, s.mode.replace("-", " \u00b7 "), 12, DIM, True).pack(side="left")
        self.lbl_time = label(top, "", 34, ACCENT, True)
        self.lbl_time.pack(side="right")

        self.bar = tk.Canvas(self.body, height=6, bg=PANEL, highlightthickness=0)
        self.bar.pack(fill="x", pady=(10, 22))

        self.text = tk.Text(self.body, height=6, wrap="word", bg=PANEL, fg=DIM, relief="flat",
                            font=(MONO_FONT, 22), padx=24, pady=20, spacing1=6, spacing3=6,
                            highlightthickness=0, cursor="arrow", takefocus=0)
        self.text.insert("1.0", s.target)
        self.text.tag_configure("ok", foreground=GOOD)
        self.text.tag_configure("bad", foreground=BAD, background=BAD_BG)
        self.text.tag_configure("cur", foreground=TEXT, background=PANEL_HI, underline=True)
        self.text.config(state="disabled")
        self.text.pack(fill="x")

        stats = tk.Frame(self.body, bg=BG)
        stats.pack(fill="x", pady=(24, 0))
        self.lbl_wpm = self._live(stats, "WPM", GOOD)
        self.lbl_acc = self._live(stats, "Accuracy", ACCENT)
        label(self.body, "Start typing to begin the clock.   Esc to cancel.", 11, DIM).pack(anchor="w", pady=(30, 0))

        self.bind("<Key>", self._on_key)
        self.focus_set()
        self._render()
        self._tick()

    def _live(self, parent, title, color):
        box = tk.Frame(parent, bg=BG)
        box.pack(side="left", padx=(0, 48))
        label(box, title.upper(), 9, DIM, True).pack(anchor="w")
        value = label(box, "0", 30, color, True)
        value.pack(anchor="w")
        return value

    def _on_key(self, event) -> str:
        s = self.session
        if s is None:
            return "break"
        if event.keysym == "Escape":
            self.session = None  # abandon the test: nothing is saved
            self.show_home()
            return "break"
        if event.keysym == "BackSpace":
            s.backspace()
        elif len(event.char) == 1 and event.char.isprintable() and not (event.state & 0x4):
            s.type_char(event.char)
        self._render()
        if s.is_over():
            self._finish()
        return "break"

    def _render(self) -> None:
        s = self.session
        t = self.text
        for tag in ("ok", "bad", "cur"):
            t.tag_remove(tag, "1.0", "end")
        for i, (c, e) in enumerate(zip(s.typed, s.target)):
            t.tag_add("ok" if c == e else "bad", f"1.{i}", f"1.{i + 1}")
        pos = len(s.typed)
        if pos < len(s.target):
            t.tag_add("cur", f"1.{pos}", f"1.{pos + 1}")
        self._scroll_to(pos)
        self._paint_live()

    def _scroll_to(self, pos: int) -> None:
        """Keep the cursor on the 3rd visible line, scrolling in whole lines."""
        line = (self.text.count("1.0", f"1.{pos}", "displaylines") or (0,))[0]
        want_top = max(0, line - 2)
        if want_top != self._top_line:
            self.text.yview_scroll(want_top - self._top_line, "units")
            self._top_line = want_top

    def _paint_live(self) -> None:
        s = self.session
        # the first seconds give wild WPM readings, so show a dash until it settles
        self.lbl_wpm.config(text=f"{s.live_wpm():.0f}" if s.elapsed() >= 2 else "\u2013")
        self.lbl_acc.config(text=f"{s.live_accuracy():.0f}%" if s.typed else "\u2013")
        left = s.time_left()
        if left is None:
            self.lbl_time.config(text=f"{s.elapsed():.0f}s")
        else:
            self.lbl_time.config(text=f"{math.ceil(left)}s" if s.started else f"{int(s.time_limit)}s")
        self.bar.update_idletasks()
        w = max(self.bar.winfo_width(), 1)
        self.bar.delete("all")
        self.bar.create_rectangle(0, 0, w * s.progress(), 6, fill=ACCENT, width=0)

    def _tick(self) -> None:
        if self.session is None:
            return
        self._paint_live()
        if self.session.is_over():
            self._finish()
        else:
            self._tick_id = self.after(100, self._tick)

    def _finish(self) -> None:
        s = self.session
        self.session = None  # guards against a second save from a late tick or key
        result = s.finish()
        if result.chars_typed == 0:
            self.show_home()
            return
        saved = engine.is_plausible(result)
        if saved:
            self.storage.save_result(self.user.id, result)
        self.show_results(result, new_best=saved and result.wpm > self._best_before, saved=saved)

    # ---- results --------------------------------------------------------
    def show_results(self, r: engine.Result, new_best: bool, saved: bool = True) -> None:
        self._clear()
        totals = self.storage.totals(self.user.id)
        label(self.body, "Results", 14, DIM, True).pack(anchor="w")
        if not saved:
            label(self.body, f"Not saved: faster than humanly possible (limit {engine.MAX_REALISTIC_WPM} WPM).",
                  13, BAD, True).pack(anchor="w", pady=(2, 0))
        if new_best and totals["tests"] > 1:
            label(self.body, "New personal best!", 16, WARN, True).pack(anchor="w", pady=(2, 0))

        big = tk.Frame(self.body, bg=BG)
        big.pack(fill="x", pady=(14, 8))
        for i, (title, value, color) in enumerate([
            ("WPM", f"{r.wpm:.0f}", GOOD), ("Accuracy", f"{r.accuracy:.1f}%", ACCENT),
            ("Points", f"+{r.points}" if saved else "0", WARN), ("Level", str(totals["level"]), TEXT),
        ]):
            self._card(big, title, value, color).grid(row=0, column=i, padx=(0 if i == 0 else 10, 0), sticky="ew")
            big.columnconfigure(i, weight=1)

        label(self.body, f"{r.correct_chars} correct \u00b7 {r.errors} errors \u00b7 {r.duration:.0f}s \u00b7 "
              f"gross {r.gross_wpm:.0f} WPM", 11, DIM).pack(anchor="w", pady=(4, 12))
        label(self.body, "Speed during the test (WPM)", 10, DIM, True).pack(anchor="w")
        chart = tk.Canvas(self.body, height=130, bg=PANEL, highlightthickness=0)
        chart.pack(fill="x", pady=(4, 20))
        self.after(50, lambda: self._draw_series(chart, r.wpm_series, GOOD))

        row = tk.Frame(self.body, bg=BG)
        row.pack(anchor="w")
        make_button(row, "Try again", lambda: self.start_test(*self.mode_key), primary=True).pack(side="left", padx=(0, 10))
        make_button(row, "Home", self.show_home).pack(side="left", padx=(0, 10))
        make_button(row, "My stats", self.show_stats).pack(side="left")

    # ---- stats ----------------------------------------------------------
    def show_stats(self) -> None:
        self._clear()
        head = tk.Frame(self.body, bg=BG)
        head.pack(fill="x")
        label(head, "My stats", 22, TEXT, True).pack(side="left")
        make_button(head, "Back", self.show_home, width=10).pack(side="right")

        hist = self.storage.history(self.user.id, 40)
        label(self.body, "WPM over your last tests", 11, DIM, True).pack(anchor="w", pady=(18, 4))
        trend = tk.Canvas(self.body, height=150, bg=PANEL, highlightthickness=0)
        trend.pack(fill="x")
        self.after(50, lambda: self._draw_series(trend, [h["wpm"] for h in hist], ACCENT,
                                                  "Take a test to start your trend." if not hist else ""))

        label(self.body, "Keys that cost you the most (error rate)", 11, DIM, True).pack(anchor="w", pady=(20, 4))
        keys = self.storage.key_stats(self.user.id)[:6]
        panel = tk.Frame(self.body, bg=PANEL, padx=18, pady=14)
        panel.pack(fill="x")
        if not keys:
            label(panel, "Not enough data yet \u2014 complete a few tests.", 11, DIM, bg=PANEL).pack(anchor="w")
        for k in keys:
            row = tk.Frame(panel, bg=PANEL)
            row.pack(fill="x", pady=3)
            label(row, key_name(k["key"]), 12, TEXT, True, bg=PANEL, width=7, anchor="w").pack(side="left")
            bar = tk.Canvas(row, height=14, width=520, bg=PANEL_HI, highlightthickness=0)
            bar.pack(side="left")
            bar.create_rectangle(0, 0, 520 * min(1.0, k["error_rate"] * 4), 14, fill=BAD, width=0)
            label(row, f"{k['error_rate'] * 100:.0f}%  ({k['errors']}/{k['attempts']})", 10, DIM, bg=PANEL).pack(side="left", padx=12)

    def _draw_series(self, canvas: tk.Canvas, values: list[float], color: str, empty: str = "") -> None:
        canvas.delete("all")
        w, h = max(canvas.winfo_width(), 300), int(canvas["height"])
        if len(values) < 2:
            canvas.create_text(w / 2, h / 2, text=empty or "Not enough data", fill=DIM, font=(UI_FONT, 11))
            return
        lo, hi = min(values), max(values)
        span = (hi - lo) or 1.0
        pad = 26
        pts = []
        for i, v in enumerate(values):
            x = pad + (w - 2 * pad) * i / (len(values) - 1)
            y = h - pad - (h - 2 * pad) * (v - lo) / span
            pts += [x, y]
        canvas.create_line(*pts, fill=color, width=3, smooth=True)
        for x, y in zip(pts[::2], pts[1::2]):
            canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=color, width=0)
        canvas.create_text(6, 12, anchor="w", text=f"{hi:.0f}", fill=DIM, font=(UI_FONT, 9))
        canvas.create_text(6, h - 10, anchor="w", text=f"{lo:.0f}", fill=DIM, font=(UI_FONT, 9))

    # ---- leaderboard ----------------------------------------------------
    def show_leaderboard(self) -> None:
        self._clear()
        head = tk.Frame(self.body, bg=BG)
        head.pack(fill="x")
        label(head, "Leaderboard", 22, TEXT, True).pack(side="left")
        make_button(head, "Back", self.show_home, width=10).pack(side="right")
        label(self.body, "Best result per player, ranked by points, then WPM.", 10, DIM).pack(anchor="w", pady=(4, 14))

        cols = ("rank", "player", "points", "wpm", "acc", "tests")
        tree = ttk.Treeview(self.body, columns=cols, show="headings", height=11)
        for c, title, wd in zip(cols, ("#", "Player", "Best points", "Best WPM", "Avg accuracy", "Tests"),
                                (50, 260, 130, 120, 140, 90)):
            tree.heading(c, text=title)
            tree.column(c, width=wd, anchor="w" if c == "player" else "center")
        tree.tag_configure("me", foreground=ACCENT)
        for i, r in enumerate(self.storage.leaderboard(10), 1):
            tree.insert("", "end", tags=("me",) if r["player"].lower() == self.user.username.lower() else (),
                        values=(i, r["player"], r["best_points"], f"{r['best_wpm']:.0f}",
                                f"{r['avg_accuracy']:.1f}%", r["tests"]))
        tree.pack(fill="x")
