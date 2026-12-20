# Third-party notices

## User-supplied ORBIT reference source

The user supplied `ORBIT_Complete_Product_Handoff_2026-12-19.zip` and its nested `ORBIT_Fleet_Management_Source_2026-12-19.zip` as the design and interaction reference, and explicitly requested reuse and adaptation of compatible components.

The following ReInspect files contain adapted ORBIT source or styling:

| ReInspect file | Supplied ORBIT source |
| --- | --- |
| `shared/ui/OrbitSelectCore.tsx` | `src/components/OrbitSelect.tsx` |
| `shared/ui/OrbitSelect.tsx` | ReInspect compatibility wrapper around the adapted ORBIT select |
| `shared/ui/OrbitTooltip.tsx` | `src/components/OrbitTooltip.tsx` |
| `manager-app/src/OrbitLayout.tsx` | `src/components/layout/Sidebar.tsx` expanded/collapsed navigation behavior |
| `shared/ui/base.css` | `src/styles.css` design tokens and compatible select/tooltip and shared component styles |
| `manager-app/src/style.css` | ORBIT operational layout, sidebar/topbar, cards, forms and tables styling adapted to ReInspect |
| `resident-app/src/main.tsx` and `resident-app/src/style.css` | `src/mobile/MobileApp.tsx`, `src/mobile/Profile.tsx`, `src/mobile/mobile.css` and `src/pages/user/MyRequestsPage.tsx` layout and interaction patterns |

Additional ReInspect pages adapt the supplied product's visual hierarchy and interaction conventions while retaining ReInspect's existing backend workflows. The supplied industrial application remains a separate reference and is not redistributed as an unrelated application inside the ReInspect source package.

No project-wide ORBIT license was identified in the supplied reference root. This notice records provenance and user-directed adaptation; it does not assign an open-source license or ownership to ORBIT material, or create permissions beyond those held by the user. Original authors retain their rights. Preserve this attribution and any applicable original notices when sharing the adapted application.

## Bundled fonts

Font files are bundled locally under `shared/ui/fonts/`; production builds include copies under each application's own assets path. The applications do not fetch fonts from an external CDN. The Latin normal subsets at weights 400, 500, 600 and 700 are copied without modifying their font contents from these pinned dependencies:

| Font | Source package | Package version | License copied with the font |
| --- | --- | --- | --- |
| Plus Jakarta Sans | `@fontsource/plus-jakarta-sans` | 5.2.6 | `shared/ui/fonts/plus-jakarta-sans-OFL-1.1.txt` |
| JetBrains Mono | `@fontsource/jetbrains-mono` | 5.2.6 | `shared/ui/fonts/jetbrains-mono-OFL-1.1.txt` |

Both supplied package metadata files identify the license as SIL Open Font License 1.1 (`OFL-1.1`), source repository `https://github.com/google/fonts`, and attribution `Google Inc.`. The exact package license text and metadata are copied next to the font files rather than replacing their attribution with an inferred copyright statement. These licenses apply to the fonts; they do not license ReInspect or the ORBIT application source.

## Other dependencies

JavaScript and Python dependency versions are recorded in `package-lock.json` and `backend/requirements-lock.txt`. Dependency packages retain their upstream licenses. Dependency installation restores their package-level notices; this document does not change those licenses. `node_modules`, virtual environments and private credentials are excluded from the distributable source archive.

Resident mobile additions: the bundled Noto Sans Tamil font is distributed under the SIL Open Font License; see `docs/licenses/NotoSansTamil-OFL.txt`. The bundled jsQR decoder uses its upstream license in `docs/licenses/jsQR-LICENSE.txt`. Dependency versions are pinned in the project lockfiles. The Python `qrcode` package is installed from the pinned requirements and retains its upstream distribution license.


## Administrator handoff supplied by the user

The administrator workspace follows the review, proposed CSS and mapping conventions in the user-supplied `ReInspect-Admin-Handoff.zip` (review dated 19 December 2026). Its new geometry reference is retained as `shared/ui/adminGeometry.mjs`, with the supplied tests adapted to the local import path in `tests/admin-geometry.test.mjs`. The administrator frontend reuses existing ReInspect authentication, API, modal/badge, robot illustration and map projection components. The handoff stylesheet was adapted under the administrator scope; it is not represented as extracted industrial CSS. The original industrial project remains separate.

Administrator, resident and worker builds also bundle the installed Noto Sans Tamil font assets from the pinned `@fontsource/noto-sans-tamil` package. Upstream font license notices remain with the project font assets/dependencies; no new application-wide license is inferred.
