# Worker application architecture

The separately built `/worker/` React application shares the established ReInspect typography, themes, authenticated API client, multiline ORBIT selection controls, property records, evidence storage and resident notification patterns. Its five destinations are Home, Tasks, History, Alerts and Profile. It never imports the industrial project at runtime.

`Technician` is the worker identity. `user_id` and the property-scoped employee ID prevent duplicate worker directories. An existing technician can receive an invitation without creating another person. `Membership` governs approval, expiry and suspension. `Assignment` retains offers and prior attribution; `WorkerUpdate` stores immutable attributed progress and repair evidence. `SupportRequest` holds material, assistance, clarification and reassignment requests. `ReinspectionRequest` records the verification decision and eligibility reasons.

A worker can act only on their current assignment in an approved property. Actions require both assignment and work-order revisions. User-bound idempotency keys fingerprint the complete validated submission. Completion records repair work; it cannot verify or close a work order. Independent manager inspection records VERIFIED, then the established manager closure action records CLOSED. Private locations and repairs that object detection cannot certify use human review. Physical execution is disabled.

Backend modules: `worker_access.py` (invitation, contact and membership), `worker_api.py` (owned work, support, evidence, profile and inbox), `worker_services.py` (assignment attribution, notifications, availability, eligibility and real-deadline reminders). The resident application receives sanitized work-order progress and completion evidence through its existing request API.

Text drafts are scoped to user, assignment and action. Explicit sign-out removes drafts. Service workers cache public application assets only, never authenticated API responses, evidence or tokens. Text can survive reconnection; unattached image files may need to be selected again. No GPS, payroll, attendance, procurement or robot controls are included.
