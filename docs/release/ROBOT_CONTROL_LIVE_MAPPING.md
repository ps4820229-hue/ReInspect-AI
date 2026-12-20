# Robot control live occupancy mapping

The administrator Robot control page places the live occupancy map and draft-save form beside manual controls. The existing authenticated on-demand camera sits below the manual controller and is collapsed on entry. Opening the camera panel never requests video transmission.

## Implemented behavior

The display uses the existing authenticated prepared-session grid receiver, so mapping can display genuine changing occupancy geometry before any map is published. It preserves received cell values, dimensions, resolution, world origin and yaw. Existing fixed-map telemetry is accepted only for its exact property, floor and map revision. Raw LiDAR and saved floor plans are never substituted for a live grid.

The map supports zoom, pan, explored-area fitting, measurement and fullscreen. Capture and receipt times include seconds; their exact timestamps are available as tooltips. The browser independently checks capture/receipt freshness and stops labeling data live after 15 seconds. A stale grid is explicitly marked as reference; scope/authority loss removes qualified data. Offline state suppresses the live badge; a genuinely fresh packet restores it after reconnection.

Save map requires fresh received occupancy and creates a separate named draft. It does not publish, activate localization, replace a recovered map or issue a physical command. Receiver preparation is explicit, not automatic on dashboard entry. Start/stop SLAM remain disabled pending the verified Jetson service interface. Robot pose is shown only with qualified fresh map-frame telemetry and alignment proof.

## Verification on 20 December 2026

- 18 focused projection, occupancy-render and manual-input tests passed.
- TypeScript checking and the administrator production build passed.
- 34 isolated browser/HTTP checks passed at 1366×768, 1536×864, 1920×1080 and 390×844. Generated occupancy was used only in disposable QA storage, including changing dimensions, stale expiry, offline recovery, actual draft saving/persistence, camera cleanup and no movement requests.
- 19 actual-deployment browser checks passed against the existing localhost application. No occupancy grid had arrived from the Jetson; the interface correctly showed waiting and disabled Save. No hardware mapping success is claimed.
- The administrator frontend was deployed atomically with a rollback copy. The backend process was not restarted. Existing TLS validation passed. Accounts, property/floor records, camera policies/grants and all 19 private recovered maps were preserved.
- The exact existing AMR publishing binding gained only the requested read-only mapping capability, with its original identity, scope and expiry unchanged. A floor-matched prepared receiver exists. No synthetic occupancy was inserted into operational storage.

## Remaining genuine dependency

Codex 1 must send actual SLAM occupancy grids to the prepared session using the already implemented contract and existing authenticated transport. The private operator handoff identifies the exact receiver. Raw LiDAR reception by itself does not establish an occupancy map or localization. The real SLAM start/stop command interface and verified map-frame pose are still required for those controls and overlays. Physical movement remains disabled; expired camera permission is not renewed.

Evidence is under verification/robot-live-mapping in the working project. Genuine operational screenshots and connection identifiers stay in private runtime storage and are excluded from public distribution.
