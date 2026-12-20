# Existing-work and dependency disclosure

ReInspect continues an existing project in a separate directory. The supplied ORBIT industrial fleet application and fleet-audit packages were reference materials. They are not runtime dependencies, and the original industrial application is preserved.

The recorded direct component adaptations are:

| ORBIT reference | ReInspect adaptation |
| --- | --- |
| `src/components/OrbitSelect.tsx` | `shared/ui/OrbitSelectCore.tsx`, with a form-compatibility wrapper. |
| `src/components/OrbitTooltip.tsx` | `shared/ui/OrbitTooltip.tsx`. |
| `src/components/layout/Sidebar.tsx` | `manager-app/src/OrbitLayout.tsx`. |

Compatible layout patterns, CSS and design tokens were also adapted. ReInspect’s property workflows, shared backend, role applications, migrations, simulator and integration boundaries continue the separate project implementation. Standard coordinate transforms and the property map renderer are independent implementations informed by the inspected map conventions; the industrial editor is not embedded wholesale.

Codex assisted with implementation, testing, review and documentation under user direction. Camera acquisition, AI, LiDAR and low-level Jetson work are independently integrated by Codex 1. Contracts and test fixtures do not establish physical performance.

The supplied ORBIT references did not establish a blanket project-wide open-source licence. This submission does not assert ownership of those materials or grant rights beyond those held by the owner. Review `EXISTING_WORK_DISCLOSURE.md`, `THIRD_PARTY_NOTICES.md` and dependency licences in the source distribution before public release. Bundled font and QR-decoding notices remain applicable.

The architecture figures and screenshots in this directory are reused project documentation assets. Their pending-state labels and isolated-data captions are preserved. No private key, bearer token, password, runtime database or confidential industrial map is intentionally included.
