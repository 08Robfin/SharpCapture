# SharpCapture — continuation handoff

Updated 2026-11-30 (Europe/Oslo). Read this before touching the application. This supersedes earlier optimistic summaries in TESTED.md, old release notes, and the public README where they disagree with the latest reports below.

## 1. Current task and product requirements

SharpCapture is intended to let a Mac or Windows PC use a Google TV as a network capture source, without an external capture card. It should provide whole-TV capture, including Android menus/overlays, and optionally direct capture of HDMI 1–4, with real source audio.

**The main current goal is stable 1920×1080 at 60 distinct frames per second, with no visible jitter, stutter, freezing or interruptions. This has NOT been achieved.** A configured encoder rate, a 60 Hz HDMI signal, a 60 fps browser canvas, duplicated frames, or a zero queue-underrun counter does not satisfy that goal.

The immediate prerequisite is a working, repeatable Windows application. Windows was the last priority; Mac work was explicitly deferred. Do not restart a broad UI redesign, packaging rewrite, or investigation before understanding the current failures.

### Latest reports — do not mark these resolved

1. Starting the Windows app and closing its CMD/console does not fully close it. Background processes remain, including adb.exe. This also locks the installation folder and prevents deletion.
2. The newer version with a Quit control was reported to no longer stream. A subsequent explicit startup error was: `cannot start server on remote host ... cannot connect to daemon at tcp:127.0.0.1:15037 ... actively refused ... (10061)`.
3. A fresh Windows build initially worked, but after **Stop → Start** it stopped working. Capture retries then failed. This is an important reproduction, not simply a pairing problem.
4. Windows sometimes showed approximately 15 fps. Later it showed about 1 fps, but `/api/status` actually reported zero frames, stopped=true, and three exhausted recovery attempts. The displayed rate was stale, not a functioning 1 fps stream.
5. The stream looked **darker and much more saturated than the TV**. This color mismatch was newly reported and has not been investigated or fixed.
6. Opening SharpCapture on Mac appeared to do nothing. A background host already occupied the interface port during investigation; a second-instance reopening change was added, but a general Mac launch fix was not established through a fresh packaged live test.

### Required shutdown experience

The owner does **not** want a separate file/script for quitting. A `Close SharpCapture.cmd` helper was added during troubleshooting; that is not the desired final product behavior.

The requested experience is: when the browser tab and CMD/app window are closed, **everything is closed**. There must be no ongoing stream, TV capture, recording, background SharpCapture worker, orphan FFmpeg process, or app-owned ADB server left running. Closing the console must not strand a browser-connected host or its children. Closing the last app tab should not silently leave capture running indefinitely.

Handle reloads and multiple app tabs deliberately. A page reload or a briefly lost browser connection must not randomly terminate capture. A bounded last-viewer heartbeat/grace period is one possible design, but it has not been implemented. Do not claim that the current pagehide listener provides full shutdown: it only aborts audio.

The owner wants to download, extract once, open an EXE/app, and use the interface. No long terminal setup, no manual worker cleanup, and no separate quit utility as a requirement.

### GUI and onboarding preference

The owner wants a better-looking, more polished GUI and much simpler onboarding and TV connection. The reference is **Duolingo-style onboarding**: a guided sequence that asks for just one input or decision at a time, rather than presenting a dense setup form.

Each step should explain where to go on the TV, what to look for, and what to enter. For example: introduce the connection process; guide to Developer options and Wireless debugging; guide to the pairing-code dialog; ask for the pairing address; then ask for the code; explain and ask for the separate connection address; verify connection; then show the preview. This is an illustrative flow, not a fixed requirement to add unnecessary steps. Avoid asking again for values the app can reliably discover or reuse.

Keep pairing and connection ports clearly distinguished. Use plain language, short instructions, visible progress, Back/Continue controls, inline validation, and useful recovery guidance. Returning to an already paired TV should be simpler than first-time setup. Keep advanced diagnostics and technical details out of the primary flow unless needed to solve a problem.

The Duolingo comparison refers to focused, approachable step-by-step interaction, not a request to copy its branding, mascots, or gamification. This is a recorded design preference, not an implemented redesign. Reliability, correct shutdown, faithful colors, and the 1080p60 performance goal remain required.


## 2. Where the project is

Repository: https://github.com/08Robfin/SharpCapture

Published prereleases:

- `v0.1.0-alpha.1`: fixed the initial Windows UTF-8 page-loading crash.
- `v0.1.0-alpha.2`: Windows-focused lifecycle/timestamp attempt, published with a Windows ZIP. Its tag points at commit `1e3b9e022db9f4efec35a01d164627358433aff6` as observed on the release page.
- Stable `v0.1.0` is not an approved finished release. There was also an unpublished older draft with that version name; do not confuse a draft with a shipped release.

