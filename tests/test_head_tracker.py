# SPDX-License-Identifier: GPL-3.0-or-later
"""Live head tracking: the log format, the replay, the script on the goggles, the UDP output and the app."""

from __future__ import annotations

import math
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import time
from unittest.mock import MagicMock, patch

import pytest

from fake_app import headless_app
from openn3display import app as app_mod, cli
from openn3display.config import StreamConfig
from openn3display.head_tracker import (ATTITUDE, TICKS_PER_SEC, VR_ATTITUDE, GflyDecoder, HeadPose, HeadTracker,
                                        Playback, _crc8, follow_log_command, wrap180)

SAMPLE = (Path(__file__).parent / "data/gfly-g3-sample.dat").read_bytes()
SHELL = shutil.which("sh" if sys.platform == "win32" else "bash")  # with `read -t`, like the goggles' mksh


def record(kind: int, tick: int, payload: bytes) -> bytes:
    head = struct.pack("<BH", 0x55, len(payload) + 12)
    return head + bytes([_crc8(head)]) + struct.pack("<HI", kind, tick) + bytes(b ^ tick & 0xFF for b in payload) + b"\0\0"


def attitude(tick: int, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0, *, kind: int = ATTITUDE,
             logged_pitch: float | None = None) -> bytes:
    cy, sy, cp, sp, cr, sr = (f(math.radians(a) / 2) for a in (yaw, pitch, roll) for f in (math.cos, math.sin))
    quat = (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)
    pose = struct.pack("<7f", *quat, yaw, pitch if logged_pitch is None else logged_pitch, roll)
    size, at = (88, 54) if kind == ATTITUDE else (105, 3)
    return record(kind, tick, pose.rjust(at + 28, b"\0").ljust(size, b"\0"))


def wait(until, seconds: float = 8.0) -> None:  # noqa: ANN001
    end = time.monotonic() + seconds
    while not until():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.01)


# ------------------------------------------------------------------ the log


def test_real_goggles_log() -> None:
    decoder = GflyDecoder()
    poses = decoder.feed(SAMPLE)
    assert decoder.types == {ATTITUDE: 40, VR_ATTITUDE: 20}
    assert len(poses) == 40  # only one of the two filters
    assert poses[0][1:] == pytest.approx((-28.667, -50.749, -154.902), abs=0.001)
    assert all(4.9 < (b.tick - a.tick) / TICKS_PER_SEC * 1000 < 5.1 for a, b in zip(poses, poses[1:]))


@pytest.mark.parametrize("size", [1, 7, 99, 4096])
def test_pieces_of_any_size_give_the_same_poses(size: int) -> None:
    decoder = GflyDecoder()
    pieces = [SAMPLE[i:i + size] for i in range(0, len(SAMPLE), size)]
    assert [p for piece in pieces for p in decoder.feed(piece)] == GflyDecoder().feed(SAMPLE)


def test_starting_inside_a_record_loses_only_that_record() -> None:
    assert GflyDecoder().feed(SAMPLE[30:]) == GflyDecoder().feed(SAMPLE)[1:]


def test_the_slower_record_is_used_when_the_fast_one_is_missing() -> None:
    poses = GflyDecoder().feed(attitude(1, 10, 20, 30, kind=VR_ATTITUDE))
    assert [p[1:] for p in poses] == [pytest.approx((10, 20, 30))]


@pytest.mark.parametrize("data", [
    attitude(1, 10, 20, 30, logged_pitch=-20),  # the angles and the quaternion disagree
    record(ATTITUDE, 1, bytes(88)),  # no rotation at all
    record(ATTITUDE, 1, b"\xff" * 88),  # NaN
    record(ATTITUDE, 1, bytes(60)),  # another size
    record(0x8000, 1, b"text"),
])
def test_records_that_are_no_pose(data: bytes) -> None:
    decoder = GflyDecoder()
    assert [p.yaw for p in decoder.feed(data + attitude(9, 5))] == [pytest.approx(5)]
    assert sum(decoder.types.values()) == 2


# ------------------------------------------------------------------ the replay


def poses_at(first: int, count: int, step: int = 19200) -> list[HeadPose]:
    return [HeadPose((first + i * step) & 0xFFFFFFFF, float(i), 0.0, 0.0) for i in range(count)]


def test_without_a_delay_the_newest_pose_is_shown_at_once() -> None:
    play = Playback(0)
    assert play.at(5.0) is None
    play.add(poses_at(0, 16), 5.0)
    assert play.at(5.0).yaw == 15


def test_a_block_of_poses_is_replayed_evenly_across_the_counter_wrap() -> None:
    play = Playback(0.08)
    poses = poses_at(0xFFFFFFFF - 19200 * 40, 100)  # 5 ms apart; the counter starts over in between
    shown = []
    for ms in range(0, 500, 10):  # blocks of 15 poses every 75 ms
        if ms % 75 == 0 or ms % 75 > 65:
            block, poses = poses[:15], poses[15:]
            play.add(block, 100 + math.ceil(ms / 75) * 0.075)
        pose = play.at(100 + ms / 1000)
        shown.append(pose.yaw if pose else None)
    running = [y for y in shown if y is not None and y < 80]
    assert len(running) > 30
    assert all(b - a == pytest.approx(2, abs=1) for a, b in zip(running[1:], running[2:]))


