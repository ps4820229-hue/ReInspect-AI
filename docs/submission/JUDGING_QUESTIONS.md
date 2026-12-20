# Difficult judging questions and answers

**What is actually working?** Four browser applications, property-scoped workflows, versioned maps, scheduling, evidence handling, the fleet abstraction and authenticated camera session software are implemented. Refer to the current test reports for the precise exercised cases. Physical integration is a separate validation stage.

**Where is the AI model?** Codex 1 develops the Jetson camera and inference service separately. This repository contains the integration contracts and receiving workflow, not a trained inspection model. We do not claim accuracy without an evaluated model and representative dataset.

**Is this a Qualcomm or Snapdragon project?** No. The specified edge computer is NVIDIA Jetson Orin Nano 8GB. No Qualcomm affiliation or Snapdragon implementation is claimed.

**Does the robot perform repairs?** No. Workers perform repairs. Fleet inspection and material transport interfaces support the workflow, with physical operation disabled in this software delivery.

**What happens when the camera disconnects?** The viewer expires stale imagery and reports unavailability. Sessions and publisher demand are bounded. Local inference has its own lifecycle and is not stopped by closing the viewer. Actual Jetson behavior still needs commissioning against the contract.

**Why is this better than messaging?** The product connects scoped complaints, assignments, evidence, decisions and resident updates in one history. Whether this improves service outcomes must be measured in a pilot; no comparative savings are claimed.

**Who can watch residents?** Live viewing requires an explicitly granted administrator or property manager, an active session and enforced privacy policy. Resident and worker roles are denied by the backend. Camera access and evidence permissions are separate. Policies need property approval before deployment.

**Can a recurring schedule move the robot unattended?** No. It creates reviewable requests. It neither approves missions nor bypasses physical commissioning or transport authority.

**How does this scale?** Records are property scoped, but the current supported architecture is single-host. Distributed operation needs further engineering and testing; we do not present logical scoping as demonstrated capacity.

**What existing work did you reuse?** The supplied ORBIT interface references informed selected shared components and visual patterns. EXISTING_WORK_DISCLOSURE.md identifies adapted components, original ReInspect work, third-party notices and ownership limitations.

**What does a passing test establish?** Only the stated software behavior in the stated environment. It does not establish camera image quality, model accuracy, localization reliability, safe robot movement or field usability.

**Who pays, and how much?** A property subscription and optional support are proposed. Pricing, costs, customers and commercial validation have not been established.

**What is the strongest remaining risk?** Reliable and privacy-preserving integration with actual hardware under network faults and stale telemetry. Commissioning, independent safety review and field evaluation are prerequisites to operational claims.
