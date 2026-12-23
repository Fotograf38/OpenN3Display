<div align="center">

<img src="docs/images/banner.svg" alt="OpenN3Display: 5.8 GHz analog FPV on DJI Goggles N3 with the built-in 4-antenna radio, plus PC streaming over USB" width="100%">

<br><br>

![Analog](https://img.shields.io/badge/analog-60%20fps-4cc38a)
![Analog latency](https://img.shields.io/badge/analog%20latency-40--50%20ms-4cc38a)
![Goggles](https://img.shields.io/badge/goggles-DJI%20N3-2a2d32)
![Firmware](https://img.shields.io/badge/firmware-01.00.0900-f0b64a)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011%20x64-6aa9ff)
![PC streaming latency](https://img.shields.io/badge/PC%20streaming-25--30%20ms-4cc38a)
[![CI](https://github.com/nitinbngowda/OpenN3Display/actions/workflows/ci.yml/badge.svg)](https://github.com/nitinbngowda/OpenN3Display/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0--or--later-8b909a)](#license)

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/nitinbn)

**[Quick start](#quick-start)** · **[Analog FPV](#analog-fpv)** · **[PC streaming](#pc-display-streaming)** · **[Safety](#compatibility-and-safety)** · **[Uninstall](#uninstall)** · **[Documentation](#documentation)** · **[Support](#support-the-project)**

<br>

**Fly analog drones, whoops and VTXs with the goggles' own radio.**

<img src="docs/images/goggles-analog.png" alt="Analog on the goggles: status corners in flight, the first page of tiles, the channel grid and the Receiver tiles" width="100%">

<sub>On the goggles: flying with the status corners, the tile menu, the channel grid and <b>Settings &gt; Receiver</b>. Drawn by the real goggles code over a painted background.</sub>

</div>

---

## Why pilots use it

| | |
|---|---|
| 📡 **4 antennas, combined** | QuadFusion (`QUAD4R`) joins all four antenna inputs into one cleaner picture. It is the default at 10 MHz. |
| ⚡ **60 fps, about 40–50 ms** | Glass-to-glass latency measured with a 240 fps camera in v0.6.3, on par with a conventional analog receiver. |
| 🎛️ **Native goggles menu & HUD** | Tile menu and corner HUD in the Barlow font, driven with the goggles' 5D joystick. No PC in flight. |
| 🔎 **All 40 channels + Find channel** | Bands A, B, E, F and R. **Find channel** searches the band and switches to your drone. |
| 🎥 **Onboard DVR** | Records 1080p MP4 at about 60 fps to the SD card (AVI as a fallback) and replays clips on the goggles. |
| 🪂 **Standalone** | Once installed, open **Settings > Analog** on the goggles and fly. No cable, no PC. |
| ↩️ **Reversible** | No `/system` or `/boot` writes. `/vendor` is backed up before the menu is added, and one click returns the goggles to stock. |

It only receives: transmitting is blocked in software. **PC Display Streaming** is the second feature: your Windows screen or simulator in the goggles over USB at **25–30 ms** ([more](#pc-display-streaming)).

> [!IMPORTANT]
> This works on **firmware `01.00.0900` only**. Don't update the goggles to `01.00.1000` or later: that closes the access the app needs.
> The project is unofficial and not connected to DJI. Use it at your own risk and read [Safety & Recovery](docs/SAFETY.md) first.

## Quick start

### Analog FPV in 3 steps

1. **Download** `OpenN3Display-Portable-Windows-x64.zip` from [Releases](https://github.com/nitinbngowda/OpenN3Display/releases) and unzip it anywhere. Python, FFmpeg and ADB are not needed, and the app updates itself with signed releases.
2. **Connect** the goggles (firmware `01.00.0900`, battery at 40 % or more) with USB-C, open `OpenN3Display.exe`, then on the **Analog** page click **Install Analog**. Restart the goggles when asked.
3. **Unplug and fly.** On the goggles, open **Settings > Analog**, press OK for the tile menu, and pick your channel or use **Find channel**.

<details>
<summary><b>What you need, and the one-time USB driver</b></summary>

<br>

- DJI Goggles N3 on firmware `01.00.0900`, with **Settings > About > OTG Wired Connection** set to **OFF**
- A Windows 10 or 11 PC (x64) and a USB-C cable
- For recording: an SD card in the goggles

If the app asks for it, click **Install driver**. In Zadig, check **Options → List All Devices** and install **WinUSB** only for **BULK Interface (Interface 4)**. Then click **Connect** in OpenN3Display.

The [setup guide](docs/SETUP.md) explains every step.

</details>

**PC screen instead?** Connect the same way, open **Stream** and click **Start streaming**. Nothing needs to be installed on the goggles for that.

## Analog FPV

<div align="center">
<img src="docs/images/app-analog.png" alt="The Analog page while receiving on channel R5" width="70%"><br>
<sub>The <b>Analog</b> page in the PC app: one click per channel while tethered (shown with sample values).</sub>
</div>

### Receiver

- **Four antennas (QuadFusion).** By default the goggles combine all four antennas into one cleaner picture. Under **Settings > Receiver > Antenna** in the goggles menu you can choose Dual, Auto, 2 or 3 instead.
- **10 or 20 MHz bandwidth**, chosen under **Settings > Receiver > Bandwidth** in the goggles menu. 10 MHz is the default. 20 MHz runs at 60 fps on one antenna (Auto) and takes effect at the next start (the tile shows "20 MHz next start" until then).
- **All 40 channels** (bands A, B, E, F and R), from the app or with the joystick in flight.
- **Find channel** (on the goggles, or **Scan channels** in the app) searches for your drone and switches to it. With one transmitter on A1, 10 of 10 searches ended on the right channel ([test](docs/ANALOG_RESEARCH.md#324-the-new-version-on-the-goggles)).

### Picture

- **Motion-adaptive deinterlacing** by default, so there is no stale field on motion.
- **Richer color and cleaner lines:** full saturation by default, plus filters that remove bright streaks and single-line color flashes. The four filters are under **Settings > Filters**: **Streak filter**, **Mono comb** and **Weak-signal adapt** are on by default, **Chroma smooth** can be turned on.
- **Picture controls** under **Settings > Picture**: brightness, contrast, sharpness, gamma, black and white, and video system. **Shape** switches between 16:9 and 4:3.

### Goggles menu and HUD

- **A simple HUD in the Barlow font**, drawn at the display's full 1920×1080 with its own icons. Bottom right: signal bars with dB and a trend arrow, the goggles' battery in percent, and the recording time. Bottom left: antenna, frequency and bandwidth; this corner hides itself after 6 s and comes back when the menu opens, the channel or antenna changes, or the signal gets weak. A weak signal turns the bars and dB amber; without a signal the corner reads **No signal** and a card asks whether the drone is on and on the right frequency. In 4:3 both corners stack in the black side bars.
- **A menu of tiles** at the top left. The first page has **Channel**, **Record**, **Find channel**, **Shape**, **Colour**, **Status**, **Clips**, **Settings** and **Analog** (to leave). **Settings** opens **Picture**, **Filters**, **Receiver** (antenna, decoder, auto level, NTSC V-sign, bandwidth) and **Recording**; a helper line under these tiles says what the selected one does. **Channel** opens a grid of all 40 channels, where a dot marks the ones that stood out in the last search.
- **Controls:** OK opens the tile menu, the joystick moves between tiles, OK on a setting steps to its next value, Back goes up one page, and holding Back for 1.2 s leaves Analog. A push of the joystick while the menu is closed opens the channel grid straight away.

### Recording (DVR)

- **Recording to the SD card** as 1080p MP4 at about 60 fps, with AVI as a fallback. **Settings > Recording** picks *MP4 clean*, *MP4 + HUD* (with the goggles' text in the clip) or *AVI*.
- **The Clips tile** replays the newest clips on the goggles in real time, and the app copies the last one to the PC.

<details>
<summary><b>Technical details of Analog</b></summary>

<br>

- **Radio:** the Sparrow2 changes are in RAM only and disappear at power-off. At 10 MHz (15.36 MSPS) the radio's CP core combines all four antennas coherently (maximum-ratio combining) and streams 8-bit I/Q to the goggles. There, a NEON thread on the A55 cores runs a 9-tap 6 MHz complex IF low-pass filter, the FM demodulator and a click blanker. DUAL, AUTO, ANT2 and ANT3 stay selectable.
- **20 MHz:** selectable under **Settings > Receiver > Bandwidth** on the goggles and no longer experimental. It always runs AUTO on one antenna: 30.72 MSPS is averaged in pairs down to 15.36 MSPS, with the pipelined chord DC fit and the same A55 NEON IF filter, at 60 fps.
- **Latency:** in v0.6.3 the I/Q demodulator moved to its own core, which brought the goggles to 59.8–60.2 fps with 8.3–12.4 ms capture-to-display time and 40–50 ms glass-to-glass (240 fps camera). Details in the [changelog](CHANGELOG.md).
- **Dashed lines:** a DC tracker in the radio hook removes most of them. It is on by default since 16 December 2026. To turn it off, create `/data/local/tmp/odji/no_dcfit` on the goggles. Not tested yet: PAL, a start after a power-on, and an O4 link afterwards ([§33.7](docs/ANALOG_RESEARCH.md#337-the-tracker-ships-and-is-on-by-default-2026-12-16)).
- **Decoder:** 3-line adaptive comb filter for color, NEON, 640×480 motion-adaptive deinterlacing (`ADAPTIVE`) by default: no 16.7 ms stale field on motion as with the old `WEAVE` default. The streak filter, a clamp for single-line color burst and timing outliers, and the black-and-white line comb are on by default, and the receiver queues its next radio request early (L2), which halves the radio-to-host lag. To turn L2 off, create `/data/local/tmp/odji/no_pipe_epoch`. Measured on the goggles at 60 FPS on a strong signal; not tested yet at flight range or with PAL ([§36](docs/ANALOG_RESEARCH.md#36-phase-1--phase-2-latency-reduction-and-picture-quality--live-goggles-ab-bench-2026-12-18)).
- **Renderer:** `n3_analog_disp` draws straight to `/dev/dji_display`. The default `HYBRID` mode needs 7.4–7.5 ms per frame in 16:9 and 9.2 ms in 4:3, of 16.7 ms available.
- **Recording:** hardware H.264 at 12 Mbit/s. It needs an SD card, keeps 256 MiB free, and a clip survives a crash with at most about 3 s lost. Replay on the goggles decodes in several threads straight to NV12, in real time.
- **Menu start:** the menu shows `Loading menu` until DJI's joystick is ready, about 24 s after the start; if it is not ready after 60 s, OK only starts and stops recording and channels are changed from the PC app.
- **While Analog runs**, `dji_gfsk_agent` and `dji.media_server` are paused and started again afterwards.

Measurements, dead ends and memory maps are in [ANALOG_RESEARCH.md](docs/ANALOG_RESEARCH.md).

</details>

## PC Display Streaming

<div align="center">
<img src="docs/images/app-stream.png" alt="The Stream page with connection, bitrate and encoder" width="70%"><br>
<sub>The <b>Stream</b> page in the PC app (shown with sample values).</sub>
</div>

Plug in USB-C, click **Start streaming** and fly your simulator in the goggles: **1080p at 60 fps, 25–30 ms** from screen to goggles. Nothing is written to `/vendor`.

- **One click, or `Ctrl+Alt+S`** from inside a fullscreen simulator.
- **Two connections.** *Fast* (USB network, RNDIS) takes 25–30 ms and needs a one-time network setup that the app does for you. *Plug and play* (ADB) needs no setup and is about 10 ms slower.
- **NVIDIA, Intel and AMD.** The app finds the hardware encoder by itself (NVENC, Quick Sync or AMF). NVIDIA is the fastest; the 25–30 ms were measured with it.
- **Older NVIDIA cards work too.** The sender picks the newest NVENC version your driver supports (API 12.2 to 13.1), so a GTX 970 or GTX 10xx on an older driver runs as well as a current RTX card, up to the RTX 50 series.
- **Higher frame rates** such as 120 fps can be set with `--fps` and `--max-fps` on the command line; 60 fps is the default.
- **Checks before it starts.** USB, ADB, firmware, Analog, encoder and network are checked while the DJI screen is still on. The first problem is shown with a button that fixes it.
- **Battery and temperature on the goggles**, not on your PC monitor.
- **The DJI screen comes back by itself** when you stop, close the app or lose the connection.
- **Head tracking (experimental).** Switch it on on the **Stream** page and your head movement goes to [OpenTrack](https://github.com/opentrack/opentrack) (input *UDP over network*, port 4242). `Ctrl+Alt+Home` centers the view. It only reads a log the goggles write anyway, which reaches the PC about 13 times a second, so it suits looking around, not fast head movements. Checked on an N3 lying on a desk, not yet while worn or during a stream ([details](docs/HEADTRACKING_PRELOG.md#live-head-tracking-in-the-app)).

<details>
<summary><b>How the latency went from 95 ms to 25 ms</b></summary>

<br>

Measured by filming a millisecond clock on the PC next to the goggles.

| Step | What changed | Latency |
|---|---|---|
| Start | FFmpeg with CPU scaling, stock `/vendor` receiver | 95–100 ms |
| Receiver settings only | Reordering off, smaller input buffers | 95–100 ms |
| GPU encoding | `d3d11-nvenc` without CPU scaling | 50–60 ms |
| Fewer receiver buffers | 4 instead of 7, real timestamps | 38–52 ms |
| `n3_video0_rx` | Own receiver, nothing written to `/vendor` | 40–55 ms |
| **`n3_dxgi_nvenc.exe` (default)** | **Own sender instead of FFmpeg** | **25–30 ms** |

*Plug and play* (`usb-adb`) adds about 10 ms. Intel Quick Sync through FFmpeg measured 120 ms or more, because it buffers frames internally.

The result varies by a few milliseconds because the PC monitor and the goggles refresh independently. DJI's own O4 link takes about 24–32 ms. All variants are in [RESEARCH.md](docs/RESEARCH.md).

</details>

## How it works

```mermaid
flowchart LR
    subgraph G["DJI Goggles N3"]
        R["5.8 GHz radio<br/>(Sparrow2, receive only)"] --> S["s2_sdr_daemon<br/>(video decoder)"] --> T["n3_analog_disp<br/>(scaling, menu, HUD)"] --> U["Display<br/>+ MP4 recording"]
        D["n3_video0_rx"] --> E["Hardware decoder<br/>(2-5 ms)"] --> F["Display plane VIDEO0<br/>+ battery overlay"]
    end
    subgraph PC["Windows PC"]
        A["Desktop<br/>(DXGI capture)"] --> B["Color conversion<br/>(D3D11, on the GPU)"] --> C["H.264 encoder<br/>(NVENC, 1.5-2.1 ms)"]
    end
    C -->|"USB, TCP port 5572"| D
```

The radio path is Analog, the PC path is streaming. Only one of them runs at a time.

## Install, update and recovery

- **Install, Update or Repair.** The app compares the goggles with its own files and offers only what is needed. Updates keep your channel, settings and recordings.
- **Undo built in.** The vendor partitions are backed up before they are changed, every file is verified, and a failed switch puts the old version back.
- **Everything in one download, and it updates itself.** The Portable and single-.exe releases include the OpenDJI helpers. **Check for updates** on the **Device** page downloads a new version, checks its signature, and restarts the app.
- **Support report** as a ZIP from the **Logs** page, without your Windows user name.

### Update

1. On the **Device** page, click **Check for updates**, then **Update app**. The download is checked before anything changes and the app restarts. Or unzip the new version yourself and open it. Your settings are kept in `%USERPROFILE%\.openn3display`.
2. Connect the goggles. If their version is older, the **Analog** page shows **Update now**. Don't uninstall first.
3. Restart the goggles when asked. The app checks that Analog came back.

PC streaming needs no update step: its receiver is copied again at each start.

### From source

```powershell
git clone https://github.com/nitinbngowda/OpenN3Display.git
cd OpenN3Display
python -m pip install -r requirements.txt
python -m pip install -e .
python -m openn3display
```

### Build the app

```powershell
# Portable folder and ZIP with everything inside
.\build_exe.ps1 -Portable

# Single .exe that uses the FFmpeg and ADB on your PC
.\build_exe.ps1
```

Both end up in `dist\`.

### Command line

The same functions are available as `openn3display <command>`:

| Task | Commands |
|---|---|
| Use Analog | `analog-start`, `analog-stop`, `analog-tune`, `analog-scan`, `analog-dvr`, `analog-synth` |
| Install Analog | `analog-status`, `analog-update`, `analog-install`, `analog-install-menu`, `analog-remove-menu`, `analog-uninstall`, `analog-uninstall-all` |
| Stream | `stream`, `probe-gpu`, `restore` |
| Goggles | `status`, `enable-adb`, `install-persist`, `uninstall-persist`, `persist-status` |
| Backups | `backup-vendor`, `verify-backups` |

Examples are in the [setup guide](docs/SETUP.md#4-headless-cli-usage).

## Compatibility and safety

| Firmware | Status |
|---|---|
| `01.00.0900` (`01.00.09.00`) | ✅ Supported |
| `01.00.1000` and later | ❌ Not supported. Don't update: it closes the access the app needs. |

- **No changes to `/system`, `/boot` or the bootloader.** The radio changes live in RAM only and are gone at power-off.
- **PC streaming writes nothing to `/vendor`.** Only the optional **Settings > Analog** menu is added to `/vendor`, after a backup of the vendor partitions, with every file verified.
- **The app refuses unknown firmware** before it installs anything.
- **Receive only.** Transmitting is blocked in software.

What is written where, the backups and the way back to stock are in [Safety & Recovery](docs/SAFETY.md).

## Uninstall

Click **Uninstall** on the **Device** page, or run `openn3display analog-uninstall-all`. Then restart the goggles. That removes the Analog menu, its files and Persistent Root. Recordings stay on the goggles.

If you only streamed your PC screen, nothing starts with the goggles. A small receiver and its log stay in `/data/local/tmp/odji` until you uninstall.

## Documentation

| For users | |
|---|---|
| [Setup guide](docs/SETUP.md) | Installing, connecting, command line, building |
| [Safety & Recovery](docs/SAFETY.md) | What is written where, backups, getting back to stock |
| [Changelog](CHANGELOG.md) | What is new and what was tested |

| For developers | |
|---|---|
| [Knowledge transfer](docs/AGENT_KT.md) | Ground rules, address map, known traps, code map |
| [Analog research](docs/ANALOG_RESEARCH.md) | Radio, decoder, recording and bench results |
| [Streaming research](docs/RESEARCH.md) | Latency measurements, display and encoder findings |
| [Hardware census](docs/HARDWARE_AND_HEADTRACKING.md) | What is inside the N3, and head tracking |
| [References](docs/REFERENCES.md) | Every project and tool this builds on |
| [Third-party notices](THIRD_PARTY_NOTICES.md) | Every file and its license |
| [Contributing](CONTRIBUTING.md) | Safety, licensing and tests |

## Support the project

If OpenN3Display is useful to you, you can buy me a coffee. Thank you!

<div align="center">

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-buymeacoffee.com%2Fnitinbn-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/nitinbn)

</div>

Bug reports help too. Please attach the report from the **Logs** page.

## Credits

OpenN3Display builds on the work of the DJI goggles research community:

- **[OpenDJI](https://github.com/open-dji/OpenDJI)** (MIT): N3 root and ADB research, the safe `/vendor` update method, the file validator and the first PC receiver.
- **AnalG3N** (GPL-3.0-or-later): the Sparrow2 receiver and the analog video decoder that ours descends from.
- **djAI** (MIT): the AVI picture decoder and the basis of the DC tracker.
- **OpenGoggles** (MIT): antenna and gain safeguards, and the NTSC color calibration.
- **analog-n3** (GPL-3.0-or-later): weak-signal lock and N3 calibration findings.
- **E420Z**: public documentation of the stream format.
- **free-visor, tinkerglass, OpenG3 and toolya**: published research. No code was copied from them.
- **[ArmasF31](https://github.com/ArmasF31/dji-goggles-n3-pc-stream)**: the idea of showing battery and temperature while streaming.

Tools: [NVIDIA Video Codec SDK](https://developer.nvidia.com/nvidia-video-codec-sdk), [Khronos OpenMAX IL](https://www.khronos.org/openmax/), [FFmpeg](https://ffmpeg.org/), [Android Platform-Tools](https://developer.android.com/tools/releases/platform-tools), [Zadig](https://github.com/pbatard/libwdi), [PyUSB](https://github.com/pyusb/pyusb), [libusb](https://libusb.info/), [PyInstaller](https://pyinstaller.org/) and the Barlow font. The full list with licenses is in [REFERENCES.md](docs/REFERENCES.md).

## License

Copyright (c) 2026 nitinbngowda. **OpenN3Display is free software under the GNU General Public License, version 3 or later** ([LICENSE](LICENSE)).

- You may use, share, change and sell it. If you pass it on, changed or not, you have to pass on the source code and these same rights too.
- Our own programs that use DJI's or NVIDIA's closed libraries come with a [linking permission](THIRD_PARTY_NOTICES.md#11-linking-permission-gpl-30-section-7) for that.
- The analog radio and decoder code descends from AnalG3N and is under the same license.
- Files from OpenDJI and djAI stay under **MIT** ([LICENSE-MIT](LICENSE-MIT)).
- It comes without any warranty.
- Earlier versions stay under the license they came with: MIT up to v0.3.4, PolyForm Strict for our own code in v0.4.0 and v0.4.1.
- Bundled tools keep their own licenses. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) lists every file.