Alpha releases were explicitly authorized. Do not publish a stable release or call the app working merely because CI succeeds. Release assets should be the direct application ZIPs, not the outer ZIP automatically added by GitHub Actions. GitHub also automatically lists source-code archives; those are not the desktop downloads.

The current build workflow uploads artifacts and does not automatically publish a release. Read the current repository state before preparing any new tag.

### Local workspace from the original session

Source project:

`/Users/robinfinnestad/Documents/Codex/2026-11-29/files-pasted-by-the-user-project/outputs/SharpCapture/`

Intermediate scripts, captures, disassemblies and logs:

`/Users/robinfinnestad/Documents/Codex/2026-11-29/files-pasted-by-the-user-project/work/sharp-capture/`

An older source copy was saved under:

`/Users/robinfinnestad/Desktop/SharpCapture/project/SharpCapture/`

That Desktop copy, source ZIPs and previously downloaded binaries can be stale. Do not assume they match current source or a release tag.

The NDK used locally was under:

`/Users/robinfinnestad/Desktop/SharpCapture/tools/android-ndk-r29/`

These are original-machine paths, not application runtime dependencies. A clone on another computer should use its own workspace and build environment.

## 3. Important local-only change after alpha.2

The last diagnosis found an actual ADB startup configuration error introduced in alpha.2:

```python
# Shipped alpha.2 setting — ADB treats this as a remote server.
os.environ['ADB_SERVER_SOCKET'] = 'tcp:127.0.0.1:15037'

# Corrected in local source only during the last attempt.
os.environ['ADB_SERVER_SOCKET'] = 'tcp:15037'
```

The local socket specification `tcp:15037` was tested on the Mac with the bundled ADB: start-server succeeded, devices returned, and kill-server succeeded. This was **not a Windows packaged/live validation**.

Local `tools/build.py` was also changed to explicitly run ADB start-server and kill-server with `ADB_SERVER_SOCKET=tcp:15037` during packaging, so a subsequent Windows build would exercise this failure mode.

**No replacement build was completed or published after those two local edits in the recorded session.** If working from GitHub alone, inspect app.py and tools/build.py: the local correction may be absent. Do not send alpha.2 again and describe it as containing this correction.

There is no alpha.3 known to have been published in this handoff. Verify actual repository/release state rather than inventing a later version.

## 4. Hardware and connection facts

Development used one Sharp 4K Google TV, MediaTek MT5896 / MT9676, Android 14. Its relevant vendor capture libraries and CaptureCmd are **32-bit ARM**, despite the chipset’s broader capabilities. No other TV model has been validated. The public project is intended for Google TVs, with an explicit current Sharp/MediaTek-specific backend; pull requests and compatibility contributions are welcome.

Source: Xbox on physical HDMI 3. Apple TV is on physical HDMI 2. Sound route: **TV eARC → Apple TV → HomePods**. Preserve that route; real game audio was captured without switching to TV speakers.

Verified mapping on this TV:

| Physical port | Android passthrough hardware ID |
| --- | --- |
| HDMI 1 | HW2 |
| HDMI 2 / Apple TV | HW3 |
| HDMI 3 / Xbox | HW4 |
| HDMI 4 | HW5 |

An earlier wrong assumption that HW3 meant HDMI 3 repeatedly switched to Apple TV. Do not repeat that. CEC child IDs are separate from these hardware IDs. Current port+1 switching is device-specific, not universal discovery.

Each PC must pair independently through Wireless debugging. The **pairing port** and **connection port** differ. Connection ports can change after a TV restart. Do not reuse an old six-digit code or publish private addresses/ADB keys. Read connection data from local settings or the TV UI when on the home network.

The TV’s route was inspected: it used the home router, not the Mac as its gateway. The TV had distinct Mac and Windows pairing entries. Windows successfully connected after the Mac capture host and Mac ADB server were fully stopped. That disproved a requirement for an active Mac SharpCapture relay in that test; it did not reproduce every physical Mac-off/network scenario.

Live-TV tests require access to the TV’s LAN. Code and synthetic/packaging tests can proceed at work without that access. Do not enable public ADB access or expose the local interface to the Internet.

## 5. Architecture and code map

