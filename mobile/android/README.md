# ReInspect Android client

A native Android application hosts the existing ReInspect web workspaces. It connects to the same application backend; it does not run a second database or modify robot services. Administrator, manager, resident and worker workspaces retain the existing role checks, mobile layouts, forms, notifications, map controls and upload API.

## Install and connect

Android 8.0/API26 or newer and an up-to-date Android System WebView are required. Install the signed `ReInspect-Android.apk` using the Android package installer. Allow installation from the chosen file manager only when Android asks.

Open ReInspect. Enter the authorised application laptop's **HTTPS origin**, including its configured port, in Server. Do not enter `127.0.0.1` or `localhost`: these address the phone. The laptop and phone must share the authorised network. Use the independently supplied public CA certificate when the server uses a private CA; install it through Android security settings. The certificate must match the entered hostname/IP. The application never bypasses certificate errors and never accepts cleartext HTTP.

Choose the appropriate Workspace, then use the existing account login. Role selection does not grant permissions. Android, Windows and Linux clients use the same backend records and server permissions. Use the existing logout control to end the account session.

## Security and connection behaviour

- Server origin and role are saved in application-private preferences; passwords are never saved by the native shell.
- Existing bearer sessions are stored only as AES-GCM ciphertext using an Android Keystore key. They are scoped to the exact HTTPS origin and role and bounded to at most twelve hours from capture. The backend remains authoritative for expiry, logout and revocation. No token is passed to JavaScript interfaces or exported files. Session/user data are restored into the existing per-role sessionStorage only on that configured origin.
- Changing the server clears saved sessions, WebView cookies, cache and web storage. Android backup of app data is disabled.
- A foreground connection monitor checks the same HTTPS server and reconnects after network recovery. Existing WebSocket notification and telemetry reconnection remains unchanged.
- Existing inbox/unread notifications work while the application is open. Background push delivery is not implemented or claimed; the backend does not currently provide an Android push integration.
- Image attachment controls support the system file picker and a real camera capture through a temporary, restricted content URI. Existing upload validation and authorisation are unchanged. No microphone permission is requested; web camera/microphone/geolocation permissions are denied.
- Backgrounding the application emits the existing viewer cleanup event so on-demand camera and LiDAR sessions stop. Returning does not automatically start a viewer or renew viewing grants.
- No private map data, operational database, password, CA private key, signing key or deployment profile is bundled. The app loads authorised live backend data only after connection and authentication.

## Build and signing

Use JDK17, Android SDK platform35 and build-tools35.0.0. `scripts/build-android.py --toolchain PATH` compiles Java, packages resources with aapt2, produces classes.dex with d8, aligns the APK and signs it with apksigner. No Gradle, remote application wrapper or renamed ZIP is involved.

Extract toolchain directories under `.runtime-cross-platform/android/toolchain/`, then run:

```sh
python3 scripts/build-android.py
```

The default output is `../FINAL-RELEASE/ReInspect-Android.apk`. Build intermediates, the signing key and its random password remain in the hidden private `.runtime-cross-platform/android/` tree and are excluded from all release source packages. Back up that private signing material through an authorised secure process if future APKs must update this installation. Losing it prevents an in-place signed update. Do not distribute it with the APK.

The APK must pass `apksigner verify --verbose --print-certs`. Physical device/emulator installation and startup results are reported separately in the release validation report; a successful compile or signature check alone does not prove device execution.
