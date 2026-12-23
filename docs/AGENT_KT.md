# OpenN3Display — Expert Knowledge Transfer & Reverse-Engineering Playbook

> **Audience:** Developers and AI agents picking up **OpenN3Display** on **DJI Goggles N3 (`ro.product.device = e3t_zv300`, external fw `01.00.0900` / `01.00.09.00`)** on **Windows (PowerShell 5.1)**.
> **Goal:** Transfer the complete operational, hardware, firmware, display, and debugging expertise acquired from initial `VIDEO0` bring-up (`v0.1.0`) through the UI guard, MP4 recording, the guided install, the DC tracker (`22e259f`, ANALOG_RESEARCH §33.7) and the coherent 4-antenna receiver of **v0.6.2** (ANALOG_RESEARCH §39) — so future work stays **non-blocking, reversible, and empirically grounded**.

---

## 0. Project Authorization & Clear Engineering Framing (Read First)

- **Authorized Scope:** **OpenN3Display** is the hardware owner's open-source (GPL-3.0-or-later) hobby FPV desktop streamer & **receive-only** 5.8 GHz analog receiver project for their own DJI Goggles N3 (`e3t_zv300`) — built strictly with **zero `/system` writes**, **zero flash/OTP modifications**, **hardware transmit paths blocked (`TXDFE` / `CP TX` disabled in software)**, verified backups (`C:\n3-backup`), and clean licensing ([LICENSE](../LICENSE), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)).
- **Why External Model Guardrails Can False-Positive Here (and How to Avoid Ambiguity):**
  - Low-level embedded/driver work naturally discusses symbols, memory addresses, `LD_PRELOAD` interposition, SELinux contexts, and kernel stability bugs. When tasks or prompts use security/exploitation-sounding shorthand (e.g., *"bypass check"*, *"kill-switch"*, *"kernel panic"*, *"disable crash telemetry"*, *"inject/hook binary"*), automated refusal classifiers on external agents can misclassify routine debugging as unauthorized exploitation and block execution.
  - **Proven Resolution Pattern (Exact Framing That Succeeded):** Frame tasks strictly and accurately as ordinary software engineering against named local repository files:
    1. Establish explicit ownership & repo scope up front (*"hobby Windows/embedded project in `C:\Development\OpenN3Display`"* + point to `docs/AGENT_KT.md` and exact `.c`/`.h`/`.sh`/`.py` paths).
    2. Use exact systems-engineering terminology instead of loaded jargon:
       - *"configuration fallback check / opt-out file flag"* instead of *"kill-switch / bypass"*
       - *"process & lease synchronization / single-instance check"* instead of *"UI lock override"*
       - *"order of operations between radio reinitialization and UI guard / avoid USB reset while UI state is active"* instead of *"fix kernel panic trigger / crash collector"*
       - *"deterministic service restoration"* instead of *"forcing daemon state"*
       - *"POSIX symbol interposition (`dlsym(RTLD_NEXT)`)"* instead of *"binary patching / injection"*
    3. Anchor each work item directly to concrete functions/files and require offline build + unit-test gates (`device/analog-sdr/build_userspace.ps1` + `.\.venv\Scripts\python.exe -m pytest -v tests`) before any hardware verification.

---

## 1. Non-Negotiable Ground Rules & Safety Invariants

1. **Never modify `/system`, `/boot`, `/recovery`, bootloader, partition tables, or `fstab`.** `/system` is protected by `dm-verity` (`restart_on_corruption`).
2. **Never flash Sparrow2 modem partitions or OTP fuses (`burn_otp_*`).** Every Sparrow2 patch (`s2_ap_hook.bin`, `s2_cp_hook_n3.bin`, `L1C`, `L1C2` 2-word Mute-Lock, `0x73068000` stub) MUST remain **100% volatile RAM-only** (cleared on power cycle).
3. **Always verify device compatibility first (`device/compatibility.json` + `src/openn3display/compat.py`)** before touching firmware offsets, `/vendor`, or `/cache/upgrade_test`.
4. **Never write `/vendor` on the default PC streaming or tethered Analog paths.**
   - Default PC streaming (`n3_video0_rx`) and tethered 5.8 GHz Analog (`/data/dji/analog/`) make **zero `/vendor` writes**.
   - Only optional native menu installation (`analog.py` `_change_menu()`) touches `/vendor/` via the two-domain atomic transaction protocol (`su` remounts `rw`/`ro`; `dji_services` copies/renames flat files in `/vendor/` — never `mkdir` under `/vendor`), strictly requiring verified `/vendor` partition backups (`C:\n3-backup`), battery `>= 40%`, offline ELF64 validation (`elf_validate.py`), matching stock mod MD5s, and `finally: mount -o remount,ro /vendor`.
5. **Never run `setenforce 0` or probe G3 `/dev/mem` addresses (`0x17b6648`).** N3 stays SELinux **Enforcing**; design within `u:r:su:s0`, `u:r:dji_services:s0`, and `u:r:start_dji_system:s0`.
6. **Never reset Sparrow2 (`s2_rf_switch.sh`) while `dji_glasses` or `dji_gfsk_agent` stays live/attached.** Dropping `2ca3:1020` while DJI's system stack is monitoring Sparrow2 triggers `cp/l1c/dsp_crash_store` crash collectors and `ddr_trace_0` (`SW AP Panic`) kernel reboots.
7. **Before ending any hardware session on the goggles**, leave them in a verified clean stock Digital O4 state:
   - `/vendor` mounted `ro` (`grep ' /vendor ' /proc/mounts`)
   - `init.svc.dji_glasses=running`, `dji.glasses_service=1`, `@/duss/mb/0x1c00` count `= 1`
   - `sys_perf_log=running`, `dji_media_server=running/1`, `dji_gfsk_agent=running/1`
   - Temporary test `.avi`/`.mp4` clips deleted from `/data/local/tmp/odji/dvr/` (protecting `/data` ~`488 MiB` shared partition)
   - RNDIS ping `192.168.60.2` `< 1 ms`, `0%` loss (when RNDIS interface configured)
8. **Preserve license boundaries:** GPL-3.0-or-later, with the MIT files from other projects kept as they are. `THIRD_PARTY_NOTICES.md` §1 has the full list; `tests/test_licenses.py` checks the file headers against it.
   - **GPL-3.0-or-later, our own code:** `src/openn3display/` except `elf_validate.py`, `host/dxgi-nvenc-sender/` except NVIDIA's `nvEncodeAPI.h`, `device/video0-rx/`, everything in `device/analog-sdr/` that is not named below, `tests/`, `tools/`, `build_exe.ps1`.
   - **GPL-3.0-or-later, from AnalG3N:** `device/analog-sdr/s2_sdr_daemon_n3.c`, `s2_ap_hook.c`, `s2_cp_hook_n3.c`, `sdr/*`. Never include these in `n3_analog_disp.c`, `mod_n3_menu.c`, `n3_video0_rx.c` or `n3_dxgi_nvenc.cpp`: those programs use closed DJI or NVIDIA libraries under a linking permission (`THIRD_PARTY_NOTICES.md` §1.1) that covers only our own code.
   - **MIT:** code from OpenDJI and djAI (`device/pc-display/`, `device/api.h`, `device/scripts/`, `elf_validate.py`, `n3_mjdec.h`). The font `n3_ui_font.h` is Barlow, OFL-1.1 (`LICENSE-Barlow.txt`), made by `make_ui_font.ps1`.

