# 4. Background jobs in the database

## Status

Accepted, replaces decision 2

## Context

We lost forty reminders when Redis restarted during an upgrade.

## Decision

Jobs are rows in a PostgreSQL table. Workers take them with `SELECT ... FOR UPDATE SKIP LOCKED`. A job is written in
the same transaction as the reservation it belongs to.

## Consequences

No separate queue to operate. Throughput is limited to a few hundred jobs per second, far above our needs.
