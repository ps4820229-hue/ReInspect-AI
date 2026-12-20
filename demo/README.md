# Repeatable fictional demonstration
Run the resident/manager scenario in `DEMO_GUIDE.md`. Demo controls change the virtual obstacle and evidence-quality faults; the simulator is the separate simulated observation producer. It sends the same `InspectionEvent` through the backend ingestion service; it never trains a model or emits physical commands.

Use separate browser tabs for Manager and Resident. Each application retains its own bearer token in sessionStorage; WebSocket authentication uses the first frame, not a URL token. Photographs remain authorization protected. Demo reset removes workflow records only, preserving generated accounts and configuration.
