# SPDX-License-Identifier: GPL-3.0-or-later
"""The desktop app: one window for setting up Analog, streaming and device care.

flow.py decides what each page says, ui/ draws it, and this file runs the work:
device access happens on worker threads, the model only changes on the Tk thread.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox
import traceback
from typing import Any, Callable

from . import __app_name__, __version__, update
from .analog import AnalogController
from .config import StreamConfig, load_settings, save_settings
from .device import DeviceController, stop_bundled_adb_server
from .diagnostics import RotatingLogWriter, export_support_bundle, log_file_path
from .flow import Live, Model, Strip, app_update_notice, device_rows, last_line, side
from .gpu_probe import detect_best_encoder
from .head_tracker import HeadTracker
from .hotkey import VK_HOME, GlobalHotkey
from .install import MIN_BATTERY, Goggles, Installer, Outcome, steps
from .state import AppState, DeviceTaskRunner, StateMachine
from .streamer import StreamStats, StreamWorker
from .ui.pages import AnalogPage, DevicePage, LogsPage, Page, SidePanel, StreamPage
from .ui.theme import BG, Theme, make_dpi_aware
from .ui.widgets import Button, Text
from .usb_state import UsbState, goggles_on_usb

PAGES = ("Analog", "Stream", "Device", "Logs")
WATCH_MS = 1500
CLIPS_DIR = Path.home() / "Videos" / "OpenN3Display"


@dataclass(frozen=True)
class Reading:
    """Everything one look at the goggles found."""

    goggles: Goggles
    live: Live
    dji_screen: bool
    fast_ready: bool


def live_from(status: dict[str, Any]) -> Live:
    if not status.get("analog_running"):
        return Live()
    return Live(True, status.get("channel") or "", status.get("freq_mhz"), bool(status.get("recording")),
                status.get("rssi_db"))


def read_goggles(cfg: StreamConfig) -> Reading:
    """Read the goggles over ADB. Never restarts ADB and changes nothing on them."""
    installer = Installer(cfg)
    goggles = installer.read()
    status = installer.analog.read_live() or {}
    return Reading(goggles, live_from(status), bool(status.get("dji_screen")), installer.dev.ping_host())


def monitor_count() -> int:
    if sys.platform != "win32":
        return 1
    return max(1, ctypes.windll.user32.GetSystemMetrics(80))  # SM_CMONITORS


class OpenN3DisplayApp(tk.Tk):
    _head: HeadTracker | None = None  # only while a stream with head tracking runs
    _center_key: GlobalHotkey | None = None

    def __init__(self) -> None:
        super().__init__()
        self.title(f"{__app_name__} v{__version__}")
        self.configure(bg=BG)
        self.theme = Theme(self)
        px = self.theme.px
        # Leave room for the title bar and the taskbar; pages scroll when they don't fit.
        width, height = min(px(880), self.winfo_screenwidth()), min(px(670), self.winfo_screenheight() - px(90))
        self.geometry(f"{width}x{height}")
        self.minsize(width, min(height, px(520)))
        self._dark_title_bar()

        settings_warnings: list[str] = []
        self.cfg = load_settings(on_warn=settings_warnings.append)
        self.cfg.receiver_backend = "video0"
        self.cfg.auto_start_device = self.cfg.auto_enable_adb = True

        self._destroyed = False
        self._log_queue: queue.Queue[str] = queue.Queue(maxsize=500)
        self._file_logger = RotatingLogWriter()
        self._file_logger.write(f"=== {__app_name__} v{__version__} session started ===")
        for warn in settings_warnings:
            self._log(f"WARNING: {warn}")
        self._stats_queue: queue.Queue[StreamStats] = queue.Queue(maxsize=16)
        self._stream_worker: StreamWorker | None = None
        self._started_device = False
        self._fsm = StateMachine()
        self._tasks = DeviceTaskRunner(self._fsm, on_bg_error=self._log)
        self._hotkey = GlobalHotkey()

        self.m = Model()
        self._page = "Analog"
        self._recent_log: list[str] = []
        self._status_epoch = 0  # a reading started before the last change is dropped
        self._lost = 0  # missed answers in a row
        self._ticks = 0
        self._restart_boot_id = ""
        self._restart_since = 0.0
        self._render_pending = False

        self._resizing_until = 0.0
        self._last_win_size = (0, 0)
        self._resize_hidden = False
        self._resize_restore_id: str | None = None

        self._app_layout = update.detect_layout()
        self._app_release: update.Release | None = None
        self._app_prepared: update.Prepared | None = None

        self._build_ui()
        self._render_now()
        self._register_global_hotkey()
        self.bind("<Configure>", self._on_root_configure)
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._drain_queues)
        self.after(200, self._watch)
        self.after(700, self._probe_gpu_async)
        self.after(500, self._app_update_startup)  # runs once the main loop has drawn the window
        self.after(update.FIRST_CHECK_MS, self._app_update_tick)

    # ------------------------------------------------------------ Window --

    def _dark_title_bar(self) -> None:
        if sys.platform != "win32":
            return
        try:
            self.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            val = ctypes.c_int(1)
            for attr in (20, 19):
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
        except Exception:
            pass

    def _build_ui(self) -> None:
        t, px = self.theme, self.theme.px
        header = tk.Frame(self, bg=BG, height=px(64))
        header.pack(fill="x", padx=(px(24), px(16)))
        header.pack_propagate(False)
        Text(header, __app_name__, t.name).pack(side="left")
        self._nav: dict[str, Button] = {}
        nav = tk.Frame(header, bg=BG)
        nav.pack(side="right")
        for name in PAGES:
            b = Button(nav, t, name, lambda n=name: self._select_page(n), kind="nav", height=44, pad=18,
                       font=t.label_bold)
            b.pack(side="left", padx=(px(2), 0))
            self._nav[name] = b
        self._main = tk.Frame(self, bg=BG)
        self._main.pack(fill="both", expand=True)
        self._side = SidePanel(self._main, t)
        self._side.pack(side="left", fill="y", padx=(px(16), 0), pady=(0, px(16)))
        self._holder = tk.Frame(self._main, bg=BG)
        self._holder.pack(side="left", fill="both", expand=True, padx=(px(14), px(16)), pady=(0, px(16)))
        self._analog = AnalogPage(self._holder, t, self._act, self._on_pick_channel)
        self._analog.choose("R", 5)
        self._stream = StreamPage(self._holder, t, self._act, self._change_settings, self.cfg, monitor_count())
        self._logs = LogsPage(self._holder, t, self._act, self._on_read_goggles_logs)
        self._pages: dict[str, Page] = {
            "Analog": self._analog, "Stream": self._stream,
            "Device": DevicePage(self._holder, t, self._act), "Logs": self._logs,
        }

    def _select_page(self, name: str) -> None:
        self._page = name
        self._render_now()

    def _render(self) -> None:
        """Redraw soon. Several changes in a row cost one redraw."""
        if not self._render_pending:
            self._render_pending = True
            self._safe_after(0, self._render_now)

    def _render_now(self) -> None:
        self._render_pending = False
        self.m.log_tail = "\n".join(self._recent_log)
        self._side.show(side(self.m))
        for name, button in self._nav.items():
            button.update_button(kind="nav_on" if name == self._page else "nav")
        page = self._pages[self._page]
        page.show(self.m, self.cfg)
        if not page.winfo_manager():
            for other in self._pages.values():
                other.pack_forget()
            page.pack(fill="both", expand=True)

    def _on_wheel(self, event: tk.Event) -> None:
        if not isinstance(event.widget, tk.Text):
            self._pages[self._page].wheel(event)

    def _on_root_configure(self, event: tk.Event) -> None:
        """Hide the page while the window is being resized, so dragging stays smooth."""
        if event.widget is not self:
            return
        size = (event.width, event.height)
        if self._last_win_size == (0, 0) or size == self._last_win_size:
            self._last_win_size = size
            return
        self._last_win_size = size
        self._resizing_until = time.monotonic() + 0.18
        if not self._resize_hidden:
            self._resize_hidden = True
            self._holder.pack_forget()
        if self._resize_restore_id is not None:
            self.after_cancel(self._resize_restore_id)
        self._resize_restore_id = self.after(120, self._finish_resize)

    def _finish_resize(self) -> None:
        self._resize_restore_id = None
        if self._destroyed or not self._resize_hidden:  # it stays open while closing waits for a task
            return
        self._resize_hidden = False
        px = self.theme.px
        self._holder.pack(side="left", fill="both", expand=True, padx=(px(14), px(16)), pady=(0, px(16)))

    def report_callback_exception(self, exc: Any, val: Any, tb: Any) -> None:
        """Errors in the window go to the log; the packaged app has no console."""
        self._log("Window error: " + "".join(traceback.format_exception(exc, val, tb)).strip())

    @property
    def _closing(self) -> bool:
        return self._fsm.is_closing

    @property
    def _streaming(self) -> bool:
        return self._fsm.is_streaming_lifecycle

    def _safe_after(self, ms: int, fn: Callable[[], object]) -> None:
        """Run ``fn`` on the Tk thread unless the window is closing. Safe from any thread."""
        if self._closing or self._destroyed:
            return

        def _wrapped() -> None:
            if self._closing or self._destroyed:
                return
            fn()

        try:
            self.after(ms, _wrapped)
        except (tk.TclError, RuntimeError):
            pass

    def _log(self, msg: str) -> None:
        self._file_logger.write(msg)
        line = f"{datetime.now():%H:%M:%S}  {msg}"
        while True:
            try:
                self._log_queue.put_nowait(line)
                return
            except queue.Full:
                try:
                    self._log_queue.get_nowait()
                except queue.Empty:
                    pass

    def _push_stats(self, stats: StreamStats) -> None:
        try:
            self._stats_queue.put_nowait(stats)
        except queue.Full:
            try:
                self._stats_queue.get_nowait()
                self._stats_queue.put_nowait(stats)
            except (queue.Empty, queue.Full):
                pass

    def _drain_queues(self) -> None:
        if self._closing:
            return
        resizing = time.monotonic() < self._resizing_until
        try:
            if self._hotkey.pressed():
                self._on_hotkey()
            center = self._center_key  # one look: the stream's thread clears it when the stream ends
            if center is not None and center.pressed():
                self._on_center_head()
            if not resizing:
                self._show_news()
        finally:  # one error must not end the log, the statistics and the shortcut
            self._safe_after(150 if resizing else 100, self._drain_queues)

    def _show_news(self) -> None:
        """Put new log lines and the latest stream statistics on the pages."""
        lines = []
        while not self._log_queue.empty():
            lines.append(self._log_queue.get_nowait())
        if lines:
            self._logs.add(lines)
            self._recent_log = (self._recent_log + [ln[10:] for ln in lines])[-6:]  # without the time
            if self.m.setup == "install" or self.m.uninstall == "run":
                self._render()
        latest: StreamStats | None = None
        while not self._stats_queue.empty():
            latest = self._stats_queue.get_nowait()
        if latest is not None:
            self._stream.show_stats(latest)

    def _register_global_hotkey(self) -> None:
        """Ctrl+Alt+S starts and stops the stream, also inside a full-screen game."""
        self._hotkey.stop()  # a shortcut that is still registered would refuse its own successor
        self._hotkey = GlobalHotkey()
        if not self._hotkey.start():
            self._log("Ctrl+Alt+S doesn't work now: another program, or a second copy of this app, uses it.")

    def _on_hotkey(self) -> None:
        if self._streaming:
            self._log("Ctrl+Alt+S: stopping the stream.")
            self._on_stop_stream()
        else:
            self._log("Ctrl+Alt+S: starting the stream.")
            self._on_start_stream()

    def _start_head_tracking(self, cfg: StreamConfig) -> None:
        """Runs on the stream's thread. Head tracking is an extra: the stream goes on without it."""
        try:
            self._head = HeadTracker(
                cfg, on_log=self._log, on_state=lambda state: self._safe_after(0, lambda: self._set(head=state)))
            self._safe_after(0, lambda: self._set(head="waiting"))  # before the first "on" can come
            self._head.start()
        except Exception as exc:
            self._log(f"Head tracking didn't start: {exc}")
            self._stop_head_tracking()
            return
        self._log(f"Head tracking: sending to OpenTrack at {cfg.head_host}:{cfg.head_port}.")
        self._center_key = GlobalHotkey(key=VK_HOME)
        if not self._center_key.start():
            self._log("Ctrl+Alt+Home doesn't work now: another program uses it. Use OpenTrack's own center key.")

    def _stop_head_tracking(self) -> None:
        head, key = self._head, self._center_key
        self._head = self._center_key = None
        if key is not None:
            key.stop()
        if head is not None:
            head.stop()
            self._safe_after(0, lambda: self._set(head=""))

    def _on_center_head(self) -> None:
        head = self._head  # one look: the stream's thread clears it when the stream ends
        if head is not None:
            head.recenter()
            self._log("Head tracking: this is straight ahead now.")

    # ------------------------------------------------------------ Buttons --

    def _act(self, action: str) -> None:
        """Every button in the pages ends up here."""
        {
            "connect": self._on_connect,
            "driver": self._on_install_usb_driver,
            "refresh": self._on_check_again,
            "home": self._on_home,
            "review": lambda: self._set(setup="review"),
            "install": self._on_install,
            "reinstall": lambda: self._on_install(reinstall=True),
            "pc_only": self._on_pc_only,
            "uninstall": self._on_ask_uninstall,
            "uninstall_no": lambda: self._set(uninstall=""),
            "uninstall_yes": self._on_uninstall_everything,
            "report": self._on_export_support_bundle,
            "network": self._on_assign_rndis,
            "restore": self._on_force_restore,
            "stream": self._on_start_stream,
            "stop_stream": self._on_stop_stream,
            "stream_plug": self._on_stream_plug_and_play,
            "swap_to_stream": lambda: self._on_start_stream(stop_analog=True),
            "stream_back": lambda: self._set(stream=""),
            "start_analog": self._on_analog_start,
            "stop_analog": self._on_analog_stop,
            "scan": self._on_analog_scan,
            "scan_close": self._on_close_scan,
            "bars": self._on_analog_bars,
            "record": self._on_analog_record,
            "copy_clip": self._on_analog_copy_clip,
            "open_clips": lambda: self._open_folder(CLIPS_DIR),
            "open_logs": lambda: self._open_folder(log_file_path().parent),
            "clear_logs": self._logs.clear,
            "notice_close": self._on_close_notice,
            "app_update_check": self._on_app_update_check,
            "app_update": self._on_app_update,
            "app_update_later": self._on_close_notice,
            "open_releases": self._on_open_releases,
            "app_recover": self._on_app_recover,
        }[action]()

    def _set(self, **changes: Any) -> None:
        for key, value in changes.items():
            setattr(self.m, key, value)
        self._render()

    def _notify(self, title: str, text: str, *buttons: tuple[str, str], page: str = "") -> None:
        """Show a message on top of a page until it is closed."""
        self.m.notices[page or self._page] = Strip(title, text, (*buttons, ("Close", "notice_close")))
        self._render()

    def _on_close_notice(self) -> None:
        self.m.notices.pop(self._page, None)
        self._render()

    def _on_check_again(self) -> None:
        self._refresh_all_status_async()
        self._probe_gpu_async()  # a new graphics driver counts without restarting the app

    def _on_home(self) -> None:
        was_restart = self.m.setup == "restart"
        self._set(setup="", reinstall=False, marks={}, outcome=None, zadig=False, restart_slow=False)
        if was_restart or self.m.goggles is None:
            self._refresh_all_status_async()
        else:
            self._update_steps()

    def _change_settings(self, **changes: Any) -> None:
        if not self._fsm.is_idle:
            self._render()
            return
        try:
            cfg = replace(self.cfg, **changes)
            cfg.validate()
            self.cfg = cfg
            save_settings(cfg)
        except (OSError, ValueError) as exc:
            self._notify("Couldn't save this setting", str(exc))
        self._render()

    def _open_folder(self, folder: Path, select: Path | None = None) -> None:
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if sys.platform == "win32":
                subprocess.Popen(["explorer", f"/select,{select}" if select else str(folder)])
            else:
                subprocess.Popen(["xdg-open", str(folder)])
        except OSError as exc:
            self._log(f"Could not open {folder}: {exc}")

    # ------------------------------------------------------------ Watching the goggles --

    def _watch(self) -> None:
        """Look for the goggles every moment, but never while something else talks to them."""
        self._ticks += 1
        if self._fsm.is_idle:
            m, tick = self.m, self._ticks
            epoch = self._status_epoch
            if m.setup == "restart":
                if tick % 2 == 0 and m.restart != "no_menu":  # that answer is final
                    self._tasks.submit_background("watch", lambda: self._watch_restart(epoch))
            elif m.connect != "read":
                # ADB is on but reading failed: the goggles may still be starting, so look again.
                retry = m.connect == "failed" and m.adb_came_on and tick % 10 == 0
                known, quiet, net = m.goggles is not None, m.connect == "" or retry, m.fast_ready
                self._tasks.submit_background("watch", lambda: self._watch_goggles(epoch, known, quiet, net, tick))
        self._safe_after(WATCH_MS, self._watch)

    def _watch_goggles(self, epoch: int, known: bool, quiet: bool, net: bool, tick: int) -> None:
        usb = goggles_on_usb()
        status: dict[str, Any] | None = None
        answers = True
        if known:
            if usb != "absent" and tick % 3 == 0:
                ctl = AnalogController(self.cfg)
                status = ctl.read_live()
                answers = status is not None
                # The USB network needs a few seconds to return after ADB was turned on.
                net = net or (answers and ctl.dev.ping_host())
        elif quiet and usb != "absent":
            # ADB is already on after a restart with Persistent Root, or from an earlier session.
            # One try per tick: the watch comes back in WATCH_MS anyway.
            answers = DeviceController(self.cfg).adb_answers()
        self._safe_after(0, lambda: self._seen(epoch, usb, known, quiet, answers, net, status))

    def _seen(self, epoch: int, usb: UsbState, known: bool, quiet: bool, answers: bool, net: bool,
              status: dict[str, Any] | None) -> None:
        if epoch != self._status_epoch or not self._fsm.is_idle:
            return
        m = self.m
        before = (m.usb, m.live, m.dji_screen, m.goggles, m.fast_ready)
        m.usb = usb
        if usb == "ready":
            m.zadig = False
        if usb == "absent" and m.connect == "failed":
            m.connect = ""
        if known:
            if status is not None:
                self._lost = 0
                m.fast_ready = net
                self._show_live(live_from(status), bool(status.get("dji_screen")))
            elif usb == "absent" or not answers:
                self._lost += 1
                if self._lost >= 2:  # USB drops for a moment when Analog starts or stops
                    self._forget_goggles()
        elif quiet and usb != "absent" and answers:
            self._refresh_all_status_async()
        if before != (m.usb, m.live, m.dji_screen, m.goggles, m.fast_ready):
            self._render()

    def _show_live(self, live: Live, dji_screen: bool) -> None:
        m = self.m
        if live.running and live.channel and live.channel != m.live.channel:
            self._analog.choose(live.channel[0], int(live.channel[1:]))
        m.live, m.dji_screen = live, dji_screen

    def _forget_goggles(self) -> None:
        m = self.m
        self._lost = 0
        m.goggles, m.live, m.dji_screen, m.fast_ready = None, Live(), None, False
        if m.setup in ("review", "battery"):
            m.setup = ""
        if m.uninstall == "ask":
            m.uninstall = ""

    def _apply_reading(self, r: Reading) -> None:
        m = self.m
        self._lost = 0
        m.goggles, m.fast_ready, m.connect, m.connect_error = r.goggles, r.fast_ready, "", ""
        self._show_live(r.live, r.dji_screen)
        if m.setup == "battery" and (r.goggles.battery or 0) >= MIN_BATTERY:
            m.setup = ""
        self._update_steps()
        self._render()

    def _update_steps(self) -> None:
        """Keep the list while an install runs or its result is on screen."""
        if self.m.goggles and self.m.setup in ("", "review", "battery"):
            self.m.steps = steps(self.m.goggles)

    def _refresh_all_status_async(self) -> None:
        """Read the goggles again in the background. ADB is never restarted here."""
        if not self._fsm.is_idle:
            return
        self._status_epoch += 1
        epoch, cfg = self._status_epoch, self.cfg
        self.m.connect = "read"
        self._render()

        def work() -> None:
            reading: Reading | None = None
            error = ""
            if DeviceController(cfg).wait_for_adb_ready(timeout=1.5):
                for attempt in range(2):
                    try:
                        reading, error = read_goggles(cfg), ""
                        break
                    except Exception as exc:
                        error = str(exc) or type(exc).__name__
                        self._log(f"Reading the goggles failed: {error}")
                        if attempt == 0:
                            time.sleep(1.0)
            usb = goggles_on_usb()
            self._safe_after(0, lambda: _done(reading, error, usb))

        def _done(reading: Reading | None, error: str, usb: UsbState) -> None:
            if epoch != self._status_epoch:
                return
            self.m.usb = usb
            if reading is not None:
                self._apply_reading(reading)
            else:
                self._forget_goggles()
                self.m.connect, self.m.connect_error = ("failed" if error else ""), error
                self.m.adb_came_on = bool(error)  # there is only an error when ADB answered
                self._render()

        if not self._tasks.submit_background("all_status", work):
            # An older reading is still finishing. Its answer is dropped, so ask again.
            self._safe_after(200, lambda: epoch == self._status_epoch and self._refresh_all_status_async())

    # ------------------------------------------------------------ Exclusive work --

    def _run_serialized_device_op(
        self,
        badge: str,
        fn: Callable[[], object],
        *,
        on_error: Callable[[str], None] | None = None,
        on_done: Callable[[], None] | None = None,
        refresh_after: bool = False,
        critical: bool = False,
    ) -> bool:
        """Run ``fn`` on a worker thread while nothing else may touch the goggles."""
        self._status_epoch += 1
        if self.m.connect == "read":
            self.m.connect = ""  # the answer of a running reading is dropped, so nothing else clears this
        self.m.notices.pop(self._page, None)

        def _on_err(exc: Exception) -> None:
            text = str(exc) or type(exc).__name__
            self._log(f"{badge} failed: {text}")
            show = on_error or (lambda t: self._notify("That didn't work", last_line(t)))
            self._safe_after(0, lambda: show(text))

        def _on_fin() -> None:
            def _ui_fin() -> None:
                if on_done is not None:
                    on_done()
                self._render()
                if refresh_after:
                    self._refresh_all_status_async()

            self._safe_after(0, _ui_fin)

        started = self._tasks.submit_exclusive(
            AppState.DEVICE_OP, badge, lambda _cancel: fn(), on_error=_on_err, on_finally=_on_fin, critical=critical
        )
        if not started:
            # The caller set its busy flags before asking; on_done clears them again.
            if on_done is not None:
                on_done()
            self._notify("The goggles are busy", "Wait until the current step has finished.")
        self._render()
        return started

    # ------------------------------------------------------------ Connect --

    def _on_connect(self) -> None:
        cfg = self.cfg
        self.m.connect, self.m.connect_error, self.m.adb_came_on = "adb", "", False

        def failed(text: str) -> None:
            self._set(connect="failed", connect_error=text)
            if self._page == "Device":  # the page itself has no room for the reasons
                self._page = "Analog"

        def work() -> None:
            ok, msg = DeviceController(cfg, on_log=self._log).enable_adb_session()
            self._log(f"Developer access: {msg}")
            if not ok:
                raise RuntimeError(msg)
            self._safe_after(0, lambda: self._set(connect="read", adb_came_on=True))
            reading = read_goggles(cfg)
            self._safe_after(0, lambda: self._apply_reading(reading))

        if not self._run_serialized_device_op("Connecting", work, on_error=failed):
            self.m.connect = ""

    def _on_install_usb_driver(self) -> None:
        cfg = self.cfg
        self.m.other_work = True

        def work() -> None:
            ok, msg = DeviceController(cfg, on_log=self._log).launch_mi04_driver_installer()
            if ok:
                self._safe_after(0, lambda: self._set(zadig=True))
            else:
                self._safe_after(0, lambda: self._notify("The driver tool didn't open", last_line(msg)))

        self._run_serialized_device_op("Opening the driver tool", work, on_done=lambda: self._set(other_work=False))

    # ------------------------------------------------------------ Install --

    def _on_install(self, reinstall: bool = False) -> None:
        m, cfg = self.m, self.cfg
        retry = m.setup == "failed"
        if m.goggles is None and not retry:
            return
        m.reinstall = reinstall or (retry and m.reinstall)
        if m.goggles is not None:
            if m.goggles.battery is None or m.goggles.battery < MIN_BATTERY:
                self._set(setup="battery")
                return
            m.steps = steps(m.goggles, reinstall=m.reinstall)
            m.old_version = m.goggles.version
            m.first_time = m.goggles.installed.menu == "none" and m.goggles.installed.data == "none"
            self._restart_boot_id = m.goggles.boot_id
        again = m.reinstall
        pending = m.outcome is not None and m.outcome.undo_pending
        m.setup, m.marks, m.outcome, m.zadig = "install", {}, None, False

        def on_step(key: str, state: str, _text: str) -> None:
            self._safe_after(0, lambda: self._set(marks={**self.m.marks, key: state}))

        def work() -> None:
            out = Installer(cfg, on_log=self._log, on_step=on_step).run(reinstall=again)
            if not out.ok and not out.failed and pending:
                out = replace(out, undo_pending=True)  # this try stopped before it could look
            self._log(f"Install: {'done' if out.ok else 'stopped at ' + (out.failed or 'the first checks')}. {out.message}")
            reading: Reading | None = None
            try:
                reading = read_goggles(cfg)
            except Exception as exc:
                self._log(f"Reading the goggles failed: {exc}")
            self._safe_after(0, lambda: self._after_install(out, reading))

        started = self._run_serialized_device_op(
            "Installing Analog", work, critical=True,
            on_error=lambda text: self._after_install(Outcome(False, text), None),
        )
        if not started:
            m.setup = ""

    def _after_install(self, out: Outcome, reading: Reading | None) -> None:
        m = self.m
        m.outcome = out
        m.setup = "restart" if out.ok else "failed"
        if out.ok:
            m.restart, m.restart_slow = "waiting", False
            self._restart_since = time.monotonic()
            if reading is not None:
                self._restart_boot_id = reading.goggles.boot_id
        if reading is not None:
            self._apply_reading(reading)
        self._render()

    def _watch_restart(self, epoch: int) -> None:
        state = Installer(self.cfg).after_restart(self._restart_boot_id)
        reading: Reading | None = None
        if state in ("ready", "no_menu"):
            try:
                reading = read_goggles(self.cfg)
            except Exception:
                return  # still starting; look again
        self._safe_after(0, lambda: self._restart_seen(epoch, state, reading))

    def _restart_seen(self, epoch: int, state: Any, reading: Reading | None) -> None:
        m = self.m
        if epoch != self._status_epoch or m.setup != "restart":
            return
        m.restart = state
        m.restart_slow = state in ("waiting", "starting") and time.monotonic() - self._restart_since > 150
        if reading is not None:
            self._apply_reading(reading)
        if state == "ready":
            m.setup = "done"
        self._render()

    def _on_pc_only(self) -> None:
        cfg = self.cfg
        self.m.pc_files = True

        def work() -> None:
            ok, msg = AnalogController(cfg, on_log=self._log).refresh_bundle()
            if not ok:
                raise RuntimeError(msg)

        def done() -> None:
            self.m.pc_files = False

        self._run_serialized_device_op("Copying Analog", work, on_done=done, refresh_after=True, critical=True)

    def _restore_rndis_dhcp(self, cfg: StreamConfig) -> str:
        """Undo the fixed USB network address of Fast network. Returns what went wrong, or ""."""
        try:
            ok, msg = DeviceController(cfg, on_log=self._log).restore_windows_rndis_dhcp()
        except Exception as exc:
            ok, msg = False, str(exc) or type(exc).__name__
        if msg:
            self._log(f"Fast network: {msg}")
        return "" if ok else "The goggles' USB network on this PC is still set by hand (see the log)."

    def _on_ask_uninstall(self) -> None:
        self.m.uninstall = "ask"
        self._select_page("Device")

    def _on_uninstall_everything(self) -> None:
        cfg = self.cfg
        self.m.uninstall = "run"

        def work() -> None:
            ok, msg = AnalogController(cfg, on_log=self._log).uninstall_everything()
            self._log(msg)
            net_problem = self._restore_rndis_dhcp(cfg)
            title = "Everything is uninstalled" if ok else "The uninstall didn't finish"
            text = "Restart the goggles once. ADB goes off then." if ok else f"{last_line(msg)} Try again, or save a report."
            if net_problem:
                text += f" {net_problem}"
            self._safe_after(0, lambda: self._notify(title, text, page="Device"))

        def done() -> None:
            self.m.uninstall = self.m.setup = ""

        self._run_serialized_device_op("Uninstalling", work, on_done=done, refresh_after=True, critical=True)

    # ------------------------------------------------------------ Analog --

    def _analog_op(self, busy: str, badge: str, call: Callable[[AnalogController], tuple[bool, str]], failed: str,
                   after: Callable[[], None] | None = None) -> None:
        """Run one Analog command, then show what the goggles are doing."""
        cfg = self.cfg
        self.m.analog_busy = busy

        def work() -> None:
            ctl = AnalogController(cfg, on_log=self._log)
            ok, msg = call(ctl)
            status = ctl.read_live()

            def show() -> None:
                if status is not None:
                    self._show_live(live_from(status), bool(status.get("dji_screen")))
                if not ok:
                    self._log(f"{badge}: {msg}")
                    on = self.m.live
                    if busy == "tune" and on.running and on.channel:
                        self._analog.choose(on.channel[0], int(on.channel[1:]))
                    self._notify(failed, last_line(msg), page="Analog")
                elif after is not None:
                    after()

            self._safe_after(0, show)

        def done() -> None:
            self.m.analog_busy = ""

        self._run_serialized_device_op(badge, work, on_done=done)

    def _channel(self) -> tuple[str, int]:
        return self._analog.bands.value or "R", int(self._analog.channels.value or 5)

    def _on_pick_channel(self, band: str, ch: int) -> None:
        if not self._fsm.is_idle or self.m.working:
            return
        self._analog.choose(band, ch)
        if self.m.live.running:
            self._analog_op("tune", "Changing channel", lambda c: c.tune(band, ch), "The channel didn't change")
        self._render()

    def _on_analog_start(self) -> None:
        band, ch = self._channel()
        self._on_close_scan()
        self._analog_op("start", "Starting Analog", lambda c: c.start_analog(band=band, ch=ch), "Analog didn't start")

    def _on_analog_stop(self) -> None:
        self._analog_op("stop", "Stopping Analog", lambda c: c.stop_analog(), "Analog didn't stop cleanly")

    def _on_analog_bars(self) -> None:
        self._analog_op("bars", "Color bars", lambda c: c.run_synth_test(duration_sec=6), "The color bars didn't show")

    def _on_analog_record(self) -> None:
        action = "stop" if self.m.live.recording else "start"
        self._analog_op("record", "Recording", lambda c: c.set_dvr(action), f"Recording didn't {action}")

    def _on_analog_scan(self) -> None:
        found: list[dict[str, object]] = []

        def scan(ctl: AnalogController) -> tuple[bool, str]:
            ok, rows, msg = ctl.scan_raceband()
            found.extend(rows)
            for r in rows:
                self._log(f"  {r['channel']} {r['freq_mhz']} MHz  ANT2 {r['rms2']}  ANT3 {r['rms3']}")
            return ok, msg

        self._analog_op("scan", "Scanning", scan, "The scan didn't work", after=lambda: self._analog.set_scan(found))

    def _on_close_scan(self) -> None:
        self._analog.set_scan(None)
        self._render()

    def _on_analog_copy_clip(self) -> None:
        result: list[str] = []

        def copy(ctl: AnalogController) -> tuple[bool, str]:
            ok, clips, msg = ctl.list_dvr_clips()
            if not ok or not clips:
                return ok, msg
            ok, dest, msg = ctl.pull_dvr_clip(str(clips[0]["path"]), CLIPS_DIR)
            if dest is not None:
                result.append(dest.name)
            return ok, msg

        def after() -> None:
            if result:
                self._notify("Copied your last clip", f"{result[0]} is in your Videos folder, under OpenN3Display.",
                             ("Open folder", "open_clips"), page="Analog")
            else:
                self._notify("No clips yet", "There are no recordings on the goggles.", page="Analog")

        self._analog_op("copy", "Copying the last clip", copy, "The clip wasn't copied", after=after)

    # ------------------------------------------------------------ Stream --

    def _on_stream_plug_and_play(self) -> None:
        self._change_settings(transport_mode="usb-adb")
        self._on_start_stream()

    def _on_start_stream(self, stop_analog: bool = False) -> None:
        if not self._fsm.is_idle:
            if not self._streaming:
                self._notify("The goggles are busy", "Wait until the current step has finished.")
            return
        cfg = self.cfg
        try:
            save_settings(cfg)
        except OSError as exc:  # every change was saved already, so this copy is only a spare
            self._log(f"Couldn't save the settings: {exc}")
        self._started_device = False
        self._status_epoch += 1
        self._page = "Stream"  # the shortcut works from any page
        self._set(stream="checking", checks={}, stream_error="", encoder="", connect="", analog_stopped=stop_analog)
        self.m.notices.pop("Stream", None)
        err_holder: list[str] = [""]

        def on_check(key: str, state: str, text: str) -> None:
            self._safe_after(0, lambda: self._set(checks={**self.m.checks, key: (state, text)}))

        def work(cancel_ev: threading.Event) -> None:
            dev = DeviceController(cfg, on_log=self._log)
            try:
                if stop_analog:
                    on_check("analog", "run", "")
                    ok, msg = AnalogController(cfg, on_log=self._log).stop_analog()
                    if not ok:
                        on_check("analog", "fail", msg)
                        err_holder[0] = msg
                        return
                ok, msg = dev.start_receiver(cancel_event=cancel_ev, on_check=on_check)
                if not ok:
                    if not cancel_ev.is_set():
                        err_holder[0] = msg
                    self._log(f"The stream didn't start: {msg}")
                    return
                self._started_device = True
                if cancel_ev.is_set():
                    self._log("Stopped right after the receiver started.")
                    return
                encoder = dev.encoder or cfg.encoder_mode
                worker = StreamWorker(replace(cfg, encoder_mode=encoder), on_stats=self._push_stats, on_log=self._log)
                # Publish the worker before the last cancel check: a Stop pressed
                # from here on either sees the worker or is seen by this thread.
                self._stream_worker = worker
                if cancel_ev.is_set() or not self._fsm.transition(AppState.STREAMING, label="LIVE"):
                    self._log("Stopped before the stream began.")
                    return
                self._safe_after(0, lambda: self._on_stream_live(encoder))
                if cfg.head_tracking:
                    self._start_head_tracking(cfg)
                stats = worker.run()
                self._log(f"Stream ended after {stats.frames} frames ({stats.elapsed_sec:.1f} s).")
            except Exception as exc:
                if not cancel_ev.is_set():
                    err_holder[0] = str(exc) or type(exc).__name__
                self._log(f"Stream error: {exc}")
            finally:
                self._stream_worker = None
                self._stop_head_tracking()
                if self._started_device:
                    self._fsm.transition(AppState.RESTORING_STOCK, label="RESTORING...")
                    self._safe_after(0, lambda: self._set(stream="stopping"))
                    problem = ""
                    try:
                        r_ok, r_msg = dev.restore_stock_ui()
                        if not r_ok:
                            problem = r_msg
                    except Exception as r_exc:
                        problem = str(r_exc) or type(r_exc).__name__
                    finally:
                        self._started_device = False
                    if problem:
                        self._log(f"Bringing the DJI screen back failed: {problem}")
                        err_holder[0] = err_holder[0] or f"The DJI screen didn't come back: {problem}"

        started = self._tasks.submit_exclusive(
            AppState.PREPARING_RECEIVER,
            "STARTING...",
            work,
            on_finally=lambda: self._safe_after(0, lambda: self._on_stream_finished(err_holder[0])),
        )
        if not started:
            self._set(stream="")
            self._notify("The goggles are busy", "Wait until the current step has finished.")

    def _on_stream_live(self, encoder: str) -> None:
        if self._fsm.state == AppState.STREAMING:
            self._stream.clear_stats()
            self._set(stream="live", encoder=encoder)

    def _on_stream_finished(self, err_msg: str) -> None:
        self._set(stream="failed" if err_msg else "", stream_error=err_msg)
        self._refresh_all_status_async()

    def _on_stop_stream(self) -> None:
        if not self._streaming:
            return
        self._log("Stop requested.")
        self._fsm.transition(AppState.STOPPING, label="STOPPING...")
        self._tasks.cancel_active()
        self._stop_worker()
        self._set(stream="stopping")

    def _stop_worker(self) -> None:
        worker = self._stream_worker  # one look: the stream's thread clears it when the stream ends
        if worker:
            worker.stop()

    # ------------------------------------------------------------ Device --

    def _on_force_restore(self) -> None:
        """Bring the DJI screen back, stopping whatever is in the way first."""
        if self._tasks.has_active_critical:
            return
        cfg = self.cfg
        if self._tasks.has_active_exclusive:
            self._log("Restore: stopping the current task first.")
            self._tasks.cancel_active()
            self._stop_worker()

            def _wait() -> None:
                deadline = time.monotonic() + 45.0
                while self._tasks.has_active_exclusive and time.monotonic() < deadline:
                    time.sleep(0.1)
                self._safe_after(0, self._on_force_restore_idle)

            self._tasks.submit_background("force-restore-wait", _wait)
            return
        analog = self.m.live.running
        self.m.other_work = True

        def work() -> None:
            if analog:
                ok, msg = AnalogController(cfg, on_log=self._log).stop_analog()
            else:
                ok, msg = DeviceController(cfg, on_log=self._log).restore_stock_ui()
            self._log(f"Restore the DJI screen: {msg}")
            if ok:
                self._safe_after(0, lambda: self._notify("The DJI screen is back", "The goggles are ready to fly.", page="Device"))
            else:
                self._safe_after(0, lambda: self._notify("The DJI screen didn't come back",
                                                         f"{last_line(msg)} Restart the goggles to get it back.", page="Device"))

        self._run_serialized_device_op("Restoring the DJI screen", work, refresh_after=True,
                                       on_done=lambda: self._set(other_work=False))

    def _on_force_restore_idle(self) -> None:
        if self._tasks.has_active_exclusive:
            self._notify("The goggles are still busy", "Restart them to get the DJI screen back.", page="Device")
        else:
            self._on_force_restore()

    def _on_assign_rndis(self) -> None:
        cfg = self.cfg
        page = self._page
        self.m.other_work = True

        def work() -> None:
            dev = DeviceController(cfg, on_log=self._log)
            ok, msg = dev.assign_windows_rndis_ip()
            self._log(f"Fast network: {msg}")
            answers = False
            if ok:
                for _ in range(10):
                    answers = dev.ping_host()
                    if answers:
                        break
                    time.sleep(0.5)
                msg = "Windows saved the address, but the goggles don't answer yet. Unplug them, plug them in again, then check."

            def show() -> None:
                self.m.fast_ready = answers
                if answers:
                    self._render()
                else:
                    self._notify("The fast connection isn't ready", last_line(msg), page=page)

            self._safe_after(0, show)

        self._run_serialized_device_op("Setting up the fast network", work,
                                       on_done=lambda: self._set(other_work=False))

    def _probe_gpu_async(self) -> None:
        if not self._fsm.is_idle:
            self._safe_after(5000, self._probe_gpu_async)
            return
        ff = self.cfg.ffmpeg_path

        def work() -> None:
            try:
                res = detect_best_encoder(ff)
            except Exception as exc:
                self._log(f"Looking for video encoders failed: {exc}")
                self._safe_after(0, lambda: self._set(encoders=()))
                return
            self._log(f"Video encoders: {', '.join(res.available_modes) or 'none'}")
            for mode, detail in res.details.items():
                self._log(f"  {mode}: {detail}")
            self._safe_after(0, lambda: self._set(encoders=res.available_modes))

        self._tasks.submit_background("gpu_probe", work)

    # ------------------------------------------------------------ This app's updates --
    # update.py downloads and checks; update_swap.ps1 swaps after the window has closed.
    # None of this talks to the goggles: they are updated afterwards with Update now.

    def _app_update_startup(self) -> None:
        """The window is drawn: tell a waiting swap helper so, and show what the last update did."""
        try:
            updated = update.mark_healthy()
            result = update.take_result() or {}
        except OSError as exc:
            self._log(f"App update: couldn't read its state ({exc}).")
            return
        status, msg = result.get("status"), str(result.get("message") or "")
        if updated:
            self._log(f"App update: now running {__version__}.")
            self._notify(f"App updated to {__version__}", "Your settings were kept. If the goggles need new files, "
                         "the Analog page offers Update now.")
        elif status == "rolled_back":
            self._log(f"App update: went back to {__version__}. {msg}")
            self._notify("The app update was undone", f"{last_line(msg)} This is still version {__version__}.",
                         ("Open releases", "open_releases"))
        elif status == "failed":
            self._log(f"App update: didn't finish. {msg}")
            self._notify("The app update didn't finish", f"{last_line(msg)} This is still version {__version__}.")
        elif status == "recovered":
            self._notify("The app is back in its folder", last_line(msg))
        usual = self._app_layout.recovery_target()
        if usual is not None:
            self._notify("This is the previous version of the app",
                         f"It runs from {self._app_layout.target.name}, and {usual.name} is missing. Move it back?",
                         ("Move back", "app_recover"))

    def _app_update_tick(self) -> None:
        """Look for a new version now and then. Never while the goggles are busy."""
        delay = update.CHECK_EVERY_MS
        if self.cfg.update_checks:
            if self._fsm.is_idle and not self.m.working:
                self._check_app_update(manual=False)
            else:
                delay = 60_000
        self._safe_after(delay, self._app_update_tick)

    def _on_app_update_check(self) -> None:
        self._check_app_update(manual=True)

    def _check_app_update(self, *, manual: bool) -> None:
        if self.m.app_update in ("downloading", "ready"):
            return
        channel = self.cfg.update_channel
        if manual:
            self.m.notices.pop(self._page, None)
            self._set(app_update="checking")

        def work() -> None:
            res = update.check(channel, manual=manual)
            self._safe_after(0, lambda: self._app_update_checked(res, manual))

        if not self._tasks.submit_background("app-update", work) and manual:
            self._safe_after(1000, lambda: self.m.app_update == "checking" and self._set(app_update="none"))

    def _app_update_checked(self, res: update.Check, manual: bool) -> None:
        m = self.m
        if m.app_update in ("downloading", "ready"):
            return
        if m.app_update == "checking":
            m.app_update = "none"
        if res.status == "available" and res.release is not None:
            rel = self._app_release = res.release
            m.app_update, m.app_new_version, m.app_notes = "available", rel.version, rel.notes
            m.app_can_install = update.can_install(self._app_layout, rel)
            m.app_update_error = ""
            self._log(f"App update: {rel.version} is available ({'can be installed here' if m.app_can_install else 'releases page'}).")
            if manual or update.first_notice(rel.version):
                m.notices[self._page] = app_update_notice(m)
        elif res.status in ("current", "none"):
            m.app_checked = True
            if manual:
                text = f"Version {__version__} is the newest" + (" (prereleases included)." if self.cfg.update_channel
                                                                  == "prerelease" else ".")
                self._notify("This app is up to date", text if res.status == "current" else res.message)
        else:
            self._log(f"App update check: {res.message}")  # one line; no message unless asked
            if manual:
                self._notify("Couldn't check for updates", res.message)
        self._render()

    def _app_busy_reason(self) -> str:
        m = self.m
        if self._streaming or m.stream in ("checking", "live", "stopping"):
            return "Stop streaming first, then update the app."
        if m.setup == "install" or self._tasks.has_active_exclusive or m.working:
            return "Wait until the goggles are free, then update the app."
        if (m.outcome is not None and m.outcome.undo_pending) or (m.goggles and m.goggles.installed.interrupted):
            return "The goggles' last install is unfinished. Finish it with Repair first, then update the app."
        return ""

    def _on_open_releases(self) -> None:
        import webbrowser

        url = self._app_release.url if self._app_release else update.RELEASES_PAGE
        try:
            webbrowser.open(url if url.startswith("https://github.com/") else update.RELEASES_PAGE)
        except Exception as exc:
            self._log(f"Could not open {url}: {exc}")

    def _on_app_update(self) -> None:
        lay, rel = self._app_layout, self._app_release
        if rel is None or not self.m.app_can_install:
            self._on_open_releases()
            return
        ok, why = update.preflight(lay, backup_dir=self.cfg.backup_dir, busy=self._app_busy_reason())
        if not ok:
            self._notify("The app can't update itself right now", why)
            return
        self.m.notices.pop(self._page, None)
        if self._app_prepared is not None and self._app_prepared.version == rel.version:
            self._app_swap()
            return
        self._set(app_update="downloading", app_progress=0, app_update_error="")

        def progress(pct: int) -> None:
            self._safe_after(0, lambda: self._set(app_progress=pct))

        def work() -> None:
            try:
                prepared = update.prepare(rel, lay, on_log=self._log, progress=progress)
            except Exception as exc:
                text = str(exc) or type(exc).__name__
                self._log(f"App update failed: {text}")
                self._safe_after(0, lambda: self._app_update_failed(text))
                return
            self._safe_after(0, lambda: self._app_downloaded(prepared))

        if not self._tasks.submit_background("app-update-download", work):
            self._set(app_update="available")

    def _app_update_failed(self, text: str) -> None:
        self._app_prepared = None
        self._set(app_update="failed", app_update_error=text)
        self._notify("The app update didn't finish", f"{last_line(text)} Nothing was changed.")

    def _app_downloaded(self, prepared: update.Prepared) -> None:
        self._app_prepared = prepared
        self._set(app_update="ready")
        self._app_swap()

    def _app_swap(self) -> None:
        """Start the helper, then close. The helper swaps the folders once this app has ended."""
        busy = self._app_busy_reason()
        prepared = self._app_prepared
        if busy or prepared is None:
            self._notify("The app update is ready", f"{busy} Then click Update app.".strip())
            return
        lay = self._app_layout

        def work() -> None:
            try:
                # Our adb server keeps bin\adb.exe open: the helper couldn't replace the folder.
                stop_bundled_adb_server()
                ready = update.start_swap(prepared, pids=update.app_pids(lay), names=(lay.exe.stem,))
                if not update.wait_ready(ready, timeout=15.0):
                    raise update.UpdateError("The update helper didn't start. Windows may block PowerShell scripts.")
            except Exception as exc:
                text = str(exc) or type(exc).__name__
                self._log(f"App update failed: {text}")
                self._safe_after(0, lambda: self._app_update_failed(text))
                return
            self._log(f"App update: closing so {prepared.version} can take this app's place.")
            self._safe_after(0, self._on_close)

        self._tasks.submit_background("app-update-swap", work)

    def _on_app_recover(self) -> None:
        lay = self._app_layout
        if lay.recovery_target() is None or self.m.working:
            return

        def work() -> None:
            try:
                stop_bundled_adb_server()
                ready = update.start_recover(lay, pids=update.app_pids(lay), names=(lay.exe.stem,))
                if not update.wait_ready(ready, timeout=15.0):
                    raise update.UpdateError("The update helper didn't start.")
            except Exception as exc:
                text = str(exc) or type(exc).__name__
                self._safe_after(0, lambda: self._notify("The app couldn't be moved back", last_line(text)))
                return
            self._safe_after(0, self._on_close)

        self._tasks.submit_background("app-update-recover", work)

    # ------------------------------------------------------------ Logs --

    def _on_read_goggles_logs(self) -> None:
        if not self._fsm.is_idle or self.m.goggles is None:
            self._logs.show_goggles("Connect the goggles first." if self.m.goggles is None else
                                    "Not available while something else is running.")
            return
        cfg = self.cfg

        def work() -> None:
            try:
                receiver, display = DeviceController(cfg).read_device_logs()
                text = f"PC stream receiver\n{receiver}\n\nPC display\n{display}"
            except Exception as exc:
                text = f"The goggles' logs couldn't be read: {exc}"
            self._safe_after(0, lambda: self._logs.show_goggles(text))

        self._tasks.submit_background("device_logs", work)

    def _report_text(self) -> str:
        s = side(self.m)
        lines = [f"Goggles: {s.name}, {s.state}"]
        if s.facts:
            lines += [f"{k}: {v}" for k, v in zip(SidePanel.FACTS, s.facts)]
        lines += [f"{r.title}: {r.detail}" for r in device_rows(self.m)]
        if self.m.outcome and not self.m.outcome.ok:
            lines.append(f"Last install: stopped at {self.m.outcome.failed or 'the first checks'}. {self.m.outcome.message}")
        if self.m.stream_error:
            lines.append(f"Last stream: {self.m.stream_error}")
        return "\n".join(lines)

    def _on_export_support_bundle(self) -> None:
        page, text, cfg = self._page, self._report_text(), self.cfg

        def work() -> None:
            try:
                path, files = export_support_bundle(DeviceController(cfg), status_text=text)
            except Exception as exc:
                err = str(exc)
                self._log(f"Saving the report failed: {err}")
                self._safe_after(0, lambda: self._notify("The report wasn't saved", last_line(err), page=page))
                return
            self._log(f"Report saved ({len(files)} files): {path}")

            def done() -> None:
                self._open_folder(path.parent, select=path)
                self._notify("Report saved", f"{path.name} is selected in the folder that just opened.", page=page)

            self._safe_after(0, done)

        self._tasks.submit_background("export-support-bundle", work)

    # ------------------------------------------------------------ Close --

    def _on_close(self) -> None:
        if self._tasks.has_active_critical:
            messagebox.showwarning(
                "Your goggles are being changed",
                "Wait until this step has finished, then close the app.",
            )
            return
        if self._closing:
            return
        self._hotkey.stop()
        self._stop_worker()
        if self._tasks.has_active_exclusive:
            last = "bringing the DJI screen back" if self._streaming else f"finishing first ({self._fsm.label})"
            self.title(f"{__app_name__}: {last}")
        # Cancel active work and give it up to 45 s to bring the DJI screen back.
        self._tasks.begin_shutdown()
        self._close_by = time.monotonic() + 45.0
        self._wait_closed()

    def _wait_closed(self) -> None:
        """Close once the last task has ended. Waiting here for its thread could block both:
        a worker's after() returns only when this thread has handled it."""
        if self._tasks.has_active_exclusive:
            if self._tasks.has_active_critical or time.monotonic() < self._close_by:
                self.after(50, self._wait_closed)  # not _safe_after: that one is off while closing
                return
            self._log("The last task didn't end within 45 s. Closing anyway.")
        self._destroyed = True
        self.destroy()


def launch_gui() -> int:
    make_dpi_aware()
    app = OpenN3DisplayApp()
    try:
        app.mainloop()
    finally:
        # The adb server started from bin\adb.exe would outlive the app and keep that file
        # open, so the app folder couldn't be replaced (update) or deleted.
        stop_bundled_adb_server()
    return 0
