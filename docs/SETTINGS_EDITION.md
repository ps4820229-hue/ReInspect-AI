# Settings edition implementation

The ReInspect settings experience adapts the supplied ORBIT `src/pages/admin/SettingsPage.tsx` and the final settings rules in `src/styles.css` (4089–4109). The original five-section navigation, selected dark surface with orange icon, section-by-section saves, arrow/Home/End keyboard operation, and Back/Next footer remain recognizable. ReInspect fields and permissions replace industrial controls.

## Source files

- `manager-app/src/SettingsEdition.tsx`: default-exported settings screen.
- `manager-app/src/settings-edition.css`: locally scoped ORBIT settings styles and responsive adaptations.
- `shared/ui/OrbitSelect.tsx`: shared wrapper around the supplied ORBIT dropdown implementation.
- `backend/app/settings_api.py`: additive persisted settings, service diagnostics, password and session routes.

## Implemented sections

1. Connections: actual backend health request, recorded fleet and observation timestamps, explicit absent external AI heartbeat, camera unavailable state, local diagnostics, saved telemetry import and restoration.
2. Property: atomic persistent property identity/type/time zone/working hours, building/floor/unit creation, zone inventory and actual checkpoint enablement. Working hours are planning metadata; they do not claim to restrict robot dispatch.
3. Security: current identity/memberships, role descriptions, real manager/resident account creation, confirmed account deactivation, password updates, session inventory/revocation and sign-out.
4. Inspection defaults: default priority used for newly created maintenance issues, read-only mandatory verification/human review, documented existing duplicate-link behavior, working mission/cleaning navigation, actual notification preferences and virtual capability flags.
5. History and storage: persisted record counts, recorded evidence bytes, authorized CSV/PDF exports, actual audit history, explicitly unavailable managed backup and persistent retention policy.

Settings save to the existing property's JSON settings field through strict authenticated APIs. Existing database records and schema remain intact. No absolute industrial-project paths are runtime dependencies.

## Deliberate limits

- Retention values document policy; this release does not silently delete evidence or maintenance records.
- Physical transport, camera and mission dispatch remain disabled. No settings control can enable them.
- AI availability is represented by recorded observations and an explicit lack of live heartbeat; a previous event is not described as a currently connected service.
- Automatic backups and full disk-capacity monitoring are not claimed.
- Working hours are recorded operational planning information, not an automatic dispatch window.

## Verification

`npm run typecheck` and the manager production build passed. Isolated browser checks passed property save/reload, inspection default save, retention save/reload, rendering all five sections and keyboard End navigation. The browser recorded no JavaScript page errors. Actual screenshots are in `screenshots/manager/settings-*.png`, `screenshots/dark-mode/settings-1536.png`, and `screenshots/mobile/settings-390-dark.png`.

The first 390px review found a global topbar overflow (474px document width), reported to the shell owner. Settings forms and cards themselves fitted the viewport. The same visual pass led to fixes for dark inactive-tab icon contrast and inherited checkbox direction. Consolidated final browser screenshots and overflow checks should be rerun after the shared shell changes finish.

A reproducible browser check is provided as `tests/settings-browser.mjs`. Run it only against an isolated seeded QA runtime, for example:

```sh
REINSPECT_QA_RUNTIME=/tmp/reinspect-settings-qa REINSPECT_QA_URL=http://127.0.0.1:8791 node tests/settings-browser.mjs
```

It changes the isolated property's name/retention policy and produces screenshots and `verification/settings-browser-results.json`; it must not target production or personal property records.