```text
TV HDMI / composed screen
  → TV's stock CaptureCmd.bin, copied unchanged into a unique temporary directory
  → process-local libsharp_loop.so adapter
  → normal non-secure synchronous vendor capture
  → NV12 in a cached DMA buffer
  → copy into TV c2.mtk.avc.encoder
  → H.264 over that PC's paired ADB connection
  → bundled host FFmpeg
  → JPEG stream over loopback HTTP
  → buffered browser canvas

TV digital loopback
  → AAudio, 48 kHz PCM16, 10 channels
  → verified first stereo pair
  → ADB → loopback HTTP → Web Audio
```

| File | Purpose / points to inspect |
| --- | --- |
| `app.py` | Main desktop host, interface server on 8766, pairing/start/stop/audio API, manager, recovery, ownership record, ADB lifecycle and Quit attempt. |
| `capture_engine.py` | Separate capture worker on 18765; remote staging, native adapter, FFmpeg subprocesses, frame parsing and cleanup. Dynamically executed through runpy. |
| `media_pipeline.py` | Host FFmpeg command; regenerates monotonically increasing timestamps without intentional frame duplication/drop. |
| `viewer.html` | Setup, source selection, canvas queue/pacing, audio scheduling, status display and Quit button attempt. |
| `native/native_loop.cpp` | 32-bit process-local capture adapter, cached heap selection, capture loop, encoder and timing logs. |
| `native/audio_record.cpp` | Explicit digital-loopback capture and pre/post-start input-ID checks. |
| `assets/` | Android binaries and base64 representations. These execute on the TV, not Windows/Mac. |
| `tools/build.py` | PyInstaller packaging; Google platform-tools, imageio-ffmpeg, notices, smoke tests and helper copying. |
| `tools/build-native.sh` | NDK builds and base64 refresh. |
| `tools/restore_assets.py` | Reconstructs the supplied Android binaries from base64. |
| `tools/Close SharpCapture.cmd` | Temporary Windows cleanup helper. Owner does not want this as the final shutdown UX. |
| `tests/` | Address validation, CP1252 HTTP regression, lifecycle ordering and second-launch checks. |
| `.github/workflows/build.yml` | Windows x64, Apple Silicon Mac and Intel Mac build jobs; artifacts only. |

All host services should bind to loopback. The browser URL refers to the PC running the application. It should never rely on a web server on another PC.

## 6. Capture discoveries worth preserving

### Stock tool failure and stdin

Stock CaptureCmd initially exited successfully without an image. The underlying problem was transferring an adbd socket descriptor from stdin through the vendor interface. Redirecting stdin from `/dev/null` fixed the normal screenshot path. No SELinux policy change was necessary.

Non-secure stock capture parameters used:

- `-m 0`: one-shot mode, repeated by the adapter.
- `-S 0`: non-secure only.
- Direct HDMI: `-E 0 -P <physical port> -p 2`.
- Whole TV including OSD: `-p 10`, without the direct-source flags.
- NV12: `-f 11`.
- `-O width,height`: output size.
- `-r`: documented capture-rate argument; explicit rates did not solve 60 fps in tests.

### Continuous callbacks

The stock continuous mode encountered a Binder transfer denial from shell to hal_capture_default. One recorded log had `avc: denied { transfer }` for that Binder transfer. Do not disable SELinux or attempt to disguise the caller to bypass it.

The current adapter uses the normal synchronous interface instead. It hooks exported setCaptureInfo/captureOnce and the raw-plane write. `setCaptureInfo` must be reissued before every captureOnce; omitting it caused zero destination dimensions on the second call.

Preserve the 32-bit C++ ABI and Binder status ownership semantics. The nontrivial status return object is important. Do not replace it with an assumed plain pointer signature.

Copying the unmodified TV tool into the session directory permits the process-local library loading path. The proprietary tool is obtained from that TV per session, not distributed in the app or repository.

### Cached buffer breakthrough

Original CPU read/copy time at 720p was about 40 ms per frame. NEON alone did not materially fix it. The native adapter substitutes the normal cached `mtk_dip_gpu` heap for the process’s `mtk_dip_capture_uncached` allocation and performs DMA-BUF CPU read synchronization. Copy time fell to roughly 1 ms at 720p.

The generic cached `mtk_system` heap was rejected in an earlier experiment. `mtk_disp_source` and `mtk_venc_in_1` were accepted in bounded tests, but the production choice was the visually checked DIP GPU heap. Do not swap heaps blindly or access protected memory.

EGL did not advertise EGL_EXT_image_dma_buf_import. Some native-buffer extensions existed. A safe, legitimate zero-copy/native-buffer or asynchronous path remains research, not an implemented feature.

## 7. Performance evidence and limits

