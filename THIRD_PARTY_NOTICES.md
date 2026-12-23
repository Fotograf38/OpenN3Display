# Third-Party Notices & Binary-to-Source Correspondence

OpenN3Display is free software: Copyright (c) 2026 nitinbngowda and the authors
named below, under the GNU General Public License, version 3 or (at your option)
any later version (`LICENSE`). Files taken from OpenDJI and djAI stay under MIT.
Every first-party source file carries an `SPDX-License-Identifier` line that
matches section 1.

| Licence | Text | SPDX line |
|---|---|---|
| GPL-3.0-or-later | `LICENSE` (same text in `device/analog-sdr/sdr/LICENSE`) | `GPL-3.0-or-later` |
| MIT | `LICENSE-MIT` | `MIT` |

Versions published earlier stay under the licence they came with: up to and
including v0.3.4 that was MIT apart from the GPL files, and for v0.4.0 and v0.4.1
the project's own code was under the PolyForm Strict License 1.0.0.

Every artifact that contains our programs must carry the GPL text and the
corresponding source or a written offer for it (section 5).

## 1. Licences by path

### GPL-3.0-or-later: our own code (Copyright (c) 2026 nitinbngowda)

- `src/openn3display/` except `elf_validate.py`
- `host/dxgi-nvenc-sender/n3_dxgi_nvenc.cpp`, `build.ps1`
- `device/video0-rx/`
- `device/analog-sdr/`: `n3_analog_disp.c`, `mod_n3_menu.c`, `n3_shm.h`,
  `n3_conf.h`, `n3_menu.h`, `n3_hud.h`, `n3_channel.h`, `n3_ui_draw.h`,
  `n3_overlay_yuv.h`, `n3_scale_yuv.h` (section 3.2), `n3_guard.h`, `n3_avc.h`,
  `n3_avc_queue.h`, `n3_mp4.h`, `n3_dvr.h`, `n3_play.h`, `make_ui_font.ps1`,
  `build_userspace.ps1`, `build_hooks.ps1`, `*.sh`, `n3_lk_load.c`,
  `n3_lk_load.h`, `n3_lk_probe.py`, and the tests `test_n3_*.c`
- `tests/`, `tools/`, `build_exe.ps1`
- the documentation and pictures of this project

### GPL-3.0-or-later: the receiver and radio hooks, descended from AnalG3N

- `device/analog-sdr/s2_sdr_daemon_n3.c`
- `device/analog-sdr/s2_ap_hook.c`, `s2_ap_hook.ld`, `s2_ring_snap.h`,
  `test_ring_snap.c`, `atan2_6x6_itcm.h`
- `device/analog-sdr/s2_cp_hook_n3.c`, `s2_cp_hook_n3.ld`
- everything under `device/analog-sdr/sdr/` (`cvbs/*`, `dvr_mjpeg.h`,
  `s2_cp_offload.h`, `s2_dcf.h`, `sdr_gain.h`, `sdr_shm3.h`, `video_lock.h`,
  `sdr_command_reader.h`, `analg3n_version.h`, `n3_fast_gain.h`,
  `n3_agc_step.h`, `n3_path_align.h`, `n3_freeze.h`, `n3_log_ring.h`, `n3_rt_budget.h`, `s2_rate.h`, `n3_gain_map.h`, `n3_scan_slot.h`, and the tests)

These files descend from the AnalG3N `sdr/` tree after its relicensing to
GPL-3.0-or-later (AnalG3N commit `2365b05`, 2026-12-09), which itself grew from
the MIT OpenDJI `sdr/` code. `sdr/s2_dcf.h` started as the circle-fit DC
tracker that AnalG3N ported from djAI `73dd169` (MIT). The fit has been rewritten
here; its chord equation and 64-bit helpers remain from djAI, whose notice is
reproduced in section 4.2. The weak-signal acquisition in `sdr/cvbs/cvbs_sync.c` follows analog-n3
`3cb70da` (GPL-3.0-or-later, Tamer Vassib).

### MIT (`LICENSE-MIT`)

From other projects, so their licence stays:

- `device/pc-display/` (except `include/OMX_*.h`, see below), `device/api.h`,
  `device/scripts/`: from OpenDJI (section 4.3)
- `src/openn3display/elf_validate.py`: adapted from OpenDJI
  `mods/host/elf_validate.py`, commit `f528130` (section 4.3)
- `device/analog-sdr/n3_mjdec.h`: adapted from djAI (section 3.1; the upstream
  notice is kept in the file)

