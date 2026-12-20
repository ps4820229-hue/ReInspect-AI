# Remaining functional gaps and operational boundaries

Date: 20 December 2026. This report separates application findings from commissioning requirements. The owner has confirmed completion of the Jetson integration and on-demand LiDAR implementation; these are not treated as unfinished work here.

## Application findings addressed

- Passive AI observations now notify management and support an explicit, evidence-backed maintenance decision at an existing authorised location.
- Repeated observations share an existing open location/category ticket; source decisions remain traceable.
- Private AI evidence remains manager-only throughout assignment and repair.
- Administrator camera grants now expose duration, countdown, explicit renewal, revocation and separate evidence permission in the existing interface.
- All four inboxes have consistent search and ordering. Administrator/manager inboxes have bounded pages and property-scoped bulk actions; resident/worker lists have bounded load-more controls. Undo expiry matches the bounded server operation.
- Resident request lists support explicit newest/oldest ordering, including Tamil labels, alongside existing filters and bounded results.
- Property-scoped management inbox actions use an additive version 2 query route; the frozen version 1 action body is unchanged. Targeted compatibility regression passes after restoring that exact schema.

## Release verification still to close

The final full backend regression, clean-extraction validation and four updated archive checksums must be recorded in [CROSS_DASHBOARD_TEST_RESULTS.md](CROSS_DASHBOARD_TEST_RESULTS.md) and [FINAL_RELEASE_CHECKLIST.md](FINAL_RELEASE_CHECKLIST.md) before declaring this audit release complete. The 41 cross-role browser interactions and five AI-to-maintenance browser interactions already pass; these do not substitute for the remaining release gates.

## Deliberate operational restrictions

| Boundary | Required action for real operation |
| --- | --- |
| Physical movement and autonomous dispatch remain disabled | Complete genuine hardware commissioning and the separate explicit operational authorisation process |
| No fabricated position for unlocalized AI observations | A manager must select and attest a legitimate existing shared location before maintenance conversion; calibrated localization remains a distinct hardware acceptance item |
| Loading and delivery are not inferred from elapsed schedule time | Obtain genuine identity-bound loading and receipt confirmations for each actual trip |
| Camera permissions expire automatically | An administrator must explicitly approve each new period; this audit does not extend operational grants |
| Privacy enforcement must remain genuine | Publisher must satisfy current capture/redaction/privacy policy and revision checks; software tests cannot prove what a physical camera sees |
| AI findings remain observations until human review | Management must review actual evidence; no confidence threshold establishes a confirmed defect |

## Measurement limits

No new hardware performance or model accuracy claims are made by this audit. Test fixtures establish workflow correctness, not actual repair success, sensor calibration, optical privacy, autonomous navigation or transport reliability. Previous dated integration reports remain historical evidence for their observed sessions and are not updated by fabricating new measurements.

English/Tamil and light/dark browser coverage is recorded at three widths. Unexamined physical devices, operating-system accessibility configurations and real-world connectivity conditions remain field acceptance work rather than silently claimed passes.

No additional product redesign or feature expansion is required to address the identified workflow handoff and inbox findings. Remaining release checks and commissioning boundaries must be reported honestly, without disabling safeguards to make a demonstration appear complete.
