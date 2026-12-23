# SPDX-License-Identifier: GPL-3.0-or-later
"""The four pages and the goggles panel. They show a flow.Model and report clicks."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable, Sequence

from .. import flow
from ..analog import FPV_BANDS, channel_freq_mhz
from ..config import StreamConfig
from ..flow import Model, Offer, Side, Strip
from .taskcard import RowList, TaskCard, bullet
from .theme import AMBER, BG, BLUE, CARD, FG, OK, SOFT, SUB, TONES, Theme, blend
from .widgets import Box, Button, Choice, Goggles, Scroller, Select, Switch, Text, frame, small_button

Act = Callable[[str], None]
GAP = 14  # between cards


class SidePanel(Box):
    """The goggles on the left: picture, state and facts."""

    FACTS = ("Firmware", "Battery", "Persistent Root", "Analog")

    def __init__(self, parent: tk.Misc, theme: Theme) -> None:
        super().__init__(parent, theme)
        px = theme.px
        self.configure(width=px(256))
        self.pack_propagate(False)
        self.picture = Goggles(self, theme)
        self.picture.pack(pady=(px(28), px(18)))
        self.name = Text(self, "", theme.name, anchor="center")
        self.name.pack(fill="x", padx=px(20))
        self.state = Text(self, "", theme.label, anchor="center", wrap=True)
        self.state.pack(fill="x", padx=px(20), pady=(px(2), 0))
        bottom = frame(self)
        bottom.pack(side="bottom", fill="x", padx=px(20), pady=(0, px(22)))
        self.values: list[Text] = []
        for title in self.FACTS:
            line = frame(bottom)
            line.pack(fill="x", pady=px(6))
            Text(line, title, theme.label, fg=SUB).pack(side="left")
            value = Text(line, "", theme.label_bold)
            value.pack(side="right")
            self.values.append(value)
        self.note = Text(bottom, "", theme.small, fg=SUB, wrap=True)

    def show(self, side: Side) -> None:
        self.picture.show(side.picture)
        self.name.configure(text=side.name)
        self.state.configure(text=side.state, fg=TONES[side.tone])
        for i, label in enumerate(self.values):
            colour = AMBER if side.low_battery and i == 1 else FG if side.facts else SUB
            label.configure(text=side.facts[i] if side.facts else "–", fg=colour)
        self.note.configure(text=side.note)
        if side.note:
            self.note.pack(fill="x", pady=(self.theme.px(10), 0))
        else:
            self.note.pack_forget()


def stack(cards: Sequence[tuple[tk.Widget, bool]], gap: int) -> None:
    """Show the wanted cards under each other. Does nothing when they already are."""
    parent = cards[0][0].master
    wanted = [w for w, on in cards if on]
    if list(parent.pack_slaves()) == wanted:
        return
    for w, _ in cards:
        w.pack_forget()
    for i, w in enumerate(wanted):
        w.pack(fill="x", pady=(0 if i == 0 else gap, 0))


class StripCard(Box):
    """A heading, one line of text and small buttons."""

    def __init__(self, parent: tk.Misc, theme: Theme, act: Act) -> None:
        super().__init__(parent, theme)
        self._act = act
        self._strip: Strip | None = None
        self._inner: tk.Frame | None = None
        self._buttons: list[tuple[Button, str]] = []

    def show(self, strip: Strip, m: Model) -> None:
        if strip != self._strip:
            self._strip = strip
            if self._inner is not None:
                self._inner.destroy()
            t, px = self.theme, self.theme.px
            self._inner = inner = frame(self)
            inner.pack(fill="x", padx=px(26), pady=px(18))
            self._buttons = []
            for text, action in reversed(strip.buttons):
                danger = action == "uninstall" and len(strip.buttons) == 1
                b = small_button(inner, t, text, lambda a=action: self._act(a), "warn" if danger else "ghost")
                b.pack(side="right", padx=(px(8), 0))
                self._buttons.append((b, action))
            words = frame(inner)
            words.pack(side="left", fill="x", expand=True, padx=(0, px(8)))
            Text(words, strip.title, t.bold, wrap=True).pack(anchor="w", fill="x")
            Text(words, strip.text, t.small, fg=SUB, wrap=True).pack(anchor="w", fill="x")
        for b, action in self._buttons:
            b.update_button(enabled=flow.allowed(m, action))


class Page(tk.Frame):
    """A page shows a message on top, then either one task card or its normal cards."""

    name = ""

    def __init__(self, parent: tk.Misc, theme: Theme, act: Act) -> None:
        super().__init__(parent, bg=BG, bd=0, highlightthickness=0)
        self.theme, self.act = theme, act
        self.notice = StripCard(self, theme, act)
        self.task: TaskCard | None = None
        self.home = Scroller(self, theme)
        self._current: tk.Widget | None = None

    def _present(self, m: Model, view: flow.View | None) -> bool:
        """Show the task card for ``view``, or the normal cards. True for the normal cards."""
        note = m.notices.get(self.name)
        if note:
            self.notice.show(note, m)
        if view is not None:
            if self.task is None:
                self.task = TaskCard(self, self.theme, self.act)
            self.task.show(view, lambda a: flow.allowed(m, a))
        body: tk.Widget = self.home if view is None or self.task is None else self.task
        if body is not self._current or bool(note) != bool(self.notice.winfo_manager()):
            for w in (self.notice, self.home, self.task):
                if w is not None:
                    w.pack_forget()
            if note:
                self.notice.pack(fill="x", pady=(0, self.theme.px(GAP)))
            body.pack(fill="both", expand=True)
            self._current = body
        self.home.fit_soon()
        return view is None

    def wheel(self, event: tk.Event) -> None:
        if isinstance(self._current, Scroller):
            self._current.wheel(event)

    def show(self, m: Model, cfg: StreamConfig) -> None:
        raise NotImplementedError

    def _panel(self, gap: int = 18) -> tuple[Box, tk.Frame]:
        px = self.theme.px
        box = Box(self.home.body, self.theme)
        inner = frame(box)
        inner.pack(fill="both", expand=True, padx=px(26), pady=px(gap + 4))
        return box, inner

    def _line(self, parent: tk.Misc, label: str, width: int) -> tk.Frame:
        px = self.theme.px
        line = frame(parent)
        line.pack(fill="x", pady=(px(12), 0))
        left = tk.Frame(line, bg=CARD, width=px(width), height=px(20))
        left.pack_propagate(False)
        left.pack(side="left", padx=(0, px(14)))
        Text(left, label, self.theme.label, fg=SUB).pack(anchor="w")
        return line


# ------------------------------------------------------------------ Analog


class ScanBar(tk.Canvas):
    """One channel of a scan: a bar with its name. Click to tune."""

    def __init__(self, parent: tk.Misc, theme: Theme, name: str, value: float, top: bool, tune: Callable[[], None]):
        self.theme = theme
        super().__init__(parent, width=10, height=theme.px(112), bg=CARD, bd=0, highlightthickness=theme.px(1),
                         highlightbackground=CARD, highlightcolor=BLUE, takefocus=True, cursor="hand2")
        self.name, self.value, self.top, self.hover = name, value, top, False
        for event in ("<ButtonRelease-1>", "<space>", "<Return>"):
            self.bind(event, lambda _e: tune())
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Enter>", lambda _e: self._light(True))
        self.bind("<Leave>", lambda _e: self._light(False))

    def _light(self, on: bool) -> None:
        self.hover = on
        self._draw()

    def _draw(self) -> None:
        px, w, h = self.theme.px, self.winfo_width(), self.winfo_height()
        fill = blend(SOFT, "#ffffff", 0.07) if self.hover else SOFT
        self.delete("all")
        self.create_rectangle(0, 0, w, h, fill=fill, width=0)
        r = px(12)
        for where, x, y in (("nw", 0, 0), ("ne", w, 0), ("sw", 0, h), ("se", w, h)):
            self.create_image(x, y, image=self.theme.corner(r, fill, CARD, where), anchor=where)  # type: ignore[arg-type]
        bar = max(px(3), round(px(66) * min(1.0, self.value)))
        base = h - px(32)
        self.create_rectangle(w // 2 - px(11), base - bar, w // 2 + px(11), base, fill=OK if self.top else "#565c66", width=0)
        self.create_text(w // 2, h - px(14), text=self.name, font=self.theme.label_bold, fill=FG)


class AnalogPage(Page):
    name = "Analog"

    def __init__(self, parent: tk.Misc, theme: Theme, act: Act, tune: Callable[[str, int], None]) -> None:
        super().__init__(parent, theme, act)
        self._tune = tune
        self._offer: Offer | None = None
        self._scan: list[dict[str, Any]] | None = None
        px, body = theme.px, self.home.body

        self.offer_card = Box(body, theme)
        self.tuner, t = self._panel()
        top = frame(t)
        top.pack(fill="x")
        self.channel = Text(top, "R5", theme.channel)
        self.channel.pack(side="left", padx=(0, px(14)))
        self.power = Button(top, theme, "Start Analog", lambda: act(self._power_action))
        self._power_action = "start_analog"
        self.power.pack(side="right")
        words = frame(top)
        words.pack(side="left", fill="x", expand=True)
        self.mhz = Text(words, "", theme.bold)
        self.mhz.pack(anchor="w")
        self.hint = Text(words, "", theme.small, fg=SUB, wrap=True)
        self.hint.pack(anchor="w", fill="x")
        self.bands = Choice(self._line(t, "Band", 64), theme, [(b, b, "") for b in FPV_BANDS],
                            lambda b: self._tune(b, int(self.channels.value or 5)))
        self.bands.pack(side="left", fill="x", expand=True)
        self.channels = Choice(self._line(t, "Channel", 64), theme, [(str(c), str(c), "") for c in range(1, 9)],
                               lambda c: self._tune(self.bands.value or "R", int(c)))
        self.channels.pack(side="left", fill="x", expand=True)
        actions = frame(t)
        actions.pack(fill="x", pady=(px(16), 0))
        self.buttons = {
            a: small_button(actions, theme, text, lambda x=a: act(x))
            for a, text in (("scan", "Scan channels"), ("bars", "Test with color bars"), ("record", "Record"),
                            ("copy_clip", "Copy last clip to PC"))
        }
        self.scan_card, self._scan_inner = self._panel()
        self.live_hint = StripCard(body, theme, act)
        self.version = StripCard(body, theme, act)

    def set_scan(self, rows: list[dict[str, Any]] | None) -> None:
        """Rows from AnalogController.scan_raceband, or None to close the card."""
        self._scan = rows
        if not rows:
            return
        t, px = self.theme, self.theme.px
        for w in self._scan_inner.winfo_children():
            w.destroy()
        power = [max(float(r["rms2"]), float(r["rms3"])) for r in rows]
        best = power.index(max(power))
        top = frame(self._scan_inner)
        top.pack(fill="x", pady=(0, px(14)))
        small_button(top, t, "Close", lambda: self.act("scan_close")).pack(side="right", padx=(px(12), 0))
        words = frame(top)
        words.pack(side="left", fill="x", expand=True)
        Text(words, f"Strongest on {rows[best]['channel']}", t.bold).pack(anchor="w")
        Text(words, "Pick a channel to tune to it. Signals with no drone on are usually 5 GHz Wi-Fi.", t.small,
             fg=SUB, wrap=True).pack(anchor="w", fill="x")
        bars = frame(self._scan_inner)
        bars.pack(fill="x")
        for i, (row, p) in enumerate(zip(rows, power)):
            bars.grid_columnconfigure(i, weight=1, uniform="bar")
            name = str(row["channel"])
            # About 250 is a strong signal nearby; weak noise sits around 30.
            ScanBar(bars, t, name, p / max(250.0, max(power)), i == best, lambda n=name: self._tune(n[0], int(n[1:]))).grid(
                row=0, column=i, sticky="ew", padx=(0 if i == 0 else px(6), 0))

    def _show_offer(self, offer: Offer, m: Model) -> None:
        if offer != self._offer:
            self._offer = offer
            for w in self.offer_card.pack_slaves():
                w.destroy()
            t, px = self.theme, self.theme.px
            inner = frame(self.offer_card)
            inner.pack(fill="x", padx=px(26), pady=px(22))
            Text(inner, offer.title, t.title, wrap=True).pack(anchor="w", fill="x")
            Text(inner, offer.sub, t.body, fg=SUB, wrap=True).pack(anchor="w", fill="x", pady=(px(4), px(14)))
            for point in offer.points:
                bullet(inner, t, point, t.body).pack(fill="x", pady=px(2))
            line = frame(inner)
            line.pack(fill="x", pady=(px(14) if offer.points else 0, 0))
            self._offer_button = Button(line, t, offer.button[0], lambda a=offer.button[1]: self.act(a))
            self._offer_button.pack(side="left", padx=(0, px(16)))
            Text(line, offer.note, t.small, fg=SUB, wrap=True).pack(side="left", fill="x", expand=True)
        self._offer_button.update_button(enabled=flow.allowed(m, offer.button[1]))

    def show(self, m: Model, cfg: StreamConfig) -> None:
        if not self._present(m, flow.analog_view(m)):
            return
        offer, strip, free = flow.offer(m), flow.version_strip(m), not m.working
        if offer:
            self._show_offer(offer, m)
        if strip:
            self.version.show(strip, m)
        live = m.live.running
        band, ch = self.bands.value, int(self.channels.value)
        self.channel.configure(text=f"{band}{ch}")
        self.mhz.configure(text=f"{channel_freq_mhz(band, ch)} MHz")
        self.hint.configure(text=flow.tuner_note(m))
        self._power_action = "stop_analog" if live else "start_analog"
        self.power.update_button(text="Stop Analog" if live else "Start Analog", enabled=free,
                                 kind="ghost" if offer else "main")
        self.bands.choose(band, enabled=free)
        self.channels.choose(str(ch), enabled=free)
        self.buttons["record"].update_button(text="Stop recording" if m.live.recording else "Record",
                                             kind="warn" if m.live.recording else "ghost")
        wanted = [self.buttons[a] for a in (("record", "copy_clip") if live else ("scan", "bars", "copy_clip"))]
        if wanted[0].master.pack_slaves() != wanted:
            for b in self.buttons.values():
                b.pack_forget()
            for b in wanted:
                b.pack(side="left", padx=(0, self.theme.px(8)))
        for b in wanted:
            b.update_button(enabled=free)
        self.live_hint.show(LIVE_HINT, m)
        stack([(self.offer_card, offer is not None), (self.tuner, True), (self.scan_card, bool(self._scan)),
               (self.live_hint, live), (self.version, strip is not None and not self._scan)], self.theme.px(GAP))

    def choose(self, band: str, ch: int) -> None:
        self.bands.choose(band)
        self.channels.choose(str(ch))


LIVE_HINT = Strip(
    "On the goggles",
    "OK opens the menu. Push the joystick to pick a channel, then press OK. Hold Back for the DJI screen.",
)

# ------------------------------------------------------------------ Stream

START_SUB = "Puts your monitor on the goggles. Ctrl+Alt+S also starts and stops it, even inside a game."

HEAD_STATES = {"": "Off", "waiting": "Waiting for the goggles", "on": "On", "lost": "No data, trying again"}


class StreamPage(Page):
    name = "Stream"

    def __init__(self, parent: tk.Misc, theme: Theme, act: Act, change: Callable[..., None], cfg: StreamConfig,
                 monitors: int) -> None:
        super().__init__(parent, theme, act)
        px = theme.px
        self._hero_action = "stream"
        self.hero, h = self._panel(22)
        self.start = Button(h, theme, "Start streaming", lambda: act(self._hero_action))
        self.start.pack(side="right", padx=(px(20), 0))
        words = frame(h)
        words.pack(side="left", fill="x", expand=True)
        self.title = Text(words, "Stream your PC", theme.title, wrap=True)
        self.title.pack(anchor="w", fill="x")
        self.sub = Text(words, START_SUB, theme.body, fg=SUB, wrap=True)
        self.sub.pack(anchor="w", fill="x", pady=(px(4), 0))

        self.setup, s = self._panel(22)
        Text(s, "Set up the fast connection", theme.title, wrap=True).pack(anchor="w", fill="x")
        Text(s, "Windows gives the goggles a network address. It asks for permission, once per PC.", theme.body,
             fg=SUB, wrap=True).pack(anchor="w", fill="x", pady=(px(4), px(16)))
        line = frame(s)
        line.pack(fill="x")
        self.setup_buttons = (Button(line, theme, "Set up", lambda: act("network")),
                              Button(line, theme, "Use plug and play", lambda: change(transport_mode="usb-adb"), kind="ghost"))
        for b in self.setup_buttons:
            b.pack(side="left", padx=(0, px(10)))

        self.settings, f = self._panel(10)
        self.connection = Choice(self._line(f, "Connection", 92), theme,
                                 [("rndis-tcp", "Fast", "25 to 30 ms. One-time setup."),
                                  ("usb-adb", "Plug and play", "About 10 ms slower. No setup.")],
                                 lambda v: change(transport_mode=v), height=58)
        rates = [("8M", "8", ""), ("12M", "12", ""), ("16M", "16", ""), ("20M", "20", "")]
        if cfg.bitrate not in [r[0] for r in rates]:
            rates.append((cfg.bitrate, flow.mbps(cfg.bitrate), ""))
        self.rate = Choice(self._line(f, "Bitrate, Mbps", 92), theme, rates, lambda v: change(bitrate=v))
        count = max(1, monitors, cfg.output_idx + 1)
        line = self._line(f, "Monitor", 92)
        self.monitor = Choice(line, theme, [(str(i), str(i + 1), "") for i in range(count)],
                              lambda v: change(output_idx=int(v)))
        if count == 1:
            line.pack_forget()
        self.encoder = Select(self._line(f, "Encoder", 92), theme, lambda v: change(encoder_mode=v))
        for w in (self.connection, self.rate, self.monitor, self.encoder):
            w.pack(side="left", fill="x", expand=True)
        hud = frame(f)
        hud.pack(fill="x", pady=(px(16), px(8)))
        self.hud = Switch(hud, theme, lambda on: change(show_hud=on))
        self.hud.pack(side="right")
        Text(hud, "Show battery and temperature", theme.bold).pack(anchor="w")
        Text(hud, "Only on the goggles, not on your PC.", theme.small, fg=SUB).pack(anchor="w")

        head = frame(f)
        head.pack(fill="x", pady=(px(8), px(8)))
        self.head = Switch(head, theme, lambda on: change(head_tracking=on))
        self.head.pack(side="right")
        Text(head, "Head tracking", theme.bold).pack(anchor="w")
        Text(head, "Sends your head movement to OpenTrack. Ctrl+Alt+Home centers the view.", theme.small,
             fg=SUB).pack(anchor="w")

        self.live, v = self._panel(20)
        grid = frame(v)
        grid.pack(fill="x")
        self.stats: dict[str, tk.Label] = {}
        for i, (key, unit, label) in enumerate((("fps", "fps", "Frame rate"), ("mbps", "Mbps", "Bitrate"),
                                                ("send", "ms", "Send time"), ("frames", "", "Frames sent"))):
            grid.grid_columnconfigure(i % 2, weight=1, uniform="stat")
            tile = Box(grid, theme, bg=SOFT, outside=CARD, radius=16)
            tile.grid(row=i // 2, column=i % 2, sticky="ew", padx=(px(10) if i % 2 else 0, 0), pady=(px(10) if i > 1 else 0, 0))
            inner = frame(tile)
            inner.pack(fill="x", padx=px(18), pady=px(14))
            number = frame(inner)
            number.pack(anchor="w")
            self.stats[key] = Text(number, "–", theme.title)
            self.stats[key].pack(side="left")
            Text(number, unit, theme.bold, fg=SUB).pack(side="left", anchor="s", padx=(px(6), 0), pady=(0, px(4)))
            Text(inner, label, theme.small, fg=SUB).pack(anchor="w")
        Text(v, "Settings", theme.bold).pack(anchor="w", pady=(px(18), px(6)))
        self.used: dict[str, Text] = {}
        for title in ("Connection", "Bitrate limit", "Monitor", "Encoder", "Head tracking"):
            line = frame(v)
            line.pack(fill="x", pady=px(4))
            Text(line, title, theme.label, fg=SUB).pack(side="left")
            self.used[title] = Text(line, "", theme.label_bold)
            self.used[title].pack(side="right")
        Text(v, "Stop streaming to change these.", theme.label, fg=SUB).pack(anchor="w", pady=(px(10), 0))

    def show_stats(self, stats: Any) -> None:
        for key, text in (("fps", f"{stats.fps:.0f}"), ("mbps", f"{stats.bitrate_mbps:.1f}"),
                          ("send", f"{stats.last_send_ms:.2f}"), ("frames", f"{stats.frames:,}")):
            self.stats[key].configure(text=text)

    def clear_stats(self) -> None:
        for label in self.stats.values():
            label.configure(text="–")

    def show(self, m: Model, cfg: StreamConfig) -> None:
        if not self._present(m, flow.stream_view(m)):
            return
        on, stopping, free = m.stream == "live", m.stream == "stopping", not m.working
        fast = cfg.transport_mode == "rndis-tcp"
        need_setup = fast and not m.fast_ready and not (on or stopping)
        self._hero_action = "stop_stream" if on or stopping else "stop_analog" if m.live.running else "stream"
        if on or stopping:
            self.title.configure(text="Streaming your PC" if on else "Stopping")
            self.sub.configure(text="Stopping brings the DJI screen back. Ctrl+Alt+S works too." if on else
                               "The DJI screen comes back in a few seconds.")
            self.start.update_button(text="Stop streaming", enabled=on)
        else:
            self.title.configure(text="Stream your PC")
            self.sub.configure(text="Stop Analog first. Only one of them can use the goggles' screen."
                               if m.live.running else START_SUB)
            self.start.update_button(text="Stop Analog" if m.live.running else "Start streaming", enabled=free)
        for b in self.setup_buttons:
            b.update_button(enabled=free)
        ready = "25 to 30 ms. Ready on this PC." if m.fast_ready else "25 to 30 ms. One-time setup."
        self.connection.chips["rndis-tcp"].update_button(detail=ready)
        self.connection.choose(cfg.transport_mode, enabled=free)
        self.rate.choose(cfg.bitrate, enabled=free)
        self.monitor.choose(str(cfg.output_idx), enabled=free)
        self.encoder.show(flow.encoder_options(m, cfg.encoder_mode), cfg.encoder_mode)
        self.hud.show(cfg.show_hud)
        self.head.show(cfg.head_tracking)
        encoder = m.encoder or cfg.encoder_mode
        for title, text in (("Connection", "Fast" if fast else "Plug and play"),
                            ("Bitrate limit", f"{flow.mbps(cfg.bitrate)} Mbps"), ("Monitor", str(cfg.output_idx + 1)),
                            ("Encoder", flow.ENCODER_NAMES.get(encoder, "Automatic")),
                            ("Head tracking", HEAD_STATES[m.head])):
            self.used[title].configure(text=text)
        running = on or stopping
        stack([(self.setup, need_setup), (self.hero, not need_setup), (self.live, running),
               (self.settings, not running)], self.theme.px(GAP))


# ------------------------------------------------------------------ Device


class DevicePage(Page):
    name = "Device"

    def __init__(self, parent: tk.Misc, theme: Theme, act: Act) -> None:
        super().__init__(parent, theme, act)
        self.card, inner = self._panel(22)
        top = frame(inner)
        top.pack(fill="x", pady=(0, theme.px(16)))
        self.check = small_button(top, theme, "Check again", lambda: act("refresh"))
        self.check.pack(side="right")
        Text(top, "Device", theme.title).pack(side="left")
        self.rows = RowList(inner, theme, act)
        self.rows.pack(fill="x")
        self.uninstall = StripCard(self.home.body, theme, act)

    def show(self, m: Model, cfg: StreamConfig) -> None:
        if not self._present(m, flow.device_view(m)):
            return
        self.check.update_button(text="Checking" if m.connect == "read" else "Check again",
                                 enabled=flow.allowed(m, "refresh"))
        self.rows.show(flow.device_rows(m), lambda a: flow.allowed(m, a))
        self.uninstall.show(UNINSTALL, m)
        stack([(self.card, True), (self.uninstall, m.goggles is not None)], self.theme.px(GAP))


UNINSTALL = Strip("Uninstall everything", "Puts the goggles back to stock.", (("Uninstall", "uninstall"),))

# ------------------------------------------------------------------ Logs


class LogsPage(Page):
    name = "Logs"
    KEEP = 4000  # lines shown; the log file has everything

    def __init__(self, parent: tk.Misc, theme: Theme, act: Act, read_goggles: Callable[[], None]) -> None:
        super().__init__(parent, theme, act)
        px = theme.px
        self._read_goggles = read_goggles
        self._source = "pc"
        self.card = Box(self.home.body, theme)
        inner = frame(self.card)
        inner.pack(fill="both", expand=True, padx=px(28), pady=px(26))
        top = frame(inner)
        top.pack(fill="x")
        Text(top, "Logs", theme.title).pack(side="left")
        self.tabs = {
            key: small_button(top, theme, text, lambda k=key: self.pick(k), "tab")
            for key, text in (("goggles", "Goggles"), ("pc", "This PC"))
        }
        for tab in self.tabs.values():
            tab.pack(side="right", padx=(px(6), 0))
        foot = frame(inner)
        foot.pack(side="bottom", fill="x")
        Text(foot, "A report packs these logs and your goggles' details into one .zip file, to send when you ask for "
             "help.", theme.label, fg=SUB, wrap=True).pack(anchor="w", fill="x", pady=(px(14), px(14)))
        line = frame(foot)
        line.pack(fill="x")
        self.report = Button(line, theme, "Save report", lambda: act("report"))
        for b in (self.report, Button(line, theme, "Open folder", lambda: act("open_logs"), kind="ghost"),
                  Button(line, theme, "Clear", lambda: act("clear_logs"), kind="ghost")):
            b.pack(side="left", padx=(0, px(10)))
        well = Box(inner, theme, bg=SOFT, outside=CARD, radius=16)
        well.pack(fill="both", expand=True, pady=(px(16), 0))
        self.text = tk.Text(well, bg=SOFT, fg="#d3d6db", font=theme.mono, bd=0, highlightthickness=0, wrap="word",
                            width=10, height=4, spacing1=px(2), spacing3=px(2), insertwidth=0, state="disabled",
                            selectbackground=BLUE, selectforeground="#0b1626")
        self.text.pack(fill="both", expand=True, padx=px(18), pady=px(16))
        self.lines: list[str] = []
        self.card.pack(fill="both", expand=True)

    def pick(self, source: str) -> None:
        self._source = source
        if source == "goggles":
            self._fill("Reading the goggles' logs.")
            self._read_goggles()
        else:
            self._fill("\n".join(self.lines) or "Nothing logged yet.")
        self._mark()

    def _mark(self) -> None:
        for key, tab in self.tabs.items():
            tab.update_button(kind="tab_on" if key == self._source else "tab")

    def _fill(self, text: str) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.text.see("end")
        self.text.configure(state="disabled")

    def show_goggles(self, text: str) -> None:
        if self._source == "goggles":
            self._fill(text.strip() or "The goggles have nothing logged.")

    def add(self, lines: list[str]) -> None:
        first = not self.lines
        self.lines = (self.lines + lines)[-self.KEEP:]
        if self._source != "pc":
            return
        if first or len(lines) >= self.KEEP:
            self._fill("\n".join(self.lines))
            return
        follow = self.text.yview()[1] > 0.999
        self.text.configure(state="normal")
        self.text.insert("end", "\n" + "\n".join(lines))
        extra = int(self.text.index("end-1c").split(".")[0]) - self.KEEP
        if extra > 0:
            self.text.delete("1.0", f"{extra + 1}.0")
        self.text.configure(state="disabled")
        if follow:
            self.text.see("end")

    def clear(self) -> None:
        self.lines = []
        self.pick("pc")

    def show(self, m: Model, cfg: StreamConfig) -> None:
        self._present(m, None)
        self._mark()