| Measurement | Result and scope |
| --- | --- |
| Raw 1080p captures with pixel output discarded | Approximately 30 fps; not end-to-end streaming. |
| Initial uncached 720p live path | Approximately 14–15 fps. |
| Initial uncached 1080p local H.264 | Approximately 9.4 fps. |
| Synthetic cached 720p encoder input | 99.12 fps; generated images, not TV capture. |
| Synthetic cached 1080p encoder input | 50.97 fps; not proof of 60 fps capture. |
| Improved 720p direct HDMI / whole TV | Approximately 28–29 fps received. |
| Later 1080p whole-TV live runs | Typically 24–29 fps; thousands of frames in some runs, not established interruption-free stability. |
| Direct HDMI, isolated 1080p with 60 fps encoder request | 180 frames in 6.051 seconds, 29.749 fps. |
| Whole TV, same isolated test | 180 frames in 6.042 seconds, 29.793 fps. |
| Other capture points 9, 11 and 5 | Approximately 29.7 fps in isolated 1080p tests. |
| Explicit stock capture rates 30, 60 and 119 | Each approximately 29.8 fps. |
| Input source metadata at points 2 and 10 | 3840×2160 at 60 Hz; source rate only. |

Representative isolated 1080p per-frame costs: capture about 25–26 ms; copy about 2 ms; input wait about 0.3–0.5 ms; encoder queue about 1.1–1.5 ms; drain about 1.7–2.2 ms. A 60 fps path needs about 16.67 ms per delivered frame, with adequate overlap if stages are pipelined. The existing synchronous capture stage already exceeds that budget.

This establishes a limitation of the tested path, **not a proven universal hardware impossibility**. Simply setting SHARP_FPS to 60 did not produce 60 captures. Whole-TV throughput also fell when Android menus were used. This remains unresolved.

The original MJPEG `<img>` preview averaged 29 fps but delivered bursts: 344 frames in a 12-second test, 29 gaps over 100 ms, maximum around 178 ms. The browser canvas queues roughly seven decoded frames and adjusts presentation pacing. It improved perceived smoothness, but increases latency and cannot manufacture missing unique frames.

The interruption counter only measures an empty playback queue. It is not proof of frame uniqueness, perfect cadence, low latency or a healthy stream after an error. One stale-rate display bug was addressed in source, but verify actual behavior rather than trusting the label.

## 8. Latest Windows failure evidence

Windows runtime.log contained:

```text
SharpLoop configure encoder=0 ...
SharpLoop start encoder=1100
Output file does not contain any stream
Error opening output file pipe:1.
Error opening output files: Invalid argument
```

The NDK header identifies 1100 as AMEDIACODEC_ERROR_INSUFFICIENT_RESOURCE. Two abandoned TV CaptureCmd processes were directly observed after Windows Stop. During a slow run, timing showed capture about 60.8 ms per frame with copy about 0.75 ms — consistent with approximately 15 fps rather than a slow pixel copy on Windows.

There was also a host FFmpeg mux/output failure. Do not assume every failure was resource exhaustion. The exact Windows binary must be tested with the current conversion command.

Current `media_pipeline.py` uses:

```text
-vf setpts=N/30/TB -enc_time_base 1:30 -fps_mode passthrough
```

An attempted combination of output `-r 30` with passthrough was caught locally as contradictory and removed. Do not reintroduce it. The packaged media smoke test generates 12 H.264 frames and checks that conversion yields 12 JPEG frames. This verifies basic conversion, not prolonged live stability or 60 fps capability.

The manager previously replaced the original failure with a generic three-retry connection message. Source now tries to preserve the original error and native diagnostics. Verify the error paths, including failures before any first frame appears.

## 9. Shutdown attempts present in source — still need validation

Implemented/attempted changes include:

- Host assigns a unique remote capture session path and passes it to the worker.
- Worker `/stop` accepts a session header for app-managed sessions.
- Manager requests graceful worker stop before killing the process.
- Fallback cleanup reads that exact session’s capture.pid and verifies `/proc/<pid>/exe` matches its copied executable before killing it.
- Windows terminates the owned worker process tree with taskkill; do not globally kill arbitrary adb.exe processes from other tools.
- A `capture-session.json` record is intended to clean up a previous owned session after a crash.
- `/api/quit` stops capture and shuts down the HTTP server.
- Host attempts to stop its private ADB server on exit.
- A second launch should reopen an already running local interface rather than fail silently on port 8766.

These changes did not establish the desired final close behavior. Windows terminate() uses TerminateProcess; Unix SIGTERM handlers/finally blocks cannot be assumed to run. Closing a Windows console or forcibly killing the app needs separate handling. Consider explicit console-close handling, owned-process supervision/job objects, and a bounded TV-side lease/heartbeat if required, without adding persistent TV configuration.