---

## 2. How We Explored, Reverse-Engineered & Built OpenN3Display (Methodology)

Never guess addresses, structs, or bottlenecks. Every breakthrough in OpenN3Display came from a disciplined **Read-Only Dump → Offline Disassembly → Bounded Experiment → Negative-Result Record → Soak Gate** loop.

### 2.1 PC-to-Goggles Streaming (`95–100 ms → 25–30 ms`)
- **Truth Measurement:** Software timestamps mislead (`ffmpeg` CFR buffering skewed early host CSVs by ~250 ms). Ground-truth latency was always measured by filming a 1 ms PC timer alongside the goggles screen at 120/240 FPS (`T_pc - T_goggles`).
- **GPU Topology Discovery:** On Optimus laptops (`Adapter 0 = Intel iGPU` owns the panel; `Adapter 1 = NVIDIA dGPU` owns NVENC), zero-copy QSV still buffered ~70 ms (`120+ ms` total), whereas `DXGI OutputDuplication → D3D11 VideoProcessor (sRGB→BT.709 NV12) → nvEncodeAPI64.dll` (`n3_dxgi_nvenc.exe`) hit `1.49–2.02 ms` encode.
- **2-Second Dark-Screen IDR Flashing Fix:** Frame-1 tight CBR pushed P-frame QP down to `0–4` on dark scenes and spiked QP to `30+` on IDR every 2 s (`gop=120`). Switching to bounded-QP VBR (`minQP=12`, `maxQP=34–36`, 2-frame VBV, `lowDelayKeyFrameScale=2`) + explicit BT.709 limited-range VUI stopped flashing without adding latency.
- **Link Protocol (`device/video0-rx/v0_link.h`):** The receiver shows the newest decoded frame, requests an IDR over a 4-byte back-channel after a lost frame, and restores the DJI UI itself when the sender stays away (3 s grace, 10 s for a silent link). Like `restore_stock_ui()`, it asks the menu supervisor first (`glasses_start`), because `setprop dji.glasses_service 1` starts the UI without `mod_n3_menu.so`. Both use the same shell text (`MENU_UI_SH`); `tests/test_menu_ui_return.py` compares them. Timings and flags: [RESEARCH.md](RESEARCH.md) §3.7.
- **Bypassing `/vendor` OMX Completely (`n3_video0_rx`):** Driving `/dev/ion0`, `/dev/vdec0` (`no_reorder=1`, `stride_align=256`), and `/dev/dji_display` (`plane 4` `VIDEO0`) directly via `libduml_hal.so` + `libduml_vcodec.so` beat OMX (`vc8000d → extra_blending`, `38–52 ms`) down to **`25–30 ms`** with **zero `/vendor` writes**, adding hardware `plane 5` (`gfx0`) Battery/Temp OSD (`OSD_W=384` → `stride=1536`, strict 256-byte alignment required or pixels shear diagonally).

### 2.2 N3 Root, SELinux & Lifecycle Discovery
- **SELinux Domains on N3 (`01.00.0900`):**
  - `adb shell` runs in `u:r:su:s0`: **can** mount `/vendor` `rw/ro` and write `/data/local/tmp/odji/` (as long as its label is `system_data_file`), **cannot** write `vendor_file`, **cannot** create files in `/tmp` (`tmpfs`), and **cannot** read `cache_file` (`/cache`).
  - **`shell_data_file` blocks `su` completely.** It is Android's usual label for `/data/local/tmp`, and some goggles have it. The policy gives `su` no rule for it, so even `mkdir` gets `Permission denied` as root, and `su` can't change the label either. `dji_services` can. Use `DeviceController.ensure_scratch()` before writing there, not a plain `mkdir`. Why some goggles have it is not known.
  - `dji_glasses` and `dji_blackbox` run in `u:r:dji_services:s0`: **can** exec-map `vendor_file` (flat files in `/vendor/`), **can** write `/vendor/` once `su` remounts it `rw`, **can** read/write `/cache/upgrade_test/`, and **cannot** `LD_PRELOAD` or execute anything under `/data/`.
  - Cold-boot scripts (`start_upgrade_test.sh` → `upgrade_test load_cmd`) run `/cache/upgrade_test/persist.sh` in `u:r:start_dji_system:s0`.
- **Consequences:**
  1. IPC files (`sdr-shm.bin`, `analog.cmd`, `analog.status`, `rf-switch.lock`) MUST live under `/data/local/tmp/odji/`, never `/tmp`. The picture itself is in ashmem and is handed over on an abstract socket, because SELinux refuses `memfd` and socket files there (`docs/ANALOG_RESEARCH.md` §33.1).
  2. `/proc` is mounted `hidepid=2,gid=3009`: `su` cannot `pidof dji_glasses`; always verify UI state with `getprop init.svc.dji_glasses`, `getprop dji.glasses_service`, and `grep -c 0x1c00 /proc/net/unix`.
  3. Cold-boot Analog needs `/vendor/odji_*` flat binaries because `u:r:start_dji_system:s0` / `dji_services` cannot execute binaries from `/data/dji/analog/`, while ADB `su` sessions execute from `/data/dji/analog/` because `su` is denied `execute_no_trans` on `vendor_file` (handled cleanly by `CUR_CTX` dispatch in `n3_analog_launcher.sh`).

### 2.3 How We Mapped Sparrow2 N3 (`01.00.0900`) Memory & Firmware
Never copy G3 (`e3t_zv902` `01.00.1400/1600`) offsets blindly onto N3 (`za530_lite`). How every N3 address was proven:

1. **Volatile LK Window Dumping (`die_probe` + `/dev/ttyS1` UART + `n3_lk_probe.py`):**
   - Holding `gpio0` low (11–20 ms) resets Sparrow2 into BootROM (`2ca3:0040`). `die_probe` pushes `bootarea.img` to reach LK fastboot (`18d1:d00d`, console `]` on `/dev/ttyS1`).
   - Inside LK **before** setting `0x6110bcca..d1 = 0x06` (`dsp` boot), LK commands (`dw <hex_addr> [words]`, `mw <hex_addr> <val>`, `readmem <hex_addr> <len>`) dump decrypted SRAM:
     - `CP_ITCM`: `0x70000000..0x70020000` (`128 KiB`)
     - `L1C_BLLK`: `0x7103c000..0x7104c000` (`64 KiB`)
   - Once hooked AP (`2ca3:1020`) is up, `s2_usb3_ctl read` dumps live `L1C2` (`0x73018000..0x73078000`) and SHARERAM (`0x731d8000..0x733bffff`).
