# Portable integration connection guide

This public distribution intentionally excludes actual deployment addresses, account bindings, public trust anchors, private credentials and the operator deployment receipt. Existing installations must keep their current private connection configuration. The active integration handoff is a separate operator artifact and was not changed by this export.

Read [v2 integration](docs/JETSON_INTEGRATION_V2.md), [API contracts](API_DOCUMENTATION.md), [camera contract](JETSON_CAMERA_STREAM_CONTRACT.md), [deployment](DEPLOYMENT.md) and [hardware commissioning](HARDWARE_COMMISSIONING.md). Provision trust and scoped identities independently for each installation. Never reuse another deployment's host keys, certificates or access credentials. No tunnel or hardware service is activated by source installation.
