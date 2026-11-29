# Test record — 2026-11-29

One Sharp4KGoogleTV, MediaTekMT5896/MT9676, Android14,32-bitARMvendorABI. MacBookAirM4host. No other TV model or live Windows host has been tested.

| Test | Result / scope |
|---|---|
| Stock non-secure HDMI screenshot | Valid1080pimage after stdin redirected from/dev/null |
| Whole-TV composition | Xbox picture and Android settings/input overlays visually verified |
| Raw1080pcapture, pixels discarded | ~30fps; excludes actual pixel reads, encoding and network |
| Initial720puncachedlive capture | ~14–15fps |
| Initial1080pH.264local file | ~9.4fps |
| Synthetic cached encoder720p |99.12fps; generated frames, not capture |
| Synthetic cached encoder1080p |50.97fps; generated frames, not capture |
| CacheableDIPGPU720pcopy |~1ms/frame, versus~40msuncached |
| Improved720pHDMI/wholeTV |~28–29fpsreceived; smooth buffered playback confirmed |
| DirectMJPEGtiming12s |344frames,29gapsover100ms,maxgap178ms |
| Later1080pwholeTVlive run |Thousands of consecutive frames, typically24–29fps; still experimental |
| Source metadata |3840×2160at60Hzforcapturepoints2and10; this is input rate, not delivered capture rate |
|60fpsUItrial |Low rate/interruptions while old competing sessions were present; not a valid isolated hardware-limit test |
| Source-switch cleanup |TV->HDMI3->TV repeated; one remoteCaptureCmdremained, expected source/settings |
| WholeTVmenus |Frame rate drops during TV menu activity; unresolved |
| Digital loopback |Device4,48kHzPCM16,10channels; first stereo pair confirmed as game audio |
| Echo reference1997 |Device3initialized, returnedzeros |
| Earlier playback/output audio |Returnedzeros; no universal audio-format support claim |
| HyperionMediaProjectioncapture |AndroidUIvisible,HDMIblackonthisTV |
| Original continuousCaptureCmdcallback |Bindertransferpermissiondenied; no policy changes made |
| EGLDMA-BUFimport |EGL_EXT_image_dma_buf_importnotadvertised; native-bufferextensionspresent |
| StandaloneAppleSiliconMac |Built,dependencyself-testandworkerhelpsmoke-testpassed; live packaged capture still to validate |
| Windows/IntelMac |All three target builds passed in Actions run 46294543172. Later Windows and ARM Mac builds passed; one Intel rerun hit Google download DNS failure. Retry added. No live Windows/Intel TV test. |

Do not turn synthetic throughput, source60Hzor requested encoder60fps into a1080p60capture claim. Preserve measured evidence and revise this table as tests change the conclusions.

## Isolated 1080p60 request

With no competing capture and encoded output discarded locally,180frames:directHDMI29.749fps;wholeTV29.793fps. Capture stage25.46/26.05msperframe,copy2.34/1.91ms,inputwait0.47/0.27ms,queue1.16/1.41ms,drain1.66/2.19ms. Thus the synchronous capture path itself exceeds the16.67msbudget for60fps. This does not establish a universal hardware limit; a different capture path/pipeline is required.

## Additional validation

Explicit stock capture rates30,60and119 all delivered~29.8fps at1080p in isolated180-frame tests. Capture points9,11and5 also stayed~29.7fps. Mode0and1initialCaptureInfostructures matched apart from process-local addresses; no continuous-mode toggle was found there.

Downloaded AppleSiliconMacapp self-test passed and live packaged whole-TV1080p capture was verified. CI run46295424004passed all3targets. The Windows package has not been tested live with the TV.

Packaged-app recovery check: intentionally terminated the uniquely identified CaptureCmd process. The app created a replacement session automatically and resumed whole-TV1080pcapture with one process. The test polling script initially exited during the brief no-process gap; subsequent status/process checks confirmed successful recovery.

## Windows interface encoding regression

Windows testing reported a cp1252 UnicodeDecodeError when serving viewer.html. Fixed by reading the interface explicitly as UTF-8, and making settings and ADB text encoding explicit. Added a real HTTP regression test with a simulated cp1252 default and a packaged --http-self-test run in CI. Build/startup checks alone did not exercise the page route and missed this defect.

The owner authorized an alpha prerelease on 2026-11-29. Use v0.1.0-alpha.1; stable v0.1.0 remains unapproved. Release assets should contain the actual app ZIPs, with no GitHub Actions outer ZIP.

## Windows Stop / Start failure

Windows connected with the Mac capture host and Mac ADB server completely stopped. No Mac relay was needed. Windows Stop left two active CaptureCmd processes on the TV. Logs showed ~60ms capture time (about15fps) and later encoder error1100 (insufficient resources). Manual cleanup removed the abandoned instances.

Fix: graceful worker shutdown over loopback HTTP, session-scoped direct TV cleanup as fallback, Windows worker child-tree termination, and an owned-session recovery record. Preview timestamps are regenerated monotonically without adding/dropping frames. A stopped stream no longer displays stale FPS.

Validation: seven unit/HTTP/cleanup tests passed. The real-TV test completed three Start/Stop cycles at25.7–28.5fps and verified zero capture processes after every Stop. The host media self-test converted all12synthetic H.264 frames into12JPEGs. Windows packaged tests must pass before distributing the replacement.
