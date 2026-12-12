# A timeout after a successful write

**Question.** When the client times out waiting for a booking response, is retrying safe?

**Experiment.** The same cURL payload goes to the local FastAPI service in two modes. A test-only switch sleeps for two seconds after the original database transaction commits. The client stops waiting after 500 ms. A separate PostgreSQL connection checks for the saved row before the retry. The retry uses the same payload. One mode omits the operation key; the other repeats it.

**Observed.** Both first requests timed out. In unkeyed mode the retry returned HTTP 201 and there were two persisted rows. In keyed mode it returned HTTP 200 and there was one. The raw client output is in evidence/timeout.txt. The query result is in evidence/03_idempotency_audit.csv.

**Alternative explanations.** The immediate read from an independent database connection establishes that the first write committed. A unique appointment slot constraint could have hidden a duplicate; this benchmark ledger permits duplicates across attempts so that the write count is observable.

**Implementation.** A transaction-scoped advisory lock serializes writers with the same key. The mutation and original response are saved in one transaction. Repeating the operation returns the original booking ID. A key reused for a different request returns 409. Integration tests cover concurrent POST requests and replaying a PATCH against the same appointment ID.

**Reproduce.** Start the stack with ENABLE_TEST_FAULTS=1 and execute bash repro/timeout_after_commit.sh. The script supports Docker Compose and a native PostgreSQL instance via DATABASE_URL and psql. This HTTP experiment measures duplicate writes. Spoken confirmations are evaluated separately by the audio suite.