Inspect these potential gaps rather than assuming they are solved:

- Browser tab close currently is not complete host/capture shutdown.
- ADB_USED tracking is set in Manager.adb, while pairing uses a separate direct subprocess path; quitting after pairing alone may miss private-server cleanup.
- Cleanup command success does not necessarily prove encoder resources are already fully released; wait for the owned process to disappear before restarting where necessary.
- Old releases have no new ownership record, so a new build cannot safely assume it owns every preexisting TV capture.
- Reopening a newer build while an older host owns port 8766 can reopen the old interface, making upgrades look ineffective. Detect/version this deliberately.
- Automatic recovery must not restart capture after Stop or while shutdown is underway.
- Shared/global ADB servers must not be killed indiscriminately. Fix ownership instead.
- An app-owned ADB executable can keep its installation folder locked even after the visible host closes.

Three real-TV Start/Stop cycles on the Mac source host left zero capture processes after every Stop and delivered approximately 25.7–28.5 fps. Windows-targeted unit and packaged tests passed in CI before alpha.2. **Those results did not prove Windows console/tab close cleanup or validate the later local ADB socket correction.**

## 10. Audio facts

The successful source was AAudio digital loopback device 4, 48 kHz, PCM16, ten channels. Channels 0 and 1 carried stereo game audio; channels 2–9 were zero in the checked sample. Listening confirmed game sound while HomePods remained active.

On this TV, device 2 was Built-In Mic, device 3 Echo Reference, and device 4 LoopBack In. The probe checks the selected device before and after starting and refuses a different device. Never silently fall back to a microphone. These numeric IDs are not universal.

Android showed its input privacy indicator during testing, prompting concern about microphone capture. The unverified initial sample was deleted; a new short sample was recorded at an explicit request and identified as game audio. Do not interpret the green icon alone as proof of which source is captured.

Earlier scrcpy playback/output and echo-reference tests returned digital zeros. Exact source/format dependence remains unresolved. An earlier speaker-route comparison was inconclusive because of the incorrect HDMI-ID mapping. The sound route was restored to eARC; successful capture did not require changing to TV speakers.

Audio scheduling uses Web Audio with adjustable delay, initially 500 ms, and gain because source volume was low. Audio generally needs enabling again after source changes or recovery. Do not claim full A/V synchronization has been measured just because one menu sounded correctly timed.

## 11. Color mismatch — new unresolved requirement

The stream is reported as darker and much more saturated than the actual TV. No objective color validation has been done.

**Owner’s sidenote:** HDR is enabled on the setup, and the owner suspects it may explain the color difference. Treat HDR/SDR transfer or tone mapping as an investigation lead, not a confirmed diagnosis.

Investigation candidates, not established diagnoses:

- Full versus limited YUV range conversion at capture, H.264 encoding or JPEG conversion.
- BT.601 versus BT.709 matrix selection for NV12/RGB conversion.
- Missing or incorrect H.264 color-standard, color-range and transfer metadata. Earlier encoder format logs showed several color fields as zero/unspecified.
- SDR versus HDR input and missing/wrong transfer or tone mapping. Verify actual input mode; do not assume it is HDR.
- Capture point before versus after TV picture processing, gamut enhancement, dynamic contrast, local tone mapping or display-specific adjustments.
- Browser/display color management and laptop/Windows display settings.

Compare the same known test pattern/content, source mode and capture point. Inspect raw NV12 and decoded H.264 before JPEG/browser presentation to locate where the mismatch appears. Record range, matrix, primaries and transfer metadata at each stage. Do not hide the defect with arbitrary brightness/saturation filters or claim a faithful match based solely on screenshots of different displays.

## 12. Packaging, tests and logs

Runtime is standard-library Python, bundled with PyInstaller for desktop downloads. ADB comes from Google platform-tools; FFmpeg is bundled from imageio-ffmpeg. Android clients are built with NDK r29 for armv7a-linux-androideabi29. Native changes require rebuilding binaries and their base64 representations.

Useful commands for a developer, not mandatory end-user setup:

```sh
python tools/restore_assets.py
python -m unittest discover -s tests -v
python app.py --http-self-test
python app.py --media-self-test
python tools/build.py
```

The last build script includes dependency self-test, real HTTP interface test, worker help/import check, synthetic H.264-to-JPEG test, and the local-only new ADB auto-start check. Build on the target OS/architecture; a Mac build is not a Windows build. GitHub Actions provides those target environments but cannot validate the TV on the home LAN.