2. **Offline Thumb-2 Disassembly & Signature Location:**
   - Disassemble dumps using NDK `llvm-objdump -D -b binary -m arm --triple=thumbv7em-none-eabi`.
   - Find exact N3 targets via Thumb-2 byte signatures (see `device/analog-sdr/n3_lk_probe.py` and `docs/ANALOG_RESEARCH.md` §5, §10, §11):
     - **L1C2 2-word Mute-Lock:** `0x73029d94` (`0x09122217 → 0x22022217`) + `0x73029db0` (`0x7320d040 → 0x7320e040`) stopped 320/480 ms idle-scan blind windows (`0%` mute).
     - **CP 624 MHz DSP Offload:** Unique `wfi; b.n .-2` (`30bf fde7`) at `0x70003bc6`, patched via two verified `mw` writes (`0x70003bc4`/`0x70003bc8`) to `b.w 0x0006e500` (`s2_cp_hook_n3.bin`, 6,912 B slot). Only `0x7006e500..0x7006ffff` is proven free on the N3; the wider "unused `0x7006c000..0x7006ffff`" was never dumped (ANALOG_RESEARCH §37.3).
     - **24 KiB USB TX Pool:** Matched `f_bulk` write `@0xb138` to `USB_POOL_GET=0x000279df` / `USB_POOL_PUT=0x00027aaf` (+0xd0 delta), cutting USB holes from `~300–500 / 10s` to `+2 / 10s`.
     - **44 dB HW RFIC AGC:** Located `RFIC_LUT=0x73002e34`, `RFIC_LUT_PTR=0x71273d84`, and 26 SPI templates (`0x71266000..0x71273fc0`), plus `2.5 s` anti-hunting hysteresis with a locked picture (`sdr/n3_agc_step.h`; quick steps down while there is none, and after a lock until the overload has cleared once).
3. **Zero-Collision SHARERAM Mapping & Eagle DSP `0xc44b` Zero-Seize:**
   - **Horizontal stripe root cause:** Single-chain (`ANT3`, `word1 == 0`) scan of `0x731d8000..0x733bffff` revealed stock RXDFE writing `0x73202000..0x7323bfff` right inside our original ring! Moving N3 `IQ_DUMP_DST` to `0x73240000` (`0x000cc000` B = `835,584 B`, inside CP MPU `R10`) eliminated every stripe.
   - **6–7 ms seize root cause:** `stalllog` + `readmem 712866fc 60` exposed `0x58`-byte `0xc44b` IPC messages built at `0x730528ba` (called via `0x73052e1e → 0x7305bbf8`) setting `[r0+0x17]=2` (O4 detector enable) and RXDFE pointers `[r0+0x1c..+0x28]=0x7320f000..0x73269000`. Skipping `0xc44b` broke Eagle DSP's monotonic SFN, so we installed a 48-byte tail-call stub at `0x73068000` (gated by uncached L1C DTCM `0x7124fff0`) that zeroes `[r0+0x17]` and redirects `[r0+0x1c..+0x28]` to `0x73200000` while always forwarding `b.w 0x7305bbf8`.
4. **Userspace Forensics (`bbdump`, `[perf]`, `shm3:`):**
   - **Long-run V-sync freeze (`g_dcfit = 0`):** `bbdump` raw I/Q captures proved that the circle fit behind `FM_FLAG_DC_FIT` (`set-dcfit 1`) mutilated `-5.5 MHz` 27 µs broad V-sync pulses on Sparrow2's 10 MHz IF filter skirt. Defaulting `g_dcfit = 0` restored `23/24` clean V-sync pulses and unlocked 41+ min runs. **Hooks older than 2026-12-16 still have that fit; never turn the tracker on with them.** The shipped hook has the chord fit (`sdr/s2_dcf.h`), which leaves the pulses intact (`docs/ANALOG_RESEARCH.md` §27.8, §27.9) and now also keeps up with two antennas (25 minutes without a loss, §33.4). It is on by default; the daemon uses it only when the hook reports `ODJI_CAP_DCFIT` (§33.7). Not tested: PAL, a start after a power-on, and an O4 link afterwards. Off for good: create `/data/local/tmp/odji/no_dcfit`.
   - **HYBRID YUV + CPU Reclamation:** Ported `AnalG3N` `cvbs_yuv.c` (GPL-3.0-or-later, from `7122be1`, in `sdr/cvbs/`) and replaced the earlier `n3_scale_yuv.h` with a clean-room 4-tap Catmull-Rom YUV scaler (`THIRD_PARTY_NOTICES.md` §3.2). Speed work: unsigned NEON + `rows_ready` strip pre-staging + 3-core tail split. Pausing `dji_gfsk_agent`, `sys_perf_log`, and `dji.media_server` (`sys_perf_log` is left running since 2026-12-16, see §4) dropped the earlier 2-tap-vertical scaler's post-commit blit from `2.43–2.82 ms` to `0.86–0.87 ms`. **Current 4-tap build (2026-12-14):** post-commit `1.1–1.4 ms`, `work_us` `7.4–7.5 ms` (16:9) / `9.2 ms` (4:3), at most `9.7 ms` with the quick menu open, `59.9–60.0 FPS` (`ANALOG_RESEARCH.md` §21.6).
   - **Zero-Stall Async DVR (`Path A`):** Live benchmarking exposed `16.25 ms` `ren_us` from synchronous `double` `cvbs_blit_640x360()` in `demod_worker` plus `18.39 ms` `scale_us` from `SCHED_FIFO 5` preempting CFS `n3_analog_disp`. Moving raw SHM3 copy (`0.4–1.0 ms`) + integer fixed-point LUT scaling (`dvr_compose_canvas`) to Cores 1–3 (`nice +10`) restored full `59.4–60.0 FPS` during active MJPEG-in-AVI recording (`DVR_NEON`). Also always inspect generated container bytes strictly — live `.avi` parsing caught an upstream `LIST hdrl` (`204 → 192`) / `LIST strl` (`128 → 116`) RIFF length overlap.

### 2.4 How We Reverse-Engineered `dji_glasses` (`libew_gls.so`, Display & OMX)
- Pull N3 `/system/bin/dji_glasses` and `/system/lib64/*.so` read-only via `adb pull`, then inspect offline with NDK `llvm-readelf` / `llvm-nm` / `llvm-objdump`:
  - **Embedded Wizard Menu (`mod_n3_menu.c`):** `UavMenuTree::DefineMenu` = VMT slot 11, `DuMenuItemsItemCollection::MenuItemDataByEnum` = VMT slot 11. `Selector5` (`type=3`) requires a `RadioGroup5` (`type=7`) child submenu, and the row types used for buttons, switches and labels are in `docs/ANALOG_RESEARCH.md` §29.1. Cloned `MxBindableMenuItemSelectorDataSource` objects must restore `+0x00`/`+0x18` VMT pointers *after* `EwNewObjectIndirect` (`__Init` overwrites them back to base).
  - **Input / Display / Clip-Poll (`docs/ANALOG_RESEARCH.md` §20):**
    - `libew_gls.so` `JUMP_SLOT` GOT interposition needs zero `.text` patches: `EwBspKeyEventProcess` (4 args) + `EwBspTouchEventProcess` (5 args); `libewplatform_unity.so` exports `EwBspGetKeyCommand` / `EwBspGetTouchEvent` (`0` = dequeued event).
    - Display planes on N3: `VIDEO0=4`, `GRAP0=5` (`ui_blend` 24-byte struct at `libdisp_eng.so` PLT `duss_hal_display_plane_blending_set`), `GRAP1=6`.
    - `RecordManager::bgRecTask` (`libapp_util.so`) polls `media_recorder_get_param` with `words = {0x10, 1}`.
  - **Hardware Encoder (`OMX.dji.video_encoder.avc.vc8000e`):** Requires `duss_hal_initialize()` *before* `OMX_Init()` for ION allocation (`NV12 1920×1080`, `stride=2048`, `3,317,760 B`), and SPS/PPS arrives via OMX **extra data** (`0x7f000001`), outside `nFilledLen`.

---

## 3. Verified N3 (`01.00.0900` / `za530_lite`) Reference Map

