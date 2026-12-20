# Recovered map import — verified deployment

Direct administrator URL: http://127.0.0.1:8790/admin/maps#recovered-map-library

The updated backend and all four application builds are deployed. The supplied ZIP matches SHA-256 `73b53a2548fc787939184f771a31efcf4e82229e7e1cbac3615091c575af66e2`; all 102 SHA256SUMS entries and the JSON manifest verify. Only the portable directory was imported.

All **19 genuine maps** are available in the private unassigned library. Source filenames, dimensions, resolution, origin and yaw match the portable originals. Full-preview pixels and all thumbnails were independently compared with the genuine PGM images. Repeating the exact import created zero records and skipped all 19 duplicate hashes. There are zero floor assignments and zero published map versions.

The actual Chrome browser passed **40 checks**, including all 19 individual previews, thumbnail loading, fullscreen, zoom, pointer panning, metric measurement, two-map comparison, deliberate floor-assignment safeguards, six desktop/tablet/mobile and light/dark layout combinations, and the genuine camera permission display. No JavaScript or HTTP errors occurred. The isolated browser workflow also passed 24 checks, including confirmed draft assignment. Existing draft station/waypoint editing and separate explicit publication were checked through isolated tests; no genuine map was edited or assigned to an unverified floor.

The application regression suite passed **683 tests**. Follow-up portable-import/camera checks passed 29 tests with overlapping coverage, and the private-packaging exclusion check passed. Frontend type checking and all four builds passed. The top-level repository pytest discovery also encounters separate Jetson publisher tests that require their own module path; the reported full application result uses `pytest tests`, without changing those hardware integration sources.

The live camera viewer now correctly displays **Camera connected** and **Viewing permission expired** using genuine hardware health and the existing expired grant. Streaming remains unavailable until a separately authorized grant and privacy-qualified publisher are ready. No permission was renewed and no viewing session was started.

Existing accounts, properties, floors, robot registration, integration bindings, camera policy/grants and settings matched their pre-update hashes after import and browser testing. Database integrity and foreign-key checks passed. The rollback backup is recorded in `verification/map-library/deployment.json`; all its manifest entries were rehashed. A consistent post-import private SQLite backup is retained with the detailed runtime evidence.

Genuine map data, catalogues and screenshots remain under private runtime storage. Git ignore and source-release collector/verifier rules exclude private map stores. Source collection and the existing four release ZIPs contain no matching recovered-map payloads. Those existing ZIPs predate this application update and were checked for privacy, not rebuilt here. No external publication occurred.

SLAM start/stop, verified pose/localization and physical navigation remain disabled or unverified. Navigation and delivery stations still require a legitimately associated, edited and explicitly published map. Previous Nav2 evidence is provenance, not fresh commissioning. No SSH access was needed or changed.

Detailed map-by-map checks and screenshots: `.runtime-map-library/operational-verification/` (private; excluded from distribution). Machine-readable non-sensitive summary: `verification/recovered-map-completion.json`.
