# Resident ORBIT edition redesign

The resident application continues the existing implementation. No backend modules, database records, migration files, authentication endpoints or shared AI contracts were replaced.

## Reference and attribution

The supplied ORBIT source was reviewed directly:

- `src/mobile/MobileApp.tsx`: 80px header, constrained mobile main, compact workspace connection status, five equal navigation items and 52px primary action.
- `src/mobile/mobile.css`: Plus Jakarta Sans typography, JetBrains Mono references, orange accent, light/dark surfaces, touch targets, responsive header and bottom navigation, and reduced motion support.
- `src/mobile/Profile.tsx`: horizontal resident identity, grouped property/access/preferences sections and account exit.
- `src/pages/user/MyRequestsPage.tsx`: request filters, search and contextual request details.

The resident styles adapt these supplied ORBIT layout declarations and interaction patterns. Comments in the source identify the derivation. ReInspect business logic remains its existing resident implementation. Original ORBIT source stays in the separate reference directory and is not included as an unrelated industrial application in the release archive. Applicable source ownership and notices remain as recorded in the repository's main attribution documents.

## Changes

- Replaced the teal promotional welcome block with resident name, property membership and actual unit.
- Removed the hardcoded building name, decorative illustration, marketing slogan and operational footer attribution. Team Zynk is available under About.
- Applied the ORBIT 540px mobile layout, 80px header, compact section hierarchy, neutral 16px cards, orange actions and equal bottom navigation: Home, Requests, Report, Notifications and Profile.
- Replaced the large two-column action cards with clear report and cleaning actions.
- Added request search using reference, category, location and readable status alongside existing active/completed/all filters.
- Retained request status history and now exposes available manager timeline messages alongside statuses.
- Reworked profile into ORBIT-style identity and grouped property, preferences and access sections.
- Appearance and notification changes use the existing persisted `/auth/preferences` endpoint. The initial theme is applied on every app entry, including deep links.
- Retained photo preview/removal, size limits, saved text draft and submission error retention. Saved draft locations are reconciled with current property configuration.
- Avoided recreating an empty draft immediately after a successful request submission.
- Added loading/error handling for both home request and update data.
- Kept high contrast dark text over the exact orange primary action; active navigation labels use a darker orange in light mode and a lighter orange in dark mode while the icons retain the original primary orange.

## Preserved resident workflows

| Workflow | Existing backend connection |
| --- | --- |
| Resident sign-in and session | Shared AuthProvider, `/auth/login`, `/auth/me`, `/auth/logout` |
| Own requests only | `/complaints`; server authorization retained |
| Issue and cleaning report | `POST /complaints` with unchanged schema and idempotency key |
| Property location choices | `/config` with per-user offline configuration cache |
| Optional photograph | Existing evidence upload and authorized image loader |
| Request progress and summary | Existing complaint response, timeline and resolution summary |
| Request additional review | `POST /complaints/{id}/request-review` |
| Resolved request feedback | `POST /complaints/{id}/feedback` |
| Notifications and read state | `/notifications`, `POST /notifications/{id}/read` |
| Resident preference persistence | `PUT /auth/preferences` |
| Live updates | Existing authenticated resident WebSocket subscription |
| Offline draft | Existing per-resident localStorage draft and cached property configuration |
| Installation | Existing PWA manifest, service worker registration and browser install flow |

No fleet position, camera stream, robot dispatch or actuator interface is present in the resident application.

## Validation

- `npm run typecheck`: passed after implementation.
- Full browser validation and final shared-theme review are recorded in the release's `VISUAL_QA_REPORT.md` and `FUNCTIONAL_TEST_RESULTS.md`.
- No physical AMR connections, ROS nodes, mission commands or hardware controls were used in this redesign.
