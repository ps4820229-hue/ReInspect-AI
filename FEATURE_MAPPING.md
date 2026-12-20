# ORBIT to ReInspect feature mapping

| ORBIT concept | ReInspect destination / actual behavior |
| --- | --- |
| Fleet overview | Operations overview: four property KPIs, fleet activity, attention decisions, floor preview and recent requests |
| Maps/navigation | Property map: building/floor selection, fit/pan/zoom, checkpoints, zones, issue/robot selection and virtual route; one fictional mapped ground floor |
| Fleet cards | Robots: scoped virtual/recorded state, nullable battery/pose and mission/camera/capability details; no teleoperation |
| Transportation approvals | Complaints/Missions: private resident reports, manager review/link/notify, separate simulation intent creation/approval |
| Workflow execution | Inspection/reinspection: predefined checkpoint intents with durable lifecycle/cancellation; no industrial graph/PLC actions |
| Inspection evidence | AI Inspections: protected stored evidence, available source/model/capture metadata, review and experimental-category labels; no fake live stream |
| Request tracking | Work Orders: tables/filters/sort, optional board, assignment/notes/repair uploads/history and revision guards |
| Completion confirmation | Verification: original/latest comparison, quality reasons, reopen/reinspect/human review and explicit manager closure |
| Recurring workflows | Cleaning: property-local daily approval intents and simulated visited/missed checkpoints; no physical coverage claim |
| Operators | Residents/Technicians: memberships, manager-created accounts, availability and assignments; no resident robot powers |
| Analytics | Reports: stored-record maintenance/mission/verification metrics, CSV and printable PDF |
| Connection settings | Connections: actual backend/received-event/camera/fleet state and saved replay; no physical enablement |
| Workspace settings | Property: persistent name/type/address/time zone/hours, hierarchy and checkpoints; hours are planning metadata |
| Administrator access | Security: account/roles/memberships, account management, password confirmation and session revocation |
| Fleet defaults | Inspection defaults: effective issue priority, mandatory verification/review, preferences and virtual capabilities |
| Log retention | History/storage: actual counts/bytes/audit/export and saved retention policy; no automatic purge/managed backup |
| Mobile dispatch/MyRequests | Resident Home/Requests/Report/Notifications/Profile: private reports/photos/progress/feedback/review and drafts; no fleet or live-camera view |

Authentication, migrations and maintenance/simulation workflows are retained. The v1 camera contract connects a separately developed service. Added floors can be recorded, but no map/route graph is invented for them. The SVG renderer adapts visual conventions rather than embedding the industrial 3D editor.

Excluded powers include joystick/raw velocity, actuators/motor configuration, PLC operations and live native dispatch. The product runs from its own source/dependencies and fictional fixtures without original absolute paths.
