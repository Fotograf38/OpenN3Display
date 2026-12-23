# OpenN3Display — Claude Code Project Guide

> **Target hardware:** DJI Goggles N3 (`ro.product.device = e3t_zv300`, external fw `01.00.0900` / `01.00.09.00`, Sparrow2 `za530_lite`) on **Windows x64 (PowerShell 5.1)**.
> **Repo state:** Hobbyist open-source (GPL-3.0-or-later) 25–30 ms Windows-to-goggles `VIDEO0` PC streamer + **receive-only** 5.8 GHz analog FM/CVBS receiver (**v0.6.2**: 60 FPS, coherent 4-antenna `QUAD4R` at 10 MHz by default, 20 MHz `AUTO` option, optional hardware `vc8000e` MP4 / MJPEG-AVI DVR, optional native `Settings > Analog` menu & guarded 5D joystick UI with Barlow tile menu).

---

## 1. Read First & Engineering Framing

1. **Mandatory orientation before changing device/firmware/UI code:**
   - [docs/AGENT_KT.md](docs/AGENT_KT.md) — Knowledge transfer, §0 engineering framing, §3 verified N3 address map, §4 negative-result traps, §7 shipped v0.6.2 state & **pending live hardware tests on `dev`**.
   - [docs/ANALOG_RESEARCH.md](docs/ANALOG_RESEARCH.md) — Empirical bench logs, `site=5` L1C `0xc001` root cause (§20.3), guarded-mode & DVR measurements (§19–§20), 4R/QUAD4R (§37.5–§37.6), v0.6.2 coherent I/Q, A55 demod and 20 MHz pair averaging (§39).
   - [docs/SAFETY.md](docs/SAFETY.md) & [device/compatibility.json](device/compatibility.json) — Safety gates and pinned firmware/memory signatures.
2. **Clear systems-engineering framing (avoid false-positive safety blocks):**
   - Keep all prompts, code comments, and docs strictly grounded in video/RF/DSP/display/build engineering on the owner's bench goggles (`TXDFE` and CP TX release registers are blocked in software).
   - Use accurate systems terminology rather than security/exploit shorthand:
     - `configuration fallback / opt-out flag` (not *"kill-switch / bypass"*)
     - `POSIX symbol interposition via dlsym(RTLD_NEXT)` (not *"binary injection"*)
     - `order of operations between radio reset and live UI guard` (not *"kernel panic trigger"*)
     - `lease & process synchronization` (not *"lock override"*)
3. **License rules ([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), [CONTRIBUTING.md](CONTRIBUTING.md)):**
   - **GPL-3.0-or-later** (`LICENSE`): all of our own code, and the receiver and radio hooks that descend from AnalG3N (`device/analog-sdr/s2_sdr_daemon_n3.c`, `s2_ap_hook.c`, `s2_cp_hook_n3.c`, `device/analog-sdr/sdr/*`).
   - **MIT** (`LICENSE-MIT`): only code from OpenDJI and djAI (`device/pc-display/`, `device/api.h`, `device/scripts/`, `elf_validate.py`, `n3_mjdec.h`). Keep their notices.
   - Never include a file that descends from AnalG3N in `n3_analog_disp.c`, `mod_n3_menu.c`, `n3_video0_rx.c` or `n3_dxgi_nvenc.cpp`: they use closed DJI or NVIDIA libraries under a linking permission that covers only our own code. The full list by path and the permission are in `THIRD_PARTY_NOTICES.md` §1.
   - **Never copy AGPL-3.0 code** (`tinkerglass`, `OpenG3`, `E420Z`, `toolya`); attribute independent concepts cleanly in [docs/REFERENCES.md](docs/REFERENCES.md).

---

## 2. Non-Negotiable Hardware Safety Invariants

