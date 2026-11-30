# Week 6 concurrency check

## Race in SignalQ

Two staff members can click **Call Next** at the same time. Without a row lock, both requests can select the same first waiting ticket. Both staff members could then call the same customer.

The `call_next()` function in `queries.py` uses `with_for_update(skip_locked=True)`. The first request locks the oldest waiting ticket. The next request skips that ticket and selects the next one. The function changes the ticket status and commits the transaction.

The row lock protects the Call Next action. The `unique_active_ticket_per_user` constraint protects a different race. It stops one customer from getting two active tickets.

## Test setup

Both terminals used service ID `1`. At least two tickets were waiting for that service.

```sql
BEGIN;
SELECT id
FROM tickets
WHERE service_id = 1 AND status = 'waiting'
ORDER BY created_at, id
LIMIT 1
FOR UPDATE;
```

## Test 1: `FOR UPDATE`

Terminal A selected ticket `19`. Terminal B ran the same query and waited for A to release the row lock. After A committed, B selected ticket `19`. Both terminals then committed.

![Terminal B waits for Terminal A to release ticket 19](screenshots/for_update_1.png)

![Both terminals select ticket 19 and commit](screenshots/for_update_2.png)

## Test 2: `FOR UPDATE SKIP LOCKED`

Both terminals ran this query. Terminal B ran it before Terminal A committed.

```sql
BEGIN;
SELECT id
FROM tickets
WHERE service_id = 1 AND status = 'waiting'
ORDER BY created_at, id
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

Terminal A selected ticket `19`. Before A committed, Terminal B ran the query with `SKIP LOCKED`. B did not wait. It skipped ticket `19` and selected ticket `20`. Both terminals then committed.

![The terminals select different tickets with SKIP LOCKED](screenshots/skip_locked_1.png)

![Both terminals commit the SKIP LOCKED test](screenshots/skip_locked_2.png)

