# Architecture diagrams

The following existing project figures are included as both editable SVG and PNG. White cards describe implemented software; amber dashed cards identify physical integration or field validation. An arrow describes a relationship, not proof that hardware is connected. The database figure selects important relationships rather than claiming to show every table.

![ReInspect ecosystem](architecture/01-complete-ecosystem.png)

| Figure | Editable source | Image |
| --- | --- | --- |
| Complete ecosystem | [SVG](architecture/01-complete-ecosystem.svg) | [PNG](architecture/01-complete-ecosystem.png) |
| AMR and Jetson hardware | [SVG](architecture/02-jetson-hardware.svg) | [PNG](architecture/02-jetson-hardware.png) |
| Camera acquisition and local AI | [SVG](architecture/03-camera-local-ai.svg) | [PNG](architecture/03-camera-local-ai.png) |
| On-demand streaming | [SVG](architecture/04-on-demand-streaming.svg) | [PNG](architecture/04-on-demand-streaming.png) |
| LiDAR and mapping | [SVG](architecture/05-lidar-mapping.svg) | [PNG](architecture/05-lidar-mapping.png) |
| Resident complaint lifecycle | [SVG](architecture/06-resident-complaint.svg) | [PNG](architecture/06-resident-complaint.png) |
| Worker maintenance lifecycle | [SVG](architecture/07-worker-maintenance.svg) | [PNG](architecture/07-worker-maintenance.png) |
| Material delivery lifecycle | [SVG](architecture/08-material-delivery.svg) | [PNG](architecture/08-material-delivery.png) |
| Role permissions | [SVG](architecture/09-role-permissions.svg) | [PNG](architecture/09-role-permissions.png) |
| Selected database relationships | [SVG](architecture/10-database-relationships.svg) | [PNG](architecture/10-database-relationships.png) |

These figures were reused from `docs/diagrams/`, where source generation and visual QA are documented. The additive v2 receiving boundary is further described in the technical companion: raw LiDAR and attributed localization reports do not verify physical transforms, and passive observations do not create movement authority or automatically resolve maintenance work. The figures are conceptual views and do not enumerate every later v2 table or endpoint.
