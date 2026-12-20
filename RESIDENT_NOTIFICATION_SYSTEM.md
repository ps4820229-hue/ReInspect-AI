# Resident notification system

The visible navigation label is **Alerts**; the page title remains **Notifications**. The inbox provides a numerical unread count, all/unread filtering, individual read/unread actions through an accessible menu, mark-all-read, individual deletion, touch swipe deletion, multi-select deletion, clear-all confirmation and a 30-second undo window. Items group by Today, Yesterday and Earlier and link to the resident's own request.

`GET /api/v1/resident/notifications` returns the authenticated resident's undeleted notifications for active, unexpired memberships. `POST /api/v1/resident/notifications/actions` accepts `read`, `unread`, `read_all`, `delete`, `clear_all` or `undo`, with `ids` or a deletion `batch` where required. Ownership is verified before any mutation; an unknown/foreign ID rejects the operation.

Deletion writes `deleted_at` and `delete_batch`. Undo clears those fields within 30 seconds. Complaints, work orders, resident/manager messages, photographs and audit logs are independent records and are never deleted by inbox dismissal. The existing notification API also excludes dismissed records.

A unique `(user_id,event_key)` constraint and stable event IDs prevent repeated ingestion of the same event. Ticket transitions use the persisted history ID and complaint ID; manager replies use their message ID; request receipts use their complaint ID; announcements use their announcement ID. A genuinely later event gets its own ID. Old notifications without titles derive a meaningful title from their existing message.

Resident messages are stored independently of notifications. Manager replies remain visible in the request conversation after the notification is dismissed. No email, SMS, browser push or background notification delivery is claimed. The in-app inbox polls while open; existing websocket invalidations remain supported. Notification preference is stored for future external delivery integration and does not erase the operational inbox.
