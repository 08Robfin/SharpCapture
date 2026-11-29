# Architecture and investigation

## Working data flow

```text
Sharp HDMI / TV composition
  -> stock CaptureCmd.bin + process-local native adapter
  -> normal vendor synchronous capture API
  -> cached non-secure DIP GPU DMA buffer (NV12)
  -> CPU copy into c2.mtk.avc.encoder
  -> H.264 over paired ADB
  -> host FFmpeg -> JPEG frames
  -> local HTTP -> buffered browser canvas

TV digital loopback device 4
  -> AAudio 48 kHz, PCM16, 10 channels
  -> first stereo pair -> paired ADB -> local HTTP -> Web Audio
```

`app.py` manages one capture worker, connection/pairing, source changes, audio lifetime and the local HTTP interface. `capture_engine.py` creates a unique TV session directory, stages the custom library, copies the TV’s own CaptureCmd into it and feeds its encoded output to host FFmpeg. `native/native_loop.cpp` runs on the TV inside that copied tool’s process. `viewer.html` performs buffered video presentation and optional audio playback. `native/audio_record.cpp` is the independent digital-loopback client.

## Why the stock tool originally failed

An ADB shell’s stdin can be an adbd socket descriptor. Passing it through the vendor capture setup produced a SELinux descriptor-use denial; the HAL received zero destination dimensions even though CaptureCmd exited successfully. Redirecting stdin from `/dev/null` resolved it. No security policy was changed.

A working stock screenshot command uses `-m 0`, non-secure `-S 0`, direct HDMI source `-E 0 -P 3 -p 2`, and explicit output dimensions. NV12 uses `-f 11`. Whole-TV composition is selected with `-p 10`, without the direct HDMI source flags. These are vendor-specific semantics, not Android APIs.

The stock continuous callback mode encountered a separate Binder callback-transfer permission denial. Rather than altering policy, the adapter reuses the normal synchronous calls. It intercepts exported capture methods and the raw-plane write, retains the normal object/buffer lifetime, then repeats capture in that process. `setCaptureInfo` must be repeated before every `captureOnce`; otherwise the second request loses its destination dimensions. C++ Binder status ownership must follow the vendor’s 32-bit ABI.

## The performance breakthrough

Initial measurements were easy to misinterpret:

| Measurement | Observed result |
|---|---:|
| Raw 1080p capture without reading pixels/network | ~30 fps |
| Initial 720p capture, H.264 and live preview | ~14–15 fps |
| Initial 1080p capture and local H.264 | ~9.4 fps |
| Synthetic cached 720p frames through encoder | ~99 fps |
| Synthetic cached 1080p frames through encoder | ~51 fps |
| Improved 720p direct/whole-TV live preview | ~28–29 fps |

Timing showed the original uncached capture buffer took about 40 ms per 720p frame to read/copy, while capture itself took about 25–33 ms. NEON alone did not fix it. A generic cached system heap was rejected. Normal vendor heaps `mtk_dip_gpu`, `mtk_disp_source` and `mtk_venc_in_1` were accepted in bounded tests. The implementation uses the visually verified `mtk_dip_gpu` path, replacing only the capture process’s allocation of `mtk_dip_capture_uncached`. It uses DMA-BUF CPU-read synchronization around reads. Copy time fell to roughly 1 ms/frame.

This is an ABI-sensitive, experimental heap substitution, not a guarantee for other firmware. It does not request secure buffers or alter kernel permissions. The old uncached path is available in the engine as `--memory uncached` for diagnosis.

## Why a 29 fps preview still stuttered

A 12-second direct MJPEG measurement delivered344frames, but had29intervals above100ms; maximum gap was178ms. An `<img>` MJPEG viewer displayed those bursts immediately. The new canvas viewer prebuffers seven decoded frames, measures incoming rate and gently adjusts presentation pace with queue depth. The user confirmed smooth playback after this change. A zero queue-underrun count does not establish perfect frame uniqueness, exact cadence or end-to-end latency.

## Audio investigation

Scrcpy playback/output capture and echo reference initially returned digital zeros. The direct digital loopback also returned zeros during earlier sources. A later installed-game menu produced nonzero data. Because Android showed an input privacy indicator, recording was stopped; a separate five-second sample was made only after the user requested it, and the user explicitly identified it as game audio.

The test TV labels device4 `LoopBack In` and device2 `Built-In Mic`. AAudio opens device4 at48kHz with ten PCM16 channels, then checks the actual device again after starting. Channels0/1 carried the confirmed game stereo; channels2–9 were zero during this sample. No microphone fallback is allowed. Existing eARC/HomePod playback remained active. The exact reason earlier digital tests returned zero is not established; do not assume that all HDMI audio formats or sources work.

A speaker-route comparison earlier in the investigation was inconclusive because it coincided with an incorrect HDMI hardware-ID assumption. It was restored to HDMI eARC. The successful audio path does not rely on that setting change.

## Input mapping and limitations

On this TV: physical HDMI1 ->HW2, HDMI2 ->HW3, HDMI3 ->HW4, HDMI4 ->HW5. The app’s optional input switch uses this tested mapping. CEC child IDs are separate. Never assume HW3 means HDMI3.

Whole-TV capture was visually verified on the Xbox and on Android settings/input overlays within a live session. Source transitions can change audio availability. No protected-content capture,60fps capture,liveWindows test or universal-TV compatibility is claimed.

Alternative apps were researched. MediaProjection-based Hyperion Android Reborn captured Android UI but black HDMI on this TV; it did not provide the working vendor path. Xbox Remote Play would not cover the user’s other HDMI inputs or all required games. The custom adapter is therefore the project’s primary capture path.