def test_old_poses_are_dropped() -> None:
    play = Playback(0)
    play.add([HeadPose(500, 1, 0, 0), HeadPose(400, 2, 0, 0)], 1.0)
    assert play.at(1.0).yaw == 1


def test_wrap180() -> None:
    assert [wrap180(a) for a in (0, 179, 181, -181, 360)] == [0, 179, -179, 179, 0]


# ------------------------------------------------------------------ the script on the goggles


@pytest.mark.skipif(SHELL is None, reason="needs sh")
def test_the_script_follows_the_newest_log_into_the_next_file(tmp_path: Path) -> None:
    old, logs = tmp_path / "flight0001/gls_flyctrl", tmp_path / "flight0002/gls_flyctrl"
    for folder in (old, logs):
        folder.mkdir(parents=True)
    (old / "GFLY-0001-01.DAT").write_bytes(b"old")
    time.sleep(1.1)  # `ls -t` needs a newer time
    first = logs / "GFLY-0002-01.DAT"
    first.write_bytes(b"x" * 9000)
    proc = subprocess.Popen([SHELL, "-c", follow_log_command(tmp_path.as_posix())],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert proc.stdout.read(4096) == b"x" * 4096  # only the end of what was there
        with first.open("ab") as log:
            log.write(b"grown")
        assert proc.stdout.read(5) == b"grown"
        time.sleep(1.1)
        (logs / "GFLY-0002-02.DAT").write_bytes(b"next file")
        assert proc.stdout.read(9) == b"next file"
        assert proc.stdout.read() == b""  # nothing new for a while: it ends by itself
        assert proc.wait(5) == 0
    finally:
        proc.kill()
        proc.stdin.close()
        proc.stdout.close()


@pytest.mark.skipif(SHELL is None, reason="needs sh")
def test_the_script_ends_when_the_pc_hangs_up(tmp_path: Path) -> None:
    logs = tmp_path / "flight0001/gls_flyctrl"
    logs.mkdir(parents=True)
    (logs / "GFLY-0001-01.DAT").write_bytes(b"log")
    proc = subprocess.Popen([SHELL, "-c", follow_log_command(tmp_path.as_posix())],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert proc.stdout.read(3) == b"log"
        proc.stdin.close()
        assert proc.wait(2) == 0  # sooner than the 3 s without a new pose
    finally:
        proc.kill()
        proc.stdout.close()


@pytest.mark.skipif(SHELL is None, reason="needs sh")
def test_the_script_only_reads_and_ends_without_a_log(tmp_path: Path) -> None:
    script = follow_log_command()
    assert ">" not in script.replace("2>/dev/null", "") and "/blackbox/flight*" in script
    r = subprocess.run([SHELL, "-c", follow_log_command(tmp_path.as_posix())], capture_output=True, timeout=10)
    assert (r.returncode, r.stdout) == (1, b"")


# ------------------------------------------------------------------ the tracker


def producer(code: str) -> list[str]:
    return [sys.executable, "-c", f"import sys, time\nout = sys.stdout.buffer\n{code}"]


def test_poses_reach_opentrack_centered_and_inverted() -> None:
    data = [attitude(19200, 170, 10, 5), attitude(38400, -170, 15, 5)]
    states: list[str] = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as game:
        game.bind(("127.0.0.1", 0))
        game.settimeout(8)
        cfg = StreamConfig(head_port=game.getsockname()[1], head_smooth_ms=0, head_invert_pitch=True)
        head = HeadTracker(cfg, on_state=states.append, command=producer(
            f"out.write({data[0]!r}); out.flush(); time.sleep(0.5); out.write({data[1]!r}); out.flush(); time.sleep(30)"))
        head.start()
        try:
            first = game.recv(100)
            assert struct.unpack("<6d", first) == pytest.approx((0,) * 6)
            wait(lambda: head.received == 2 and head.angles[0] > 1)
            assert head.angles == pytest.approx((20, -5, 0), abs=0.001)  # the short way over 180 degrees
            head.recenter()
            wait(lambda: head.angles[0] == 0)
            wait(lambda: states == ["on", "lost"])  # no new pose for a second
            game.setblocking(False)
            with pytest.raises(BlockingIOError):
                while True:
                    game.recv(100)
            time.sleep(0.1)
            with pytest.raises(BlockingIOError):  # and nothing is sent any more
                game.recv(100)
        finally:
            head.stop()
    assert head._proc.poll() is not None
    assert not any(t.is_alive() for t in head._threads)


@pytest.mark.parametrize(("code", "expected"), [
    ("out.write(b'error: no devices/emulators found\\n')", "adb says: error: no devices/emulators found."),
    ("pass", "there is no attitude log"),
    (f"out.write({record(0x1234, 1, b'abc')!r})", "records: 0x1234"),
])
def test_the_log_says_why_there_is_no_head_pose(code: str, expected: str) -> None:
    logs: list[str] = []
    with patch("openn3display.head_tracker.RETRY_SEC", 0.05):
        head = HeadTracker(StreamConfig(), on_log=logs.append, command=producer(code))
        head.start()
        try:
            wait(lambda: logs)
            time.sleep(0.5)  # several more tries
        finally:
            head.stop()
    assert len(logs) == 1 and expected in logs[0]


@pytest.mark.parametrize(("flip", "roll"), [(False, -12), (True, 12)])
def test_opentrack_counts_roll_to_the_left_as_positive(flip: bool, roll: float) -> None:
    head = HeadTracker(StreamConfig(head_invert_roll=flip), command=["unused"])
    head._packet(HeadPose(0, 0, 0, 0))
    assert struct.unpack("<6d", head._packet(HeadPose(1, 30, 20, 12)))[3:] == (30, 20, roll)
    assert head.angles == (30, 20, -roll)


def test_a_missing_adb_is_no_crash() -> None:
    logs: list[str] = []
    head = HeadTracker(StreamConfig(), on_log=logs.append, command=["no-such-program-here"])
    head.start()
    wait(lambda: logs)
    head.stop()


# ------------------------------------------------------------------ settings, command line and app


@pytest.mark.parametrize("bad", [{"head_port": 0}, {"head_host": "a b"}, {"head_smooth_ms": 501}, {"head_tracking": 1}])
def test_bad_settings_are_refused(bad: dict) -> None:
    with pytest.raises(ValueError):
        StreamConfig(**bad).validate()


def test_command_line_options() -> None:
    with patch.object(cli, "load_settings", side_effect=lambda: StreamConfig(head_invert_roll=True)), \
         patch.object(cli, "_headtrack", return_value=0) as run:
        assert cli.main(["headtrack", "--opentrack", "192.168.1.5:5000", "--smooth-ms", "0", "--invert-yaw",
                         "--no-invert-roll", "--duration", "3"]) == 0
        cfg, duration = run.call_args.args
        assert (cfg.head_host, cfg.head_port, cfg.head_smooth_ms, duration) == ("192.168.1.5", 5000, 0, 3)
        assert (cfg.head_invert_yaw, cfg.head_invert_pitch, cfg.head_invert_roll) == (True, False, False)
        for wrong in ("4242", "host:", ":1", "host:x", "host:70000"):
            assert cli.main(["headtrack", "--opentrack", wrong]) == 2
        assert run.call_count == 1


@pytest.mark.parametrize("on", [False, True])
def test_cli_stream_stops_head_tracking_before_the_dji_screen_returns(on: bool) -> None:
    calls = MagicMock()
    calls.dev.return_value.start_receiver.return_value = (True, "")
    calls.dev.return_value.restore_stock_ui.return_value = (True, "")
    calls.dev.return_value.encoder = ""
    calls.worker.return_value.run.return_value.frames = 5
    with patch.object(cli, "load_settings", return_value=StreamConfig()), patch.object(cli, "HeadTracker", calls.head), \
         patch.object(cli, "DeviceController", calls.dev), patch.object(cli, "StreamWorker", calls.worker):
        assert cli.main(["stream", *(["--headtrack"] if on else [])]) == 0
    names = [c[0] for c in calls.mock_calls]
    assert ("head().start" in names) == on
    if on:
        assert names.index("head().start") < names.index("worker().run") < names.index("head().stop") \
            < names.index("dev().restore_stock_ui")


@pytest.mark.parametrize("start_error", [None, OSError("no")])
def test_app_runs_head_tracking_only_during_the_stream(start_error: Exception | None) -> None:
    app = headless_app()
    app.cfg = StreamConfig(head_tracking=True)
    app._refresh_all_status_async = MagicMock()
    app._stream = MagicMock()
    seen: list[object] = []
    with patch.object(app_mod, "DeviceController") as dev, patch.object(app_mod, "StreamWorker") as worker, \
         patch.object(app_mod, "save_settings"), patch.object(app_mod, "HeadTracker") as tracker, \
         patch.object(app_mod, "GlobalHotkey") as key:
        dev.return_value.encoder = "qsv-zc"
        dev.return_value.start_receiver.return_value = (True, "")
        dev.return_value.restore_stock_ui.return_value = (True, "")
        tracker.return_value.start.side_effect = start_error

        def run() -> MagicMock:
            if start_error is None:
                tracker.call_args.kwargs["on_state"]("on")
                app._on_center_head()
            seen.append(app.m.head)
            return MagicMock(frames=5, elapsed_sec=1.0)

        worker.return_value.run.side_effect = run
        app._on_start_stream()
        wait(lambda: app._refresh_all_status_async.called)
        tracker.return_value.stop.assert_called_once()
        assert tracker.return_value.recenter.called == (start_error is None)
        assert key.return_value.stop.called == (start_error is None)
    assert seen == ["" if start_error else "on"]  # the stream runs either way
    assert (app.m.head, app.m.stream, app._head, app._center_key) == ("", "", None, None)
