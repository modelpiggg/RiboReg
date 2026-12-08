# Integration tests

PostgreSQL-specific queue integration tests are intentionally gated on a real PostgreSQL development instance. They must cover concurrent `SKIP LOCKED` claims, lease heartbeat/expiry, retry budget, idempotency collisions, cancellation recovery, fencing, and result commit races. SQLite is not a substitute. The current machine has no verified PostgreSQL instance; do not mark this suite passed until the user authorizes/provides the PostgreSQL instance and connection configuration.
