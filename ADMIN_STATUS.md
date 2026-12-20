# Administrator status

The prior missing-administrator audit finding is superseded by the current implementation. A separate protected administrator workspace now exists at `http://127.0.0.1:8790/admin/`, with Maps at `/admin/maps`. It shares the integrated backend origin and selected database with the manager, resident and worker applications.

Administrator access requires a distinct `admin` account and active property membership, provisioned explicitly through `scripts/provision-admin.py`. A manager login or UI role selection cannot grant administrator permissions. No default administrator credential is shipped in the source archive.

Mapping import, draft checkpoints/stations and orientation, save/reload, immutable publication to managers, exact-revision workflow configuration/validation and five independent settings groups are implemented. Inventory, requests, audit reports and account directory expose actual scoped records. Hardware actions are consistently disabled. See `ADMIN_IMPLEMENTATION.md` and `ADMIN_TEST_RESULTS.md` for exact functionality, tests and limits.

Global tenant administration, billing, impersonation, live mapping/SLAM, physical localization and robot dispatch remain unimplemented. Metadata-only settings are labelled as policy records and never represented as an active hardware connection.
