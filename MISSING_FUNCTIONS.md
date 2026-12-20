# Missing functions and integration boundaries

The audit's software gaps were addressed in the existing applications: isolated manual-control workspace, map lifecycle/session architecture, shared recurrence and material transportation, independent worker supplies, guided setup, apartment completion and staff inbox actions. `COMPLETE_FEATURE_MATRIX.md` separates each function from its external integration.

Still missing or unverified:

1. **Missing integration:** authenticated live mapping/camera/odometry/transform transport. Data contracts and defensive rendering exist; current API snapshots remain null/disconnected. Exact ROS topic names/types/QoS/frame graph must be supplied and verified by Codex 1.
2. **Hardware dependent:** real motor-controller commissioning, independent controller watchdog, physical emergency-stop circuit/status, actual cargo/cleaning mechanisms and safe physical navigation. The Arduino communication issue remains unresolved. Isolated tests cannot validate hardware.
3. **Missing:** SMS delivery provider. Unconfigured contact delivery is disclosed and manager verification is an explicit separate action.
4. **Implemented but unverified externally:** actual SMTP delivery, native browser zoom 125/150/200%, installed PWA behavior on physical phones and external provider interoperability. These are not inferred from viewport tests.
5. **Intentionally restricted:** physical control, serial access, ROS velocity/navigation publishing, firmware changes and Jetson services. No UI grant, health event, map publication or schedule can enable these.
6. **Policy records only:** retention settings do not implement an automatic deletion/managed-backup service; security configuration does not replace the implemented authentication/session rules. This existing boundary is preserved and documented.

No placeholder scan, nominal battery, invented location, fake apartment, false complaint, automatic hardware readiness or second AI model was introduced. Live databases retain their existing records; QA data stays isolated.
