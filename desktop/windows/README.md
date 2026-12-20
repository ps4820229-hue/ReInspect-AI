# Windows distribution

`ReInspect-Windows-Setup.exe` is a genuine Unicode NSIS installation wizard containing a native x86-64 Windows application, application icon, desktop/Start menu shortcuts and an uninstaller. It installs for the current Windows account without administrator privileges.

The application connects to the existing Linux backend. It does not install a second database or backend, alter accounts, change SSH/TLS services, or issue physical robot commands. Select Administrator, Manager, Resident or Worker; the existing application's sign-in enforces the selected account role. The workspace opens in the system browser, retaining the existing frontend, evidence upload controls, permissions and notifications. Authentication remains in the browser and is never stored by the native launcher. Existing backend session expiry and logout continue to apply.

## Connect

1. Install the setup executable on 64-bit Windows 10 or 11.
2. Connect the Windows computer to the authorized local network.
3. Enter the administrator-provided **HTTPS** private LAN server origin and port. `127.0.0.1` refers to the Windows computer itself and is not the remote Linux server.
4. Ensure the exact address is covered by the server certificate and its issuing CA is trusted by Windows. An authorized operator must verify a supplied public CA fingerprint independently before installing it. The package embeds no deployment-specific certificates and never bypasses certificate validation.
5. Select the workspace and choose **Open workspace** when the connection status is connected. Sign in using the existing account.

Only explicitly entered loopback or RFC1918 IPv4 hosts are accepted; the launcher does not discover devices, expose a server publicly, store passwords, or authorize a subnet. The non-secret address and workspace are saved under `HKEY_CURRENT_USER\Software\ReInspect\Desktop`. Reconnection health checks run every 15 seconds with bounded network timeouts. Redirects are refused. The browser handles application reconnection and server-enforced session expiry. Closing the launcher cancels its monitoring and leaves the remote backend and browser running. Sign out in the workspace when finished.

The Windows client uses the default browser as the workspace host. It does not provide a bundled WebView engine or native background push service; notifications are the existing in-application notifications while the workspace is open. A Windows Authenticode publisher certificate is not included; Windows may show an unknown-publisher warning. Verify the supplied SHA-256 checksum before installation.

## Rebuild from Linux

Prerequisites: Python 3 with Pillow (existing application icon conversion), MinGW-w64 x86-64 GCC/windres, and NSIS 3. The build script supports a user-extracted Ubuntu toolchain via `--toolchain-root`; no privileged system installation is necessary.

```sh
python3 scripts/build-windows-release.py \
  --toolchain-root /path/to/extracted-toolchain \
  --output /path/to/ReInspect-Windows-Setup.exe
```

The build compiles the C source to a Windows GUI PE32+ binary, embeds the existing ReInspect icon and manifest, and compiles an NSIS PE32 installer. It writes a JSON report with binary format, dependencies and SHA-256 hashes. Binary inspection is distinct from Windows installation/execution testing. A real Windows 10/11 installation remains necessary before claiming runtime qualification.
