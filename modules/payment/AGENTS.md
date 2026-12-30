# Payment Module Instructions

- Payment owns payment attempts, provider operations, PSP adapter/emulator, webhook Inbox, payment idempotency, cancellation intents, and append-only double-entry Ledger.
- Model authorize, capture, void, and refund as separate stable operations with their own IDs, request hashes, provider references, amounts/currencies, and statuses.
- Treat timeout, lost response, or process crash after sending as `UNKNOWN` until status inquiry/webhook/reconciliation establishes the result.
- Webhook processing: verify original bytes/signature and replay window; durably save a unique provider event to Inbox before returning success; process asynchronously and idempotently; write Payment state and Outbox in one local transaction.
- Older or out-of-order webhooks must not regress operation state or duplicate Ledger postings.
- `void` intent for an unknown authorize must remain durable and execute if a late success is confirmed.
- Never make Payment depend on Booking internals or update Booking tables. Return results through the agreed Outbox/relay contract.
- Ledger entries are append-only; every posted transaction balances by currency; corrections use compensating entries. Use integer minor units and currency metadata, never floating point.
- Bound PSP concurrency and rate; do not let retries or mass refunds overload the provider or database.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
