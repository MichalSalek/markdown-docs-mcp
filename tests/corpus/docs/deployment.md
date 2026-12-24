# Deployment

## Releasing

Every merge to `main` builds an image. A release is a tag: pushing `v2.4.0` deploys that image to production after
the smoke tests pass on staging.

## Rolling back

Deploy the previous tag again. Migrations are additive, so an older image runs against a newer schema. Never roll the
database back by hand.

## Secrets

Secrets live in the host's credential store and reach the container as environment variables. A secret that was
printed in a log is rotated the same day.
