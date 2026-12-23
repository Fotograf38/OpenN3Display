<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# DJI Goggles N3 pre-log head tracking

**Status — research paused, 2026-12-19.** The [harness](#harness) decodes
copies of six-byte messages supplied by the caller. Live capture and Fast
integration remain open. See the
[`dji_blackbox` proposal for `burst_size: 0`](#gfly-burst-size-zero)
and [where testing stopped](#where-testing-stopped).

**Update, 2026-12-23.** The app now has [live head tracking](#live-head-tracking-in-the-app)
through the GFLY log. The faster pre-log source is still open.

## Live head tracking in the app

`src/openn3display/head_tracker.py` follows the newest
`/blackbox/flight*/gls_flyctrl/GFLY-*.DAT` with `adb exec-out` and sends OpenTrack's
"UDP over network" packet (six little-endian doubles: x, y, z, yaw, pitch, roll). It only
reads. No file is written on the goggles and no command goes to the M7. The script on the
goggles ends by itself when the PC stops reading or the log stops growing.

| Record | Size | Quaternion w, x, y, z | Yaw, pitch, roll (degrees) |
| --- | ---: | --- | --- |
| `0x4A4D`, ~200 Hz | 100 B | payload offset 54 | payload offset 70 |
| `0x8219`, ~100 Hz, only used when the first is missing | 117 B | payload offset 3 | payload offset 19 |

A record is `0x55`, a 10-bit size, a CRC8 of those three bytes (start value `0x77`), a 16-bit
type, a 32-bit counter at 3.84 MHz, the payload XORed with the counter's low byte, and a CRC16.

- **PROVEN offline** on a log from Goggles 3 (`tests/data/`): sizes, CRC8, offsets and 5.00 ms
  between poses.
- **PROVEN live on an N3** (01.00.0900, 2026-12-23, lying on a desk, DJI menu on): the same
  layout, 200 poses/s with 5.00 ms between them (4.97 to 5.03). In 15 s the blocks came 63 ms
  apart (median), p95 141 ms, maximum 625 ms. The log still grew 9 minutes after power-on. No
  process stayed on the goggles after a stop.
- **Cost on the goggles (PROVEN):** 12 % of one core. The first version took 67 %, because every
  start of toybox `cat` or `sleep` costs about 13 ms of CPU there. The stock `/sbin/busybox`
  starts in under 3 ms, and the shell's own `read -t` waits without starting anything.
  `tail -f` fails with "Permission denied" on its inotify watch.
- **Yaw and pitch signs (PROVEN, worn by the owner, 2026-12-23):** right and up are positive.
- **OPEN on the N3:** roll while worn (its sign follows from the other two axes), whether the log keeps growing during a
  long Fast stream (on Goggles 2 it is reported to stop after about 300 s), the effect on the
  stream's latency, and the feel. `openn3display headtrack` prints the angles and poses per second.
- **OpenTrack 2026.1.0 (PROVEN on the PC, 2026-12-23):** known angles sent to its UDP input came
  out at its game output (FreeTrack shared memory) with yaw to the right and pitch up. OpenTrack
  counts roll to the **left** shoulder as positive (its SteamVR module: `roll = asin(m[1][0])`),
  the goggles to the right one, so the packet carries `-roll`. A program that takes the packet
  directly and counts roll the other way needs `--invert-roll`.
- **Center the view while wearing the goggles.** Lying on the desk they read a pitch near -80
  degrees, where yaw and roll run into each other, so a center taken there is of no use.

The log reaches the PC in blocks, ~77 ms apart (median, see below). By default the poses in a
block are replayed at their own pace, 80 ms later (`--smooth-ms`, `head_smooth_ms`). With 0 the
newest pose is sent at once: less delay, but the view moves in steps.

**Next step for a faster source.** Issue #17 reports that `0x150031` switches attitude
forwarding and `0x150032` carries 26-byte quaternion messages at 99.85 Hz on the N3 without a
drone. Subscribing to it means sending a command to the M7, and the payloads aren't published.

## Evidence

| Path | Rate | Evidence |
| --- | --- | --- |
| GFLY flight log to PC via ADB | ~13 Hz (median gap ~78 ms) | **PROVEN** with stock firmware 01.00.0900. Timed runs with the preview off measured 12.79–12.90 fresh poses/s. |
| Consecutive pose records inside GFLY | 199.28 records/s | **PROVEN** on this run. Two size snapshots of the same active file spanned 10.101 s on the host monotonic clock. Parsing the appended byte range yielded 2,013 complete quaternion records with distinct device timestamps. |
| M7 to recorder | 184.1 diagnostic events/s | **OBSERVED** in flight 0265. Pose count and freshness per event are unknown. |
| Live pre-log source | Unknown | **OPEN**. A passive capture is needed to measure the fresh sample rate on the PC. |

The device timestamps describe the spacing of records inside GFLY. The ADB
measurement describes when fresh poses became visible to the PC as the file grew.
In a separate 10 s live test, 85.17 polls/s yielded 13.43 new latest poses/s.
The median host gap was 77.0 ms, p95 was 140.6 ms and the maximum was 205.6 ms.

**PROVEN with the polling delay removed.** In a separate 10 s run, a
persistent ADB session repeatedly read the last 1,024 bytes without a
deliberate delay. 175.79 reads/s yielded 12.88 new latest poses/s
(median gap 76.5 ms, p95 142.0 ms). Faster GFLY polling did not increase
fresh pose delivery on this run.

**PROVEN during a rotation trial.** A 30.1405 s window contained 6,032 valid
GFLY poses with distinct timestamps. After normalizing each quaternion and
aligning its sign to its predecessor, all 6,031 adjacent pairs had a nonzero
angular difference (200.10 changes/s). Of these, 6,027 exceeded 0.01 degrees
(199.96/s) and 4,659 exceeded 0.1 degrees (154.58/s). These counts describe
the recorded orientation. Live delivery before file buffering remains open.

**PROVEN in disassembly.** [Hardware census, §5](HARDWARE_AND_HEADTRACKING.md#5-9-dof-head-tracking-imu--compass-research-proven)
identifies a six-byte `imu_ctrl_msgq` message consumed by `dji_sys`. The
stock AR angle subscription is a separate interface. The documented standalone
probe for that subscription returned `03`.

## Upstream research

### M7 outbound traffic

The stock profile in `/system/etc/dji.json` routes `gls_fly_rtos` (RTOS RPC,
host type 25, index 2) through `gls_flyctrl_rpc` to a single file output,
`gls_fly_ctrl`. The stock logs confirm that the recorder opens this channel.
The framework registers command set 3, ID 0xd7 in its MCU RPC setup.

**OBSERVED** in five diagnostic files from flight 0265. The scan matched
512,350 candidate M7 records over 2,554.7 s. For each destination, command
and reported length, we kept the observer with the most records to reduce
double counting across hops. This can miss partial observations and retain
retries. Diagnostics may omit other transports.

| Destination | Command | Reported bytes | Events/s |
| --- | --- | ---: | ---: |
| Recorder `0x1d02` | `0x0300d7` | 3–317 | 184.095 |
| `0x1c01` | `0x00004b` | 0 | 4.991 |
| `0x1c01` | `0x150034` | 1 or 3 | 1.993 |
| UI `0x1c00` | `0x0d0002` | 34 | 0.999 |
| `0x0200` | `0x06001e` | 48 | 0.998 |

The recorder path accounted for 470,307 events, including 466,820 reporting
317 bytes. The median gap was 6.16 ms, p95 10.21 ms and maximum 59.77 ms.
Only 0.43% of gaps were between 4 and 6 ms. No other destination/command
pair exceeded 15 events in any rolling second. These are internal timestamps.
The metadata cannot establish how many new orientations reached the PC.

**Shared memory census (PROVEN for this session).** The ADB shell could read
`/proc/sysvipc/shm`. It listed keys `0xda000000` (4,208,640 bytes, 15
attachments) and `0xda000101` (288 bytes, four attachments), both created by
PID 306. These metadata do not identify their contents or all attached
processes. The collector PID's maps and fd directory were inaccessible.
The DLS channel configuration lists only the file output. Neither segment
has been linked to GFLY or tested for pose cadence.

### Recorder timing

**PROVEN in the stock binary (follow-up).** In libduml_frwk.so (SHA-256
`9196f88c36aadaa71cfd94afe58d70a3efb4fd8cea0b4cf44d36c1445da56db5`),
the static channel parser looks up `latency` at ELF VA 0x2401c8 and stores
the integer at channel offset 0xa0 (0x240248). The unsigned range check
accepts 50 through 60000 inclusive and special-cases zero. Other values
trigger the channel flush interval diagnostic and store 5000 ms (0x2402b0).
The flush monitor reads the same offset at 0x232280, skips that timed path
for zero and compares elapsed time against interval times 1000 at 0x2322a8.
The configured 200 is therefore a timed flush threshold. Other flush triggers
and RPC batching can determine actual file visibility. No device changes.

**Alternate profile selection (static evidence).** The recorder's getopt
string is `hfl:v:`; it has no config-path switch. In the framework's
`bb_json_initialize` path (0x23e644–0x23e760), a missing per-name system
profile permits the `DJI_JSON` environment fallback. A matching
`/data/dji/cfg/en_dls_json_<name>` marker can select the stock debug DLS
profile instead. On this unit no matching marker was listed, and the regular
`/system/etc/dji.json` also sets the goggles RPC latency to 200. Selection of
a temporary profile by the running init-managed recorder remains untested.

**RPC payload forwarding (static evidence).** The MCU RPC forwarding routine
at 0x253920 passes a pointer and byte count to an internal callback when
present. Otherwise it iterates active channel outputs. The running callback
and the number of poses per delivery remain **OPEN**. The diagnostic writer
`mb_diag_record_message` passes a fixed 30-byte metadata body to the
serializer at 0x12a500. It does not pass the RPC payload. The firmware
includes `duss_mb_find_sniffer_route` and defines a generic UDP output on
port 2000. We found no active mirror for this channel. The two SysV keys
are consistent with the range used by `mb_diag_shm_create`. Their contents
and producers remain unverified.

### GFLY burst size zero

**Proposed change to `dji_blackbox` — `burst_size: 0` (OPEN on hardware).**
The goal is to make a partial block visible sooner so the PC can read a
newer pose. The stock GFLY file grew in median steps of 4,096 bytes.
The proposed comparison changes one field in the `file` object of output
`gls_fly_ctrl` (prefix `GFLY`) in a temporary copy of the normal
`/system/etc/dji.json` profile. The following is an excerpt only.

```diff
  "cache_size": 2048,
- "burst_size": 4
+ "burst_size": 0
```

Keep the 2 MiB cache, the `gls_flyctrl_rpc` channel's `latency: 200` and
all other outputs unchanged. The debug profile uses 128 KiB and is not
the baseline. Stock GFSK and CRASH set both cache and burst to zero, so
they do not validate the proposed combination.

**PROVEN in offline branch replay.** The writer checks the burst threshold
when deciding whether to signal a write (0x26121c). A separate decision
selects how many bytes to write (0x25d878–0x25d8c0). With the stock cache
and the special flush flag clear, every positive burst tested rounds down
to whole 4 KiB blocks. Zero selects all available bytes.

| Bytes available | Selected with burst 4, 2 or 1 KiB | Selected with burst 0 |
| ---: | ---: | ---: |
| 256 | 0 | 256 |
| 1,024 | 0 | 1,024 |
| 2,048 | 0 | 2,048 |
| 4,095 | 0 | 4,095 |
| 4,096 | 4,096 | 4,096 |
| 5,120 | 4,096 | 5,120 |

**OPEN.** The replay covered byte selection only. It did not measure when
the writer runs or when the PC can read a complete pose. Smaller writes
could increase CPU and storage activity. The 184 RPC events/s and 200
recorded pose changes/s do not predict the live rate with this setting.

### Temporary 50 ms trial

The temporary bind mount was denied. On a separate attempt, the official
recorder was stopped and a single manual instance was launched with a copy
of the normal JSON whose only edit was the channel latency (200 to 50).
The retained exit trace shows that event-client creation failed with
`-1001` in `bb_start_event`. Two shared-memory permission errors preceded
the failure. Their causal role is unknown. The video symbol warnings came
from other processes.
Profile selection was not confirmed. The original JSON was verified byte
for byte, the temporary copy removed, and the restored service wrote
`GFLY-0252-04.DAT`. The stock runs before and after measured 12.70 and
13.99 updates/s respectively. Neither is a 50 ms measurement. The stock init
service declares no profile environment override.

### Standalone AR angles

**PROVEN** in the UI code and logs. The local AR service `dji_arhome`
owns endpoint `0x1c06`. Its marker type 11 delivers horizontal and vertical
angles to the UI. The standalone subscription returned `0x03` when the
transform-tree readiness flag was clear. A local switch can also suppress
tree processing. The response alone does not establish a drone requirement.

**OPEN.** No tree traffic was identified in the same five diagnostic files.
A separate fallback builds a transform from the gimbal quaternion. We have
no evidence that it represents the headset or that the UI angle messages
match the six-byte input below.

## Where testing stopped

The existing menu customizes `dji_glasses` at startup. We considered a
similar startup change for the separate recorder, `dji_blackbox`, and
paused before implementation. No recorder extension was built or loaded.
The [`burst_size: 0` experiment](#gfly-burst-size-zero) was never run on
the goggles. The earlier 50 ms trial changed only the timer.

The unresolved startup dependency is getting the official recorder to
select a temporary profile while retaining its event client. `BLACKBOX_JSON`
selects the daemon configuration. The GFLY output belongs to the separate
framework profile. The stock service exposes no confirmed override for
that profile. A successful menu launch does not validate recorder startup.

Resume only with a reversible, supported profile selection method. Verify
the active settings, compare fresh pose intervals on the PC with Fast
running against the 16 ms target, and verify stock recording after the trial.

## Harness

Use the Python package from the checkout with `PYTHONPATH` pointing to `src`.
Pass an aligned binary capture containing only copies of the six-byte messages.

```powershell
$env:PYTHONPATH = "$PWD/src"
python tools/read_headtracking.py capture.bin
```

For a live producer, connect its binary stdout directly to the harness stdin
using a byte-preserving pipe and pass `-` as the input. Each input frame
produces one flushed JSON line. The format is little-endian.

| Offset | Field |
| --- | --- |
| 0 | Marker `0xFF` |
| 1–2 | Signed 16-bit yaw |
| 3–4 | Signed 16-bit pitch |
| 5 | Unsigned mode byte |

The decoded yaw and pitch preserve native units. The frame carries neither
roll nor a device sample counter or timestamp. The harness timestamps frames
with the host monotonic clock and rejects incorrect markers and truncated
frames. File replay measures parsing and output timing. Live pipe timing
also includes USB and producer buffering.

## Live capture and app integration (OPEN)

The stock topic list marks `cam_imu_motion` and `cam_imu_calib_info`
disabled. The `imu_data` block of `dji.json` is a camera-index-6 routing
table for flight, gimbal and vision endpoints. We found no connection
between that table and the goggles' standalone orientation source.
No subscription or transport settings were changed.

1. Identify a passive producer. Capture a copy of its frames without draining the queue consumed by
   DJI or changing M7 state. Confirm the framing against stationary, yaw-only
   and pitch-only captures. Verify units, mode values and axis signs.
2. Compare producer time and host receipt time if the producer can supply
   timestamps. Record capture duration, reported frame rate, counts, median,
   p95 and maximum gaps, and the fraction within 16 ms. Include a moving
   trial with concurrent Fast video at 60 fps. Establish freshness separately
   from message rate.
3. Wire the validated producer into the app behind
   `openn3display.headtracking.iter_samples`. Own one reader per session and
   use the newest sample for export. Stop the reader with the session and
   surface source failures. Choose the export protocol after verifying the
   source and its axes.