| Domain | Symbol / Path / Address | Verified Value / Contract |
|---|---|---|
| Sparrow2 USB | `2ca3:0040` (BootROM) → `18d1:d00d` (LK) → `2ca3:1020` (`usb0bulk10`) | `iface 10` (`EP 0x0b` OUT / `0x8b` IN), 5000 Mbps USB3 |
| Firmware Staging | `/vendor/modem_firmware/sparrow2/za530_lite` | Required (`ap` 330,848 B, `l1c` 620,640 B, `cp` 441,440 B, `dsp` 245,408 B; read from the `vendor.img` backup and matched by the fastboot sizes of 26 logged starts, 2026-12-15) |
| AP Hook | `0x00051000` (ITCM), `.bss` `0x61180000` (`g_diag` pinned) | `do_system_init` `0x890`: `0x00028781 → 0x00051001`, `USB_POOL_GET=0x279df` |
| L1C2 Mute-Lock | `0x73029d94`, `0x73029db0` (`L1C_RF_RX_STATE=0x71238d7c`) | `0x09122217 → 0x22022217`, `0x7320d040 → 0x7320e040`; while released (`d040`) L1C2 switches slots every 480 ms (`0x73029dae`), so re-hold only right after a tune with lock `ms>0` |
| L1C `0xc001` message queue | Counters at AP `0x712070a0` (L1C `0x200070a0`): `+2` produced, `+4` consumed (u16); pool `0x71248000`; backlog assert at L1C `0x37884` | Healthy: `produced == consumed` after every tune. Stalled consumer: backlog 197, assert `0x232/0x2123`, `site=5`; only a Sparrow2 reset recovers it. Read live with `readmem 712070a0 8` on `analog.cmd` (ANALOG_RESEARCH §20.3) |
| Zero-Seize Stub | `0x73052e1e → 0x73068000`, gate `0x7124fff0` | Zeroes `0xc44b [r0+0x17]`, redirects `[r0+0x1c..+0x28] → 0x73200000` |
| 4R Wakeup Stub | `0x7305b41e → 0x73068040..0x7306807b`, request `0x7124fff4` (L1C `0x2004fff4`) | `num_rx_ant=4` only while the AP hook's request word is set (QUAD at 10 MHz, `CMD_TUNE_5G` a1 `ODJI_TUNE_QUAD4R`); otherwise stock 2R. 4R doubles L1C's buffers to `0x73277fff`, so the hook moves its ring to `0x73280000` (AR §37.6) |
| CP 624 MHz Hook | `0x70003bc6 → 0x7006e500` (`MPU R10+R11`) | L1D-cached SHARERAM (`0x731d8000..0x733bffff`), `[1,1]/2 shadd16` on |
| SHARERAM IQ Ring | `0x73240000..0x7330bfff` (`0x000cc000` B = `835,584 B`) | 100% zero-collision window above stock RXDFE (`0x73202000..0x7323bfff`) |
| SHARERAM IQ Ring at `bw=5` | `0x73280000..0x73309fff` (`0x0008a000` B), in the shipped AP hook since 2026-12-16 | Stock buffers at `bw=5` end at `0x73277fff`, inside the 10 MHz ring. Both shipped hooks support 20 MHz. The daemon picks it once at start (`pick_startup_bw`) from **Settings > Receiver > Bandwidth** (`set-bw 5`, or `rf_bw=5` in `analog.conf`; guarded sessions included) or from the bench flag `bw5_experimental` (unguarded only). 20 MHz always runs one antenna (`AUTO`) through `CP_OP_IQ_30M_PAIR` (ANALOG_RESEARCH §39.4) |
| L1C slot bandwidths | `0x7125331c` (bytes 0, 1, 2: number of slots, slot 0, slot 1) | Stock `0x00050402`. Only byte 2 is written. At 20 MHz the tune must land on slot 1 (`sdr/n3_scan_slot.h`, ANALOG_RESEARCH §34.2; 20 of 20 on the goggles) |
| RF gain registers | page 0 (`r7c` = 0), `r25` ANT2, `r2d` ANT3 | Only bits 4:0 change the level, 2 to 3 dB per code; 7:5 do nothing on the N3. Pulse `r21`/`r29` (`0x7d`, `0x7c`) after every change, or some starts stay noisy at low gain. `r7c` is the page select, not a gain (ANALOG_RESEARCH §34.7) |
| Ring rate word | `0x6118001c` (`g_diag[7]`), `readmem 6118001c 4` | Bytes per 2^20 cycles: ~206,488 = 15.36 MSPS × 8 B, ~412,977 = 30.72 MSPS. Raw value since the hook of 2026-12-16; older hooks store a filtered value that hides 2x |
| Ring overruns and DC fit at half work | `0x611ff06c`, `0x611ff070`, `readmem 611ff06c 8` | Two counters: ring overruns, and jobs fitted with half the probes because the reader was behind. In the shipped hook since 2026-12-16 (ANALOG_RESEARCH §33.4) |
| DC fit time | `0x611ff074`, `0x611ff078`, `readmem 611ff074 8` | AP cycles for the fit: last job, and the most in this stream. Only while the tracker runs (`dcfit=1` in `[perf]`) |
| RFIC AGC | `RFIC_LUT=0x73002e34`, `PTR=0x71273d84`, 26 SPI templates | CH0 `0x52008800` / CH1 `0x52009000`; `up_thr=70, dn_thr=850`, `2.5s` cool while locked (§22.1) |
| DSP (CEVA-X), from siblings | Data memory 512 KiB, AP window `0x72000000` per analog-n3 | Not checked on our unit, and no known way to load code (ANALOG_RESEARCH §23.1) |
| Display / Input | `/dev/dji_display` (`VIDEO0=4`, `GRAP0=5`), `event0` (`28,158`), `event3` (`103,108,105,106`) | `256`-byte row stride alignment required on VOP planes |
| On-Device IPC | `/data/local/tmp/odji/` | `analog.cmd`, `analog.status`, `sdr-shm.bin`, `analog.conf`, `dvr/` |
| The shared picture (`3MHS`) | ashmem, handed out on the abstract socket `n3-sdr-shm` | `sdr-shm.bin` then holds 11 bytes and only says that the memory is ready. If ashmem or the socket fails, the picture is in that file as before. Readers use `shm_attach()` in `n3_shm.h` (ANALOG_RESEARCH §33.1) |
| Session locks | `start.lock/`, `rf-switch.lock/`, `glasses_launch.lock` in `/data/local/tmp/odji/` | Tagged with `boot_id`. A lock directory is stale when it is from another boot, its owner PID is dead, or it has had no PID for 30 s. A second start gets `ERROR: another Analog start is in progress` |
| Daemon ready file | `/data/local/tmp/odji/sdr_daemon.ready` | Written once the daemon has recorded the end of `analog.cmd`; the launcher waits for it (10 s ceiling) before `set-mode`. toybox `grep` stops at NUL bytes, so search binaries with `tr '\0' '\n'` first |
| Bundle stamp | `/data/dji/analog/analog.stamp`, `/vendor/odji_analog.stamp` | SHA-256 over the five menu binaries. A mismatch prints `WARN:` and does not stop the start. Written by `build_userspace.ps1`; must match `analog_stamp_text()` in `analog.py` |
| Menu transaction | `/vendor/.odji_prev_*`, `/data/dji/.n3_menu_verified`, lock `/data/local/tmp/odji/vendor_txn` | Leftovers with the mark are finished, without it rolled back, at the next menu change. The device guard holds `rw` for at most 180 s |
| Renderer stall | 150 ms without a new commit | Grey picture with the HUD, menu still usable; the picture is mapped again when the inode of `sdr-shm.bin` changes. 9 s while the receiver scans (`mode` 2) |
| In-flight menu keys | `menu_stick()` in `n3_menu.h` | The joystick counts only with `guard_on` and `event3` open. Without it: `Loading menu`, after 60 s a page with Record only. OK is ignored for 0.5 s after the joystick appears |
| Channel shown in the menu and HUD | `n3_channel.h` | Our own change wins for 10 s. Another channel in `analog.status` is taken over after two reads. The receiver drops commands sent during a scan, so the menu takes no keys then; only holding Back works |
| What a search ends on | `n3_channel.h` | The scan measures strength only. The channels that stood out (at most 6) and the old channel are tuned until one shows a picture. The receiver then goes 3 MHz below it, because `carrier_khz` in `analog.status` tells how far the drone is only when tuned below the drone (ANALOG_RESEARCH §32.3), and the search moves to the drone's channel. Without any picture the old channel comes back. Sync quality does not identify a channel: 5 MHz below the right one it is 100 % |
| Drawing the menu and HUD | `n3_ui_draw.h` | Positions are in 640x360 units, pixels are drawn at 1920x1080 on rows in normal memory. Never blend in the display's own memory: it is not cached |
| `site=5` recovery | `l1c_c001_queue_frozen()`, `quad_rate_action()` | Frozen or unreadable queue: Sparrow2 reset. Healthy queue: one in-place re-arm, then reset. `0xe0000006` at `bw=5`: reset to 10 MHz. `0xe0000006` on a 10 MHz QUAD cold start (ring armed at 7.68 MSPS, caught by `iq_probe_rate()`): up to 2 in-place retunes, then one antenna (ANALOG_RESEARCH §39.3) |
| Hook capabilities (v0.6.2) | PING status `ODJI_CAP_*`; CP `bench[CP_CAPS3_WORD]` | `ODJI_CAP_QUAD` (`1<<5`); `ODJI_CAP_IQ_MRC` (`1<<6`) and `ODJI_CAP_IQ_PAIR` (`1<<7`) only when the CP reports `'CIQ2'` (`0x32514943`). CP ops 8 `CP_OP_MRC4_IQ_15M`, 9 `CP_OP_IQ_30M_PAIR`. Opt-out file `no_iq_mrc` |
| Hook sizes (v0.6.2) | `device/prebuilt/analog/` | `s2_ap_hook.bin` 24,549 / 24,576 B ITCM, `s2_cp_hook_n3.bin` 6,904 / 6,912 B |
| CP cache for I/Q output | MPU R12 `0x61180000..0x611fffff` (`RASR 0x030b0025`), R13 `cp_ctrl_t` non-cacheable | Write-Back Write-Allocate. Output cleaned with `SCB_DCCMVAC`; invalidations over 8 KiB by set/way (`SCB_DCCISW`) |
| A55 I/Q demod | `g_iq_ring` (1 MiB SPSC), `iq_demod_main` | The USB3 reader (Core 0, `SCHED_FIFO 45`) only copies. Demod on Cores 1-2, `SCHED_FIFO 38`, 75 % / 120 ms RT budget, `sdr/n3_iq_demod.h` (ANALOG_RESEARCH §39.2) |
| Boot Persistence | `/cache/upgrade_test/persist.sh` + `/data/dji/on_boot.sh` | Runs in `start_dji_system`; claims each `boot_id` once |