### 1.1 Linking permission (GPL-3.0 section 7)

Four of our programs use closed libraries that come with the goggles or with the
graphics driver: `n3_analog_disp`, `mod_n3_menu.so`, `n3_video0_rx` and
`n3_dxgi_nvenc.exe`. For the files listed above as our own code:

> Additional permission under GNU GPL version 3 section 7: if you modify this
> Program, or any covered work, by linking or combining it with the software that
> DJI installs on its goggles (such as `dji_glasses`, `libduml_hal.so` and
> `libew_gls.so`) or with the NVIDIA display driver (such as `nvEncodeAPI64.dll`),
> or with modified versions of these, the licensors of this Program grant you
> additional permission to convey the resulting work.

This permission does not cover the files that descend from AnalG3N or analog-n3:
it is not ours to give. Those files are therefore not compiled into these four
programs, and `tests/test_licenses.py` checks that. The receiver runs on the
goggles as a separate program.

### Third-party files in the source tree

Zadig is not committed (`host/tools/` is ignored by git); it has to be present on
the packaging machine.

| File | Licence | Notice |
|---|---|---|
| `host/dxgi-nvenc-sender/nvEncodeAPI.h` (NVENC API 13.1) | MIT-style, NVIDIA | Reproduced in section 4.1 and kept in the header |
| `device/pc-display/include/OMX_*.h` | MIT-style, The Khronos Group Inc. (2008) | Kept in each header |
| `host/tools/zadig-2.9.exe` | GPL-3.0 | Section 2 |
| `device/analog-sdr/n3_ui_font.h` (Barlow Medium and Bold 1.422 drawn as pixels, built into `n3_analog_disp`; no font file ships) | OFL-1.1, Copyright 2017 The Barlow Project Authors | `device/analog-sdr/LICENSE-Barlow.txt` and the header |
| `tests/data/gfly-g3-sample.dat` (test data, not in any package) | MIT, Copyright 2026 the dji-goggles3-headpose authors | `tests/data/README.md` |

In the portable ZIP, `licenses/` holds the FFmpeg licence, its build notes with the
source commit, the adb notice and both version outputs
(`tools/copy_tool_licenses.ps1`; the build stops when one is missing. Files kept from an
earlier package count only when they belong to the same version of the program).

## 2. Binary-to-source correspondence

