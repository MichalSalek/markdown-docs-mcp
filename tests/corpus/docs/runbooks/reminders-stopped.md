# Reminders are not being sent

## Check

Open the jobs page. When the oldest waiting job is older than ten minutes, the workers are down.

## Fix

Restart the workers. Jobs wait in the database, so none is lost. If a job failed five times, it stays on the jobs page
with its last error; repair the cause and press retry.
