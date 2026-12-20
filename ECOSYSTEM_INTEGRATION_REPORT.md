# Maintenance ecosystem integration

The existing manager and resident applications remain separate builds and retain their established workflows. The new worker application extends the same technician, work order, evidence, notifications, property, checkpoint, verification and audit records. It does not duplicate the industrial application or depend on its absolute paths.

The tested maintenance sequence is resident complaint → manager review/assignment → approved worker offer → accept/start → resident sees in progress → attributed repair evidence/materials/notes → awaiting independent verification → manager functional inspection → VERIFIED → separate final manager closure → resident resolution notification and feedback/reopen → worker history. Rejection, decline, hold, reassignment, reinspection failure and reopen remain server-controlled alternatives.

AI verification eligibility checks location scope, mapping, category and available commissioned capabilities. Hidden electrical/plumbing repairs and private residences require human inspection. The distributed system keeps physical execution disabled even if inventory claims a capability. An AI object-detection output cannot certify hidden repairs, electrical safety or functional compliance.

Codex1 continues to own the separate camera service. ReInspect exports the existing inspection-event schema, camera manifest and OpenAPI under `shared/contracts/` and a self-contained shared-contract ZIP. No second model or fabricated camera detections are added. Captured evidence, event identity, timestamps and work-order context remain mandatory at the integration boundary.

Material delivery follows this completed maintenance stage. It will extend the existing materials SupportRequest and Mission/Robot/Checkpoint architecture, with no worker dispatch permission and no physical activation. The manager, resident, worker and material source checkpoints remain separately recoverable.