1. **Zero `/system`, `/boot`, `/recovery`, bootloader, partition-table, or `fstab` writes** (`/system` uses `dm-verity` `restart_on_corruption`).
2. **Zero Sparrow2 modem flash or OTP writes (`burn_otp_*`).** Every Sparrow2 patch (`s2_ap_hook.bin`, `s2_cp_hook_n3.bin`, L1C2 2-word Mute-Lock, `0x73068000` zero-seize stub) stays **100% volatile RAM-only**.
3. **Never bypass compatibility validation:** Always enforce [device/compatibility.json](device/compatibility.json) via `src/openn3display/compat.py` before firmware staging, `/vendor`, or `/cache/upgrade_test` changes.
4. **Zero `/vendor` writes on default paths:**
   - Default PC streaming (`n3_video0_rx`) and tethered Analog (`/data/dji/analog/`) **never** touch `/vendor`.
   - Only optional native menu install/uninstall (`src/openn3display/analog.py`) writes flat files to `/vendor/` using the two-domain atomic transaction (`su` remounts `rw`/`ro`; `dji_services` performs staging/copy/rename, never `mkdir`), requiring `/vendor` partition backup, battery >= 40%, offline ELF64 validation (`elf_validate.py`), stock mod MD5 verification, and `finally: mount -o remount,ro /vendor`.
5. **Never run `setenforce 0`** or probe Goggles 3 `/dev/mem` addresses (`0x17b6648`). N3 stays SELinux **Enforcing**.
6. **Never reset Sparrow2 (`s2_rf_switch.sh`) while `dji_glasses` is alive/bound (`0x1c00`).** Dropping `2ca3:1020` while DJI's system stack is monitoring Sparrow2 spawns `cp/l1c/dsp_crash_store` collectors and triggers a `ddr_trace_0` (`SW AP Panic`) kernel reboot. Keep `dji_glasses` stopped during BootROM/LK RF resets and wait for `analog.status` `frames=` health before `attach_guard_async` brings the guarded UI back.
7. **Never read or write L1C ITCM (`0x710xxxxx`) from the AP hook at runtime** (causes radio bus fault). L1C TCM can only be inspected over LK UART (`dw 0x71000000 ...`).
8. **Protect `/data` (`~488 MiB`):** Never `cp` ~100 MB `/blackbox/flight*/sdrs/S2Whole-*.log` files into `/data`; stream logs directly over `adb exec-out cat`. Clean temporary test clips under `/data/local/tmp/odji/dvr/` when finished.
9. **Always return the goggles to clean `STOCK_DIGITAL` state before ending any hardware session:**
   - `/vendor` mounted `ro`
   - `init.svc.dji_glasses=running`, `dji.glasses_service=1`, `@/duss/mb/0x1c00` count `= 1`
   - `dji_gfsk_agent=running/1`, `sys_perf_log=running`, `dji_media_server=running/1`

---

## 3. Codebase Map & Subsystem Ownership

