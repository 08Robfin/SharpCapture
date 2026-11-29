# Contributing

Pull requests are welcome! SharpCapture aims to make Google TV capture accessible, starting with the Sharp/MediaTek implementation documented here. No other TV model has been tested by this project yet.

For compatibility reports include brand/model, Android version, SoC,32/64-bit vendor ABI, available non-secure capture interface, measured frame delivery, and whether audio was independently verified. Do not upload firmware/vendor executables, private ADB keys, pairing codes or personal network logs.

For code changes: explain the behavior, run the address-validation tests and package smoke tests, and document which hardware you actually tested. Keep platform-specific TV capture/audio/input mappings separate where possible. Preserve normal permissions and non-secure capture; do not introduce root, policy weakening or protected-content bypasses.

Useful contributions include additional TV backends, automatic capability detection, input inventory rather than fixed mappings, validated digital audio selection, lower latency,60fps capture evidence, Windows live testing, signed installers, and accessibility improvements.
