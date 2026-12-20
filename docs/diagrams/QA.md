# Diagram verification

20 December 2026. Generated ten SVG and ten PNG files using `python3 scripts/build-architecture-diagrams.py`. All SVG files parsed as XML; all PNG files decoded and verified at 1600×1100. All 90 cards were checked with the same font metrics used to render PNGs: every title and body line fits the 416-pixel available text width. A contact sheet of all ten rendered PNGs was visually inspected after correcting arrow relationships and the pending-state border treatment.

Source relationships were reviewed against `backend/app/models.py`, `delivery.py`, `scheduling.py`, the camera publisher contract and current architecture/mapping documents. The database figure intentionally selects relationship groups rather than attempting an unreadable complete schema. The diagrams establish documentation consistency, not physical hardware readiness.
