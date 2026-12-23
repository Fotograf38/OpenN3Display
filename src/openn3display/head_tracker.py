# SPDX-License-Identifier: GPL-3.0-or-later
"""Live head tracking: the goggles' own attitude log, sent to OpenTrack over UDP.

``dji_blackbox`` writes the goggles' attitude to ``/blackbox/flight*/gls_flyctrl/GFLY-*.DAT``
about 200 times a second, with or without a drone. This module follows that file over ADB. It
only reads: no program or setting on the goggles is touched and no command goes to their MCU.

The file grows in blocks, about 13 times a second on the N3 (docs/HEADTRACKING_PRELOG.md). Each
block holds every pose since the last one, so ``Playback`` can replay them at their own pace, a
little later, instead of letting the view jump 13 times a second.
"""

from __future__ import annotations

from collections import Counter, deque
import math
import socket
import struct
import subprocess
import sys
import threading
import time
from typing import Callable, Literal, NamedTuple

from .child_process import end_with_app
from .config import StreamConfig
from .device import DeviceController

TICKS_PER_SEC = 3_840_000
ATTITUDE = 0x4A4D  # 200 per second
VR_ATTITUDE = 0x8219  # 100 per second, from another filter; used only when the first is missing
# record type: (record size, offset of the quaternion w, x, y, z in the payload). Yaw, pitch and
# roll in degrees follow the quaternion. Every value is a little-endian float32.
_POSES = {ATTITUDE: (100, 54), VR_ATTITUDE: (117, 3)}
_HEADER, _TRAILER = 10, 2

SEND_INTERVAL = 0.01
STALE_SEC = 1.0  # without a new pose for this long nothing is sent, so the game sees the loss
RETRY_SEC = 1.0
HeadState = Literal["waiting", "on", "lost"]


class HeadPose(NamedTuple):
    """Degrees. Yaw is positive to the right, pitch up, roll to the right shoulder."""

    tick: int
    yaw: float
    pitch: float
    roll: float


def follow_log_command(blackbox: str = "/blackbox") -> str:
    """Shell script for the goggles: write the newest GFLY log to stdout as it grows.

    It ends by itself when the PC hangs up or the log stops growing for about 3 s, so nothing
    stays behind on the goggles. The log goes on in a new file at about 100 MiB.

    Starting a program costs the N3 about 13 ms of CPU, so `cat` and `sleep` in a loop took 67 %
    of a core. The stock busybox starts in under 3 ms, and `read -t` waits without a program:
    stdin is the connection to the PC, which stays silent until it closes. `tail -f` can't be
    used, because SELinux refuses its inotify watch.
    """
    return f"""f=$(ls -t {blackbox}/flight*/gls_flyctrl/GFLY-*.DAT 2>/dev/null | head -n 1)
[ -n "$f" ] || exit 1
b=/sbin/busybox
[ -x $b ] || b=
exec 3<"$f" || exit 1
tail -c 4096 <&3 || exit 1
n=0; size=0; idle=0
while :; do
  $b cat <&3 || exit 0
  read -t 0.03 x
  [ $? -gt 128 ] || exit 0
  n=$((n+1))
  [ $n -ge 25 ] || continue
  n=0
  s=$($b stat -c %s "$f")
  if [ "$s" != "$size" ]; then size=$s; idle=0; continue; fi
  new=$(ls -t "${{f%/*}}"/GFLY-*.DAT 2>/dev/null | head -n 1)
  if [ -n "$new" ] && [ "$new" != "$f" ]; then
    $b cat <&3 || exit 0
    f=$new; size=0; idle=0
    exec 3<"$f" || exit 1
  else
    idle=$((idle+1))
    [ $idle -lt 4 ] || exit 0
  fi
done"""


def _crc8(data: bytes) -> int:
    crc = 0x77
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8C if crc & 1 else crc >> 1
    return crc


