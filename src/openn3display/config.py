# SPDX-License-Identifier: GPL-3.0-or-later
"""Configuration models and empirically tested streaming presets."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path
import re
import shutil
import sys
from typing import Callable, Literal

EncoderMode = Literal["auto", "dxgi-nvenc", "d3d11-nvenc", "nvenc-cpu", "qsv-zc", "amf-d3d11", "testsrc2"]
TimestampMode = Literal["real", "zero", "synthetic"]
ReceiverBackend = Literal["video0", "omx"]
TransportMode = Literal["usb-adb", "rndis-tcp"]
VALID_ENCODER_MODES = ("auto", "dxgi-nvenc", "d3d11-nvenc", "nvenc-cpu", "qsv-zc", "amf-d3d11", "testsrc2")
VALID_RECEIVER_BACKENDS = ("video0", "omx")
VALID_TRANSPORT_MODES = ("usb-adb", "rndis-tcp")
VALID_UPDATE_CHANNELS = ("stable", "prerelease")
_HOST_RE = re.compile(r"\A[A-Za-z0-9._-]{1,253}\Z")
_RATE_RE = re.compile(r"\A[1-9]\d*[kKmM]\Z")


def _check_types(obj: object, ints: tuple[str, ...], bools: tuple[str, ...], texts: tuple[str, ...] = ()) -> None:
    """A hand-edited settings file can hold 5572.0, "false" or null. Refuse them here, where the
    file is read, instead of failing later on the goggles' port format or the monitor list."""
    for name in ints:
        value = getattr(obj, name)
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be a whole number, not {value!r}")
    for name in bools:
        if not isinstance(getattr(obj, name), bool):
            raise ValueError(f"{name} must be true or false, not {getattr(obj, name)!r}")
    for name in texts:
        if not isinstance(getattr(obj, name), str):
            raise ValueError(f"{name} must be text, not {getattr(obj, name)!r}")


def _rate_to_bps(rate: str) -> int:
    s = rate.strip().upper()
    if s.endswith("M"):
        return int(s[:-1]) * 1_000_000
    if s.endswith("K"):
        return int(s[:-1]) * 1_000
    return int(s)


@dataclass
class OmxConfig:
    """Device-side OMX decoder/renderer toggles for mod_pc_display_exp.so."""

    disable_reorder: bool = True
    tcp_nodelay: bool = True
    in_buf: int = 4
    main_buf: int = 4
    skip_sub: bool = True
    ts_mode: TimestampMode = "real"

    def to_env_args(self) -> list[str]:
        """Build `KEY=VAL` arguments accepted by `run_pcd_exp.sh`."""
        args: list[str] = []
        if self.disable_reorder:
            args.append("ODJI_PC_DISABLE_REORDER=1")
        if self.tcp_nodelay:
            args.append("ODJI_PC_TCP_NODELAY=1")
        if 1 <= self.in_buf <= 16:
            args.append(f"ODJI_PC_IN_BUF={self.in_buf}")
        if 1 <= self.main_buf <= 16:
            args.append(f"ODJI_PC_MAIN_BUF={self.main_buf}")
        if self.skip_sub:
            args.append("ODJI_PC_SKIP_SUB=1")
        if self.ts_mode in ("real", "zero"):
            args.append(f"ODJI_PC_TS_MODE={self.ts_mode}")
        return args

    def validate(self) -> None:
        _check_types(self, ("in_buf", "main_buf"), ("disable_reorder", "tcp_nodelay", "skip_sub"))
        if not (3 <= self.in_buf <= 16):
            raise ValueError("in_buf must be between 3 (VC8000D nBufferCountMin) and 16")
        if not (3 <= self.main_buf <= 16):
            raise ValueError("main_buf must be between 3 (sink/decoder min) and 16")
        if self.ts_mode not in ("real", "zero", "synthetic"):
            raise ValueError(f"Unsupported ts_mode: {self.ts_mode}")


