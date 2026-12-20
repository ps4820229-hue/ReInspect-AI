# Codex 1 integration update — manager production edition

The shared handoff ZIP includes the current OpenAPI and `inspection-event.schema.json`. Existing clients may omit `bounding_boxes`. Each supplied box has a service-provided `label`, normalised top-left `x,y`, positive `width,height` within the original unrotated image, and nullable confidence. Coordinates lie in [0,1]; boxes must fit the image. An absent detection cannot carry positive boxes. Do not label fixture images as real captures. The receiver preserves old event hashes when boxes are omitted/empty.

`camera-service-manifest.schema.json` defines the information Codex 1 must supply: service ID, deployed model version, emission timestamp, actual class list, camera orientations, and whether boxes and depth are provided. No model classes are assumed from the maintenance complaint taxonomy. This manifest is a validation/handoff interface, not an implemented service-registration endpoint or proof that a model is deployed.

Development receiver on port 8787 continues to accept validated recorded events through the existing authenticated evidence/observation flow. The separate production manager on port 8790 deliberately refuses ingestion (403 for physical/simulated, 409 for recorded until model commissioning). It has no integration account provisioned automatically. Neither service opens the camera, robot, serial port or navigation transport.

Before production integration, agree on:

1. Actual deployed class IDs/labels and their mapping into maintenance categories. Unsupported categories must stay unavailable.
2. Original image dimensions, box coordinate convention, orientation/rotation handling and timestamp synchronisation.
3. Model version/build identifier, inference latency semantics, camera/depth availability and calibration validity.
4. Property/robot/checkpoint/map IDs and revision, completed-mission correlation and capture-session IDs.
5. Authenticated service identity provisioning, TLS endpoint, timeout/retry/idempotency policy, payload limits and protected evidence upload/storage.
6. Service and camera heartbeat transport, stale timeout, fault codes, retention and reconnection behavior.
7. Fresh matched before/after capture validation and explicit manager closure. No automatic closure based on a missing detection.

Use only isolated test storage for integration experiments. The production workspace contains no QA images, model scores, artificial missions or robot poses. No hardware operation is authorised by this handoff.
