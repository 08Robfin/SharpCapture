# SharpCapture

**Capture a Google TV over your network on a Mac or Windows PC.** View the whole TV, including its menus and overlays, or choose HDMI 1–4. Video and game audio travel over the TV’s paired ADB connection. No capture card, root, firmware patch, APK, or cloud streaming subscription is required.

## Status

SharpCapture is a Google TV capture project. Its current experimental backend was developed specifically for one **Sharp 4K Google TV, MediaTek MT5896 / MT9676, Android 14, 32-bit ARM vendor capture libraries**. **It has not been tested on any other TV model.** Google TV does not provide a universal HDMI-capture API; other TVs may need a different backend. Pull requests, compatibility reports and backend contributions are welcome. Mac playback was tested with an Xbox on HDMI 3. Windows packages are built and smoke-tested in CI; live Windows-to-TV testing has not been performed.

Verified on the test TV:

- Whole TV at 1280×720, about **28–29 frames received per second**, including Android settings and input overlays.
- Direct HDMI 3 capture at about the same rate.
- Buffered playback resolved the observed bursty delivery in the user’s test.
- The user confirmed real game sound from digital loopback, while **eARC → Apple TV → HomePods** continued playing normally.
- Audio sync is adjustable; a 500 ms initial delay worked in the user’s test.

The interface keeps 60 fps disabled until it is verified. **60 distinct captured frames per second have not been demonstrated.** 1080p is experimental. Protected content may remain black; this project does not bypass content protection.

## Download and open

Download the ZIP for your computer from [Releases](../../releases):

| Computer | Download |
|---|---|
| Apple Silicon Mac | `SharpCapture-mac-arm64.zip` |
| Intel Mac | `SharpCapture-mac-intel.zip` |
| Windows 64-bit | `SharpCapture-windows-x64.zip` |

Extract the complete ZIP. On Mac, open `SharpCapture.app`; on Windows, open `SharpCapture.exe` inside the extracted folder. The app opens its local interface at `http://127.0.0.1:8766/`. Python, ADB and FFmpeg are bundled; you do not install them separately for a packaged download. Keep the whole Windows folder together.

Builds are unsigned and not notarized. Your OS may require its normal approval flow for downloaded software. Do not disable system security protections. Before a tagged release is available, the same ZIPs appear under the latest successful **Actions → Build desktop apps** run.

## First connection

1. Put the computer and TV on the same trusted LAN. Keep the TV on.
2. On the TV, enable Developer options by selecting its Android TV OS build number seven times, then enable **Wireless debugging**. Menu names vary with firmware.
3. In SharpCapture, open **TV connection & setup**.
4. For a new computer, choose **Pair device with pairing code** on the TV. Enter that dialog’s **pairing address/port** and six-digit code in SharpCapture and click **Pair TV**.
5. Leave the pairing dialog. Enter the separate **wireless-debugging connection address/port** in the connection field. Pairing and connection ports are different and can change after a TV restart.
6. Choose **Whole TV screen**, 720p, 30 fps and click **Start capture**.
7. Click **Enable game audio**. Adjust volume and sync delay as needed. TV speaker/HomePod playback is retained.

Each computer pairs separately. The app does not enable wireless debugging remotely, grant itself permissions, change the TV’s sound route or enable autostart. The TV may display its Android input privacy indicator during digital loopback recording.

## Source and playback controls

**Whole TV screen** follows what the TV displays, including Android menus and the active HDMI input. **HDMI 1–4** captures a port directly, excluding Android overlays. Click **Apply changes** after choosing a different source, quality or frame rate. With **Show selected HDMI on TV** checked, choosing an HDMI port also changes the TV’s displayed input. Input switching uses the tested MediaTek mapping and may need adaptation on other models.

**Enable game audio** starts a single digital loopback listener. It selects device 4, verifies it again after starting, reads 48 kHz ten-channel PCM, and uses the first two channels confirmed as stereo game sound on the test TV. This numeric mapping is firmware-specific. Microphone device 2 is not requested. Other models require independent audio validation before use.

The preview buffers seven frames and adjusts presentation pacing to the observed incoming rate. That adds latency to absorb packet/encoder bursts. This is intended for viewing and sharing; use the TV for responsive gameplay. The FPS indicator measures arrival rate, not the number configured in an encoder setting. “Interruptions” counts an empty playback queue, not every repeated frame or subtle motion irregularity.

Only one app instance and audio listener should run at a time. Stop capture before closing the application. Closing only the browser tab does not stop the desktop host; closing the host stops its capture process. A source run shows a terminal window. Windows packaged builds also retain a console window for closing the host and diagnostics.

## Run from source

Requires Python 3.9+, Android platform-tools (`adb`) and FFmpeg on PATH. Obtain platform-tools from [Google](https://developer.android.com/tools/releases/platform-tools) and FFmpeg from an official/vendor-supported distribution. No Python runtime dependencies are needed for source execution.

```sh
python tools/restore_assets.py
python app.py
```

On macOS the command may be `python3`. On Windows it may be `py`. See [build instructions](docs/BUILDING.md) for self-contained packages, and [architecture and investigation](docs/ARCHITECTURE.md) for the full capture path and how the working configuration was found.

## Compatibility and troubleshooting

- A black HDMI frame from scrcpy/MediaProjection does not necessarily mean the TV’s vendor capture path is unavailable. This project uses a different interface.
- “Unauthorized” or “offline”: check the current connection port and pair the computer again through the TV dialog.
- No picture: keep unprotected content visible and use the tested device family. Check logs under `~/Library/Application Support/SharpCapture` on Mac or `%LOCALAPPDATA%/SharpCapture` on Windows.
- No sound: the source may be silent or the model’s loopback routing may differ. An Xbox dashboard alone is not a reliable sound test. Do not substitute microphone recording for game sound.
- Whole TV follows Android screens too; sound may change or become silent when the TV leaves HDMI playback.
- HDMI input hardware IDs are not physical port numbers. On the test TV physical HDMI 3 is `HW4`; physical HDMI 2 / Apple TV is `HW3`.
- The 60 fps encoder request remains available only in the development engine. The desktop interface uses stable 30 fps.
- There is no support yet for phones/tablets as capture hosts. Mac and Windows are the supported desktop targets; other TV hardware and Linux hosting remain unverified.

## Contributing

Pull requests are welcome. Please include your TV brand/model, Android version, SoC, vendor ABI and whether video/audio were tested. Preserve the non-secure capture boundary, verify digital audio routing, and avoid hard-coding a new model’s details into every backend. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Privacy, licensing and boundaries

The interface listens on loopback only. Capture uses paired encrypted ADB. Settings contain the TV connection address and playback choices; pairing codes are passed through stdin and not saved. No account, analytics, external streaming service or telemetry is used. GitHub builds download build dependencies. A supported TV’s stock executable is copied into a temporary session directory, **never redistributed or modified**.

All capture requests use non-secure mode `-S 0`. There is no root, SELinux policy change, HDCP/DRM bypass or protected-memory capture. Custom source is MIT-licensed. Python, PyInstaller, ADB and FFmpeg retain their own licenses; packaged dependency notices and a build manifest are included in the app’s `THIRD_PARTY` folder. The FFmpeg binary comes from imageio-ffmpeg; see its source/build links there.
