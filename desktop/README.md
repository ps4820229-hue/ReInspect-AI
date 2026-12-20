# ReInspect Desktop for Linux

The desktop launcher is a small Python supervisor with a branded splash screen and control center. It opens a dedicated Chrome/Chromium/Edge app window when one of these browsers is installed; otherwise it opens the default browser. It is not an embedded native webview and does not require Electron. All four workspaces keep their existing frontend, backend and authentication contracts.

## Installation

Linux x86-64 or ARM64 with Python 3.10+, `python3-venv`, `python3-pip`, a graphical session and a modern browser are required. The Debian package declares its system dependencies. The first launch installs the locked Python dependencies into private user storage if a verified source virtual environment is unavailable. This needs access to your configured Python package index. No system Python packages are changed. Node.js is unnecessary for running the supplied prebuilt applications; rebuilding source requires the versions documented in the project installation guide.

Install the supplied `.deb` with your normal graphical package installer, or an operator may run:

```sh
sudo apt install ./reinspect-desktop_2.0.0_all.deb
```

No package installation was performed on the development laptop. Open **ReInspect** in your application menu. The installed entry can also be copied to your desktop using the file manager; Linux desktops may ask you to mark the launcher trusted. This security prompt is never bypassed.

For a source extraction that already includes the four `dist/` folders:

```sh
./desktop/install-user.sh
./desktop/reinspect
```

The user installer requires no administrator privileges, registers the custom icon, and does not copy source to another location. Keep the extraction at its installed path. `./desktop/uninstall-user.sh` removes its menu entry and icon while retaining private data.

## First launch and everyday use

The control center shows startup progress while dependencies and contracts are checked. For a new desktop workspace it asks for a property name, manager username and a private password of 12–200 characters. It uses the existing workspace initializer to create an empty property; no operational data or default passwords are shipped. Provision administrator accounts explicitly using the existing administrator provisioning utility against the same desktop storage. Residents and workers use the existing invitation workflow. Each workspace still requires its own authorised login.

The backend starts in the background on an automatically selected **loopback-only** port. Choose one of the four workspace links in the control center. Each opens a separate application window/tab. The control center monitors health every three seconds; disconnected application links are disabled. It does not claim that disconnected Jetson hardware is online. The UI splash and control center support the operating system's dark theme, responsive sizing and reduced-motion preference.

Use **Quit ReInspect** in the control center for a clean server shutdown, or:

```sh
./desktop/reinspect --stop
# Debian installation:
reinspect --stop
```

Closing an application tab/window leaves the background server running intentionally. Reopening the launcher reconnects to the single existing desktop instance. Explicit Quit stops only the backend owned by this desktop supervisor; closing the browser never terminates an operator's other ReInspect deployment. The supervisor handles SIGINT/SIGTERM; a small process guardian also shuts down its backend if the supervisor is killed. The browser may remain open showing a stopped session and can be closed normally.

For an ordinary browser window instead of browser app-mode:

```sh
REINSPECT_DESKTOP_BROWSER=browser ./desktop/reinspect
```

If no browser can launch, a private local control-center URL is written to the launcher log. It contains a session capability: do not share the URL or log. Browser sandbox protections remain enabled. A headless operator can run `python3 desktop/launch.py --serve --no-browser`; it prints the private local control URL and holds the foreground until shutdown.

## Storage, updates and separation from Jetson

| Item | Default location |
| --- | --- |
| Database and map storage | `~/.local/share/reinspect-desktop/workspace/` |
| Locked dependency environment | `~/.local/share/reinspect-desktop/venv/` |
| Consistent pre-migration SQLite backups | `~/.local/share/reinspect-desktop/backups/` |
| Dedicated browser profile | `~/.local/share/reinspect-desktop/browser-profile/` |
| Private lifecycle metadata and logs | `~/.local/state/reinspect-desktop/` |

