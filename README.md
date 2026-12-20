# ReInspect AI

**From inspection observations to accountable maintenance.**

[Live Website — INSERT LIVE WEBSITE URL](#live-website) · [Real AMR Demo Video — INSERT REAL AMR DEMO VIDEO URL](#real-amr-demonstration) · [System Architecture](#system-architecture) · [Project Documentation](docs/README.md)

ReInspect AI connects robot-assisted inspection data with property management, resident reporting and maintenance work. Four role-based dashboards share one backend, so observations can move through assignment, repair and human verification.

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![React](https://img.shields.io/badge/React-20232A?logo=react) ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00) ![WebRTC](https://img.shields.io/badge/WebRTC-333333)

> **Verified scope:** implemented web applications, inspection-event ingestion, maintenance workflows, map management and robot integration interfaces. Dated local reports record genuine Jetson health/LiDAR reception and brief browser camera playback. Model accuracy, end-to-end genuine defect evidence and autonomous physical navigation remain unverified. Physical dispatch is disabled in this public software profile.

## Project Overview

Building inspection often separates observations, complaints and repair records across different tools. Manual follow-up makes it difficult to see who owns a problem and whether it was resolved.

ReInspect AI brings those steps together. Its robot integration accepts inspection observations and sensor reports; administrators, managers, residents and workers use dedicated interfaces over shared property-scoped records. The project’s central contribution is the connection between inspection, evidence, operational review and maintenance accountability.

## Key Features

- **Four connected dashboards:** administrator configuration, manager oversight, resident reporting and worker tasks.
- **Inspection-to-maintenance workflow:** scoped observation/evidence ingestion, review, assignment, repair evidence and verification.
- **Live sensor integration:** timestamped equipment health and raw LiDAR reception with explicit unavailable/stale states.
- **Authorized camera viewing:** WebRTC signaling, expiring grants, viewing demand and freshness checks.
- **Mapping and mission preparation:** occupancy-map import, versioned storage, annotations, stations and validated navigation/patrol plans.
- **Operational records:** notifications, schedules and material delivery approval/receipt workflows.

These are software capabilities. A prepared mission or populated dashboard does not demonstrate safe robot movement.

## System Architecture

```mermaid
flowchart LR
    subgraph HW[Physical hardware and control boundary]
      H["AMR / Jetson Orin Nano 8GB"]
      S["USB camera + RPLIDAR A2M8"]
      C["External navigation / low-level control
Commissioning not established here"]
      S --> H
      C -. "physical interface" .-> H
    end
    subgraph AI[Edge integration]
      I["Existing external inference owner
Weights / training not bundled"]
      P["Camera publisher + sensor relay"]
      H --> I
      H --> P
      I -->|inspection observations| P
    end
    subgraph BE[Application backend]
      B["FastAPI
Scoped APIs + workflow services"]
      D[("SQLite via SQLAlchemy
Evidence + versioned map files")]
      P -->|authenticated reports / signaling| B
      B --> D
    end
    subgraph FE[User interfaces]
      W["React dashboards
Admin · Manager · Resident · Worker"]
      B <-->|REST / notification invalidation| W
      P -->|authorized WebRTC video| W
    end
    classDef hardware fill:#eef2f6,stroke:#64748b,color:#172033
    classDef ai fill:#f3e8ff,stroke:#9333ea,color:#172033
    classDef backend fill:#dcfce7,stroke:#16a34a,color:#172033
    classDef frontend fill:#dbeafe,stroke:#2563eb,color:#172033
    class H,S,C hardware
    class I,P ai
    class B,D backend
    class W frontend
```

The external inference block marks an integration boundary, not a bundled model. No model name or training pipeline can be verified from this source tree. See [architecture and implementation boundaries](ARCHITECTURE.md) and [AI model status](AI_MODELS.md).

## Real AMR Demonstration

**[Watch Real AMR Demo — INSERT REAL AMR DEMO VIDEO URL](#demo-video-placeholder)**

<a id="demo-video-placeholder"></a>

**Real hardware thumbnail: INSERT REAL AMR THUMBNAIL.** No physical robot image or video has been substituted with a generated image or simulation.

To activate the clickable thumbnail, add your actual hardware photo as `docs/media/real-amr-thumbnail.jpg`, then replace this placeholder with:

```markdown
[![Real ReInspect AI AMR](docs/media/real-amr-thumbnail.jpg)](INSERT_REAL_AMR_DEMO_VIDEO_URL)

[Watch Real AMR Demo](INSERT_REAL_AMR_DEMO_VIDEO_URL)
```

Replace the demo URL in the header and both links above. Describe only actions visibly demonstrated in your recording. The existing local acceptance report records health/LiDAR reception and brief camera playback; it does not verify autonomous traversal or crack detection.

## Core Working Mechanism

1. **Prepare the inspection context.** Administrators configure the property, robot, maps and stations. Navigation and patrol plans are validated in software; physical movement requires separately commissioned control and localization.
2. **Collect sensor reports.** A separately integrated Jetson service supplies health, camera and LiDAR data. The camera reference supports a shared acquisition owner rather than starting a second inference pipeline.
3. **Receive AI analysis.** The external AI integration can publish versioned inspection observations and evidence. This repository does not contain the model weights, training pipeline or verified evaluation results.
4. **Review potential defects.** The application stores incoming observations for authorized review. Crack/defect categories and accuracy must be established by the actual inference owner; the API schema alone is not proof of detection.
5. **Coordinate maintenance.** Backend workflows connect findings and resident complaints to assignments, worker progress, repair evidence and human verification. Records remain scoped to the correct property and role.
6. **Visualize results.** Dashboards show workflow state, maps, sensor health and authorized camera sessions. Missing or stale measurements remain explicit.

## Core Project Files

| File / Module | Purpose | Importance |
|---|---|---|
| **[backend/app/main.py](backend/app/main.py)** | FastAPI entry point, authentication and router assembly. | Core |
| **[backend/app/passive_ai_v2.py](backend/app/passive_ai_v2.py)** | Receives scoped AI observations and protected evidence; does not run a model. | Core |
| **[ai-integration/example-publisher.py](ai-integration/example-publisher.py)** | Example inspection-event publisher for integration development. | Supporting |
| **[integrations/camera-publisher/shared_pipeline.py](integrations/camera-publisher/shared_pipeline.py)** | Shares camera acquisition between the existing inference owner and viewing branch. | Core |
| **[integrations/camera-publisher/publisher.py](integrations/camera-publisher/publisher.py)** | Camera publisher reference and viewing-demand lifecycle. | Core |
| **[backend/app/control_api.py](backend/app/control_api.py)** | Robot-control API with physical-operation guards. | Core |
| **[backend/app/navigation_planning.py](backend/app/navigation_planning.py)** | Validates navigation and patrol plans; does not establish physical autonomy. | Core |
| **[backend/app/integration_sensors_v2.py](backend/app/integration_sensors_v2.py)** | Receives device health, raw LiDAR and localization reports. | Core |
| **[backend/app/inspection_maintenance.py](backend/app/inspection_maintenance.py)** | Connects inspection findings to maintenance review and work. | Core |
| **[backend/app/models.py](backend/app/models.py)** | Relational property, robot and workflow records. | Core |
| **[backend/app/map_storage.py](backend/app/map_storage.py)** | Versioned occupancy-map bundle storage. | Core |
| **[admin-app/src/main.tsx](admin-app/src/main.tsx)** | Administrator application entry point. | Core |
| **[manager-app/src/ProductionManager.tsx](manager-app/src/ProductionManager.tsx)** | Manager dashboard and operational workflows. | Core |
| **[shared/ui/LiveCameraViewer.tsx](shared/ui/LiveCameraViewer.tsx)** | Authorized live camera viewing and frame freshness display. | Core |
| **[scripts/start-local.sh](scripts/start-local.sh)** | Starts and checks the local application deployment. | Supporting |

A model-training pipeline and low-level Arduino controller are **not present in this public application source tree**. See the [complete file reference](docs/FILE_REFERENCE.md) for the remaining files.

## Repository Structure

```text
ReInspect-AI/
├── README.md                      # Two-minute project overview
├── backend/
│   ├── app/                       # APIs, access checks and workflow services
│   └── alembic/versions/           # Database migrations
├── admin-app/src/                  # Configuration, maps and diagnostics
├── manager-app/src/                # Inspection and maintenance oversight
├── resident-app/src/               # Issue reporting and request tracking
├── worker-app/src/                 # Assignments and repair progress
├── shared/
│   ├── contracts/                 # Versioned integration schemas
│   └── ui/                        # Shared camera, sensor and workflow components
├── integrations/camera-publisher/  # Reference camera publisher and tests
├── ai-integration/                # Example event publisher, not model training
├── fleet-adapter/                  # Fleet integration/replay interface
├── simulator/                     # Isolated development simulation
├── deployment/                    # Deployment templates
├── desktop/                       # Linux and Windows client packaging
├── mobile/android/                # Android client wrapper
├── scripts/                       # Setup, startup and packaging utilities
├── tests/                         # Backend and JavaScript regression checks
├── docs/                          # Guides, contracts and architecture diagrams
└── FINAL_SUBMISSION/               # Competition narrative and supporting material
```

## Run Locally

See [installation](INSTALLATION.md) for prerequisites and initialization details. From the project root on Linux with Python 3.10+, Node.js 22 and npm:

```bash
chmod +x scripts/*.sh desktop/*.sh desktop/reinspect
bash scripts/setup.sh
.venv/bin/python scripts/init-workspace.py
./scripts/start-local.sh
```

Initialization creates an empty property and prompts for a new manager password. It refuses existing databases. For an existing installation, use only the start command. Administrator provisioning is explicit; no shared default password or operational database is distributed.

Open [administrator](http://127.0.0.1:8790/admin/), [manager](http://127.0.0.1:8790/manager/), [resident](http://127.0.0.1:8790/resident/) or [worker](http://127.0.0.1:8790/worker/). Local startup does not start physical robot services.

## Live Website

**INSERT LIVE WEBSITE URL** — no verified publicly hosted website URL was found in the inspected project documentation. Local dashboard addresses above are development/deployment entry points.

## Documentation and Verification

- [Documentation index](docs/README.md) · [Complete file reference](docs/FILE_REFERENCE.md)
- [API documentation](API_DOCUMENTATION.md) · [Database schema](DATABASE_SCHEMA.md)
- [Hardware specification](HARDWARE.md) · [Commissioning](HARDWARE_COMMISSIONING.md)
- [Latest integration gaps](FINAL_INTEGRATION_GAPS.md) · [Dated live integration observations](LIVE_INTEGRATION_ACCEPTANCE.md)
- [Testing](TESTING.md) · [Security](SECURITY.md) · [Deployment](DEPLOYMENT.md)
- [Competition submission](FINAL_SUBMISSION/README.md) · [Existing-work disclosure](EXISTING_WORK_DISCLOSURE.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

Reports preserve the conditions and dates of earlier tests. Their results are not fresh hardware tests or model benchmarks. Current acceptance limits take precedence over older aspirational descriptions.