Windows state/log directory: `%LOCALAPPDATA%\SharpCapture\`.
Mac: `~/Library/Application Support/SharpCapture/`.

- `settings.json`: connection and playback settings; no pairing code.
- `capture-session.json`: attempted ownership recovery record.
- `capture.log`: worker startup and host-side exceptions.
- `runtime.log`: FFmpeg and native diagnostics; usually more useful for stream failures.
- `http://127.0.0.1:8766/api/status`: actual manager/worker state, frames, measured arrival rate, stopped/error/recovering fields. Do not trust stale UI FPS over this status.

Use UTF-8 explicitly for interface/settings text. The first Windows release failed because viewer.html was read as CP1252; the HTTP regression simulates that default. Do not regress that fix.

## 13. Suggested continuation order

1. Establish which source/tag/binary is being tested. Apply and test the unshipped ADB local-socket correction if absent.
2. Get one Windows stream working without any Mac SharpCapture/ADB host running. Verify the specific Windows error, not a generic connection summary.
3. Fix lifecycle behavior end-to-end: repeated Stop/Start, browser reload, last tab close, console close, Quit, crashes, restart after crash, and folder deletion. Remove dependence on a separate quit file.
4. Observe host/worker/FFmpeg/app-owned ADB and remote CaptureCmd counts. There should be one active session during capture and zero app-owned stream processes after shutdown. Do not count a stopped browser view as shutdown.
5. Verify the color mismatch and fix the actual range/matrix/transfer stage responsible.
6. Pursue the 1080p60 capture path with stage timing and frame-uniqueness evidence. Keep the current ~30 fps limitation explicit until solved.
7. Measure frame pacing, long gaps, dropped/duplicated pictures and A/V timing under actual gameplay, whole-TV menus and source switches. No visible jitter/stutter is part of the goal, not just a configured number.
8. Package only after these checks. Give the owner a single-extraction Windows download with an obvious EXE; keep alpha status until live validation warrants more.

Do not burn paid Xbox cloud-game time to test silence or static frames. Use an installed game/menu with sound and motion, or synthetic tests when hardware access is unavailable.

## 14. Boundaries and communication

No root, firmware flashing, SELinux changes, secure capture, HDCP/DRM bypass, or broad process killing. All capture requests stay non-secure (`-S 0`). Do not redistribute proprietary vendor executables. Do not commit ADB private keys, pairing codes, LAN addresses, personal recordings or private diagnostic dumps.

The owner is frustrated by repeated broken builds and excessive usage. Be brief, give meaningful updates, and do the work before saying a build is fixed. Do not send a new file based only on code inspection or synthetic smoke tests. Label exactly which checks passed and which real Windows/TV behavior remains unverified. Do not call a fix complete because it worked once before Stop/Start.

The instruction for the turn that wrote this handoff was **documentation only**. No additional application fixes, builds, releases or TV operations were authorized in that turn.


## 2026-11-30 Windows alpha.3 continuation

The owner explicitly requested publishing a working Windows update on GitHub,
prioritizing reliable shutdown and deferring 60 fps. They requested one EXE with
an ordinary native Windows status window, running text and Exit. The standard
Windows titlebar close button must stop everything too; no separate stop EXE.

Implemented: corrected private ADB local socket; Windows child-process Job
ownership; graceful owned TV capture/audio cleanup; browser leases and shutdown
recovery guard; native capture SIGTERM/EPIPE handling and normal capture-handle
release; guided pairing; neutral utility interface; whole-TV full-range video
metadata; binary shell-v2 transport; stereo extraction on the TV audio client.
Windows now uses PyInstaller windowed mode and a small Win32 status window.
Titlebar close and Exit share normal shutdown; browser Quit closes that window.

Validation before the final GUI/package change: 20 alternating short 720p/1080p
Start/Stop cycles passed, reused the same freed TV capture handle and left zero
capture processes after every Stop. Previous static 15-second packaged runs
were approximately 30 fps. Isolated moving-content encoding over shell-v2
improved approximately 12.4 to 25.8 fps at the same 8 Mbps versus exec-out.
This is not a measured final-package gameplay result or a 60 fps claim.
Full-range SDR comparison improved neutral-patch error; HDR remains unverified.
The latest stereo transport change still needs live audible-content validation.

Final alpha.3 Windows package: 13 unit/HTTP tests and bundled dependency, HTTP,
worker import, media conversion and ADB smoke tests passed. Real packaged Win32
X, Exit, browser Quit, forced termination and last-tab close each removed the
window, host listener and private ADB daemon. Reload/second-tab survival passed.
The reusable packaged regression is tools/check-windows-runtime.py and runs in
Windows CI. No separate Close.cmd is packaged.

