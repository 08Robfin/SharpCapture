# Working on SharpCapture

Read `agents/HANDOFF.md` and `agents/TESTED.md` before changing the capture engine.

Keep the public README written for people using or contributing to the project. Put investigation history and coding-agent context under `agents/`.

Do not publish a GitHub release or version tag without explicit project-owner approval. Source commits and CI build artifacts are fine. Performance and reliability are still being developed; the current draft is not approval to release.

Preserve normal permissions and non-secure capture. Do not add root, firmware modifications, SELinux changes, protected-buffer access, or DRM bypasses. Keep all host servers on loopback. Do not commit LAN addresses, ADB private keys, pairing codes, logs, proprietary TV binaries or personal recordings.

Before switching capture settings, stop and verify cleanup of the previous session. Match a session's unique executable path before killing any TV process; never broadly kill vendor capture services. Run meaningful validation and record actual measurements. A configured frame rate or a healthy queue is not proof of unique frames, perfect cadence or low latency.
