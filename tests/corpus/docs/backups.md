# Backups

The database is copied every night at two and kept for thirty days. Copies are encrypted before they leave the
server.

## Restoring

1. Stop the workers, so that no reminder is sent twice.
2. Load the chosen copy into an empty database.
3. Point the service at it and start the workers again.

A restore was last rehearsed in March and took eleven minutes.

## What is not copied

Uploaded photos are not part of the nightly copy. The storage provider keeps deleted photos for fourteen days.
