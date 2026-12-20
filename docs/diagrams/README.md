# Architecture diagrams

Each diagram is supplied as an editable SVG and a 1600×1100 PNG. The diagrams use ReInspect's orange, ink and light-panel palette. White cards identify implemented software. Amber cards with dashed borders identify physical integration or field validation that remains pending. Arrows show the selected relationship or lifecycle, not evidence that a physical connection exists. The database diagram groups selected actual foreign-key relationships and labels their fields; it is not a complete schema dump.

1. [Complete ecosystem](01-complete-ecosystem.svg) · [PNG](01-complete-ecosystem.png)
2. [Jetson hardware](02-jetson-hardware.svg) · [PNG](02-jetson-hardware.png)
3. [Camera and local AI](03-camera-local-ai.svg) · [PNG](03-camera-local-ai.png)
4. [On-demand streaming](04-on-demand-streaming.svg) · [PNG](04-on-demand-streaming.png)
5. [LiDAR and mapping](05-lidar-mapping.svg) · [PNG](05-lidar-mapping.png)
6. [Resident complaint lifecycle](06-resident-complaint.svg) · [PNG](06-resident-complaint.png)
7. [Worker maintenance lifecycle](07-worker-maintenance.svg) · [PNG](07-worker-maintenance.png)
8. [Material delivery workflow](08-material-delivery.svg) · [PNG](08-material-delivery.png)
9. [Role-based permissions](09-role-permissions.svg) · [PNG](09-role-permissions.png)
10. [Database relationships](10-database-relationships.svg) · [PNG](10-database-relationships.png)

Rebuild from the repository root:

```sh
python3 scripts/build-architecture-diagrams.py
```

The authoring utility requires Pillow and the DejaVu Sans font files documented in its source. It reads no runtime database, opens no devices and performs no network operations. SVG text remains editable; the repository's Plus Jakarta Sans web fonts are used by the applications, while DejaVu Sans provides reproducible diagram rendering. See [QA record](QA.md).
