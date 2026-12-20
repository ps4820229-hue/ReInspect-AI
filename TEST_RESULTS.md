# Test results index

| Scope | Recorded result | Detailed evidence |
| --- | --- | --- |
| Backend workflows, authorization, contracts and persistence | 125 passed; 0 failed; 45.59s | `docs/backend-pytest-results.xml`, `docs/BACKEND_QA.md` |
| Resident draft/idempotency regressions | 12 passed | `tests/resident-draft.test.cjs` |
| Live-route geometry regressions | 14 passed | `verification/map-route-progress-test.tap` |
| Fresh independent staged source installation | 30 checks passed | `verification/portable-install.json` |
| Actual ZIP extraction, fresh setup and workflow | 512 file hashes verified; 32 checks and 26 Node regressions passed | `verification/archive-install.json`, `PORTABILITY_TEST.md` |
| Actual post-redesign browser workflow | Complaint through reopening, fresh verification, manager closure and resident feedback passed | `verification/browser-workflow-results.json` |
| Type checking / both production builds | Passed after latest UI refinements | `npm run typecheck`, `npm run build` |
| Reference archive preservation | All 3 match baseline SHA256 | `verification/reference-integrity.json` |

Run the automated checks from the extracted project after setup:

```bash
npm run typecheck
npm run build
.venv/bin/python -m pytest tests -q --junitxml=docs/backend-pytest-results.xml
node --test tests/resident-draft.test.cjs tests/map-route-progress.test.cjs
```

The backend tests use temporary databases and deterministic virtual ticks. The draft suite tests source helpers without a browser. The first install report records an independent source copy; the subsequent archive-install report records an actual ZIP extraction and fresh setup. Final code/build bytes match the exercised extracted install. An offline first dependency install is not claimed. Settings' isolated browser findings are retained in `verification/settings-browser-results.json` and `docs/SETTINGS_EDITION.md`; intermediate responsive findings must be read alongside the consolidated visual report.

The browser flagship involved fictional request RQ-49A6F1 and work order TK-8A49AE. Detailed functional scope and limitations are in `FUNCTIONAL_TEST_RESULTS.md`. The final visual matrix covered 252 page/theme/viewport combinations with no remaining page-level overflow; see `VISUAL_QA_REPORT.md`. A reproducible 17-step walkthrough is in `DEMO_GUIDE.md`.

One Starlette/AnyIO deprecation warning remains. No physical robot operation, external camera-model validation, production load, full accessibility certification or deployed TLS verification was performed. See `KNOWN_LIMITATIONS.md`.
