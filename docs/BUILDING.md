# Rebuilding SharpCapture

## Desktop packages

Build on the target OS and architecture: PyInstaller does not cross-compile a Windows application on a Mac. GitHub Actions builds Apple Silicon macOS, Intel macOS and x64 Windows independently.

```sh
python -m venv .venv
# Mac: source .venv/bin/activate
# Windows: .venv\Scripts\activate
python -m pip install -r requirements-build.txt
python -m unittest discover -s tests -v
python tools/build.py
```

`tools/build.py` downloads Android platform-tools from Google, obtains the platform’s FFmpeg from imageio-ffmpeg, restores the supplied Android clients, copies dependency notices and records dependency hashes. It packages the Python interpreter, host code, browser interface, tools and TV clients. It then runs the packaged dependency self-test and packaged capture-worker `--help`, which catches missing dynamic imports. The Android clients are distributed as base64 text under `assets/` so source publication can use a text-only connector; `tools/restore_assets.py` restores them losslessly.

Output is `dist/SharpCapture.app` on Mac or `dist/SharpCapture/SharpCapture.exe` on Windows. Keep the Windows directory together. macOS builds are ad-hoc signed by PyInstaller, not Developer-ID signed/notarized. Proper signed public distribution remains future work.

The latest platform-tools ZIP is not version-pinned, so subsequent builds may have different dependency bytes. Each package contains a SHA-256 build manifest for audit. The Python build requirements are pinned. Full bit-for-bit reproducibility is not claimed.

## Android native clients

Use official Android NDK r29. The tested vendor capture library ABI is32-bit ARM even on a64-bit-capable TV. On Mac:

```sh
export SHARP_NDK=/path/to/android-ndk-r29
sh tools/build-native.sh
```

The script builds `assets/libsharp_loop.so` and `assets/sharp_audio`, then refreshes their base64 representations. The cross-platform equivalent is `python tools/build-native.py` with the same `SHARP_NDK` setting; this also supports the Windows NDK toolchain. No Java SDK, Gradle, APK or TV root is needed.

On Windows, run `python tools/check-windows-runtime.py` after building to exercise the packaged native titlebar close, Exit, browser Quit, forced termination and last-tab close. It starts an isolated state directory and tests the private ADB daemon over loopback; no TV is required. Stop other SharpCapture instances first. These process-lifetime checks do not replace live capture validation.

## Release downloads

Every push to main runs the three-platform build workflow. Download ZIP artifacts from a successful run. Release publication is manual and requires project-owner approval. The build workflow does not publish releases or create version tags. Build success is distinct from live hardware validation: CI cannot access the TV.

## Local state

Mac settings/logs: `~/Library/Application Support/SharpCapture/`.
Windows: `%LOCALAPPDATA%/SharpCapture/`.
Settings save only connection address and capture options. Do not commit local settings, pairing state, ADB private keys, logs containing LAN addresses, personal screenshots or gameplay recordings. The repository intentionally includes source/build instructions rather than personal investigation recordings or proprietary vendor executables.
