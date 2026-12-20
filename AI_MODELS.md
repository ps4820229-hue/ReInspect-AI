# AI models and inspection evidence

The Jetson camera and AI service is developed independently by Codex 1. **This repository does not bundle or train an inspection model and does not establish model accuracy.** The specified edge computer is NVIDIA Jetson Orin Nano 8GB; no Qualcomm affiliation or Snapdragon implementation is claimed.

## Implemented software boundary

The backend accepts the existing versioned inspection events and protected evidence through authenticated, scoped interfaces. It connects observations to maintenance work and preserves review/verification gates. The simulator and isolated tests can exercise those paths with explicitly identified synthetic fixtures; those fixtures are not model evaluation results.

Live camera viewing uses the separate frozen publisher contract. Its optional detection overlays require metadata associated with the actual transmitted frame. Missing timestamps, clock alignment or RTP association must not be replaced with guessed values. Stopping viewing must not stop authorised local inference. The application does not create a second inference pipeline.

## Model facts that require the integration owner's evidence

Before claiming operational AI capability, record the actual model name/version, licence, task classes, weights provenance, training-data permissions, preprocessing, runtime, confidence thresholds and hardware resource settings. Report evaluation dataset provenance, per-class precision/recall, false positives, false negatives and inference latency under the intended workload. None of these are inferred from an API response schema.

Evaluation must include lighting changes, occlusion, motion blur, privacy masks and relevant property conditions. Validate that observations, evidence timestamps, map references and robot identity remain associated through reconnects. A detection is an observation for review, not proof that an issue exists or a repair succeeded.

## Deployment limitations

Physical inference readiness and camera image quality remain independently unverified in this submission. No statistics, autonomous repair achievements or model superiority are claimed. Human review remains part of the maintenance workflow. See [current remaining blockers](REMAINING_BLOCKERS.md) and [existing-work disclosure](EXISTING_WORK_DISCLOSURE.md).