@dataclass
class StreamConfig:
    """End-to-end host capture, encoding, transport, and device configuration."""

    host: str = "192.168.60.2"
    port: int = 5572
    transport_mode: TransportMode = "rndis-tcp"
    encoder_mode: EncoderMode = "auto"
    output_idx: int = 0
    fps: int = 60
    width: int = 1920
    height: int = 1080
    bitrate: str = "12M"
    bufsize: str = "400K"
    gop: int = 120  # periodic IDR only for receivers without the IDR back-channel
    max_fps: int = 0  # native sender encode-rate cap; 0 = same as fps
    reconnect_sec: float = 10.0  # native sender reconnect window; 0 = stop on first send failure
    dup_frames: bool = True
    duration_sec: float = 0.0  # 0 = stream until stopped
    listen_timeout_sec: int = 60
    use_experimental_mod: bool = True
    receiver_backend: ReceiverBackend = "video0"
    video0_max_queued: int = 3
    auto_start_device: bool = True
    auto_enable_adb: bool = True
    show_hud: bool = True
    ffmpeg_path: str = ""
    adb_path: str = ""
    opendji_root: str = ""
    backup_dir: str = r"C:\n3-backup"
    csv_log_path: str = ""
    head_tracking: bool = False  # send the goggles' head pose to OpenTrack while streaming
    head_host: str = "127.0.0.1"
    head_port: int = 4242  # OpenTrack's own default for "UDP over network"
    head_smooth_ms: int = 80  # replay the poses this much later but evenly; 0 = newest pose at once
    head_invert_yaw: bool = False
    head_invert_pitch: bool = False
    head_invert_roll: bool = False
    update_checks: bool = True  # look for a new version of this app on GitHub
    update_channel: str = "stable"  # "stable" or "prerelease"
    omx: OmxConfig = field(default_factory=OmxConfig)

    def effective_host(self) -> str:
        """Return target TCP host (`127.0.0.1` for driverless USB ADB forward, else RNDIS host)."""
        return "127.0.0.1" if self.transport_mode == "usb-adb" else self.host

    def effective_max_fps(self) -> int:
        """Encode-rate cap passed to the native sender (`max_fps`, or `fps` when 0)."""
        return self.max_fps if self.max_fps > 0 else self.fps

    def validate(self) -> None:
        _check_types(
            self,
            ("port", "output_idx", "fps", "width", "height", "gop", "video0_max_queued",
             "head_port", "head_smooth_ms"),
            ("dup_frames", "use_experimental_mod", "auto_start_device", "auto_enable_adb", "show_hud",
             "head_tracking", "head_invert_yaw", "head_invert_pitch", "head_invert_roll"),
            ("host", "head_host", "bitrate", "bufsize", "ffmpeg_path", "adb_path", "opendji_root", "backup_dir", "csv_log_path"),
        )
        if not _HOST_RE.fullmatch(self.host):
            raise ValueError(f"Invalid host: {self.host!r}")
        if not (1 <= self.port <= 65535):
            raise ValueError(f"Invalid port: {self.port}")
        if not _HOST_RE.fullmatch(self.head_host):
            raise ValueError(f"Invalid head_host: {self.head_host!r}")
        if not (1 <= self.head_port <= 65535):
            raise ValueError(f"Invalid head_port: {self.head_port}")
        if not (0 <= self.head_smooth_ms <= 500):
            raise ValueError("head_smooth_ms must be between 0 and 500")
        if self.transport_mode not in VALID_TRANSPORT_MODES:
            raise ValueError(f"Unsupported transport_mode: {self.transport_mode!r}")
        if self.encoder_mode not in VALID_ENCODER_MODES:
            raise ValueError(f"Unsupported encoder_mode: {self.encoder_mode!r}")
        if not (0 <= self.output_idx <= 7):
            raise ValueError("output_idx must be between 0 and 7")
        if self.receiver_backend not in VALID_RECEIVER_BACKENDS:
            raise ValueError(f"Unsupported receiver_backend: {self.receiver_backend!r}")
        # 0 = no cap. 1 freezes the picture: the frame on screen leaves the display queue
        # only when the next one replaces it, so with one slot nothing more is ever pushed.
        if not (self.video0_max_queued == 0 or 2 <= self.video0_max_queued <= 8):
            raise ValueError("video0_max_queued must be 0 (no cap) or between 2 and 8")
        if not (15 <= self.fps <= 240):
            raise ValueError(f"Invalid fps: {self.fps}")
        if not (320 <= self.width <= 3840) or (self.width % 2):
            raise ValueError("Width must be an even integer between 320 and 3840")
        if not (240 <= self.height <= 2160) or (self.height % 2):
            raise ValueError("Height must be an even integer between 240 and 2160")
        if not _RATE_RE.fullmatch(self.bitrate):
            raise ValueError(f"Invalid bitrate format: {self.bitrate!r} (expected e.g. '12M' or '6000K')")
        bps = _rate_to_bps(self.bitrate)
        if not (500_000 <= bps <= 100_000_000):
            raise ValueError(f"Bitrate out of range (500K..100M): {self.bitrate!r}")
        if not _RATE_RE.fullmatch(self.bufsize):
            raise ValueError(f"Invalid bufsize format: {self.bufsize!r} (expected e.g. '400K')")
        buf_bps = _rate_to_bps(self.bufsize)
        if not (50_000 <= buf_bps <= 50_000_000):
            raise ValueError(f"Bufsize out of range (50K..50M): {self.bufsize!r}")
        if self.gop < 1 or self.gop > 600:
            raise ValueError("GOP must be between 1 and 600")
        if isinstance(self.max_fps, bool) or not isinstance(self.max_fps, int) or not (
            self.max_fps == 0 or 15 <= self.max_fps <= 240
        ):
            raise ValueError("max_fps must be 0 (same as fps) or between 15 and 240")
        if (
            isinstance(self.reconnect_sec, bool)
            or not isinstance(self.reconnect_sec, (int, float))
            or not math.isfinite(self.reconnect_sec)
            or not (0 <= self.reconnect_sec <= 120)
        ):
            raise ValueError("reconnect_sec must be a finite number between 0 and 120")
        if not math.isfinite(self.duration_sec) or self.duration_sec < 0:
            raise ValueError("duration_sec must be a finite number >= 0")
        if not math.isfinite(self.listen_timeout_sec) or not (5 <= self.listen_timeout_sec <= 300):
            raise ValueError("listen_timeout_sec must be a finite number between 5 and 300")
        if not isinstance(self.update_checks, bool):
            raise ValueError("update_checks must be true or false")
        if self.update_channel not in VALID_UPDATE_CHANNELS:
            raise ValueError(f"Unsupported update_channel: {self.update_channel!r} (stable or prerelease)")
        self.omx.validate()

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "StreamConfig":
        raw = dict(data)
        omx_raw = raw.pop("omx", {}) or {}
        omx = OmxConfig(**{k: v for k, v in omx_raw.items() if k in OmxConfig.__dataclass_fields__})
        valid = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
        return cls(**valid, omx=omx)


