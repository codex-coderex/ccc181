# Week 6 query notes

## Part 2: Staff dashboard query

The `WAITING_LIST` query in `queries.py` joins tickets to users and services. It returns each active ticket with the customer name and service name. The dashboard uses the returned fields to show the queue and the called ticket.

The join uses each ticket's `user_id` and `service_id`. These are foreign keys. The query uses `t`, `u`, and `s` as short table names. It uses `AS person` and `AS service` to give the result columns clear names.

The filter keeps tickets with status `waiting` or `called`. The `ORDER BY` sorts by join time. It then sorts by ticket ID. The ticket ID gives a fixed order when two tickets have the same join time.

The query uses a named parameter for the optional service filter. SQLAlchemy sends the value separately from the SQL text. This keeps user input out of the SQL command.

### SQL: dashboard join and waiting-time check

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

### Query count and row count

| Check | Result |
| --- | --- |
| `SELECT` statements for the `/staff` page before the join | 6: one for services, one for waiting tickets, one for the called ticket, and three for customer details |
| `SELECT` statements for the `/staff` page after the join | 2: one for the service list and one joined query for active tickets |
| Waiting and called ticket rows from SQL count | 3 |
| Rows returned by the joined queue query | 3 |
| Row counts match | Yes |

## Part 3: Position in line

This query numbers waiting tickets for each service. It returns the number for one ticket and the number of waiting tickets in that service line.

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

## Part 4a: Daily summary

This query groups ticket outcomes by date in Manila time. It returns the latest seven dates with tickets.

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

## Part 4b: Today by service

This query includes every service. The average wait is the time from ticket creation until staff called the ticket.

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

## Part 4e: Check the report results

Report for November 30, 2026. The expected totals include the three tickets that were already served and five new tickets. From the five new tickets, two were served, one left, and two remained waiting.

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



