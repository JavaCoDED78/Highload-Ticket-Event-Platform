# Specification Baseline

This kit is tailored to **Highload Ticket & Event Platform + AI Operations, Technical Specification v2.14** supplied in the conversation.

The key project facts reflected in the instructions are:

- Modular Monolith MVP with API Application and separate Worker Application runtime.
- Bounded contexts: Catalog, Inventory, Booking, Payment, Ticketing, Operations; MVP Fraud rules live inside Booking.
- PostgreSQL is the source of truth for Inventory and financial operations.
- Temporal orchestrates Saga; module-owned schemas hold business state.
- At-least-once delivery with idempotent processing; no end-to-end exactly-once claim.
- Inventory lifecycle separates `HELD`, `ALLOCATED`, and `SOLD`.
- Unknown capture does not release `ALLOCATED` inventory.
- Ticket issuance and validation are idempotent/atomic.
- Reconciliation is required and acts through owning module APIs.
- Kafka/CDC, Redis, notifications, Admission Control, ClickHouse, AI/pgvector, Kubernetes and HA are staged extensions, not blanket MVP requirements.
- Testing includes PostgreSQL and Temporal integration, concurrency, fault/recovery, E2E, k6, and architecture/contract checks.

This note is not a substitute for the full specification. Always inspect the latest repository copy and approved ADRs before acting.
