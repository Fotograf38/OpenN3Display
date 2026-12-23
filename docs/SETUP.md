# Setup & Installation Guide

This guide walks through everything required to stream your Windows desktop to **DJI Goggles N3 (`e3t_zv300`)** at **`25–30 ms`** glass-to-glass latency — with **zero `/vendor` writes** using our native C++ **DXGI → D3D11 NVENC** sender (`n3_dxgi_nvenc.exe`) + direct **`VIDEO0 Zero-Copy`** receiver (`n3_video0_rx`) with native on-goggles **`gfx0` hardware OSD**.

---

## 1. Option A — Self-Contained Portable Package (Recommended)

Download or build `OpenN3Display-Portable-Windows-x64.zip` and unzip it anywhere on your Windows 10/11 PC. **Everything is bundled inside** (`OpenN3Display.exe`, `bin/n3_dxgi_nvenc.exe`, `bin/ffmpeg.exe`, `bin/adb.exe` + DLLs, `bin/zadig-2.9.exe`, `device/prebuilt/n3_video0_rx`, `device/prebuilt/mod_pc_display_exp.so`, and MIT `opendji/` DUML helpers):

- **No Python install needed**
- **No FFmpeg install needed**
- **No ADB install needed**
- **No `/vendor` modification needed** (default `video0` backend runs purely from `/data/local/tmp/odji/`)

### Only Remaining Prerequisites on a Fresh Windows PC
1. **DJI Goggles N3 (`e3t_zv300`) on firmware `01.00.0900`** *(do NOT update to `01.00.1000+`, which patches the session-ADB trigger)*.
2. **USB Driver (`MI_04` WinUSB):**
   - If you already installed **Persistent Root** (part of installing Analog, or `openn3display install-persist`), **no Zadig or extra driver is needed on any new PC** — Windows loads inbox ADB + RNDIS automatically.
   - On a fresh PC with stock goggles, click **Install driver** to open **Zadig 2.9**.
     1. Check **Options → List All Devices** so the BULK interface appears in the list.
     2. Select **BULK Interface (Interface 4)** (`MI_04`, USB ID `2CA3 0020 04`). Leave `MI_00` (RNDIS) and `MI_08` (ADB) unchanged.
     3. Choose **WinUSB** on the right, then click **Install Driver** or **Replace Driver**.
3. **NVIDIA GPU (recommended for `25–30 ms` `dxgi-nvenc`, works on both Optimus laptops and desktops);** Intel QSV (`qsv-zc`) and AMD AMF (`amf-d3d11`) are detected automatically. `n3_dxgi_nvenc.exe` negotiates NVENC API `12.2` to `13.1` with your driver, so Maxwell and Pascal cards (GTX 970, GTX 10xx) on older drivers work as well as current RTX cards.

To update the app later, open the **Device** page and click **Check for updates**, then **Update app**. The download is verified before anything changes, and your settings are kept.

---

## 2. First-Time Connection Steps

1. Boot your Goggles N3 first (ensure **Settings → About → OTG Wired Connection** is **OFF**), then plug in the USB cable and launch `OpenN3Display.exe`.
2. **Connect.** The app finds the goggles on USB by itself. If this PC has no driver for them, click **Install driver** and follow the steps on screen. Then click **Connect**, which turns ADB on until the next restart. The app now reads the firmware, the battery and the installed version.
3. **Analog.** The **Analog** page lists what will happen. Click **Install**. The app backs up the goggles' vendor files, copies and checks the new files, adds **Settings > Analog**, and installs Persistent Root last. Restart the goggles when asked; the app checks that everything came back. The battery must be at 40 % or more.
   - **Use with this PC only** skips the menu and Persistent Root. Analog then starts only from the app.
   - If the goggles have an older version, the button is **Update now**. Damaged or unfinished installs show **Repair**. Neither needs an uninstall first.
4. **Stream.** Open the **Stream** page and click **Start streaming** (or press **`Ctrl+Alt+S`**, also inside a fullscreen sim). The app checks USB, ADB, firmware, Analog, the encoder and the network before it switches the DJI screen off.
   - **Fast** (25 to 30 ms) needs a fixed network address on this PC. The app sets it when you click **Set up**, and Windows asks for permission.
   - **Plug and play** needs no setup and is about 10 ms slower.
