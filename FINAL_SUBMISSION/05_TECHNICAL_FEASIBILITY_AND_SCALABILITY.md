# Technical feasibility and scalability

## Implemented software

Four React/TypeScript applications share a FastAPI backend, SQLAlchemy persistence and Alembic migrations. The implementation includes property-scoped access, maintenance and material workflows, map versions, finite recurring requests, private evidence, notification records, a simulator and fleet adapters. Versioned Jetson extensions receive explicitly authorised telemetry, passive sensor reports and inspection evidence. Camera session software uses authenticated signaling and video-only WebRTC integration boundaries.

The source includes dependency declarations and startup utilities. Earlier clean-extraction tests installed independent dependencies, built all four applications, created an empty database and served the application entry routes. The final release validation report must be checked for the newly packaged artifacts; previous results are recorded evidence rather than a substitute for that check.

## Hardware feasibility boundary

The specified edge computer is NVIDIA Jetson Orin Nano 8GB with a FINGERS 1080 Hi-Res USB webcam. One acquisition owner is intended to feed local inference and a demand-controlled video branch. LiDAR and localization are separate read-only receiving contracts; accepting raw points does not prove map alignment.

Codex 1 owns physical Jetson integration independently. The competition materials do not establish its latest connectivity state. Physical AI accuracy, true capture-time accuracy, encoder/odometry quality, calibrated transforms, private media reachability, navigation and cargo performance remain acceptance work. No RealSense dependency is required.

## Current deployment envelope

The supported application arrangement is one backend host, SQLite storage, configured private files and built browser applications. Logical property scoping is implemented. Multi-host throughput and large-property capacity have not been benchmarked.

## Scaling work that remains

1. Define expected properties, concurrent users, sensor rates and evidence retention.
2. Benchmark the actual deployment with representative requests and fault conditions.
3. Select and test a production database and private object storage before migrating from the current local arrangement.
4. Coordinate scheduled work, leases and cleanup across processes before adding backend workers.
5. Add operational monitoring, capacity alarms and tested recovery procedures.
6. Independently review authentication, tenancy isolation, privacy and Internet exposure.

Scaling should follow measured bottlenecks. Adding property records or reproducing the interface does not demonstrate distributed reliability. Hardware bandwidth and inference load also need on-device measurement; the 640×480, up-to-15-FPS viewing profile is a configured target, not a performance result.
