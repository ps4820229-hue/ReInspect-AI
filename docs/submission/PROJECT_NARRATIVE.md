# ReInspect AI

Theme: **Smart Property Management**.

## Problem statement

A complaint can pass through several people before it is resolved. Messages, photographs, technician assignments and equipment plans can become disconnected, making responsibility and the final outcome difficult to check. Residents need a clear response, workers need actionable tasks, and managers need evidence before closing work.

## Proposed solution

Give each participant a purpose-built application backed by the same property-scoped records. Connect reporting, assignment, acceptance, material requests, repair evidence, verification and resident updates. Provide administrator configuration and map versioning without treating an uncommissioned robot as operational.

## Innovation

The central idea is joining human maintenance work with inspection and fleet context while keeping authority explicit. A schedule produces a review request; it does not approve movement. Viewing a camera is a temporary, permissioned action; it does not control local inference. Historical map references and evidence connect a decision to its context. These are implemented product choices, not claims of novelty over all existing products.

## Technical implementation

Four React/TypeScript applications share a FastAPI service, SQLAlchemy models and Alembic migrations. The backend checks roles, property memberships, ownership and state transitions. SQLite and private local evidence storage support the current single-host deployment. Reusable components provide camera viewing, scheduling and notifications. The camera integration uses authenticated WebRTC signaling and a separate publisher contract. A simulator and isolated fixtures exercise software behavior without physical commands.

## Business model

A proposed model is a property subscription with optional onboarding, support and hardware commissioning services. Pricing, operating costs and willingness to pay require customer discovery. No paid deployments, customers, revenue or savings are claimed.

## Target customers

Managed apartment communities, residential associations and property management teams that coordinate recurring maintenance. Facilities with existing inspection equipment could evaluate the fleet interfaces after a compatibility and safety review.

## Scalability

Property scoping provides a logical foundation for multiple properties. The present deployment remains single-host. Expansion requires capacity testing, database and object-storage planning, coordinated background workers, operational monitoring, tested recovery and independent security review. It is not established by adding property records alone.

## Social impact

Clear complaint histories can help residents understand progress and help workers receive complete instructions. English and Tamil support in resident and worker experiences broadens usability. These are intended benefits; accessibility, response-time and satisfaction outcomes have not been measured in field use.

## Realistic limitations

Physical camera, AI, LiDAR, Arduino, odometry and navigation readiness depend on separately verified hardware integration. Detection accuracy and end-to-end robot performance are unmeasured here. The software does not provide autonomous repairs. Network deployment requires reviewed HTTPS and credentials. External notification delivery, production operations and backup recovery must be validated for the deployment.

## Future improvements

Commission the existing Jetson services against frozen contracts. Evaluate models using a representative, consented dataset and report errors by defect type. Conduct resident and worker usability studies, improve accessibility, validate private-network deployment and recovery, and measure actual service outcomes before making performance or economic claims.
