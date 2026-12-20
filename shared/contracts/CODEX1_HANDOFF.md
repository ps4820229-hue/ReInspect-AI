# Codex 1 camera-service handoff — contract v1.0

The separate camera service produces the supplied `InspectionEvent`; it does not dispatch fleets. `inspection-event.schema.json` and `openapi.json` are the machine-readable authority. `integration-guide.md` includes current-timestamp event construction, nullable-field rules, retries and errors.

1. Receive this directory, `shared/fixtures/integration-context.json` and `ai-integration/example-publisher.py` through `REINSPECT_SHARED_CONTRACT_V1.zip`.
2. Keep capture/model processing separate. Missing confidence, distance, position/calibration/viewpoint values remain null/unknown rather than generated defaults.
3. Authenticate with the receiver's generated integration account, upload recorded evidence, then submit `/api/v1/observations` with its evidence ID and `recorded/false` provenance. Credentials/evidence are private and absent from this ZIP.
4. Use unique event IDs; retry identical events after transport failure. Changed content needs a new ID. Match property/robot/checkpoint/map and any completed mission correlation.
5. A missing detection alone cannot close maintenance. Supply calibration/viewpoint/visibility claims only when established. Suspected categories remain experimental; the receiver enforces review and manager confirmation.

The current build rejects physical-source ingestion and makes no live robot/camera connection. The publisher targets loopback; cross-computer transport/TLS and deployment authorization are later integration steps. No robot operation is authorized. Visibly labelled simulator events exercise schema/workflow integration immediately but do not validate a model.

## Manager production edition update

Read `MANAGER_CAMERA_HANDOFF.md` before connecting. Port 8790 is the clean manager workspace and rejects ingestion pending model commissioning; port 8787 retains the development contract flow. Optional validated bounding boxes and `camera-service-manifest.schema.json` are included. The manifest is a shared interface, not a deployed model registry.