| Shipped binary / artifact | Licence | Source / upstream |
|---|---|---|
| `OpenN3Display.exe` (PyInstaller one-file) | **GPL-3.0-or-later** app (with the MIT `elf_validate.py`) + PSF Python runtime + PyInstaller bootloader (GPL-2.0 with bootloader exception). **Also embeds** every file under `device/prebuilt/analog/` (including the GPL-3.0-or-later daemon and hooks), `device/prebuilt/n3_video0_rx`, `device/prebuilt/mod_pc_display_exp.so`, `n3_dxgi_nvenc.exe`, PyUSB and `libusb-package` (with `libusb-1.0.dll`) | `src/openn3display/`; `build_exe.ps1` |
| `bin/n3_dxgi_nvenc.exe` | **GPL-3.0-or-later** with the linking permission of section 1.1 (includes the NVIDIA header, section 4.1) | `host/dxgi-nvenc-sender/` |
| `device/prebuilt/n3_video0_rx` | **GPL-3.0-or-later** with the linking permission of section 1.1 | `device/video0-rx/n3_video0_rx.c` |
| `device/prebuilt/mod_pc_display_exp.so` | MIT | `device/pc-display/` (OpenDJI MIT + Khronos OMX headers) |
| `device/prebuilt/analog/n3_analog_disp` | **GPL-3.0-or-later** with the linking permission of section 1.1, with the MIT `n3_mjdec.h` (section 4.2) and the Apache-2.0 font of section 1 | `n3_analog_disp.c`, `n3_shm.h`, `n3_menu.h`, `n3_hud.h`, `n3_channel.h`, `n3_ui_draw.h`, `n3_ui_font.h`, `n3_overlay_yuv.h`, `n3_dvr.h`, `n3_avc.h`, `n3_avc_queue.h`, `n3_mp4.h`, `n3_play.h`, `n3_mjdec.h`, `n3_scale_yuv.h` |
| `device/prebuilt/analog/mod_n3_menu.so` | **GPL-3.0-or-later** with the linking permission of section 1.1 | `mod_n3_menu.c`, `n3_conf.h`, `n3_guard.h` |
| `device/prebuilt/analog/n3_lk_load` | **GPL-3.0-or-later** | `n3_lk_load.c`, `n3_lk_load.h`; `build_userspace.ps1` |
| `device/prebuilt/analog/die_probe`, `s2_usb3_ctl` | MIT | OpenDJI `sdr/` (https://github.com/open-dji/OpenDJI); no source or build script in this repository |
| `device/prebuilt/analog/s2_sdr_daemon` | **GPL-3.0-or-later** | `s2_sdr_daemon_n3.c` + `sdr/**`; `build_userspace.ps1` |
| `device/prebuilt/analog/s2_ap_hook.bin`, `s2_cp_hook_n3.bin` | **GPL-3.0-or-later** | `s2_ap_hook.c`/`.ld`, `s2_cp_hook_n3.c`/`.ld` + `sdr/` headers; `build_hooks.ps1` |
| `bin/ffmpeg.exe` (Portable ZIP only) | See section 2.1 | https://ffmpeg.org |
| `bin/adb.exe`, `AdbWinApi.dll`, `AdbWinUsbApi.dll`, `libwinpthread-1.dll` (Portable ZIP only) | See section 2.1 | https://developer.android.com/tools/releases/platform-tools |
| `bin/zadig-2.9.exe` (Portable ZIP only) | GPL-3.0 | Zadig 2.9 from libwdi `v1.5.1`: https://github.com/pbatard/libwdi/releases/tag/v1.5.1 |
| PyUSB (`usb/`), `libusb-package`, `libusb-1.0.dll` (inside `OpenN3Display.exe`) | PyUSB: BSD-3-Clause. `libusb-package`: Apache-2.0. `libusb-1.0.dll`: LGPL-2.1-or-later | https://github.com/pyusb/pyusb · https://github.com/pyocd/libusb-package · https://libusb.info |

### 2.1 Redistributed third-party binaries

All of these are copied unmodified and run as separate processes or loaded as a
shared library; none is statically linked into OpenN3Display code.

- **FFmpeg** (`ffmpeg.exe`). `build_exe.ps1 -Portable` copies whichever
  `ffmpeg.exe` `paths.find_ffmpeg()` finds on the packaging machine (portable
  `bin/`, `PATH` or WinGet). The build and version are not pinned in this
  repository; record them at packaging time (`ffmpeg -version`). FFmpeg is
  LGPL-2.1-or-later; a build configured with `--enable-gpl` is
  GPL-2.0-or-later, and with `--enable-version3` as well it is
  GPL-3.0-or-later (for example the Gyan.dev "full" builds). Ship the licence
  text that matches the configuration printed by `ffmpeg -version`, and the
  source for that exact build.
- **Android SDK Platform-Tools** (`adb.exe`, `AdbWinApi.dll`,
  `AdbWinUsbApi.dll`, and `libwinpthread-1.dll` when present beside
  `adb.exe`). Copied from whatever `paths.find_adb()` finds (portable `bin/`,
  `PATH` or the Android SDK). Version recorded at packaging time
  (`adb version`). adb is built from AOSP sources under Apache-2.0; Google's
  prebuilt Platform-Tools package carries its own `NOTICE.txt`, which should be
  shipped with these files. `libwinpthread-1.dll` is the MinGW-w64 winpthreads
  runtime; take its notice from the same package.
- **Zadig 2.9** (`host/tools/zadig-2.9.exe`, bundled only when present and its
  SHA-256 equals `4ECAA95DF3DA3621486A043AEF8B3050B8BAFE7C901402871E816229EF82039B`).
  GPL-3.0; corresponding source is the libwdi `v1.5.1` release.
- **libusb** (`libusb-1.0.dll`, supplied by the `libusb-package` wheel pinned
  as `libusb-package==1.0.30.1` in `requirements.txt`; PyUSB pinned as
  `pyusb==1.3.1`). LGPL-2.1-or-later; it is loaded as a separate DLL
  (`ctypes`), not linked into OpenN3Display code. Exact DLL version recorded at
  packaging time.

## 3. Provenance notes

### 3.1 `n3_mjdec.h` (MIT, adapted from djAI)

- Upstream: djAI `sdr/dvr_mjdec.h`, created in djAI commit `435054c`
  (2026-12-10) and unchanged at `82a186d`, the revision used here. The upstream
  file header says `License: MIT`; djAI's `LICENSE` is MIT,
  `Copyright (c) 2026 LAP87`.
- The file does not exist anywhere in AnalG3N's history (checked with
  `git log --all -- '*dvr_mjdec*'`), so it was never under AnalG3N's
  GPL-3.0-or-later licence.