class GflyDecoder:
    """Finds the poses in a GFLY log that arrives in pieces, starting anywhere in a record."""

    def __init__(self) -> None:
        self._rest = b""
        self._has_attitude = False
        self.types: Counter[int] = Counter()  # records seen, for the log when there is no pose

    def feed(self, data: bytes) -> list[HeadPose]:
        buf = self._rest + data
        found: list[tuple[int, HeadPose]] = []
        pos = 0
        while True:
            pos = buf.find(b"\x55", pos)
            if pos < 0:
                pos = len(buf)
                break
            if len(buf) - pos < 4:
                break
            size = buf[pos + 1] | (buf[pos + 2] & 0x03) << 8
            if size < _HEADER + _TRAILER or _crc8(buf[pos:pos + 3]) != buf[pos + 3]:
                pos += 1
                continue
            if pos + size > len(buf):
                break
            kind, tick = struct.unpack_from("<HI", buf, pos + 4)
            self.types[kind] += 1
            pose = self._pose(kind, tick, buf[pos:pos + size])
            if pose is not None:
                found.append((kind, pose))
            pos += size
        self._rest = buf[pos:]
        self._has_attitude = self._has_attitude or any(kind == ATTITUDE for kind, _ in found)
        use = ATTITUDE if self._has_attitude else VR_ATTITUDE
        return [pose for kind, pose in found if kind == use]

    @staticmethod
    def _pose(kind: int, tick: int, record: bytes) -> HeadPose | None:
        size, offset = _POSES.get(kind, (0, 0))
        if len(record) != size:
            return None
        key = tick & 0xFF
        start = _HEADER + offset
        w, x, y, z, yaw, pitch, roll = struct.unpack("<7f", bytes(b ^ key for b in record[start:start + 28]))
        if not all(map(math.isfinite, (w, x, y, z, yaw, pitch, roll))):
            return None
        # The angles repeat what the quaternion says. If they don't, this isn't the layout we know.
        if not 0.95 < w * w + x * x + y * y + z * z < 1.05 or abs(yaw) > 360 or abs(roll) > 360:
            return None
        if abs(math.degrees(math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))) - pitch) > 1.0:
            return None
        return HeadPose(tick, yaw, pitch, roll)


class Playback:
    """Gives the pose to show now. With ``delay`` 0 that is always the newest one."""

    WINDOW_SEC = 10.0  # how long the fastest delivery counts, so slow clock drift can't add up

    def __init__(self, delay: float) -> None:
        self._delay = delay
        self._poses: deque[tuple[float, HeadPose]] = deque(maxlen=2000)
        self._offsets: deque[tuple[float, float]] = deque()  # (arrival, arrival minus device time)
        self._tick: int | None = None
        self._time = 0.0  # device time in seconds; the 32-bit counter starts over every 18 minutes
        self._shown: HeadPose | None = None

    def add(self, poses: list[HeadPose], now: float) -> None:
        for pose in poses:
            step = 0 if self._tick is None else (pose.tick - self._tick) & 0xFFFFFFFF
            if step >= 0x80000000:
                continue  # older than the last one
            self._tick = pose.tick
            self._time += step / TICKS_PER_SEC
            self._poses.append((self._time, pose))
        if poses:
            self._offsets.append((now, now - self._time))
            while now - self._offsets[0][0] > self.WINDOW_SEC:
                self._offsets.popleft()

    def at(self, now: float) -> HeadPose | None:
        if not self._offsets:
            return None
        due = math.inf if self._delay <= 0 else now - self._delay - min(off for _, off in self._offsets)
        while self._poses and self._poses[0][0] <= due:
            self._shown = self._poses.popleft()[1]
        return self._shown


def wrap180(angle: float) -> float:
    return (angle + 180.0) % 360.0 - 180.0