def settings_file_path() -> Path:
    base = Path.home() / ".openn3display"
    base.mkdir(parents=True, exist_ok=True)
    return base / "settings.json"


def save_settings(cfg: StreamConfig, path: Path | None = None) -> Path:
    target = path or settings_file_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(cfg.to_dict(), indent=2), encoding="utf-8")
    tmp.replace(target)
    return target


def _usable_settings(data: dict) -> tuple[StreamConfig, list[str]]:
    """Take over every value that works. Returns the settings and the names of the others."""
    cfg, bad = StreamConfig(), []
    for key, value in data.items():
        if key not in StreamConfig.__dataclass_fields__:
            continue
        try:
            trial = StreamConfig.from_dict({**cfg.to_dict(), key: value})
            trial.validate()
            cfg = trial
        except Exception:
            bad.append(key)
    return cfg, bad


def load_settings(
    path: Path | None = None,
    on_warn: Callable[[str], None] | None = None,
) -> StreamConfig:
    target = path or settings_file_path()
    if not target.is_file():
        return StreamConfig()
    cfg, bad = StreamConfig(), []
    try:
        # utf-8-sig: Notepad and PowerShell 5.1 (Set-Content -Encoding UTF8) start the file with a BOM.
        data = json.loads(target.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError(f"Expected JSON object in {target}, got {type(data).__name__}")
        cfg, bad = _usable_settings(data)
        if not bad:
            return cfg
        msg = f"Some settings in {target} can't be used and were reset: {', '.join(bad)}."
    except Exception as exc:
        msg = f"Failed to load settings from {target} ({exc}); falling back to defaults."
    try:  # the next change of a setting replaces the file
        kept = target.with_suffix(target.suffix + ".bad")
        shutil.copyfile(target, kept)
        msg += f" The old file is kept as {kept.name}."
    except OSError:
        pass
    if on_warn is not None:
        on_warn(msg)
    else:
        print(f"WARNING: {msg}", file=sys.stderr)
    return cfg
