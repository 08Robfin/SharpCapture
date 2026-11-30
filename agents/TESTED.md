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
