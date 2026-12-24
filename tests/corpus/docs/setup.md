---
title: Local setup
---

You need Docker and about two gigabytes of free disk space.

# Local setup

## First start

Copy the example settings, start the containers and load the demo data:

```sh
cp .env.example .env
# The database needs a moment before the first migration.
docker compose up -d
make migrate seed
```

The member page answers on port 8080. Sign in as `anna@example.org`; the password is in `.env.example`.

## Running the tests

`make test` runs the unit tests in about ten seconds. `make test-all` also starts a real database and takes three
minutes. Run it before you open a pull request that touches a migration.

## Resetting the database

`make reset` drops the local database and loads the demo data again. It refuses to run when `APP_ENV` is
`production`.
