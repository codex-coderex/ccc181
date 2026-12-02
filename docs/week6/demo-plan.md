# SignalQ presentation plan

## Initial presentation: 2 December 2026

| Time | Part | What I will show |
| --- | --- | --- |
| 1 minute | Problem | SignalQ serves a telecom service center. Joanna is a customer. Michael is a staff member. The queue display does not show Joanna's place. Michael needs to know the service before he calls a ticket. |
| 2 minutes | User flow | Join the queue on a phone. Show the ticket number, service, status, wait time, and place. Open the staff page. Call the next ticket. Mark it as served. |
| 1 minute | Data | Show the ERD, one row in psql, and the Reports page. Explain that each ticket links one user to one service. |
| 2 minutes | API | Run the SignalQ Postman collection. Send an invalid ticket request. Show the 422 response. |
| 1 minute | Code | Open `call_next()` in `queries.py`. Explain how it locks the oldest waiting ticket. Explain how `skip_locked` lets another call select the next ticket. |

## Failure plan

Before the presentation, I will start the database and check the app:

```powershell
docker compose up -d 
flask --app app db upgrade
flask --app app seed
flask --app app run --debug
```

I will check the customer page, the staff page, the Reports page, and the Postman collection. I will save screenshots of the Reports page and Postman results. If the app or network fails, I will use the saved screenshots.

## Answers to likely questions

### Data

The `users` table stores customer data. The `services` table stores service names. The `tickets` table stores each visit. Each ticket has a `user_id` and a `service_id`. Foreign keys link these IDs to rows in the other tables.

Staff can delete a ticket made by mistake. The database blocks deletion of a user or service that a ticket uses. Deactivation keeps the service and its tickets.

### Queries

The staff query joins `tickets` to `users` and `services`. It uses `user_id` and `service_id` to show the customer and service for each active ticket.

The position query uses `ROW_NUMBER()` to count waiting tickets for each service. It sorts by `created_at` and ticket ID. The ID gives a fixed order when two tickets have the same time.

The `ix_tickets_waiting` index has `service_id` and `created_at`. It covers waiting tickets. PostgreSQL used this index in the plan after it was added.

### Concurrency

Two staff members can select the same ticket at the same time. `with_for_update(skip_locked=True)` locks the first row. A second query skips that row and selects the next waiting ticket.

### API design

The API returns 201 when it creates a ticket. It returns 422 when the request has invalid data. It returns 409 when the request conflicts with the current queue. PATCH changes selected fields. PUT replaces the full resource.

### Validation

The API checks the JSON body, customer name, phone number, service, and ticket status. The database also checks field rules and the limit of one active ticket for each user.

### Process

Show the Week 6 issue, the `feature/week6-api` branch, and the pull request.
