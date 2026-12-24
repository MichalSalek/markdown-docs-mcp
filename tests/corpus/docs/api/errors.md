# API errors

Every error has a stable code and a message for a person.

| Code | HTTP status | Meaning |
|---|---|---|
| `tool_taken` | 409 | Somebody else holds the tool on one of the chosen days |
| `deposit_missing` | 402 | The deposit was not paid within thirty minutes |
| `member_suspended` | 403 | The account is suspended because of an overdue tool |
| `limit_reached` | 429 | More than sixty requests in one minute |
| `extension_refused` | 409 | The reservation was already extended once or somebody is waiting |

A client may repeat a request that failed with `limit_reached` after the time given in the `Retry-After` header.