IMPORTANT HARDWARE BLOCKER: later TV tests encountered a filesystem hang before
capture started. mkdir and directory listing in /data/local/tmp block; ps showed
app-owned commands waiting in f2fs_mkdir/lookup_slow and the F2FS checkpoint task
in D state. Simple shell commands and network still respond; reported state is
Dreaming. adb reboot, svc power reboot and shell reboot did not complete;
sys.powerctl reported a pending normal reboot. The precise trigger is unknown;
the failure appeared during this session's experiments. The owner said nobody
is home to power-cycle the TV. Do not claim the final alpha.3 package has passed
a fresh live capture test. No root/SELinux/firmware changes or forced kernel
reboot were attempted. Do not keep launching more blocked filesystem commands.
A physical power cycle and renewed wireless-debug port discovery are needed.

60 fps experiments are paused. Raw video-only parallel capture approached
57 distinct source pictures/s, but the shared-ring encoding prototype did not
achieve 60 fps. No prototype or copied proprietary vendor binaries is included
in the repository or release. Main interface remains limited to 30 fps.

Final window refinement: native themed controls with Segoe UI, automatic browser opening and an Open web interface button. The titlebar X remains the standard Windows control. Later reboot attempts were followed by loss of TV network connectivity; a confirmed successful boot has not been observed. Owner-provided MAC was used for unicast and directed-broadcast Wake-on-LAN, without a service response. No MAC address is retained in this repository.


## 2026-11-30 network recovery and connection discovery

The Sharp returned to the network and Cast reported a fresh boot uptime. The
owner saw it in the router, not its physical screen. The exact action causing
recovery is unknown. The paired Home Assistant Android TV Remote entry for the
Sharp is enabled and responsive; launching the settings package did not produce
a confirmed foreground-app change. No blind menu navigation was performed.
No camera can view the TV. Wireless ADB is not advertising, its previous port is
closed, and all four open ephemeral endpoints failed ADB handshakes. A direct
mDNS query from the home LAN received the Sharp Cast reply while the equivalent
ADB-connect query timed out. No post-reboot capture or filesystem health probe
has run because ADB has not reconnected. Capture remains stopped.

Development source now sends a bounded unicast mDNS query to the entered IPv4
TV when Find TV automatically runs. It accepts only live ADB TLS connection SRV
records from that TV, never pairing or Cast records. This helps discover changed
ports across VPNs without scanning. Refused-port and handshake-timeout errors
now explain checking the current connection port instead of suggesting another
pairing. Local ADB-daemon errors retain their own diagnosis. Existing-PC pairing
and the current TV connection port remain distinct requirements.

Validation: 21 unit/HTTP regressions, HTTP self-test, JavaScript syntax and diff
checks passed. Tests cover compressed/malformed DNS, pairing/Cast exclusion,
source filtering, timeouts and the actual refused-port error. Positive discovery
with a real currently advertising ADB service is still unverified. These source
changes are a development preview, not a newly verified TV capture release;
alpha.3 remains the published Windows download.

## 2026-11-30 failed-start recovery guard

Reviewed current main and the latest successful build runs. Alpha.3 remains
the latest Windows release; the later direct mDNS discovery commit is source
and CI-artifact only. The owner reports Wireless debugging may simply have
been off and is retrying alpha.3 with it enabled. That is not yet confirmation
of a successful connection or capture. Do not interfere with that live test.

Fixed a separate host lifecycle bug: a failed explicit Start previously left
`wanted=True`, allowing the watchdog to repeat failed connection/filesystem
setup. Explicit Start now cleans up and stays stopped on startup failure,
preserving its diagnosis. A new explicit Start resets the recovery budget;
automatic recovery retains its existing bounded budget. Invalid configuration
is rejected before stopping a currently running stream.

Validation: 26 unit/HTTP tests passed on Windows, including five new startup
regressions. No app, capture or recording was launched on this PC. This change
has not passed a packaged live TV test and is not a new release.

## 2026-11-30 Windows green corruption and console windows

The owner re-enabled Wireless debugging and connected successfully with alpha.3.
Their screenshot shows about 28 fps but a heavily corrupted green preview, plus
two blank Windows terminal windows after Start. Current local runtime logs also
contain H.264 slice/decode errors. Successful frame counting is not image health.

A read-only probe over the existing authorized connection reproduced byte
corruption: remote printf emitted bytes 0 through 255; Windows `adb shell -T`
returned 257 bytes, replacing LF with CRLF, while `adb exec-out` returned all 256
unchanged. This is a confirmed transport defect, not evidence of a bad raw NV12
layout. No capture or recording was started for the probe. Both raw audio and
H.264 must use exec-out on Windows. Other platforms retain shell-v2. The shared
selection is in media_pipeline.adb_stream_args; tools/check-adb-transport.py
repeats the exact-byte live check without TV file writes or capture.

