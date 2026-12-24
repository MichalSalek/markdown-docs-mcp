# 2. Redis for background jobs

> **Status:** superseded by decision 4.

## Decision

Reminders and e-mails are queued in Redis, so that a slow mail server does not block the member page.

## Consequences

One more service to run and to monitor. A job is lost when Redis restarts before it is processed.
