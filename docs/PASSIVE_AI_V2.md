# Passive physical AI integration v2

This is an additive software receiving boundary for the Jetson publisher. Existing `/api/v1/observations`, `/api/v1/evidence`, active inspections, repair verification and live-view evidence capture keep their existing behavior. A v2 passive observation is a model recommendation awaiting manager review, never a confirmed defect, work-order transition or robot command.

## Permission and local inspection authorization

1. Register the actual property, floor and physical robot. Do not use fictional fixture IDs as hardware inventory.
2. An authorized administrator creates a bounded `/api/v2/admin/integration-bindings` record linking the dedicated integration account, property, robot and stable device ID. Grant `passive_ai`; grant `passive_evidence` separately if private image ingestion is approved. Existing login and bearer authentication remain unchanged.
3. A property manager reviews the actual capture area and the publisher's required privacy filtering. The manager explicitly creates `/api/v2/manager/passive-inspection-sessions` with the binding ID, purpose, privacy confirmation and bounded duration. Sessions last 60–28,800 seconds and cannot outlive their device binding. The manager must explicitly opt into captures with unknown location.
4. The returned session ID and `privacy_digest` are required for every physical event. This permission does not enable navigation, motors, mission dispatch, live camera viewing or continuous recording. Live camera viewing still requires its independent policy and viewer grant.
5. Every ingest rechecks the integration principal, active property membership, exact binding revision and capability, authorizing manager's current membership, session expiry/revocation and current map/privacy digest. Evidence upload additionally requires the `passive_ai` capability to remain active. An administrator's binding update invalidates existing authorizations even if the binding is subsequently re-enabled. A change to the privacy configuration invalidates the authorization. DELETE the session to stop further ingestion immediately; retained evidence remains private historical evidence.

No inspection session or physical inventory is provisioned automatically. Obtain real deployment IDs from the administrator; the accompanying contract examples use placeholders only. No password, token or private key belongs in an event, schema or handoff.

## Spatial truth and privacy boundary

`map_id`, `map_revision` and `checkpoint_id` may be null. `camera_orientation` explicitly supports `UNKNOWN`; unknown values must remain unknown. If map references are supplied they must match the registered robot floor, and a checkpoint must belong to that floor. The server does not invent a pose or transform.

There is currently **no independently commissioned physical TF/localization registry**. Consequently `localization_verified` must be `false`, the response reports `map_alignment_verified: false`, and a publisher cannot self-certify physical world alignment. A map reference is a label, not an alignment proof. Configured restricted world privacy zones block passive capture until reviewed physical alignment support exists. A manager's unknown-location opt-in cannot override those zones. Do not remove privacy zones to make a stream or observation pass.

`privacy_enforced: true` is a required, attributed publisher attestation. The software cannot inspect the real camera field of view or prove that on-device redaction was applied. Only authorize a capture area after that deployment review. The event must contain the exact server-issued privacy digest.

## Implemented routes

| Method and route | Caller | Behavior |
| --- | --- | --- |
| GET `/api/v2/manager/passive-devices?property_id=…` | Scoped manager | Lists currently permitted passive devices and whether unknown-location capture is possible under the stored world-zone configuration. |
| POST `/api/v2/manager/passive-inspection-sessions` | Scoped manager | Creates explicit bounded local inspection authorization. |
| GET `/api/v2/manager/passive-inspection-sessions?property_id=…` | Scoped manager | Latest 100 authorizations, including expiry/revocation and server time. |
| DELETE `/api/v2/manager/passive-inspection-sessions/{id}` | Scoped manager | Revokes further ingestion; retains history. |
| POST `/api/v2/integrations/passive-observations` | Bound integration account with `passive_ai` | Accepts an immutable physical-source event, initially `pending`. |
| POST `/api/v2/integrations/passive-evidence` | Same bound account with `passive_evidence` | Accepts one private sanitized JPEG/PNG exactly associated with an existing event. |
| GET `/api/v2/manager/passive-observations?property_id=…&limit=50&before=…` | Scoped manager | Cursor-paginated historical review queue; limit 1–100. |
| POST `/api/v2/manager/passive-observations/{id}/review` | Scoped manager | Records `reviewed`, `dismissed` or `needs_review` with a reason; no ticket mutation. |
| GET `/api/v2/manager/passive-evidence/{id}/file` | Scoped manager | Authenticated, integrity-checked image; `Cache-Control: no-store`. |

Residents, workers and integration accounts cannot review or download this private evidence. Administrators manage device bindings; this review boundary specifically requires a property manager. All operations reuse existing bearer/session authentication. The manager's AI inspections page adds a separate physical inspection review panel; older inspection functionality is retained.

## Event contract and timestamps

The schemas under `shared/contracts/v2/` are generated from the receiving Pydantic models. `schema_version` is `2.0`, `data_source` is `physical`, and unknown fields are rejected. Required identities include event, frame, device, robot, property, session and the exact model ID/version/SHA-256. Optional confidence values must be finite in `[0,1]`; absent confidence stays null. At most 64 detections, with bounded normalized image rectangles, are accepted. No arbitrary remote media URL or free-form executable model/mask payload is accepted.

Typed receipt schemas are included for session authorization, observation receipt/ingest envelope/paginated review page, and evidence receipt/ingest envelope. The corresponding OpenAPI response models describe the actual returned JSON. Ingest creates and identical retries both return HTTP 201; inspect the `created` boolean rather than inferring duplication from the HTTP code. An observation receipt contains the immutable event under `observation.payload` in the ingest envelope, alongside the server's receipt/review/freshness fields.

