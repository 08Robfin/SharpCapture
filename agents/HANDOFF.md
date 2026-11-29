# Engineering handoff

## Project intent

A local Mac/Windows app that treats a Google TV as a network capture source. Whole-TV composition and per-HDMI capture, real game audio, simple setup and packaged dependencies. The implementation started on a Sharp MediaTek MT5896/MT9676 Android14 TV with32-bit ARM vendor libraries. Other models are untested. Contributions for additional backends are welcome.

The next performance target is stable1080p60. It has NOT been achieved. Do not claim a hardware limit without evidence. Keep the regular interface at the verified30fps setting until a new capture path is measured. The UI currently disables60fps; engine-only SHARP_FPS can request60 for experiments.

## Code map

- `app.py`: local HTTP host on8766, source/pairing API, capture worker management, unique audio staging directory, input switching, saved settings, bounded recovery.
- `capture_engine.py`: separate worker on18765, unique remote capture staging, native H.264 -> host FFmpeg -> JPEG stream/status.
- `native/native_loop.cpp`: process-local adapter loaded into an unmodified copy of the TV's CaptureCmd; cached capture allocation, repeated synchronous capture, H.264 encoding.
- `native/audio_record.cpp`: AAudio digital loopback with pre/post-start device-ID checks. First2of10channels are the tested stereo source.
- `viewer.html`: canvas JPEG queue, adaptive pacing, optional Web AudioPCM scheduling, setup and source controls.
- `tools/build.py`: platform-native PyInstaller package, Google platform-tools download, imageio-ffmpeg binary, notices and hash manifest.
- `.github/workflows/build.yml`: ARM Mac, Intel Mac and x64 Windows build matrix. The workflow only uploads development artifacts. Release publication and version tagging require explicit project-owner approval.

## Session rules and discoveries

Always select a paired ADB device explicitly; duplicate mDNS entries can exist. The active connection address is local state and must not be hard-coded in published code. Pairing and connection ports differ and can change after reboot.

Physical HDMI3 is AndroidHW4 on the tested TV. PhysicalHDMI2/AppleTV isHW3. Earlier investigation incorrectly equatedHW3withHDMI3, causing unwanted input switches. Current code uses physicalport+1 and must be generalized for other backends.

Original CaptureCmd failed because stdin was an adbd socket descriptor rejected during vendor Binder transfer. Redirect stdin from/dev/null. Continuous callback transfer also encountered SELinux denial. Do not alter policy. The adapter repeats normal synchronous calls instead.

`setCaptureInfo` must precede each `captureOnce`. The32-bit C++ Binder status return ABI uses a nontrivial status object; preserve its ownership/destructor semantics. The stock executable is copied into a session directory to obtain the required vendor linker namespace; it is neither modified nor redistributed.

Stock uncached capture memory was the main initial CPU-copy bottleneck. Replacing only the process's `/dev/dma_heap/mtk_dip_capture_uncached` allocation with normal `/dev/dma_heap/mtk_dip_gpu`, plus DMA-BUF CPU read synchronization, reduced720pcopy40ms->~1ms. Generic mtk_system was rejected. Other accepted heaps were not all visually validated. Heap substitution is experimental and firmware-specific.

## Audio constraints

Keep the established TV sound route: eARC -> AppleTV -> HomePods. No speaker-route change was needed for the successful sample. Earlier output/playback/echo tests returned zero; the exact source/format dependence remains unresolved. During an installed-game menu, loopback device4 produced actual game stereo, confirmed by listening. Android's input privacy indicator alone does not identify which physical source is being captured.

Device2isBuilt-InMic,4isLoopBackIn,3isEchoReference on this TV. Never silently substitute a microphone. Other TV models need their own verified mapping. The successful source was48kHzPCM16tenchannels, with sound in0/1and zero in2–9. Existing HomePod playback stayed active.

## Reliability fixes and remaining work

A source-switch bug terminated the host worker without stopping remote CaptureCmd, leaving competing sessions. It produced~14fps and restart failures despite ADB staying connected. Fixed by remote capture.pid, unique executable-path verification, SIGTERM handling and explicit cleanup. RepeatedTV->HDMI3->TV switches left one capture. Retest this after any lifecycle change.

The capture worker now retrieves native diagnostics separately before deleting its directory. Do not append diagnostic text to the H.264 stdout channel. The manager retries up to3times when capture ends/stalls, with backoff; Stop cancels recovery. Recovery was added after the initial manual switch fix and needs more failure-injection validation. Audio must be enabled again after a source change/recovery; automatic audio resumption is not implemented.

The UI interruption counter only counts empty queues. A zero count can coexist with duplicate frames, uneven cadence or delayed playback. Whole-TV frame rate falls while Android menus are active. Current performance is not a universal30fpsguarantee.

Remaining priorities: explain and eliminate session ends; measure frame uniqueness/cadence/latency; isolate1080pcapture/copy/encode/network costs; evaluate a legitimate asynchronous or native-buffer path; improve menu-transition pacing; validate actual Windows capture; signed/notarized distribution; broader TV backends.

## Validation

Run `python -m unittest discover -s tests -v`, native rebuild after C++changes, `python tools/build.py` on each host target. The package self-test checks assets/dependencies, and the packaged worker--help checks dynamic imports. CI smoke tests are not live-TV tests.

For hardware testing, use an installed game/menu with sound, not paid cloud-game time. Keep one capture active. Observe actual source, unique process count, frame arrivals and native stage timings. Compare visibly changing frames; raw hashes of compressed images alone do not prove motion. Test source switching and Stop, then verify no session executable remains. Keep performance logs local and summarize nonprivate results inTESTED.md.
