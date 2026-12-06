# SignalQ: Week 6 Report

## 1. Title Details

| Item | Details |
| --- | --- |
| **App name** | SignalQ |
| **Setting** | Telecom service center (SIM registration, SIM replacement, line activation, postpaid and fiber applications, bill payment, technical support) |
| **Full name** | Lex Ian G. Cabasag |
| **Student ID** | 2024-0480 |
| **Section** | CS3B |
| **Date** | December 2, 2026 |
| **Pull request** | [Week 6 pull request](https://github.com/codex-coderex/ccc181/pull/6) |

## 2. Plan

In Week 6, I added database queries and reports for customers and staff, then built a REST API for the same queue. The queries show the requested service beside each active ticket, calculate a customer's place in line, and summarize ticket outcomes. See the [Week 6 plan](plan.md) and the [API documentation](../api.md) for the requirements and endpoint details.

## 3. Queries

The queries connect the queue data to the questions that Joanna, the customer, and Michael, the staff member, need to answer. I kept the SQL in [`queries.py`](../../queries.py), so the app can use the same queries for its pages and reports.

### Dashboard join

Michael needs to know the service before he calls a ticket. This query joins each active ticket to its customer and service, so the staff dashboard can show those details in one result. It also calculates `waiting_long` by comparing the ticket's wait with the average time from ticket creation to staff call.

```sql
SELECT t.id,
       u.name AS person,
       u.phone,
       u.email,
       s.name AS service,
       t.status,
       t.created_at,
       t.service_id,
       t.created_at < now() - (
           SELECT AVG(called_at - created_at)
           FROM tickets
           WHERE called_at IS NOT NULL
       ) AS waiting_long
FROM tickets AS t
JOIN users AS u ON u.id = t.user_id
JOIN services AS s ON s.id = t.service_id
WHERE t.status IN ('waiting', 'called')
  AND (
      CAST(:service_id AS integer) IS NULL
      OR t.service_id = :service_id
  )
ORDER BY t.created_at, t.id;
```

**Requirement:** FR-04. Staff can view active tickets with the customer and service details.

![Week 6 staff dashboard with the called ticket and service](screenshots/staff_dashboard.png)

### Window function for queue position

`ROW_NUMBER()` gives each waiting ticket its position within its service queue. `COUNT()` gives the total number of waiting tickets in that queue. The ticket ID breaks ties when two tickets have the same creation time.

```sql
WITH line AS (
    SELECT id,
           ROW_NUMBER() OVER (
               PARTITION BY service_id
               ORDER BY created_at, id
           ) AS position,
           COUNT(*) OVER (PARTITION BY service_id) AS in_line
    FROM tickets
    WHERE status = 'waiting'
)
SELECT position, in_line
FROM line
WHERE id = :ticket_id;
```

**Requirement:** FR-02. A customer can see their place and the queue length for their service.

![Week 6 customer ticket and queue position](screenshots/ticket_place.png)

### Daily ticket summary

The daily summary helps Michael review queue activity over the past week. This query groups tickets by the date in Manila time, then uses `FILTER` to count served, no-show, and left tickets. The CTE keeps the outcome counts together before the query calculates the served percentage.

```sql
WITH daily AS (
    SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
           COUNT(*) AS joined,
           COUNT(*) FILTER (WHERE status = 'served') AS served,
           COUNT(*) FILTER (WHERE status = 'no-show') AS no_show,
           COUNT(*) FILTER (WHERE status = 'left') AS left_queue
    FROM tickets
    WHERE CAST(:service_id AS integer) IS NULL OR service_id = :service_id
    GROUP BY 1
)
SELECT day,
       joined,
       served,
       no_show,
       left_queue,
       ROUND(100.0 * served / joined, 1) AS served_pct
FROM daily
ORDER BY day DESC
LIMIT 7;
```

**Requirement:** FR-06 and NFR-04. Staff can review ticket outcomes, and completed ticket records remain available for reports.


Staff can now select a service in Daily Summary to see its no-shows by date. I would still add average time to call by service and date.

![Reports page with the Daily Summary and Today by Service tables](screenshots/queue_reports.png)

### Ticket totals and average wait by service

This is Michael's current service report. It shows today's ticket total and average wait for each service. He can use these values to compare service demand and completed wait times. I start with `services` and use a `LEFT JOIN` so the report keeps a service even when no one used it today. The date condition is part of the join, so it does not remove a service with no matching ticket. `COUNT(t.id)` returns zero for an empty service.

```sql
SELECT s.name,
       COUNT(t.id) AS tickets,
       AVG(t.called_at - t.created_at) AS avg_wait
FROM services AS s
LEFT JOIN tickets AS t
       ON t.service_id = s.id
      AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
          = (now() AT TIME ZONE 'Asia/Manila')::date
GROUP BY s.name
ORDER BY tickets DESC, s.name;
```

**Requirement:** FR-04, FR-05, and FR-06. Staff can review today's ticket totals and average completed wait for every service, including services with no tickets.

The screenshot above also shows the service totals table. All services show zero tickets because the database was empty when I captured it.

### Scalar subquery for long waits

The subquery calculates the average time from ticket creation to the time staff called it. The outer query compares each active ticket's age with that average. A `true` result means the ticket has waited longer than the average completed wait.

```sql
SELECT AVG(called_at - created_at)
FROM tickets
WHERE called_at IS NOT NULL;
```

The app uses this subquery inside the dashboard join above. It sets `waiting_long`, which the dashboard uses to change the waiting badge.

**Requirement:** FR-04. The dashboard highlights a waiting ticket when its wait is longer than the average completed wait.

![Staff dashboard with the WAITING LONG badge](screenshots/waiting_long_badge.png)

## 4. Correctness

I checked the daily summary and the ticket totals for each service by hand, then compared those values with the database output. The expected and actual values matched for every row.

| Query | Expected by hand | Actual | Match? |
| --- | --- | --- | --- |
| Daily summary, November 30 | Joined 8, served 5, no-show 0, left 1, served 62.5% | Joined 8, served 5, no-show 0, left 1, served 62.5% | Yes |
| Daily Summary, Dec 6 - All services | Joined 4, served 1, no-show 2, left 1, served 25.0% | Joined 4, served 1, no-show 2, left 1, served 25.0% | Yes |
| Daily Summary, Dec 6 - SIM Registration | Joined 1, served 1, no-show 0, left 0, served 100.0% | Joined 1, served 1, no-show 0, left 0, served 100.0% | Yes |
| Today by service: SIM & eSIM Registration | 3 tickets | 3 tickets | Yes |
| Today by service: Postpaid Mobile Applications | 2 tickets | 2 tickets | Yes |
| Today by service: Bill Payment & Inquiry | 1 ticket | 1 ticket | Yes |
| Today by service: SIM Card Replacement | 1 ticket | 1 ticket | Yes |
| Today by service: Technical Support & Diagnostics | 1 ticket | 1 ticket | Yes |
| Today by service: Home Fiber Broadband Applications | 0 tickets | 0 tickets | Yes |
| Today by service: Line Activation | 0 tickets | 0 tickets | Yes |

## 5. Concurrency

Two staff members can click **Call Next** at the same time. Without a row lock, both requests could select the same oldest waiting ticket. The `call_next()` function uses `FOR UPDATE SKIP LOCKED`: the first request locks the oldest ticket, and the next request skips that row and selects another waiting ticket.

I tested the race in two terminal sessions with service ID `1`. With `FOR UPDATE`, the second session waited. After the first session committed, both sessions had selected ticket `19`. With `FOR UPDATE SKIP LOCKED`, the first session selected ticket `19`, while the second skipped the locked row and selected ticket `20` before the first session committed.

![FOR UPDATE test: first terminal holds the lock](screenshots/for_update_1.png)

![FOR UPDATE test: both terminals select ticket 19](screenshots/for_update_2.png)

![SKIP LOCKED test: terminals select tickets 19 and 20](screenshots/skip_locked_1.png)

![SKIP LOCKED test: both terminals commit](screenshots/skip_locked_2.png)

Another race could occur if two requests try to create an active ticket for the same customer at the same time. The `unique_active_ticket_per_user` partial unique index prevents this. It allows one ticket with status `waiting` or `called` for each user. The row lock protects **Call Next**; the unique index protects ticket creation.

## 6. Performance

I compared the query plan before and after the Week 6 index migration. Before the migration, PostgreSQL used the existing `unique_active_ticket_per_user` partial index to find active tickets, then filtered the rows by service. After the migration, it used `ix_tickets_waiting`, which is for waiting tickets by service.

### Before the Week 6 indexes

```text
Sort  (cost=212.20..212.22 rows=9 width=16) (actual time=0.077..0.079 rows=6 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 25kB
  ->  Bitmap Heap Scan on tickets  (cost=8.44..212.05 rows=9 width=16) (actual time=0.036..0.044 rows=6 loops=1)
        Recheck Cond: ((status)::text = ANY ('{waiting,called}'::text[]))
        Filter: ((service_id = 2) AND ((status)::text = 'waiting'::text))
        Rows Removed by Filter: 46
        Heap Blocks: exact=1
        ->  Bitmap Index Scan on unique_active_ticket_per_user  (cost=0.00..8.44 rows=60 width=0) (actual time=0.015..0.016 rows=79 loops=1)
Planning Time: 1.124 ms
Execution Time: 0.110 ms
```

### After the Week 6 indexes

```text
Sort  (cost=38.50..38.53 rows=9 width=16) (actual time=0.044..0.045 rows=6 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 25kB
  ->  Bitmap Heap Scan on tickets  (cost=4.21..38.36 rows=9 width=16) (actual time=0.033..0.036 rows=6 loops=1)
        Recheck Cond: ((service_id = 2) AND ((status)::text = 'waiting'::text))
        Heap Blocks: exact=1
        ->  Bitmap Index Scan on ix_tickets_waiting  (cost=0.00..4.21 rows=9 width=0) (actual time=0.013..0.013 rows=6 loops=1)
              Index Cond: (service_id = 2)
Planning Time: 0.190 ms
Execution Time: 0.081 ms
```

Both plans returned six rows, read one heap block, and sorted by creation time and ticket ID. The estimated cost changed from `212.20..212.22` to `38.50..38.53`. In these runs, execution time changed from `0.110 ms` to `0.081 ms`. These times can vary between runs, but the after plan shows that PostgreSQL used the new index for the service and status filter.

## 7. API

The API lets another client, such as the Flutter app, use SignalQ's queue features through JSON requests. All endpoints start with `/api/v1`, and the ticket list uses paging to limit the number of records in one response. The [API documentation](../api.md) has the request bodies and response examples.

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/services` | List active services | 200 | 405 | FR-01, FR-07 |
| `POST /api/v1/services` | Add a service | 201 | 400, 422 | FR-07 |
| `PATCH /api/v1/services/{service_id}` | Rename or activate or deactivate a service | 200 | 400, 404, 422 | FR-07 |
| `GET /api/v1/tickets` | List tickets by status or service, with paging | 200 | 400 | FR-04 |
| `POST /api/v1/tickets` | Join the queue | 201 | 400, 409, 422 | FR-01, NFR-02 |
| `GET /api/v1/tickets/{ticket_id}` | Read one ticket and its queue position | 200 | 404 | FR-02 |
| `PATCH /api/v1/tickets/{ticket_id}` | Change a ticket's status | 200 | 404, 409, 422 | FR-03, FR-05, FR-06 |
| `DELETE /api/v1/tickets/{ticket_id}` | Delete a mistaken ticket | 204 | 404 | FR-12 |
| `POST /api/v1/services/{service_id}/call-next` | Call the oldest waiting ticket for a service | 200 | 404, 409 | FR-05 |

**Successful response:** `GET /api/v1/tickets/4` returned `200 OK` with the ticket details.

![Postman successful ticket response](screenshots/api_success.png)

**Error response:** `GET /api/v1/tickets?status=nope` returned `400 Bad Request` because `nope` is not a valid ticket status.

![Postman invalid status response](screenshots/api_error.png)

## 8. Tests

I ran the exported collection in Postman. The Collection Runner completed 51 tests with no failures or errors.

![Postman Collection Runner results](screenshots/postman_results.png)

## 9. Reflection

**Hardest part:** Learning Postman and building a test collection took the most time. I had to put requests in the right order, save IDs as variables, and check both successful and failed responses. I also found the `EXPLAIN ANALYZE` output difficult to read. PostgreSQL used a bitmap heap scan before and after the migration, so I compared the index and estimated cost to understand the change. I also had trouble running the collection because my local and cloud Postman workspaces had different configurations.

**What I would change before the Flutter activity:** I would add authentication and role checks for staff actions. The API can call or manage tickets, so it should check that a request comes from a staff member before it allows those changes. 

## 10. Declaration

I used ChatGPT to explain the homework requirements and the SQL and API behavior, and to help format reports in Markdown. I checked the details against the project files and the recorded query and Postman results. I also used Postman's AI agent to help me understand how the software works.