`captured_at` requires an offset and is normalized to UTC. `timestamp_basis` states `synchronized_utc` or `device_utc_unverified`, consistent with the v2 sensor schema; synchronized claims require measured `clock_uncertainty_ms`. This server labels capture timing `publisher_reported`, **not independently verified capture time**. New events must be no more than 300 seconds old, no more than 2 seconds in the future and within the authorized session interval. Server `received_at` is separate. Review receipts expose `fresh` for capture age at most 15 seconds and `stale` afterward only when synchronized UTC is reported with measured uncertainty at most 100 ms; otherwise freshness is `unverified`. The image is labeled a physical inspection capture, never a live feed. Camera decoded-frame/RTP correlation uses the separate camera v2 contract.

An event ID is immutable within its device binding. Identical retries return the original receipt with `created: false`; altered retries return 409. The same exact frame/model cannot receive a second event identity. Across models, one frame ID must retain its original capture timestamp and image SHA-256. New events are bounded to 10 per second per device. Errors use existing sanitized validation behavior; rejected bodies are not echoed.

## Automatic evidence association

Submit the event first, including `frame_sha256` of the **actual JPEG/PNG bytes to upload**. Null hash supports an observation without image evidence; an image cannot later be attached without the immutable hash association. Do not hash raw pixels and upload differently encoded bytes.

The multipart POST has exactly these application fields:

* `metadata`: JSON conforming to `passive-evidence-association.schema.json` (maximum 256 KiB).
* `file`: JPEG or PNG (maximum 2 MiB compressed, single frame, width ≤1920, height ≤1080, at most 2,073,600 pixels).

Metadata repeats the exact event ID, frame ID, captured timestamp, model identity, device, property, robot, inspection session and original image SHA-256. Every field must match the accepted event. The server verifies the input SHA-256, decodes and re-encodes an RGB image with metadata removed, and returns both original and sanitized SHA-256. Pixel orientation is unchanged; EXIF orientation is discarded rather than silently transforming associated geometry. The stored image is an evidence derivative; the original byte hash preserves its input identity. Sanitized output is bounded to 8 MiB. No continuous recording/upload endpoint is introduced; the publisher must submit only authorized inspection evidence events.

Both declared and chunked request bodies are bounded before JSON or multipart parsing: 256 KiB for JSON, 3 MiB total for the multipart request, with the tighter file/association limits above. This prevents an unbounded multipart stream from filling the framework's temporary storage before application validation.

An optional mask uses `binary-rle-row-major-start-zero`: alternating background/foreground run lengths over row-major captured-image pixels, starting with background. Width and height must exactly match the image, counts must sum to its bounded area, counts are nonnegative integers, only the initial run may be zero, and at most 32,768 runs are accepted. No compressed executable string, external mask URI, world-space polygon or automatic geometry transformation is accepted. The server validates and stores the association; this does not certify segmentation quality or render a mask as a verified world detection.

Evidence is immutable, one image per observation. Identical image/metadata retries return the existing receipt; changed associations return 409. Storage is under the configured private runtime, outside static assets, with restricted filesystem permissions and authenticated retrieval. Retrieval rechecks the image SHA-256. Evidence retention/deletion policy and physical privacy commissioning remain deployment responsibilities; database rollback does not silently delete private evidence files.

## Minimal sender sequence (no credentials embedded)

1. Authenticate the dedicated integration identity over the verified private HTTPS connection and keep its bearer token in protected process memory/credential storage.
2. Obtain the real manager-approved inspection session ID, exact binding identities and privacy digest over the approved connection.
3. Acquire one shared camera frame locally, apply approved privacy filtering, run local AI, encode the selected evidence image once and compute its SHA-256. Keep frame/model/event identities unchanged on retries.
4. POST the v2 passive event using the actual known timestamp/basis, nullable unknown spatial references and `UNKNOWN` orientation when appropriate. Treat a privacy/session 403 as a stop condition; do not change the data source or fabricate references to bypass it.
5. If image ingestion is separately authorized, POST multipart evidence with exact matching metadata. Continue local AI independently of whether live viewers exist. Do not use the explicit live-view evidence endpoint for automatic AI images.
6. On 409 investigate an immutable identity mismatch; on 429 back off; on 401 reauthenticate through the approved credential mechanism; on storage/network errors keep a bounded private retry queue and discard data when its authorization or retention permits no further delivery.

## Reversible schema addition

Alembic `c126d2000015` follows sensor migration `c126d2000014` and only creates `passive_inspection_sessions_v2`, `passive_observations_v2` and `passive_evidence_v2`. Existing records/tables are unchanged. Its explicit downgrade drops those three new tables in dependency order; take a verified backup/export of passive history and private evidence before invoking rollback. Private image files are deliberately retained for operator-managed recovery and must never be copied into release archives. No downgrade through earlier irreversible historical migrations is implied.

## Verification and remaining hardware acceptance

`tests/test_passive_ai_v2.py` exercises isolated role/property/device/session boundaries, expiry/revocation, privacy changes, unknown spatial references, immutable event/frame/model associations, freshness, image hashes/sanitization, bounded masks, private retrieval and unchanged v1 gates. These checks do not prove physical camera accuracy, real privacy filtering, synchronized Jetson capture timestamps or commissioned localization. Those remain pending actual Jetson deployment and authorized manager review.

Software validation on 2026-12-20: **51 passive integration tests passed** (`.venv/bin/python -m pytest tests/test_passive_ai_v2.py -q`); application TypeScript typechecking passed (`npm run typecheck`). The test run uses synthetic, explicitly isolated protocol fixtures and never contacts a physical device. The only warning was the existing Starlette/AnyIO deprecation notice.