5. Click **Stop streaming** (or press **`Ctrl+Alt+S`**) to bring the DJI screen back. The **Device** page shows the state of each part, and **Logs** saves a report for troubleshooting. The report lists the goggles' logs it could not find, and shows your Windows user folder as `%USERPROFILE%`.

A phone or an emulator may stay connected: the app sends its ADB commands to the goggles only. Connect only one pair of goggles at a time.

---

## 3. Optional: Legacy OMX `/vendor` Backend (CLI Only)

Because `VIDEO0 Zero-Copy` (`n3_video0_rx`) beats the `/vendor` OMX mod on both latency (`25–30 ms`) and safety (zero `/vendor` writes), the GUI intentionally exposes only `VIDEO0`. Researchers or advanced users who still want to test `/vendor/mod_pc_display_exp.so` can use the CLI (`openn3display stream --backend omx`, `openn3display backup-vendor`, `openn3display verify-backups`) after reading [docs/SAFETY.md](SAFETY.md).

---

## 4. Headless CLI Usage

```powershell
# Enable session-only root ADB on freshly booted N3 (01.00.0900)
openn3display enable-adb

# Optional: install / check / uninstall untethered /cache/upgrade_test persistent root (zero /vendor writes)
openn3display install-persist
openn3display persist-status
openn3display uninstall-persist

# Auto-detect available hardware GPU encoders (DXGI-NVENC, NVENC, QSV, AMF)
openn3display probe-gpu

# Check goggles ADB, RNDIS, UI, battery, and /vendor MD5s
openn3display status

# Start streaming with default VIDEO0 zero-copy + auto GPU (25-30 ms over RNDIS, zero /vendor writes)
openn3display stream --bitrate 12M --fps 60

# Or driverless USB Plug-and-Play (no static IP required)
openn3display stream --transport usb-adb --bitrate 12M --fps 60

# Native sender only: cap the encode rate on 144 Hz+ desktops, and set how long to retry after a link drop
openn3display stream --fps 60 --max-fps 60 --reconnect-sec 10

# Head tracking to OpenTrack ("UDP over network", port 4242), with the stream or on its own (Enter centers the view)
openn3display stream --headtrack
openn3display headtrack --opentrack 127.0.0.1:4242 --smooth-ms 80

# Or explicitly select legacy OMX backend
openn3display stream --backend omx --bitrate 12M --fps 60

# Force restore stock UI if needed
openn3display restore

# Read-only backup of /vendor and /vendor_2 with SHA-256 manifest
# (folder: `backup_dir` in the settings, C:\n3-backup by default; --backup-dir DIR picks another)
openn3display backup-vendor

# Verify partition backup SHA-256 checksums
openn3display verify-backups

# Install / manage 5.8 GHz Analog FPV (/data/dji/analog/) & optional native Settings > Analog menu (/vendor)
openn3display analog-status        # compare the goggles with this version, changes nothing
openn3display analog-update        # install, update or repair everything (--reinstall copies it all again)
openn3display analog-install       # only the files for use with this PC
openn3display analog-install-menu
openn3display analog-start --band A --ch 1
openn3display analog-tune --band R --ch 5
openn3display analog-scan
openn3display analog-dvr start     # or: stop | toggle | list | pull [--out-dir DIR]
openn3display analog-stop

# Clean removal (removes menu, bundle, /data/dji/on_boot.sh, and persistent root cleanly)
openn3display analog-remove-menu
openn3display analog-uninstall
openn3display analog-uninstall-all
```

---

## 5. Building from Source & Packaging

```powershell
python -m pip install -r requirements.txt
python -m pip install -e .
pytest -v

# Standalone single-file exe (bundles the OpenDJI helpers; requires FFmpeg/ADB on target PC):
.\build_exe.ps1

# Fully self-contained portable folder + ZIP (bundles n3_dxgi_nvenc.exe, FFmpeg, ADB, Zadig 2.9, OpenDJI helpers, n3_video0_rx, mod_pc_display_exp.so):
.\build_exe.ps1 -Portable
# Output: dist\OpenN3Display-Portable-Windows-x64.zip
```