The capture worker also lacked CREATE_NO_WINDOW on its ADB/FFmpeg children.
Applied it to setup, streaming, diagnostics and cleanup calls, and handled
ConnectionAbortedError as a normal disconnected preview client.

Validation: 29 unit/HTTP tests and JavaScript syntax/diff checks passed. The fixed
production transport passed the live 256-byte probe on Windows. Full packaged
picture/audio and hidden-console validation remain outstanding; do not call
this a verified capture release.

Additional validation for code commit b70a6e3: 3,634 bytes of synthetic H.264
were emitted by TV printf and returned unchanged through the selected Windows
transport; the production FFmpeg conversion decoded all 12 test frames without
errors. Everything stayed in memory; no capture, recording or TV file writes.
Windows Actions job in run 46447978598 passed unit tests, packaged dependency/
HTTP/worker/media/ADB smoke tests, native-window shutdown regression and ZIP
upload. The downloaded ZIP passed integrity checks and its capture_engine.py
exactly matched tested source. This is a development artifact on PR #1, not a
published release. The owner still needs to verify the real picture, audio,
absence of child console windows and Stop/Start with that artifact.

## 2026-11-30 cancellation and worker identity follow-up

Owner is available in chat but away from the TV, and requested continued work.
Keep the earlier restriction against starting capture/recording on this PC.

Stop now signals startup cancellation before waiting on the manager lock.
Startup checks that signal after connection/setup operations and before/after
worker startup, so a pending Stop cannot be overwritten by a late wanted=True.
The worker serializes media-child creation and termination with CaptureChildren;
once Stop begins, no new FFmpeg/ADB media child can be added. Exited children
are reaped, with a bounded forced-exit fallback. Worker startup checks stop
between remote staging operations.

Startup and status also require the worker's unique session ID to match the
manager's current session. A stale worker on the preview port cannot report a
successful new start or supply healthy frame counters for another session.

Validation: 35 unit/HTTP tests passed on Windows. New tests exercise actual
thread interleavings during blocked connection, TV mkdir and child creation,
plus rejection of a foreign worker during startup/status. All subprocess and
TV operations in these regressions are mocked; no capture was started.
Development version is 0.1.0-dev.20261130.3. Packaged validation is next;
live picture/audio and 60 fps remain unverified.

Updated Windows Actions job in run 46449268530 passed all packaging, smoke,
HTTP, dependency, worker/media/ADB and native shutdown checks at code commit
2db5db4. Its downloaded development ZIP passed archive integrity and its worker
source matched the tested checkout exactly. This supersedes the earlier
b70a6e3 development artifact. No release/tag was published and no local app,
capture or recording was started. Live picture/audio validation remains open.

## 2026-11-30 live follow-up: source-dependent corruption

The owner confirmed dev3 still showed a badly corrupted picture, then explicitly
authorized short controlled capture diagnostics on this PC. Run one session at
a time and verify cleanup; do not change TV inputs or settings for these tests.
The owner controls the input and later provided an unprotected Xbox screen.

Stock NV12 and the normal adapter initially returned corrupt pixels before
encoding. RGB produced clean settings-menu pictures, so an RGB conversion
experiment was compiled with the official NDK and the TV's existing libyuv.
However, the owner was changing between the Apple TV and other screens during
those comparisons. On the subsequent Xbox test BOTH NV12 and RGB produced clean
pictures. The earlier inference that RGB fixed the problem was not established.
RGB code/default and its temporary native build workflow are reverted from the
final implementation. Do not add a slower RGB path as a purported protection fix.

The Apple TV/HDMI 2 corruption is source-dependent and consistent with content
protection, but actual HDCP state was not read or proven. No secure capture,
policy change or protection bypass was attempted. A healthy frame counter does
not establish a valid image. Apple TV remains unresolved; preserve this limit.

Exact Windows dev3 artifact (2db5db4) was compared against the installed EXE,
worker and native library byte-for-byte, then tested on the owner's unprotected
Xbox dashboard. Three bounded whole-TV Start/Stop cycles passed: 720p received
28.61 fps at 120 frames; 1080p received 25.69 fps at 121 frames; 720p received
28.18 fps at 122 frames. Snapshots from all three cycles were visually clean.
Each running session had one capture process; every Stop left zero. Quit closed
host, worker and private ADB ports. These short dashboard runs do not establish
gameplay cadence, long-term stability, frame uniqueness, HDR fidelity or audio.
Capture is stopped. Private screenshots/logs stayed local and are not committed.
