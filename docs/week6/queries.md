# Week 6 query notes

## Part 2: Staff dashboard query

The `WAITING_LIST` query in `queries.py` joins tickets to users and services. It returns each active ticket with the customer name and service name. The dashboard uses the returned fields to show the queue and the called ticket.

The join uses each ticket's `user_id` and `service_id`. These are foreign keys. The query uses `t`, `u`, and `s` as short table names. It uses `AS person` and `AS service` to give the result columns clear names.

The filter keeps tickets with status `waiting` or `called`. The `ORDER BY` sorts by join time. It then sorts by ticket ID. The ticket ID gives a fixed order when two tickets have the same join time.

The query uses a named parameter for the optional service filter. SQLAlchemy sends the value separately from the SQL text. This keeps user input out of the SQL command.

### Query count and row count

| Check | Result |
| --- | --- |
| `SELECT` statements for the `/staff` page before the join | 6: one for services, one for waiting tickets, one for the called ticket, and three for customer details |
| `SELECT` statements for the `/staff` page after the join | 2: one for the service list and one joined query for active tickets |
| Waiting and called ticket rows from SQL count | 3 |
| Rows returned by the joined queue query | 3 |
| Row counts match | Yes |


