# Cross-platform release documentation

`build_release_pdfs.py` generates the two final PDF guides from sanitized,
reviewed application facts. It never reads operational databases, private maps,
credentials, deployment profiles or certificate files. ReportLab and the system
DejaVu fonts are build dependencies; they are not runtime client requirements.

```sh
python3 docs/cross-platform/build_release_pdfs.py --status-json /private/non-secret-status.json
```

The optional JSON has `android`, `windows` and `network` strings containing
verified, non-secret acceptance results. Without it, platform acceptance remains
explicitly unverified. Use a verified result rather than changing that wording
to imply a successful device or Windows execution test.

The output defaults to `FINAL-RELEASE` beside the project. Render every final page
with a compatible Poppler installation and inspect the images before release.
On the current build host, `/usr/bin/pdftoppm` works; the bundled Poppler binary
requires a newer GLIBC. Build intermediates belong in the private
`.runtime-cross-platform/docs` directory, outside public source selection.

The guides intentionally distinguish in-application notifications from native
push, a Windows remote client from a bundled backend, private HTTPS from
loopback-only Jetson transport, and application tests from hardware acceptance.