class HeadTracker:
    """Follows the log on one thread and sends poses to OpenTrack from another.

    ``on_state`` is called from those threads: "waiting", then "on", and "lost" when poses stop.
    The first pose is straight ahead; ``recenter`` makes the current one straight ahead.
    """

    def __init__(self, cfg: StreamConfig, on_log: Callable[[str], None] | None = None,
                 on_state: Callable[[HeadState], None] | None = None,
                 command: list[str] | None = None) -> None:
        self.cfg = cfg
        self._log = on_log or (lambda _msg: None)
        self._on_state = on_state or (lambda _state: None)
        self._command = command or DeviceController(cfg).adb_command("exec-out", follow_log_command())
        self._target = (cfg.head_host, cfg.head_port)
        self._signs = tuple(-1.0 if flip else 1.0
                            for flip in (cfg.head_invert_yaw, cfg.head_invert_pitch, cfg.head_invert_roll))
        self._lock = threading.Lock()
        self._play = Playback(cfg.head_smooth_ms / 1000)
        self._last_pose_at = 0.0
        self._center: HeadPose | None = None
        self._stop = threading.Event()
        self._proc: subprocess.Popen[bytes] | None = None
        self._threads: list[threading.Thread] = []
        self.state: HeadState = "waiting"
        self.received = 0  # poses read from the goggles
        self.angles: tuple[float, float, float] | None = None  # yaw, pitch and roll now, signs as in HeadPose

    def start(self) -> None:
        for run, name in ((self._read_loop, "head-read"), (self._send_loop, "head-send")):
            thread = threading.Thread(target=run, name=name, daemon=True)
            self._threads.append(thread)
            thread.start()

    def stop(self) -> None:
        with self._lock:
            self._stop.set()
            proc = self._proc
        if proc is not None:
            proc.kill()
        for thread in self._threads:
            if thread is not threading.current_thread():
                thread.join(2.0)

    def recenter(self) -> None:
        self._center = None

    def _set_state(self, state: HeadState) -> None:
        if state != self.state and not self._stop.is_set():
            self.state = state
            self._on_state(state)

    # ------------------------------------------------------------ Reading --

    def _read_loop(self) -> None:
        told = ""
        while not self._stop.is_set():
            before = self.received
            try:
                problem = self._follow_once()
            except OSError as exc:
                problem = str(exc)
            if self._stop.is_set():
                return
            if self.received > before:
                told = ""  # it worked in between, so this is news again
            if problem != told:
                self._log(f"Head tracking: {problem} Trying again.")
                told = problem
            self._stop.wait(RETRY_SEC)

    def _follow_once(self) -> str:
        """Read the log until it ends. Returns why it ended, for the log."""
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.Popen(self._command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, creationflags=flags)
        end_with_app(proc)
        with self._lock:
            self._proc = proc
            self._play = Playback(self.cfg.head_smooth_ms / 1000)
            stopping = self._stop.is_set()
        if stopping:  # stop() came before it could see this process
            proc.kill()
        decoder, first, got = GflyDecoder(), b"", 0
        assert proc.stdout is not None
        try:
            while data := proc.stdout.read1(65536):  # type: ignore[attr-defined]
                if len(first) < 300:
                    first += data[:300]
                poses = decoder.feed(data)
                if poses:
                    got += len(poses)
                    with self._lock:
                        now = time.monotonic()
                        self._play.add(poses, now)
                        self._last_pose_at = now
                        self.received += len(poses)
        finally:
            proc.kill()
            proc.stdout.close()
            proc.wait()
        if got:
            return "the goggles stopped writing their attitude log."
        if decoder.types:
            kinds = ", ".join(f"0x{kind:04x}" for kind, _ in decoder.types.most_common(8))
            return f"the goggles' log holds no head pose this app knows (records: {kinds})."
        said = first.decode("ascii", "replace").strip()
        if said and said.isprintable() and "\ufffd" not in said:  # adb's own words
            return f"adb says: {said}."
        return "there is no attitude log on the goggles yet."

    # ------------------------------------------------------------ Sending --

    def _send_loop(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            failed = False
            while not self._stop.is_set():
                now = time.monotonic()
                with self._lock:
                    pose, age = self._play.at(now), now - self._last_pose_at
                if pose is not None and age < STALE_SEC:
                    packet = self._packet(pose)
                    try:
                        sock.sendto(packet, self._target)
                        failed = False
                    except OSError as exc:
                        if not failed:
                            self._log(f"Head tracking: couldn't send to {self._target[0]}:{self._target[1]} ({exc}).")
                        failed = True
                    self._set_state("on")
                elif self.state == "on":
                    self._set_state("lost")
                time.sleep(SEND_INTERVAL)

    def _packet(self, pose: HeadPose) -> bytes:
        """OpenTrack's "UDP over network": x, y, z, yaw, pitch, roll as little-endian doubles.

        OpenTrack counts roll to the left shoulder as positive, the goggles to the right one.
        """
        center = self._center
        if center is None:
            center = self._center = pose
        self.angles = tuple(  # type: ignore[assignment]
            sign * wrap180(value - zero)
            for sign, value, zero in zip(self._signs, pose[1:], center[1:])
        )
        yaw, pitch, roll = self.angles  # type: ignore[misc]
        return struct.pack("<6d", 0.0, 0.0, 0.0, yaw, pitch, -roll)