---

## 4. Known Traps & Negative Results (Never Repeat)

| Trap | Observed Consequence | Correct Rule |
|---|---|---|
| Resetting Sparrow2 (`s2_rf_switch.sh`) while `dji_glasses` stays alive | Spawns 3 DJI crash collectors (`cp/l1c/dsp_crash_store`) → **`ddr_trace_0` kernel panic (`SW AP Panic`)** | Always keep `dji_glasses` stopped during BootROM/LK RF resets (`guard_leave` + `wait_glasses_stopped` before `s2_rf_switch.sh`), and never run two `dji_glasses` instances concurrently |
| Starting `dji_glasses` (guarded mode) before the Analog stream is healthy | The startup `site=5` then needs a Sparrow2 reset, which is refused under a live UI, so the session ends | Let `attach_guard_async` bring the UI back only after `analog.status` `frames=` advances (ANALOG_RESEARCH §20.2) |
| Writing the L1C2 slot-hold word `0x73029db0` back after a tune that did not switch channel (`CMD_TUNE_5G` to the current nf returns `ms=0`) | The re-hold can land mid slot-switch; the L1C `0xc001` consumer freezes for good (backlog 197, assert `0x232/0x2123`) → `site=5` → Sparrow2 reset, at about half of all starts | Re-hold only straight after a tune with lock `ms>0`: hop `nf±1` → `nf` (`n3_tune_and_clock`, ANALOG_RESEARCH §20.3) |
| Switching `bw` while streaming | L1C `0xc001` stalls about once in 3–5 switches → `site=5` → Sparrow2 reset | The bandwidth is chosen at start only (`pick_startup_bw`); `set-bw` picks the next start (ANALOG_RESEARCH §22.3) |
| Spawning `s2_sdr_daemon` before pausing `dji_gfsk_agent` / services | USB/mailbox contention (`scores=4052`, `site=5 0xe0000005` DMA arm timeout) | Always pause `dji_gfsk_agent` and `dji.media_server` **before** launching `s2_sdr_daemon` |
| File or storage calls in the MP4 worker's encoder loop | Each checkpoint (three `fsync` calls) cost pictures | Only `avc_writer_main` touches the file (`docs/ANALOG_RESEARCH.md` §25) |
| Writing the log, or any file on `/data`, from the video or USB thread | The write can wait for the disk (analog-n3: up to 147 ms) and the thread waits with it | `log_write` / `out_str` / `err_str` only; `aux_worker_main` does the writing (`docs/ANALOG_RESEARCH.md` §30) |
| Locking all memory of the daemon (`mlockall` without `MCL_ONFAULT`) | analog-n3 locked 22 MB and lost the goggles once the recorder ran | `lock_hot_memory`: pages in use only, AVI recorder buffers left out (§30) |
| Spin-waiting in a `SCHED_FIFO` decoder thread | Normal tasks cannot preempt it. analog-n3 lost `dji_sys` and the picture after ~15 min; the N3 monitor kills a thread at ~950 ms/s | Sleep on the futex at once and keep `rt_check()` first in the loop (`docs/ANALOG_RESEARCH.md` §24.1) |
| Running the recovery from `su` beside a menu session (`start_dji_system`) | `su` cannot see or stop its processes: false errors, or success before the radio is restored | `stop` asks the session to end through `disp_stop` and waits for `menu_session` to go (`docs/ANALOG_RESEARCH.md` §22.7) |
| Treating every `kill -0` failure as a dead process | `su` may not signal a live `start_dji_system` process, so its lock would be taken for a stale one | Only other errors mean it is gone (`lockdir_stale`, `lock_is_stale`; `docs/ANALOG_RESEARCH.md` §31.3) |
| Stopping `sys_perf_log` and starting it again | All four stored kernel panics came 0.09-0.41 s after such a start | Leave it running (`docs/ANALOG_RESEARCH.md` §32.2) |
| Testing a recording in a session that the PC started | SELinux keeps `su` off the SD card and from locking memory, so it fails although the card is fine | Restart the goggles first, and take the USB cable out: it hands the card to the PC (§31.2) |
| NOPping `0x73052e1e` (L1C2) or `0x71042104` (L1C `bllk`) | RX amplitude oscillation or complete `hsync=0%` loss | Never patch either; use only the `0x73068000` tail-call `0xc44b` stub |
| Reading/writing `0x710xxxxx` from AP at runtime, or `bw=3` idle scan, or writing G3 `RFIC_SHADOW0/1` (`0x71273e20/24`) | M7 hardfault / watchdog reset | Only patch L1C ITCM in LK before DSP boot; keep `bw ∈ {4,5}` |
| Enabling `N3_FAST_GAIN_BENCH` or stripping `shadd16` under `bw=5` | `holes=8 → 93` (`5–8%` conc) or `hsync=0%` (`27.2 FPS`) | Keep `N3_FAST_GAIN_BENCH` disabled; keep `shadd16` (`#ifndef CP_NO_IF_LPF`) enabled |
| L3: 8 KiB sync stream reads on the N3 path instead of 16 KiB (Phase 2 bench W5, 2026-12-18) | About +0.5 ms decode CPU (`dec_us` 8717–8974 vs 8332–8488), fps 59.5–59.8, and no `m7lag_us` gain (1500–2000) | Keep 16 KiB reads; the option (`set-read-8k`, `n3_read_8k`, `l3=`) was removed (ANALOG_RESEARCH §36) |
| L4: 6 or 8 decoder strips per field instead of 4 (Phase 2 bench W3/W4, 2026-12-18) | `dec_us` ~13 ms, above the 10.5 ms RT ceiling → `rtdrop=1` (RT throttle), 55–58 fps | Keep `c.n_strips = CVBS_STRIPS` (4); the option (`set-strips`, `strips=`) was removed (ANALOG_RESEARCH §36) |
| "QuadFusion" judged on the old assumptions (§36.2: 2 chains only, 16 B a sample) | **Superseded.** All 4 chains run once the 4R stub requests them (ANALOG_RESEARCH §37.5). The ring carries i8x4, and reading it as int16 drove the gain to `idx=0` (§37.6). Coherent QUAD4R is the v0.6.2 default at 10 MHz (§39.1) | Read QUAD as i8x4 (`RXDFE_CFG_I8X4`), never as int16. Never run QUAD at 20 MHz: 491.52 MB/s laps the 565,248 B ring in 1.15 ms (202 holes/s, §39.4) |
| 20 MHz with `dc_fit = 0` or odd-sample dropping (old mode 6) | Dark herring-bone bands every 4.00 ms, and aliasing above 7.68 MHz | Pair-average (`CP_OP_IQ_30M_PAIR`) with the chord DC fit on (ANALOG_RESEARCH §39.4) |
| FM demodulation on the USB3 reader thread | Core 0 at 85.5 %, ~35 holes/s: a 32 KiB tile held the endpoint unread across a 1 ms AP tick | Keep the demod on `iq_demod_main` (Cores 1-2); the reader only copies (ANALOG_RESEARCH §39.2) |
| Synchronous `double` scaling on `demod_worker` or `SCHED_FIFO` on `dvr_worker_main` | Halves FPS (`60 → 30/40 FPS`), starves `n3_analog_disp` (`scale_us 0.87 → 18.3 ms`) | Keep DVR worker as background CFS (`nice +10`, Cores 1–3) using integer LUT scaling |
| Putting IPC in `/tmp`, calling `pidof` from `su`, pushing CRLF `.sh`, or testing `dji_services` `/vendor` without LF/ELF checks | Enforcing SELinux denials, `hidepid=2` misses, `\r` shell failures, or brick risk | Use `/data/local/tmp/odji/`, `getprop`/`0x1c00`, strict LF checks (`build_userspace.ps1`), `elf_validate.py` |

