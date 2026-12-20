# Material delivery status

The previous Materials & assistance view implemented support requests, not a transport lifecycle. It now links each materials SupportRequest to a single Delivery. The manager has a dedicated Material deliveries view with state tabs, search/filter/sort, plan quantities, shared pickup/destination stations, authorised loader, cargo profile, preparation, schedule, safe cancellation requests, history, eligibility reasons and actual stored metrics. Worker Home and assigned work expose supplies and delivery tracking, eligible withdrawal and actual receipt/discrepancy confirmation. Residents receive only sanitized maintenance progress.

Software lifecycle states are server enforced, with optimistic revisions and attributed history. Loading is manual and restricted to the assigned loader. Delivery completion requires the intended authenticated recipient or an explicitly attested actual manager handoff. Missing quantities produce RETURN_REQUIRED, not a completed delivery. Expiring single-use receipt codes are hashed, delivery bound, attempt limited and never returned to unrelated users.

Catalogue entries require packaged ordinary supplies and measured attributes before approval. Hazardous, flammable and unsecured materials cannot be approved. Liquids require extra verified approval and containment. Unknown payload, dimensions, cargo attachment, material categories, map, same-floor reachability, personnel, fresh robot measurements or conflicts block scheduling. Capability records are declarations, not permission to move hardware.

Physical dispatch and the public fleet-authority receiver remain403. Internal mock tests exercise robot events; application timers and generated poses do not advance deliveries. Read-only telemetry cannot grant execution authority. A future commissioned external fleet controller must enforce safety and supply authenticated correlated events. No elevator/cross-floor or private-unit delivery is supported.

Passive inspection reuses InspectionEvent with observation_mode=passive and correlated delivery mission identity. It records evidence/issue review without altering navigation or the delivery state. Actual physical observations remain unavailable in this distribution; no model/detection is fabricated.

No procurement, warehouse stock accounting, billing, HR or route distance/cost saving estimates were introduced. CARGO_HARDWARE_REQUIREMENTS.md and MISSION_COORDINATION.md list physical acceptance requirements. DELIVERY_TEST_RESULTS.md and final handoff record actual software tests.
