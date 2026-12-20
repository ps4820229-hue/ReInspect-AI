# AI camera service integration

The camera/inference service is being developed independently. This package provides a versioned ingestion contract, protected evidence storage, verification rules and a recorded-event publisher; it contains no trained model or live camera service.

Exchange `REINSPECT_SHARED_CONTRACT_V1.zip` with the service developer. It includes OpenAPI; JSON Schemas for inspection events, robot telemetry, missions and verification; the WebSocket protocol; a fictional integration context; an integration guide; and the local publisher. Regenerate all contracts with `.venv/bin/python scripts/export-contracts.py`. No credentials or captures are included.

After starting ReInspect, obtain the generated integration account locally using `scripts/demo-logins.sh`, authenticate at `/api/v1/auth/login`, upload recorded media at `/api/v1/evidence`, then send the schema-defined event to `/api/v1/observations`. Use the returned evidence ID as `evidence_reference`. The manager account cannot substitute for the integration account. Account memberships scope accepted property IDs.

```bash
.venv/bin/python ai-integration/example-publisher.py recorded-event.json --evidence capture.jpg
```

Use a genuine capture timestamp, globally unique event ID and explicit `data_source=recorded`, `simulation=false`. The local publisher restricts its destination to loopback. A separately extracted contract ZIP needs `httpx==0.28.1` and an explicit `--credentials` path. Cross-computer TLS/network deployment and credential exchange are not configured by this local build.

`shared/contracts/integration-guide.md` provides minimal event construction, nullable field rules, retry behavior and error semantics. Do not invent confidence, distance, pose, model version or object coordinates. Physical-source events are refused. Independent recorded observations can create work orders but cannot dispatch a robot. Mission-linked events must match the completed checkpoint mission and its map revision.

Verification requires new independent evidence, the original capture, calibrated matching viewpoint, sufficient visibility, matching source and adequate reported confidence. A missing detection alone never resolves an issue. Suspected crack/water/moisture categories remain experimental and require human review. `RESOLVED` means a recommendation advancing to `VERIFIED`; a manager must explicitly confirm closure. Camera unavailable, uncertain, mismatched and insufficient outcomes remain distinct.

The simulator supplies visibly labelled SVG illustrations with synthetic metadata. They demonstrate application behavior and are not model-validation evidence. Service availability is reported from actual received-event records and never described as a connected live stream.