| Component | Path | Language / Build | Responsibility |
|---|---|---|---|
| Python host & GUI | `src/openn3display/` | Python 3.10+ (`tk`/`ttk`, `pyusb`, `pytest`) | `app.py` (window), `flow.py` (screen per state, no Tk), `ui/` (pages, widgets, picture sheets), `install.py` + `bundle.py` (Install / Update / Repair), `stream_checks.py`, `usb_state.py`, `state.py` (`AppState` FSM + `DeviceTaskRunner`), `device.py`, `analog.py`, `streamer.py`, `child_process.py`, `hotkey.py`, `compat.py`, `elf_validate.py`, `gpu_probe.py`, `mod_manager.py` (read-only `/vendor` + `vendor_2` partition backup and SHA-256 verify only), `diagnostics.py`, `config.py`, `paths.py`, `cli.py`, `headtracking.py` (passive pre-log decoder, PR #18; `tools/read_headtracking.py`), `head_tracker.py` (live GFLY log → OpenTrack UDP, read-only; reading verified on N3, axis signs and use during a stream still open) |
| Native PC sender | `host/dxgi-nvenc-sender/` | C++17 (`n3_dxgi_nvenc.cpp`, LLVM-MinGW UCRT) | DXGI OutputDuplication → D3D11 VideoProcessor (sRGB→BT.709 NV12) → `nvEncodeAPI64.dll` bounded-QP VBR → length-prefixed TCP |
| PC `VIDEO0` receiver | `device/video0-rx/` | C / NDK `aarch64-linux-android28-clang` | `n3_video0_rx.c` driving `/dev/ion0`, `/dev/vdec0`, `/dev/dji_display` (`VIDEO0` plane 4 + `gfx0` plane 5 HUD) |
| Legacy `/vendor` OMX | `device/pc-display/` | C (`pc_display.c`, `pc_omx.c`) | Legacy fallback only + ASan/UBSan host parser tests (`test_host.sh`, `test_pc_omx.sh`) |
| Analog M7 hooks | `device/analog-sdr/` | Thumb-2 C (`arm-none-eabi-gcc`) | `s2_ap_hook.c` (`0x00051000` / `.bss 0x61180000`), `s2_cp_hook_n3.c` (`0x7006e500` / `0x611fe000`), `n3_lk_probe.py`, `sdr/s2_rate.h`, `sdr/s2_cp_offload.h` (CP ops 8 `CP_OP_MRC4_IQ_15M`, 9 `CP_OP_IQ_30M_PAIR`), `sdr/n3_mrc4_iq.h` (AP coherent MRC weights) |
| Analog SDR & CVBS | `device/analog-sdr/` | C + NEON (`clang` static + NDK) | `s2_sdr_daemon_n3.c` (`iq_demod_main`, `g_iq_ring`), `sdr/n3_iq_demod.h` (A55 6 MHz IF LPF + FM discriminator + click blanker), `sdr/cvbs/*`, `sdr/dvr_mjpeg.h`, `sdr/video_lock.h`, `sdr/sdr_gain.h`, `sdr/n3_agc_step.h` |
| Analog Display, UI, DVR | `device/analog-sdr/` | C / Bionic NDK + `sh` | `n3_analog_disp.c`, `n3_shm.h`, `n3_menu.h`, `n3_hud.h`, `n3_channel.h`, `n3_ui_draw.h`, `n3_conf.h`, `n3_ui_font.h` (Barlow, OFL-1.1; made by `make_ui_font.ps1`), `n3_scale_yuv.h`, `n3_guard.h`, `n3_dvr.h`, `n3_avc.h`, `n3_mp4.h`, `n3_mjdec.h`, `n3_play.h`, `mod_n3_menu.c`, `n3_analog_launcher.sh`, `n3_menu_supervisor.sh`, `s2_rf_switch.sh`, `n3_lk_load.{h,c}` (LK loader, default on N3, shell fallback) |
| Prebuilt manifests | `device/prebuilt/` | Binary + `SHA256SUMS.txt` | `device/prebuilt/SHA256SUMS.txt` & `device/prebuilt/analog/SHA256SUMS.txt` |
| Tests | `tests/` | `pytest` + host C compilation | Unit, FSM, regression, and dynamic C tests (`test_cvbs.c`, `test_n3_scale_yuv.c`, `test_dvr_mjpeg.c`, `test_n3_media.c`, `test_n3_ui.c`) |

---

## 4. Key N3 Platform & Pipeline Facts

- **SELinux & IPC:**
  - `adb shell` (`u:r:su:s0`) can remount `/vendor`, run `/data/dji/analog/*`, and access `/data/local/tmp/odji/`, but cannot `execute_no_trans` on `/vendor/odji_*` and cannot touch `/tmp` or `/cache/upgrade_test/`.
  - `dji_glasses` (`u:r:dji_services:s0`) & cold-boot `persist.sh` (`u:r:start_dji_system:s0`) execute `/vendor/odji_*` flat binaries, never `/data/dji/analog/*` (`CUR_CTX` in `n3_analog_launcher.sh` and `s2_rf_switch.sh` handles dispatch).
  - `/proc` uses `hidepid=2,gid=3009`: `su` cannot `pidof dji_glasses` — use `getprop init.svc.dji_glasses`, `getprop dji.glasses_service`, `grep -c 0x1c00 /proc/net/unix`, and PID files (`disp.pid`, `sdr_daemon.pid`).
- **Critical hardware & algorithm rules (verified regressions):**
  - The DC tracker (`g_dcfit`) is on by default, but only through `dcfit_on()`: it needs a hook that reports `ODJI_CAP_DCFIT`. Never send the flag to an older `s2_ap_hook.bin`: its circle fit mutilates broad V-sync pulses on Sparrow2's 10 MHz filter skirt ([docs/ANALOG_RESEARCH.md](docs/ANALOG_RESEARCH.md) §33.7).
  - Keep `0x73029db0` slot-hold re-applied strictly after a real `ms>0` channel switch in `n3_tune_and_clock()` (prevents L1C `0xc001` queue consumer stall / startup `site=5`): ordinary retunes/fine-tune/DUAL-heal always hop `nf±1` → `nf`; the first tune after a radio setup skips `nf±1` only when `CUR_NF != nf` so the open-hold window stays inside DJI's ~640 ms `phy_arg_1` gap ([docs/ANALOG_RESEARCH.md](docs/ANALOG_RESEARCH.md) §35.4).
  - Never change `bw` while streaming: it is chosen at start (`pick_startup_bw`). 20 MHz needs hooks that report `ODJI_CAP_BW5` and a request from the menu (**Settings > Receiver > Bandwidth**: `set-bw 5` or `rf_bw=5` in `analog.conf`, guarded sessions included) or the bench flag `bw5_experimental` (unguarded only). It always runs one antenna (`AUTO`) through `CP_OP_IQ_30M_PAIR`; never run QUAD at 20 MHz (491.52 MB/s laps the ring, [docs/ANALOG_RESEARCH.md](docs/ANALOG_RESEARCH.md) §39.4).
  - Shipped defaults (v0.6.2): `ANT_DEFAULT = ANT_QUAD` (falls back to `DUAL` without `ODJI_CAP_QUAD`), `sat=100`, `weak_adapt=1`, `chroma_smooth=0`. Hooks: `s2_ap_hook.bin` 24,549 / 24,576 B, `s2_cp_hook_n3.bin` 6,904 / 6,912 B ITCM; check the free bytes before adding hook code.
  - QUAD rings carry i8x4 (8 B a sample); never read them as int16 ([docs/ANALOG_RESEARCH.md](docs/ANALOG_RESEARCH.md) §37.6). FM demodulation of I/Q streams stays on `iq_demod_main` (Cores 1-2, `SCHED_FIFO 38`); the USB3 reader thread only copies into `g_iq_ring` (§39.2).
  - Keep `N3_FAST_GAIN_BENCH` **disabled** and `[1,1]/2 shadd16` **enabled** (`#ifndef CP_NO_IF_LPF`).
  - Keep DVR worker (`dvr_worker_main`) background CFS (`nice +10`, Cores 1–3) with integer LUT scaling; never `SCHED_FIFO` or synchronous `double` scaling in `demod_worker`.
  - Keep `VOP` (`VIDEO0`/`gfx0`) row strides `256`-byte aligned (`1920x1080` NV12, `OSD_W=384` → `stride=1536`).

---

## 5. Standard Workflows, Shell Rules & Commands

### Windows PowerShell 5.1 Rules
- Do **not** use `&&` or `||` in PowerShell 5.1 commands; chain with `; if ($LASTEXITCODE) { throw '...' }`.
- When piping multi-line shell commands to `adb shell`, always normalize `CRLF` → `LF` via a single-quoted here-string:
  ```powershell
  $adb = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.EXE"
  @'
  getprop init.svc.dji_glasses
  grep -c 0x1c00 /proc/net/unix
  '@ -replace "`r`n", "`n" | & $adb shell sh
  ```
- Device `.sh` files **must remain strict Unix LF** (`build_userspace.ps1` aborts on any `\r`).

### Build & Test Gates
1. **Run full host Python + compiled C unit suite (mandatory after any change):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v tests
   ```
2. **Rebuild stripped ARM64 N3 Analog userspace binaries & sync `.sh` + `SHA256SUMS.txt`:**
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File device/analog-sdr/build_userspace.ps1
   ```
   *(Rebuilds `s2_sdr_daemon`, `n3_analog_disp`, `n3_lk_load`, `mod_n3_menu.so`; leaves M7 `.bin` hooks untouched unless rebuilt separately with `arm-none-eabi-gcc`.)*
3. **Rebuild native DXGI/NVENC sender + update SHA-256 (`host/dxgi-nvenc-sender/SHA256SUMS.txt`):**
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File host/dxgi-nvenc-sender/build.ps1
   ```
4. **Build Windows portable executable (only when packaging/releasing):**
   ```powershell
   .\build_exe.ps1 -Portable
   ```
   *(Pass `-RebuildSender` if `n3_dxgi_nvenc.cpp` changed.)*
5. **Every bugfix or new feature requires:** regression tests (Python and/or C), checksum manifest parity, and explicit separation of what was verified offline vs on live N3 hardware.
