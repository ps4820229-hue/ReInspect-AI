# Role permission matrix

Date: 20 December 2026. Permissions are enforced by the backend and property membership, not just hidden navigation. Administrator and manager are distinct roles; an administrator is not automatically authorised for every manager-only route.

| Operation | Administrator | Manager | Resident | Worker | Integration identity |
| --- | --- | --- | --- | --- | --- |
| Property/building/floor and map/station administration | Assigned property | Read/use through authorised workspace | No | Task-specific map only | Bound data capabilities only |
| User membership and role administration | Assigned property | Approved onboarding workflows within permitted scope | Own invitation/contact/profile | Own invitation/contact/profile | No |
| Resident unit approval and private complaint management | Membership administration only where supported | Assigned property | Own authorised unit and own complaints | Assigned task information only | No |
| Submit resident complaint and photographs | No resident impersonation | Management workflow | Own approved membership | No | No |
| Read private passive AI observations/evidence | No manager-role inheritance | Assigned property | No | No | Submit through authorised device/session; no manager evidence browsing |
| Confirm/dismiss passive AI findings | No manager-role inheritance | Explicit manager review | No | No | No |
| Convert reviewed passive AI evidence to maintenance | No manager-role inheritance | Existing shared location and explicit attestations required | No | No | No |
| Assign priority/deadline/worker and review maintenance | No manager-role inheritance | Assigned property | Own complaint progress only | Own assignment details only | No |
| Accept/start/pause/resume/complete worker task | No worker impersonation | Management oversight | No | Own approved assignments | No |
| Read manager internal maintenance notes | No manager-role inheritance | Assigned property | No | No | No |
| Upload worker progress/completion photographs | No worker impersonation | Independent verification evidence | Own complaint evidence | Own assignments | Authorised sensor evidence endpoints only |
| Final verification, closure and reopening | No manager-role inheritance | Revision-controlled management actions | Resolution feedback/reopen own complaint | Submit completion; cannot self-verify closure | No |
| Request materials | No worker impersonation | Review/plan/approve | No | Own authorised task or supplies request | No |
| Configure and approve material delivery | Administrative prerequisites where supported | Assigned property | No | Request and assigned handoff only | No planning authority |
| Confirm loading/receipt | Only if explicitly assigned and eligible for the supported handoff | Only if explicitly assigned and eligible | No | Explicitly assigned eligible loader/recipient | Operational event capability required; read-only publisher denied |
| Manage camera policy and grants | Assigned property | No | No | No | No |
| View live camera | Explicit unexpired own grant plus policy | Explicit unexpired own grant plus policy | Denied | Denied | Publish-only binding, no viewer permission |
| Capture live-camera evidence | Separate evidence permission plus current policy/frame | Separate evidence permission plus current policy/frame | Denied | Denied | Fulfils authorised publisher request only |
| Renew camera access | Explicit new administrator action | Cannot self-renew | No | No | No |
| Read camera viewing history | Assigned property's robot history | Own viewing sessions only, within the authorised property | No | No | No viewer history |
| Publish telemetry/raw LiDAR/passive evidence | No publisher impersonation | No publisher impersonation | No | No | Bound property/robot/device and capability checks |
| Read/mark/delete inbox entries | Own entries | Own entries | Own entries | Own entries | No human inbox authority |
| Physical movement/autonomous dispatch | Disabled | Disabled | Disabled | Disabled | No motion grant from sensor publishing |

## Mandatory scope checks

- Account must be active and authenticated. Membership must be active, unexpired and assigned to the requested property.
- New resident and worker memberships require the existing contact-verification and approval process. Retained legacy memberships follow the existing compatibility policy; this audit does not silently revoke existing accounts.
- Private resident requests and evidence remain owner-scoped. Cross-property or other-owner record identifiers do not grant access.
- Worker evidence and task details are assignment-scoped. Private passive AI files and manager notes are not copied into worker responses.
- Camera status, sessions, signaling and evidence require the appropriate role, current property policy and explicit grant. Grant duration is bounded; renewal is not automatic.
- Publisher authentication is separate from viewer and manager permissions. A working integration connection does not authorise maintenance decisions or movement.
- Administrator and manager property-scoped bulk actions use `POST /api/v2/notifications/actions?property_id={id}` with the unchanged action body. The version 1 endpoint and `InboxAction` schema remain unchanged. Owner and authorised-property checks always apply; undo is bounded to the caller's own deletion batch. Residents and workers cannot call this new management route.

## Regression evidence

`tests/test_operational_workflow_audit.py` verifies cross-role denials, inaccessible-property observations, location restrictions, private evidence separation and property/owner-scoped inbox operations. Existing onboarding, resident, worker, camera and delivery tests cover the underlying route-specific checks. See [CROSS_DASHBOARD_TEST_RESULTS.md](CROSS_DASHBOARD_TEST_RESULTS.md) for measured results and test boundaries.

## Final additive interfaces

The recovered-map library and authenticated image/detail/assignment APIs are administrator-only and property-scoped. Residents, workers and managers cannot read private unassigned map assets. Administrators explicitly verify a floor association and create a draft; publication remains separate. The versioned camera health/authorization status is available only to the existing administrator/manager viewer roles under the unchanged camera policy and grant checks. It grants no new access and does not start video. Integration publishing still requires its existing bound capability.