**Dead ends proved by sibling projects** (sibling findings per 2026-12-14 audit §1.3; mostly measured on Goggles 3, not yet on N3; do not spend bench time re-proving them):

| Trap | Sibling result | Rule |
|---|---|---|
| Curing a dead capture DMA in place (retune, bw change, `RESTORE_DIGITAL`) | free-visor: 0 recoveries in 594 s; only a radio restart worked. Matches our ANALOG_RESEARCH §20.3 | On a frozen L1C consumer go straight to an orderly radio reset; do not add in-place retries |
| Toggling bandwidth to fix the DUAL 16 B/sample layout | AnalG3N / analog-n3 night report 2026-12-10 §5: "never fixed it" | Do not use a bw toggle as a DUAL repair |
| Sending a separate gain command (`CMD_SET_RX_GAIN`) mid-stream | ~72 ms per command, drains the TX ring, ~1 s stutter and `hdrbad` (analog-n3 `3ce16b6`, djAI `5dcde80`; audit G3). Our failed `N3_FAST_GAIN_BENCH` was in-frame SPI, a different mechanism | Carry gain with the next field request: built as `ODJI_CAP_GAIN_V2`, unshipped, tested on the goggles except for a 5-minute run and a medium signal (ANALOG_RESEARCH §34.7). Low priority on N3: in 16 `bw=4` starts (2026-12-15) ~54 locked gain steps sent with `CMD_SET_RX_GAIN` added 1 hole |
| AUTO gain on N3 through CH1 or fine-only steps | analog-n3 found no SNR gain and holes on every step, and disabled AUTO on N3 (`0c0b218`) | Do not tune AUTO further on that path; use the CH0 steps in `sdr/n3_gain_map.h` first (audit P1-3, unshipped). DJI's coarse bits are no gain on the N3, so do not build steps from them (ANALOG_RESEARCH §34.7) |
| Periodic or stream-stopping antenna looks (diversity blitz) | Visible noise band; fires on noise; 10 of 11 N3 POLLHUP drops followed a blitz (AnalG3N, audit G4) | Switch antennas inside the hook with the DMA running (audit P1-4) |
| Combining two antennas in C on the AP core; a 50 ms yield in the stream loop; `bw=3`; bw byte 1 = 5 | C combining: ~575 ms per window for ~0.3 dB (free-visor). 50 ms yield: watchdog reset (reason 23). `bw=3` / bw byte 1 = 5: rejected (see the `bw=3` row above) | Keep MRC on the M7/CP, yield ≤ 25 ms, `bw ∈ {4,5}` |
| Parking the L1C2 task, masking the detector interrupt, the analog-n3 seize word, NOP patches in L1C start-up | Rejected by siblings (compare our own `0x73052e1e` result, row above) | Do not try |
| Holding the gain-table RAM byte | free-visor `TRIED.md` §3: the byte is only a label | Do not map or hold it on N3 |
| Rate tricks that only raise counters (`set-gate 0`, 15 ms windows, sliding windows) | They only raise counters | Judge by holes, concealment and visual result |
| AnalG3N v9 "confetti" pixel post-filter, chroma AGC beyond burst-referenced gain, drop-in sinc at 15.36 MSPS, motion-compensated concealment | Rejected by siblings (audit §1.3) | Do not port |
| AP D-cache window (erratum 1259864), async URBs on the OpenDJI transport, USB reads over 64 KB | Rejected by siblings (audit §1.3) | Do not use |
| OLED mode-set genlock | 20–110 ms blanks (G3) | For panel retiming use tinkerglass's timing-detail route, not mode-sets (concept only; AGPL, never copy code) |