`XDG_DATA_HOME` and `XDG_STATE_HOME` are supported. Desktop directories are mode 0700, database, backups, metadata and logs mode 0600. No existing industrial project, production database, selected map store, SSH setting, tunnel, TLS listener or Jetson publisher is modified. The active application's configured port is never reused. Existing deployment environment variables are ignored for desktop startup. Physical dispatch and live connections are forced off; the camera publisher is never started. This separate desktop installation consequently does not show an active deployment's property records unless an operator performs a documented backup/restore into the stopped desktop workspace.

During an update, quit the desktop, replace application files/install the newer package, then reopen it. User storage remains outside the installation tree. Startup checks SQLite integrity, creates a consistent private backup, and runs the existing reversible Alembic migrations before serving the same accounts and property records. Backups are retained for the operator; there is no automatic deletion policy. If any migration or validation fails, startup stops and keeps storage for review. Follow the main deployment backup/restore procedure; downgrade the database only with the matching older source and a verified backup. Never run the first-run initializer over an existing database.

## Build and verify

```sh
# Pass a complete, sanitised source extraction with built frontend folders.
python3 desktop/build-package.py --source-tree /path/to/clean/reinspect-ai --output /path/to/output
python3 -m unittest discover -s desktop/tests -v
```

`dpkg-deb` is required for packaging. The builder copies only the supplied clean release tree, refuses obvious private files/runtime folders, adds Debian metadata, and creates a genuine architecture-independent installable package. Dependency wheels are installed for the target platform at first run; bundled Python dependencies and a network-free first installation are not claimed.

## Existing operator deployment

An existing installation can use an explicit, owner-only deployment profile with `desktop/launch.py --deployment-profile /private/profile.json`. The profile names this installation, its existing SQLite runtime and loopback environment, and optionally requests startup of the already configured application TLS proxy. Profiles are never shipped. Certificate creation, SSH setup and credential provisioning are not part of desktop startup.

The operator installer accepts `desktop/install-user.sh --deployment-profile /private/profile.json` and registers that choice in the graphical application menu. Normal users then open ReInspect without terminal commands. Startup adopts a verified existing application process or starts the existing backend against its existing storage; it never runs first-time provisioning over that database. Account and private map records are preserved. An occupied unverified port is refused. Before starting a stopped workspace it creates a consistent private SQLite backup.

The control center monitors the application and configured TLS endpoint. Quit stops only processes started by that control center and still owned by it. A backend or TLS proxy already running before the launcher is adopted remains running, preserving other operators and active Jetson integration. The default public-package launcher continues to use a new, separate XDG workspace unless an operator explicitly selects a private profile.


## Optional private LAN client entry point

Android and Windows remote clients use a configured HTTPS server origin on the authorized LAN; their loopback address refers to the client itself. `scripts/manage-lan-transport.py` can prepare and run a separate listener on one explicitly supplied, currently assigned RFC1918 IPv4 address. It retains the application's loopback backend, existing integration TLS and SSH configuration. It refuses wildcard/public binds, uses a separate private CA and certificate, and forwards the actual peer address instead of treating every client as loopback.

Prepare the new transport once with an owner-only directory, for example:

```sh
.venv/bin/python scripts/manage-lan-transport.py prepare --directory /private/runtime/lan-transport --host 192.168.1.20 --backend-port 8790
.venv/bin/python scripts/manage-lan-transport.py start --directory /private/runtime/lan-transport
```

Share only the resulting public `ca.crt` through a trusted channel; verify its fingerprint and install it on authorized Android/Windows clients. Never share private keys or disable TLS verification. The private listener defaults to port 8443. Network reachability and application sign-in never grant live-camera permission.

An explicit existing-deployment profile may set `start_existing_lan:true` only after the matching runtime's `lan-transport` certificates/settings already exist. The launcher starts/checks this service without generating certificates. Quit stops only a LAN proxy started by that launcher; an adopted pre-existing proxy remains running. An IP change requires deliberate review and a matching certificate; do not disable hostname verification to work around it. No actual operator profile or CA is part of a public release.
