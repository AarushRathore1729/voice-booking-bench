# Two callers, two valid keys, one slot

The earlier retry experiment checked whether a single operation survived a lost response. Two different callers present a second problem. Each is entitled to a unique operation key, so locking either key leaves the other request free to commit.

## Test design

The Python harness starts eight clients at a barrier for each slot. Each has a fresh run ID, phone and operation key. The control preserves independent ledger behavior. The protected arm shares a calendar UUID across callers. Both arms submit the same schedule of 100 distinct instants to the FastAPI endpoint. This is a controlled HTTP workload with 1,600 initial requests. It has no speech stage.

[The SQL audit](../sql/10_calendar_races.sql) groups requests by batch, policy and round. It cross-checks HTTP responses, distinct keys, requested timestamps and persisted rows. The control accepted all 800 requests. The protected calendar accepted exactly one per round and returned 700 conflicts. Both arms recorded zero inconsistent rounds. See [the export](../evidence/10_calendar_races.csv).

## Why the fix works

A partial unique index on calendar and timezone-aware start time arbitrates competing inserts in PostgreSQL. Runs that omit a calendar retain replay isolation. The API reads the calendar from the run record. A nested transaction creates a savepoint for the booking change. On a collision the API rolls back that change, inserts the conflict audit record and returns HTTP 409. A rejected PATCH retains the previous booking.

An operation key still protects retries. The service first checks a prior receipt under an advisory lock, so replaying a successful operation returns its original booking ID even when the slot is occupied. A different request using the same key gets a separate conflict response.

The invariant covers equal start times on one calendar. Overlapping appointments of different durations would require interval constraints. Anonymous benchmark runs intentionally remain isolated. [Integration tests](../tests/test_postgres.py) cover distinct-key races, retrying a winner, equivalent UTC offsets, failed reschedules and calendar isolation.
