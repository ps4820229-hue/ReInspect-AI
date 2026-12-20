# Remaining hardware requirements

| Requirement | Status | What establishes completion |
| --- | --- | --- |
| Authorized handoff retrieval | BLOCKED | Authenticated strict-pinned file transfer and local SHA256 verification |
| Current SLAM attachment | BLOCKED | Read genuine interface and attach to existing session without restart |
| Occupancy geometry identity | BLOCKED | Compare actual ROS cells, row-order conversion, width/height,resolution,origin/yaw against Ubuntu received bytes |
| Pose/heading/capture-time transform | BLOCKED | Fresh proven frame relation; no invented coordinate or calibration |
| Scan overlay and trajectory | BLOCKED | Genuine time/frame-compatible source and supported trajectory history; no inferred path |
| Actual start/stop/save/load/recovery | BLOCKED | Verified service interface and authorized non-disruptive acceptance; current SLAM must remain running |
| Navigation/goal cancellation/route/progress | BLOCKED | Supported actual interface plus genuine acknowledgments; expose only backend-qualified capabilities |
| Physical commissioning | NOT TESTED | Real motor/encoder, emergency stop, watchdog, localization, obstacle and operator commissioning evidence |
| Payload and delivery | NOT TESTED | Genuine capacity, loading/unloading and authenticated physical receipts; software fixture completion does not qualify |
| Genuine AI model/field evidence | NOT TESTED in this pass | Actual scoped observations/evidence and measured validation; manager review remains required |
| Camera privacy/stream | NOT TESTED in this pass | Existing unexpired grants, actual redaction and frame timestamps; no automatic renewal |
| Android hotspot phone | NOT TESTED on handset | Actual phone trust/routing/sign-in/upload; Ubuntu LAN TLS/logins already passed |
| Windows native operation | NOT TESTED | Real Windows install, startup,connection,reconnect and shutdown acceptance |
| Ubuntu OS reboot | NOT TESTED | Active deployment preserved; isolated launcher/database cold-restart tests passed |

No motion, Arduino serial session, duplicate velocity publisher, SLAM process, camera permission renewal, subnet access grant or hardware service was introduced by this release verification. Preserve the original commissioning and stopping protections.
