# Mapping and navigation audit

Date: 20 December 2026. Existing ReInspect and ORBIT reference components were inspected and reused. No industrial project source was changed. The operational database, accounts, SSH/TLS and Jetson services were not used as test fixtures.

| Area | Existing reusable behavior | Application changes | Genuine integration boundary |
|---|---|---|---|
| Map library | PGM/YAML import, previews, save-as/version history, rename, archive, immutable publication and export | Named mapping preparation; authenticated received-grid artifact intake and explicit new-draft save | No SLAM process is started or stopped |
| Canvas | Existing projection and stored occupancy | Fit, zoom, pan, reset, fullscreen, metric measurement and scale; qualified pose/heading/footprint overlays | Raw scans are not maps; missing or stale poses remain absent |
| Annotations | Existing stations/checkpoints and restricted polygons | Map-version-specific charging, parking, inspection, pickup, delivery, corridor, room, no-entry and reduced-speed configuration; rename/edit/delete | Configured zones are not claimed as enforced by navigation |
| Manual control | Exclusive administrator lease, explicit operator grant, Shift/arrow/WASD hold, speed bounds, independent timeouts | Page closure, logout and session-expiry cancellation; editable dropdown focus stops held input | Memory-only isolated controller; physical output permanently disabled |
| Navigation | Existing mission review and fleet inventory | Saved destination/final heading, administrator initial-pose proposal, pause/resume/cancel planning and conflict-checked mission review request | No invented route, position, ETA, progress or completion |
| Patrol | Existing bounded property-timezone schedule engine | Typed ordered inspection points, reorder, dwell, repeat/daily/weekly/interval and return parking | Dwell and navigation execution require verified robot support |
| Material transport | Existing measured cargo limits, plans, recurrence, loading/receipt identities and history | Published typed pickup/delivery locations produce existing checkpoint associations for the existing delivery planner | Physical dispatch and autonomous loading/unloading remain disabled |

Default naming uses genuine selected property/building/floor records. BIT / Robotics Lab / Ground floor are suggested in the existing deployment where present. Tests use clearly isolated records; no coordinates or map were invented for the operational property.

## Persistence and permissions

New configuration uses existing management records, map geometry and workflow schedules. No database migration or account reset is needed. Maps remain immutable after publication; editing uses a draft/new version and optimistic revision checks. Residents and workers cannot use mapping or navigation APIs. Administrators configure maps and pose proposals; managers request permitted missions and schedules within their property. Existing private AI evidence and manager review boundaries remain intact.

## Validation

See [MISSION_MANAGEMENT_RESULTS.md](MISSION_MANAGEMENT_RESULTS.md) and `verification/mapping-navigation/`. Automated HTTP tests use temporary storage; browser tests use a separate backend and software-only fixtures. Layout/source inventories do not mean every physical action was executed. Current ROS capabilities cannot be asserted until Codex 1's actual handoff is available.

Final software results: 654 complete backend checks passed, 4 follow-up control/contract checks passed (overlapping coverage), 66 JavaScript checks, 8 desktop source tests, 318 responsive cases and 32 focused browser checks passed. Source and desktop package validation is recorded in external digest-bound reports after archive generation.

## Existing deployment verification — 20 December 2026

The tested update was deployed at 06:38:44 UTC to the existing local service. All four served frontend indices and assets match the validated release candidates, and 162 backend/build files were compared with the validated source archive before deployment. One application backend restart took approximately 7.5 seconds including frontend promotion; no migration was required. A private rollback backup, database integrity, protected record hashes, unchanged camera policy/grants and existing TLS CA validation passed. SSH/TLS and hardware services were not modified.

Read-only browser verification of the actual deployment passed 25 checks across all four existing accounts, mapping tabs, manual controls, navigation/patrol components, mission history and material delivery, with zero JavaScript or HTTP failures. Screenshots are in `screenshots/deployment-mapping/`; machine-readable reports are in `verification/deployment-mapping/`. Fresh hardware health remains visible; no viewer, mapping workspace, navigation plan, mission, annotation or test map was created.

The operational map library contains **0 registered map versions**, not the reported 19. Its map-image cache and managed map-storage directory are also absent. Map-specific thumbnails, metadata, zoom, selection and waypoint editing cannot be verified against absent maps. Existing genuine floor/map reference fields were preserved; a floor reference alone is not a recovered occupancy grid. Isolated fixture editor results remain separate from this operational limitation.

Strict host verification matched the trusted Jetson ED25519 identity. Batch SSH and SFTP authentication were rejected. The earlier successful transfer receipt states that a masked password prompt authenticated a temporary session, which was explicitly closed; no password was retained and the transfer multiplex socket is absent. The present agent key has the same fingerprint as the previous transfer public key but is not accepted by the remote account. This does not establish a changed password or broken tunnel. No restricted forwarding identity was repurposed. A non-secret checksummed handoff ZIP is supplied as the authorised fallback; direct delivery remains unverified.
