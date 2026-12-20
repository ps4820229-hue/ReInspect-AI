# Cross-platform release and connectivity

Release date: 20 December 2026. These distributions extend the existing application without replacing operational storage, accounts or the Jetson integration. Current mapping UI changes are documented in MAPPING_UI_REFINEMENT.md.

## Android

ReInspect-Android.apk is an actual native Android WebView application compiled with aapt2, javac and d8, aligned and release-signed. It loads the existing four role interfaces from an explicitly configured HTTPS origin. It provides server/workspace preferences, Android Keystore encrypted role/origin-scoped session persistence, bounded recovery subject to backend expiry, file/gallery/camera evidence selection, fullscreen and connection monitoring. SSL failures cancel; cleartext, mixed content, microphone, unrequested browser capture and geolocation permissions are denied. Native background push is not implemented; existing in-application notifications are preserved. No deployment address, password, trust anchor or private key is embedded.

The APK was installed and launched in an isolated Android 13/API33 x86_64 KVM emulator. Actual four-role sign-in, saved-role/server recovery, encrypted authenticated cold starts and offline/reconnected UI were checked against the existing backend using a separately installed public CA. Private screenshots were visually reviewed. A uiautomator polling process terminated during reconnection checking; the final connected authenticated workspace was verified from an actual emulator screenshot. No physical phone, device camera photograph or background push acceptance is claimed. Mobile upload workflow/API coverage is separate from physical camera-device acceptance.

APK signing material is kept privately outside source/distribution. Retain it securely for future in-place updates. It is never included in release ZIPs.

## Windows

ReInspect-Windows-Setup.exe is a real Unicode NSIS installation wizard containing a native x64 Win32 client, application icon, per-user installation, desktop/Start menu shortcuts and uninstaller. Server and workspace settings are saved for the current Windows user. WinHTTP verifies HTTPS trust/hostname and checks connection with bounded timeouts and automatic retry. The existing authenticated workspace opens in the system browser. Authentication stays in that browser; the launcher never stores passwords or starts a second backend. Quit cancels its own monitor and leaves the operational server running.

Compilation, PE architecture/system-import inspection, NSIS integrity, independent extraction and payload hash comparison passed. Native Windows/Wine execution is unavailable on this build host. Actual Windows installation, high-DPI visual behavior and shutdown still require Windows acceptance. Authenticode publisher signing is not configured; no trusted publisher identity is claimed.

## Linux and network

The complete Linux distribution retains the existing desktop launcher, icon, splash, first-run private storage and complete backend/frontend payload. An explicit owner-only existing-deployment profile preserves operational accounts and starts only configured services it owns. Optional start_existing_lan starts a separately preconfigured LAN TLS proxy; it never generates over existing credentials or certificates.

The local deployment has a separate HTTPS listener bound to exactly its verified current RFC1918 address. Original loopback backend, existing Jetson TLS, tunnel and hardware services remain unchanged. The LAN listener forwards genuine peer identity, strips forged forwarding headers, restricts Host, uses normal certificate validation and never enables physical dispatch. The private CA/address handoff is held separately from distributable packages. Authorized devices must independently verify and install that public CA. Device reachability and sign-in do not extend live-camera permissions. DHCP address changes require reviewed configuration and a matching certificate.

## Verification

- 34 existing proxy/transport tests and 12 new LAN tests passed.
- 14 desktop tests passed, including optional LAN ownership/profile handling.
- 38 actual private-LAN TLS/login/logout/account-consistency/permission/preservation checks passed with independent clients on the laptop.
- 95 targeted maintenance/resident/worker/material/scheduling tests and 11 map lifecycle tests passed in disposable storage.
- 32 map-library tests and seven overlapping follow-ups passed; the safe delete action never deletes a genuine map during testing.
- Ten map-render/controller helper tests, TypeScript/admin production build and 41 actual-browser mapping checks passed.
- The previous 685-test application baseline and 318-case responsive matrix remain recorded in FINAL_INTEGRATION_TEST_RESULTS.md. They were not repeated as if they were new platform acceptance.

Exact package digests and final extraction outcomes are recorded alongside the release artifacts. Do not add overlapping test counts together. User/workflow fixtures never enter the operational database; live operational checks are read-only except bounded authentication sessions. All 19 genuine recovered maps remain private, unassigned and unpublished. Genuine map pixels, operational databases, personal configuration, passwords, keys and caches are excluded from public source, Linux and competition distributions.

## Remaining genuine dependencies

Codex 1 owns actual Jetson mapping and autonomous navigation. The application retains prepared occupancy/pose/waypoint/patrol/delivery interfaces but does not invent missing service definitions, progress or command acknowledgments. Physical dispatch remains disabled. Real floor association, privacy-qualified camera operation/renewed grants, measured sensor/AI evidence, commissioned navigation and physical delivery confirmations remain separate operational acceptance. No external publication or competition submission is performed.
