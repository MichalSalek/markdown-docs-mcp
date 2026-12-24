# 1. PostgreSQL as the only database

## Status

Accepted

## Context

Reservations must not overlap. Checking this in application code fails when two members click at the same moment.

## Decision

We keep all data in PostgreSQL and let an exclusion constraint reject overlapping reservations.

## Consequences

The rule holds no matter which process writes. We cannot move to a database without exclusion constraints.
