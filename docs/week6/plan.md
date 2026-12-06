# Week 6 query and API plan

**App:** SignalQ  
**Setting:** Telecom service center

This plan lists the questions for the database and the endpoints for the API. It uses the requirements in [requirements.md](../requirements.md). Michael Blackwood is the staff persona. Joanna Sanchez is the customer persona.

## 1a. Database questions

| Question | Who asks | Requirement | Kind of query |
| --- | --- | --- | --- |
| Which customers are waiting or called? Which service did each customer request? | Staff (Michael) | FR-04 | Join `tickets`, `users`, and `services` |
| What is my place in the line? How many tickets are waiting for this service? | Customer (Joanna) | FR-02 | Window function for each service |
| How many tickets joined, were served, were marked no-show, or left each day? | Staff (Michael) | FR-06, NFR-04 | Aggregate with `FILTER` in a CTE |
| How many tickets did each service receive today? Include services with no tickets. | Staff (Michael) | FR-04, FR-07 | `LEFT JOIN` and `GROUP BY` |
| Which waiting customers have waited longer than the average completed wait? | Staff (Michael) | FR-04, FR-06 | Scalar subquery |
| What is the average wait for each service today? | Staff (Michael) | FR-04, FR-05, FR-06 | `AVG` with `GROUP BY` and `LEFT JOIN` |
| How many no-shows did each service have on each day? | Staff (Michael) | FR-04, FR-06 | `GROUP BY` with `FILTER` and an optional service filter |

The last question supports Michael's goal to keep the counters busy. He can select a service in Daily Summary to see its no-shows by date. The All services view shows the combined daily totals.

## 1b. API endpoints

Every endpoint starts with `/api/v1`. The ticket list uses paging. The API includes services, which are a resource in the SignalQ setting. Staff can add, rename, and deactivate services in the web app. These endpoints add the same actions to the API under FR-07.

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/services` | List active services | 200 | | FR-01, FR-07 |
| `POST /api/v1/services` | Add a service | 201 | 400: invalid JSON; 422: invalid or duplicate name | FR-07 |
| `PATCH /api/v1/services/{id}` | Rename or activate or deactivate a service | 200 | 400: invalid JSON; 404: service not found; 422: invalid fields | FR-07 |
| `GET /api/v1/tickets?status=waiting` | List tickets. Filter by status or service. Use paging. | 200 | 400: invalid filter or page | FR-04 |
| `POST /api/v1/tickets` | Join a queue with a name, phone number, optional email, and active service | 201 | 400: invalid JSON; 409: customer has an active ticket; 422: invalid fields or service | FR-01, NFR-02 |
| `GET /api/v1/tickets/{id}` | Get a ticket, its service, status, counter, wait time, and place in line | 200 | 404: ticket not found | FR-02 |
| `PATCH /api/v1/tickets/{id}` | Change a ticket's status | 200 | 404: ticket not found; 409: status change not allowed; 422: invalid status | FR-03, FR-05, FR-06 |
| `DELETE /api/v1/tickets/{id}` | Delete a ticket made by mistake | 204 | 404: ticket not found | FR-12 |
| `POST /api/v1/services/{id}/call-next` | Call the oldest waiting ticket for a service | 200 | 404: service not found; 409: no ticket is waiting or a ticket is already called | FR-05 |

