# Mission coordination and authority

Material delivery reuses the existing mission entity and equipment registry. A scheduled plan has mission type `material_delivery`, status `PENDING_APPROVAL`, pickup/destination checkpoint IDs, property and ticket correlation, map identity/revision and an empty route. Creating that record does not approve execution or generate positions.

Eligibility checks reject unsupported catalogue materials, unverified weight/cargo dimensions, missing independent packing/containment evidence, uncommissioned or restricted locations, private units, cross-floor destinations, unknown/low measured battery, stale/absent physical telemetry, unavailable robots, incompatible queued/running missions and another active delivery reservation. No elevator behaviour or payload rating is assumed.

A plan with a mission cannot be rebound to another robot, loader, destination or material list through the preparation form. Predispatch manager holds preserve their prior stage. Fleet-origin safety holds cannot be resumed through manager preparation actions. Cancelling an eligible pending delivery records the reason and cancels its pending/queued mission. An active physical journey cannot be silently replaced by a manual handoff.

The public inbound fleet-event endpoint is authenticated and property scoped but rejects journey updates because fleet authority is not commissioned. Tests use the internal `isolated_mock` receiver with synthetic storage only. There is no configured physical dispatcher, navigation client or timer that advances delivery states. Read-only Jetson/device telemetry remains a separate health contract and does not establish cargo authority.

Later integration must correlate delivery, mission and robot identifiers; provide unique, ordered, fresh captured events; preserve safety authority; and keep loading and recipient confirmation independent. Physical emergency response and motion control belong to the separately commissioned fleet system. This package does not claim that physical capabilities have been tested.

Passive inspection observations reuse the existing authenticated inspection-event contract. The delivery software does not run a second model or create detections. Linked-observation metrics count only stored observations for delivery missions. Any later passive-camera integration must preserve navigation safety, evidence provenance, deduplication and manager review using the shared inspection contract; no physical passive-camera journey was performed here.