- `n3_mjdec.h` is a close copy (a diff against the upstream file shows about
  24 added or removed lines out of ~400): it limits
  the decoder to this project's baseline 4:2:0 AVI frames and adds bounds
  checks. The full MIT permission notice and the stb_image / IJG IDCT
  attribution stay at the top of the file.

### 3.2 `n3_scale_yuv.h` (clean-room rewrite)

Earlier revisions of `n3_scale_yuv.h` (added in `37c4f19`) shared implementation
structure with AnalG3N's `sdr_scale_nv12.h` (GPL-3.0-or-later at `7122be1`). That
file was replaced in full by a clean-room implementation written solely from
the public caller API and fixed-point Catmull-Rom / bilinear / OSD-mask math
specification verified in `test_n3_scale_yuv.c`, without referencing AnalG3N's
code. Both `n3_scale_yuv.h`, `test_n3_scale_yuv.c`, and the compiled renderer
`device/prebuilt/analog/n3_analog_disp` are therefore our own work. They were MIT
up to v0.3.4, under PolyForm Strict in v0.4.0 and v0.4.1, and are under
GPL-3.0-or-later since.

### 3.3 Other attributions

The HYBRID YUV decoder and temporal grain filter (`sdr/cvbs/cvbs_yuv.c`) are
GPL-3.0-or-later code from AnalG3N `7122be1`. The daemon and CVBS decoder use
the AnalG3N source baseline (`a6c8616`, upstream `sdr/`) with recovered N3
adaptations and OpenN3Display changes. The decoder's porch-noise check follows
the method documented by OpenGoggles `40ad796`. The line-sync gate implements
the timing described in Tinkerglass PR #145 (concept only). No file from
AnalG3N's `sdr/tg/` directory (AGPL-3.0, added in `7122be1`) is used. The
experimental fast-gain code is disabled in the bundled executables. The N3's own
OMX, HAL and libavcodec libraries are resolved at runtime and are not bundled.

For research citations and prior-art attributions see `docs/REFERENCES.md`.

## 4. Reproduced notices

### 4.1 NVIDIA Video Codec SDK header (`host/dxgi-nvenc-sender/nvEncodeAPI.h`)

```
This copyright notice applies to this header file only:

Copyright (c) 2010-2026 NVIDIA Corporation

Permission is hereby granted, free of charge, to any person
obtaining a copy of this software and associated documentation
files (the "Software"), to deal in the Software without
restriction, including without limitation the rights to use,
copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the software, and to permit persons to whom the
software is furnished to do so, subject to the following
conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES
OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT
HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR
OTHER DEALINGS IN THE SOFTWARE.
```

The NVENC runtime (`nvEncodeAPI64.dll`) is part of the NVIDIA display driver,
is loaded at runtime and is not redistributed.

### 4.2 djAI (`n3_mjdec.h`; the DC tracker in `sdr/s2_dcf.h`)

```
MIT License

Copyright (c) 2026 LAP87

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### 4.3 OpenDJI (`device/pc-display/`, `device/api.h`, `device/scripts/`, `elf_validate.py`; `die_probe` and `s2_usb3_ctl`)

`Copyright (c) 2026 LAP87` (OpenDJI `LICENSE`) and
`Copyright (c) 2026 OpenDJI contributors` (OpenDJI `mods/LICENSE`), both MIT. The
permission notice is the same text as in section 4.2.

## 5. Distribution obligations

Any artifact that contains our programs (the repository's `device/prebuilt/`,
`OpenN3Display.exe`, the Portable ZIP, and the CI artifact
`OpenN3Display-windows-x64`) must ship with:

- `LICENSE` (the GPL-3.0 text), `LICENSE-MIT` and this file;
- the corresponding source, or a written offer for it. The source is the
  repository commit the artifact was built from.

Status: the Portable ZIP copies `LICENSE`, `LICENSE-MIT` and this file, and puts
every file of the repository it was built from into `source/`. The CI artifact
`OpenN3Display-windows-x64` contains `OpenN3Display.exe`, `LICENSE`, `LICENSE-MIT`, this file,
the GPL text, the Barlow licence and `SOURCE.txt` with the URL of the commit it
was built from. A single `OpenN3Display.exe` from `build_exe.ps1` without
`-Portable` has none of these beside it: add them before you pass it on.
