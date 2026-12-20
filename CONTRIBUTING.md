# Contributing

Continue the existing four-application architecture and keep changes focused. Read INSTALLATION.md, ARCHITECTURE.md, SECURITY.md, TESTING.md and EXISTING_WORK_DISCLOSURE.md before proposing work. Resolve ownership and licence questions before redistributing supplied reference code.

## Local changes

Use a branch and a recoverable checkpoint. Keep original industrial reference materials unchanged. Install through the documented setup scripts, select isolated runtime storage and avoid genuine account or operational records in tests. Do not commit credentials, private databases, uploaded evidence, runtime logs, dependency caches or unrelated archives.

The Jetson publisher contract and current authentication/integration interfaces are frozen for the separate integration work. Preserve compatible field names, routes, semantics and schema versions. Propose contract changes for explicit coordinated review; do not silently regenerate a different interface or alter a publisher dependency while preparing UI changes.

## Validation

Run the focused tests that exercise the changed behavior, TypeScript checks for frontend changes and the documented build. Use actual browser inspection for visible changes, including light/dark appearance, narrow layouts and English/Tamil where supported. Test stale, empty, offline and denied states. Report actual commands and outcomes, and separate isolated fixture results from physical validation.

## Pull requests

Explain the user-visible problem, resulting behavior, validation and remaining limits. Include appropriate screenshots without personal data. Note migrations, rollback requirements and any scope/access changes. Keep existing map histories, evidence references and workflow invariants intact. Do not claim hardware measurements or AI accuracy from simulated records.

## Security and hardware

Report vulnerabilities privately to the project owner; do not publish credentials or exploit details in a public issue. Follow SECURITY.md. Never enable physical movement, open cameras, modify Jetson services, flash firmware or expose a listener externally as part of routine tests. Hardware commissioning requires a separately reviewed plan. Do not push or publish externally without the owner's approval.
