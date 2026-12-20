# Cross-application integration

All current applications use one authoritative origin and the same backend:

| Application | Current URL |
| --- | --- |
| Administrator | http://127.0.0.1:8790/admin/ |
| Manager | http://127.0.0.1:8790/manager/ |
| Resident | http://127.0.0.1:8790/resident/ |
| Worker | http://127.0.0.1:8790/worker/ |
| API reference | http://127.0.0.1:8790/api/v1/docs |

The authoritative local property workspace is `.runtime-production/reinspect.db` inside this project. Its initial property name is **Property workspace**. Port 8787 is an earlier, separate workspace in `.runtime/reinspect.db`, initially named **Zynk Campus**. Opening a resident page on 8787 alongside manager and worker pages on 8790 compares different databases. These records are preserved separately; no merge or deletion is performed. Property names are actual configuration, not a client display substitution.

The applications call same-origin `/api/v1` routes. Their compiled assets must all come from the same source release. No industrial-source absolute path is a runtime dependency. The industrial archives remain reference material.

## Unified Linux startup

After installing the dependencies and provisioning the documented property workspace, run from the extracted project:

```bash
./scripts/start-reinspect.sh
```

The script selects `.runtime-production`, port 8790 and loopback binding; runs the normal migration/start command; disables physical dispatch, live connections and simulation; and serves all four applications. It refuses an absent selected database instead of silently copying another workspace. It does not bootstrap or merge databases. `REINSPECT_RUNTIME`, `DATABASE_URL` and `REINSPECT_PORT` can explicitly select another already provisioned isolated workspace.

For a stop command targeting this same workspace:

```bash
REINSPECT_RUNTIME="$PWD/.runtime-production" REINSPECT_PORT=8790 .venv/bin/python scripts/manage.py stop
```

Before migration, take a consistent SQLite backup and preserve associated uploaded evidence. Do not replace either existing database with test fixtures. A fresh installation follows the main deployment/bootstrap instructions before this startup command.

## Simultaneous role sessions

Each application stores its opaque bearer session under a distinct role-specific `sessionStorage` key. It sends `X-ReInspect-Application` and uses `credentials: omit`; a cookie written by another tab cannot sign in a role application. Login includes the intended application, which the server checks before creating a session. Wrong-role login creates no session and changes no cookie. Every application request must have its own bearer token with the correct server-owned role. Logging out revokes that token only. The API retains compatibility for explicit legacy cookie clients; cookie-authenticated mutations require matching same-origin Origin/Referer provenance.

Use separate browser profiles or private-window sessions for independent people, particularly when testing more than one resident or worker. Separate role tabs can coexist safely on the current origin. Never copy one role's token into another role's storage. Password recovery, account suspension and explicit password changes revoke the affected user's sessions according to the existing security workflow.

## Membership and contact verification

New resident and worker memberships use `access_policy=approval_required`. Property data is accessible only when membership is active, unexpired, contact verification is recorded, and manager approval identity and timestamp are recorded. Pending users can authenticate to their own onboarding/profile/password routes; they cannot read property tasks, requests or workspace data. Legacy manager-created resident accounts also start pending contact verification. The local account naming script does not certify contact ownership.

Migration `c126d1900009` preserves explicitly identified pre-existing active memberships as `legacy_existing`. These have no approval metadata, submitted invitation or explicit local-account-creation audit record. This preserves historical access without inventing contact-verification evidence. Accounts created through invitations or explicit local provisioning remain subject to approval. An active required-policy row with missing verification is normalized to `pending_contact`; a verified row without approval becomes `pending_approval`. No users, complaints, work orders or evidence are deleted. Invitations and subsequent reactivation use the required policy.

The profile clearly distinguishes a legacy account whose contact evidence was never recorded from a newly pending contact. A manager must independently verify contact before approving new access. Email codes require configured SMTP; unavailable delivery is not presented as successful verification. SMS and physical device identity verification remain external integration requirements.

## Verification evidence

`tests/test_access_integration_audit.py` checks wrong-role login side effects, cross-tab cookie fallback rejection, three independent role sessions, scoped logout, cookie mutation origin protection, approval/contact/expiry gating, preserved explicit legacy access and legacy account-creation bypass prevention. These are isolated HTTP/database tests, not browser session claims. The final test report records the completed run counts. The visual/browser audit is recorded separately by the coordinating audit.

Administrator access now uses its own server-enforced role and property membership. Explicit local provisioning never converts another role. Administrator settings, maps and workflow routes share the same database without bypassing manager/resident/worker guards. Migration0010 adds versioned administrator tables; see ADMIN_IMPLEMENTATION.md and verification/admin/live-upgrade.json.