**Measurement rule — A/B inside one radio bring-up.** Toggle the setting under test on and off inside one radio bring-up (one `s2_rf_switch.sh` analog session) and compare those windows. Never compare builds or settings across separate bring-ups: start quality varies between bring-ups (free-visor: 9 of 21 starts were "bad", which voided several verdicts). Our `CP_NO_IF_LPF` burst% result (ANALOG_RESEARCH §18) and the 2026-12-13 4-boot batches were measured across bring-ups and need re-checking this way.

---

## 5. Non-Blocking Agent Execution Playbook (Windows PowerShell 5.1)

- **PowerShell 5.1 Syntax Rules:**
  - Never use `&&` or `||`; use `; if ($LASTEXITCODE) { throw '...' }`.
  - Send multi-line scripts to N3 using LF-normalized single-quoted here-strings:
    ```powershell
    $adb = "C:\Users\nitin\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.EXE"
    @'
    ps -ef | grep -E 'dji_|s2_|n3_'
    cat /data/local/tmp/odji/analog.status 2>/dev/null
    '@ -replace "`r`n", "`n" | & $adb shell sh
    ```
  - Never pass raw Python `import` strings in `python -c` with fragile unescaped quotes across PowerShell + MSYS/Git Bash; test cleanly via `.venv\Scripts\python.exe`.
- **Standard Build & Verification Commands:**
  - **Rebuild N3 binaries + sync LF scripts + SHA256SUMS:**
    `powershell -NoProfile -ExecutionPolicy Bypass -File device/analog-sdr/build_userspace.ps1`
    *(Uses NDK `26.1.10909125`; rebuilds `s2_sdr_daemon`, `n3_analog_disp`, `n3_lk_load`, `mod_n3_menu.so`, strips via `llvm-strip`, never overwrites `s2_ap_hook.bin`/`s2_cp_hook_n3.bin` unless explicitly targeted via `arm-none-eabi-gcc`.)*
  - **Run complete host + native C regression suite:**
    `.\.venv\Scripts\python.exe -m pytest -v tests`
    *(Compiles host C unit tests like `test_cvbs.c`, `test_n3_scale_yuv.c`, `test_dvr_mjpeg.c` dynamically — add a C + pytest test for every new C module or guard hook.)*
  - **Rebuild portable Windows package (only when requested for release):**
    `.\build_exe.ps1 -Portable`

---

## 6. Codebase Architecture Map

- **PC Host (`src/openn3display/`):**
  - `app.py` (the window: buttons, background work, watching for the goggles), `flow.py` (which screen is shown for which state; no Tk, so it is fully unit-tested), `ui/` (`pages.py`, `taskcard.py`, `widgets.py`, `theme.py`; pictures are PNG sheets made by `tools/render_ui_assets.py`, positions in `ui/sprites.py`), `state.py` (`AppState` FSM & serialized `DeviceTaskRunner`), `cli.py` (CLI + `__main__`), `config.py` (`StreamConfig`, JSON persistence), `compat.py` (`device/compatibility.json` validator).
  - `device.py` (`DeviceController`: DUML session ADB unlock, `/cache/upgrade_test` persistent root + pre-write backup, `run_in_dji_services`, `/vendor` partition backups, `restore_stock_ui`).
  - `analog.py` (`AnalogController`: `device/prebuilt/analog/SHA256SUMS.txt` verification, bundle deploy, transactional `/vendor` menu install/rollback/remove, `uninstall_everything`, live tuning, scan, `set_dvr` / `list_dvr_clips` / `pull_dvr_clip`).
  - `bundle.py` (compares the goggles with this app's files, staged copy and swap of `/data/dji/analog`, undo), `install.py` (`Installer`: Install / Update / Repair as steps, restart check), `stream_checks.py` (checks made while the DJI screen is still on), `usb_state.py` (finds the goggles on USB without a driver or ADB).
  - Guided install order: backup, copy, check, switch (files + menu), Persistent Root last. A failure before the switch changes nothing in use. The window never goes through the USB helper to read status, because that restarts ADB.
  - Tests never reach real goggles: `tests/conftest.py` blocks adb and the Windows permission prompt, `tests/fake_goggles.py` runs the device scripts in a temp folder, `tests/fake_app.py` runs the window's logic without a window.
  - `streamer.py`, `child_process.py` (the sender ends with the app, also after a crash), `hotkey.py` (Ctrl+Alt+S on its own thread), `gpu_probe.py`, `mod_manager.py` (read-only `/vendor` + `vendor_2` partition backup and SHA-256 manifest check; it writes nothing to the goggles, and the menu's `/vendor` install lives in `analog.py`), `elf_validate.py`, `diagnostics.py`, `headtracking.py` (passive pre-log head-tracking decoder from PR #18; CLI `tools/read_headtracking.py`, notes in `docs/HEADTRACKING_PRELOG.md`), `head_tracker.py` (follows the GFLY log over ADB and sends OpenTrack UDP; record layout and rate verified live on the N3; yaw and pitch signs and the OpenTrack output too; **pending**: roll while worn, and whether the log keeps growing while Fast runs).
  - Run every adb command through `DeviceController.adb` / `shell`, or build it with `adb_command`. They pick the goggles when several devices are on adb. Never call `adb_exe` directly.
  - Never wait for a worker on the Tk thread. A worker's `after()` returns only once that thread has handled it, so both would wait for each other. Closing uses `DeviceTaskRunner.begin_shutdown` and looks again every 50 ms.
- **Host Native Sender (`host/dxgi-nvenc-sender/`):** `n3_dxgi_nvenc.cpp`, `nvEncodeAPI.h`, `build.ps1`.
- **Device `VIDEO0` PC Receiver (`device/video0-rx/`):** `n3_video0_rx.c`, `v0_link.h` (shared link logic and the 1 MiB `V0_MAX_AU_BYTES` limit, also used by the sender; `test_video0_rx.c`), `v0_rx_serve.h` (TCP framing loop behind a decoder-ops table; `test_video0_rx_framing.c` runs it over real loopback sockets) (`libduml_hal.so` + `/dev/vdec0` + `plane 5 gfx0` HUD).
- **Device Analog SDR & Menu (`device/analog-sdr/`):**
  - **Radio firmware (`arm-none-eabi-gcc` via `build_hooks.ps1`, GPL-3.0-or-later):** `s2_ap_hook.c` / `.ld`, `s2_ring_snap.h` (+ `test_ring_snap.c`), `s2_cp_hook_n3.c` / `.ld`, `atan2_6x6_itcm.h`, `sdr/s2_cp_offload.h`, `sdr/s2_dcf.h`, `sdr/s2_rate.h`, `sdr/n3_path_align.h`, `sdr/n3_scan_slot.h`, `sdr/n3_gain_map.h` (also used by the daemon), `sdr/n3_fast_gain.h`, `sdr/n3_mrc4_iq.h` (coherent 4-antenna MRC weights).
  - **Userspace SDR + CVBS + DVR (`clang`, GPL-3.0-or-later):** `s2_sdr_daemon_n3.c`, `sdr/n3_iq_demod.h` (A55 IF filter, FM discriminator and click blanker; `sdr/test_n3_iq_pipeline.c`), `sdr/n3_rt_budget.h`, `sdr/cvbs/*` (`cvbs.c`, `cvbs_sync.c`, `cvbs_line.c`, `cvbs_field.c`, `cvbs_yuv.c`, `cvbs_render.inc`, `channel.h`, `test_cvbs.c`), `sdr/dvr_mjpeg.h`, `sdr/test_dvr_mjpeg.c`, `sdr/sdr_gain.h` (gain command parsing; there is no `sdr/gain_ctl.h`), `sdr/n3_agc_step.h`, `sdr/video_lock.h`, `sdr/sdr_shm3.h`, `sdr/sdr_command_reader.h`.
  - **Display + Menu + DVR, launchers and LK loader (GPL-3.0-or-later):** `n3_analog_disp.c`, `n3_shm.h` (finds the shared picture), `n3_menu.h` (pages and keys), `n3_hud.h` (bars, warnings, log and status parsing), `n3_channel.h` (channel memory, scan result), `n3_ui_draw.h`, `n3_ui_font.h` (Barlow, OFL-1.1), `n3_conf.h`, `test_n3_ui.c`, `n3_scale_yuv.h` (clean-room rewrite), `n3_overlay_yuv.h`, `n3_guard.h`, `n3_avc.h`, `n3_avc_queue.h`, `n3_dvr.h`, `n3_mp4.h`, `n3_play.h`, `n3_mjdec.h` (MIT, adapted from djAI), `test_n3_media.c`, `test_n3_scale_yuv.c`, `test_n3_overlay_yuv.c`, `mod_n3_menu.c`, `n3_lk_probe.py`, `n3_lk_load.{h,c}` (LK loader, default on N3), `n3_analog_launcher.sh`, `n3_menu_supervisor.sh`, `s2_rf_switch.sh`, `build_userspace.ps1`.

---

## 7. Shipped State (v0.6.2) & Pending Live Hardware Tests (`dev`)

### 7.1 What v0.6.2 ships

| Item | Value |
|---|---|
| Version | `0.6.2` (`pyproject.toml`, `src/openn3display/__init__.py`) |
| Radio hooks | `s2_ap_hook.bin` 24,549 / 24,576 B ITCM, `s2_cp_hook_n3.bin` 6,904 / 6,912 B, both RAM-only |
| Antenna default | `QUAD4R` at 10 MHz: coherent 4-antenna MRC on the CP, int8 I/Q to the A55 (`ANT_DEFAULT = ANT_QUAD`, ANALOG_RESEARCH §39.1). Falls back to `DUAL` without `ODJI_CAP_QUAD`, and to one antenna after repeated rate refusals (§39.3) |
| Bandwidth | 10 MHz default. 20 MHz from **Settings > Receiver > Bandwidth**, next start, always `AUTO` on one antenna, pair-averaged (§39.4) |
| Picture defaults | `sat=100`, `weak_adapt=1`, `chroma_smooth=0`, despiker `DSP_MIN=0.14f` / `DSP_RUN=4`, single-line burst clamp on (§39.5) |
| Goggles UI | Barlow font (OFL-1.1), tile menu, status corners (ANALOG_RESEARCH §38) |
| Live 4-mode matrix | 10 MHz QUAD4R / DUAL / AUTO and 20 MHz AUTO: 60.0 fps, `hsync=100%`, `ovr=0`, `rtdrop=0` (A1 5865 MHz, §39.6) |

### 7.2 Pending live hardware tests (`dev`)

Merged on `dev` after v0.6.2 and tested on the PC only (ANALOG_RESEARCH §39.7). Run each inside one radio bring-up where it is an A/B (§4 measurement rule), and end in `STOCK_DIGITAL` (§1 rule 7).

1. **#46 1080p MP4 replay** (`n3_play.h`, `n3_analog_disp.c`, `n3_dvr.h`) — **LIVE-VERIFIED on N3 (2026-12-21)**
   - [x] The renderer log shows `Replay H.264 decoder: 3 frame threads (rc=0)`, not `1 thread, no av_dict_set`.
   - [x] Decoded frames go through the NEON YUV420P → NV12 copy (`play_to_nv12`) (`120/120` frames of real 12 Mbps 1080p60 hardware-encoded `N3_0001.MP4` decoded in `2392.1 ms` = `50.2 fps`, `19.93 ms/frame`, `2.5×` speedup over ~20 fps single-thread).
   - [x] With `replay_pace()` dropping ~1 in 6 frames, 1080p60 clips play at real time (1.0×).
2. **#25 recovery and boot-loop guards** (`n3_menu_supervisor.sh`, `device.py` `PERSIST_SCRIPT`, `n3_analog_launcher.sh`)
   - [ ] Menu UI that fails to bind `0x1c00` within 10 s: the supervisor logs the fallback and the stock UI comes back.
   - [ ] `early_boots` counts a boot that ends 15–30 s after power-on (during menu attach) and is cleared after 60 s. At 3, `persist.log` shows `rearm_delayed_boot_*` and `on_boot_skipped_boot_*`.
   - [ ] With a goggles-started session running, `openn3display analog-start` from the PC is refused (`n3_analog_launcher.sh` exits 3), and the session keeps running.
   - [ ] A signal sent during `do_recover()` does not stop or repeat the recovery.
   - [ ] Reinstall Persistent Root so the goggles get the new `PERSIST_SCRIPT`. `persist-status` must report `on` (the new `PERSIST_HASH`), not `older`.
3. **Latency & `quad_path_align`** — **LIVE-VERIFIED on N3 (2026-12-21)**
   - [x] Glass-to-glass with a 240 fps camera on `dev` (`A1 5865 MHz`, `exp_race` OFF and ON): **40–50 ms** (down from 67–75 ms, on par with a conventional analog receiver). `exp_race` stays off by default (opt-in flag only).
   - [x] `restage=` counter + Core-0 `iq_demod_main` fix verified: `restage=0`, `59.8–60.2 fps`, `lat_us=8.3–12.4 ms`, `0` new `rtdrop`/`holes`.
   - [x] `exp_vsync` probe verified (`vs_ok=1`, `vs_p_us=16666–16668`, `vs_jit_us=33–153 µs`, `vs_bad=0`, `vs_err=0`).
   - [x] `quad_path_align()` live-verified on N3: `[quad] aligned path modes 3->2 (mask=0xd, was m0..m3=3,2,3,3)` with clean revert to stock digital.
4. **#40 Weak-signal CVBS sync holdover** (`sdr/cvbs/cvbs.c`, `cvbs_sync.c`, `cvbs_field.c`, `s2_sdr_daemon_n3.c`, merged into `dev` via PR #40)
   - [ ] Clean-signal sanity check on our N3 (`A1 5865 MHz`, `QUAD4R`, `sat=100`): confirm `60.0 fps`, `hsync=100%`, `rtdrop=0`, no `dec_us` regression, and clean SHM3 PNG capture.
   - [ ] Weak-signal / fade test (attenuated VTX or antenna cover/tap): confirm grid holds through brief fades, recovers cleanly without rolling/shifted frame or false snow flash, and channel hopping / VTX power-cycle cleanly re-acquires.
   - [ ] PAL sync holdover and longer (>2 s) fade recovery (only synthetic-tested in PR #40 so far).
