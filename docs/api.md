# SignalQ API

## Endpoints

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

### GET /api/v1/services

List active services. Each service has an ID, a name, and an active state.

**200 OK**

```json
[
  {"id": 6, "is_active": true, "name": "Bill Payment & Inquiry"},
  {"id": 5, "is_active": true, "name": "Home Fiber Broadband Applications"},
  {"id": 3, "is_active": true, "name": "Line Activation"},
  {"id": 4, "is_active": true, "name": "Postpaid Mobile Applications"},
  {"id": 2, "is_active": true, "name": "SIM Card Replacement"},
  {"id": 1, "is_active": true, "name": "SIM & eSIM Registration"},
  {"id": 7, "is_active": true, "name": "Technical Support & Diagnostics"}
]
```

**405 Method Not Allowed**

```json
{
  "status": 405,
  "title": "Method Not Allowed"
}
```

### POST /api/v1/services

Add a service. Its name must have 1 to 60 characters. The name must be unique without regard to letter case.

**Body**

```json
{
  "name": "API Docs Test Service"
}
```

**201 Created**

```json
{
  "id": 9,
  "is_active": true,
  "name": "API Docs Test Service"
}
```

**400 Bad Request**

Request body: `not JSON` as plain text.

```json
{
  "status": 400,
  "title": "Body must be a JSON object."
}
```

**422 Unprocessable Entity**

```json
{
  "errors": {
    "name": "A service with this name already exists."
  },
  "status": 422,
  "title": "Invalid service."
}
```

### PATCH /api/v1/services/{service_id}

Rename a service or change its active state. You can send either field or both. Use `true` or `false` for `is_active`. Deactivation keeps the service's tickets. The path parameter `service_id` is the service ID.

**Body**

```json
{
  "name": "API Docs Test Service Renamed",
  "is_active": false
}
```

**200 OK**

```json
{
  "id": 8,
  "is_active": false,
  "name": "API Docs Test Service Renamed"
}
```

**400 Bad Request**

Request body: `not JSON` as plain text.

```json
{
  "status": 400,
  "title": "Body must be a JSON object."
}
```

**404 Not Found**

Request: `PATCH /api/v1/services/999999999`

```json
{
  "status": 404,
  "title": "Not Found"
}
```

**422 Unprocessable Entity**

Request body: `{"is_active": "false"}`

```json
{
  "errors": {
    "is_active": "Use true or false."
  },
  "status": 422,
  "title": "Invalid service change."
}
```

### GET /api/v1/tickets

List tickets. The default status is `waiting`. The API returns 20 tickets by default and no more than 100 tickets per page. It sorts tickets by creation time and ID.

| Query parameter | Meaning |
| --- | --- |
| `status` | `waiting`, `called`, `served`, `no-show`, or `left` |
| `service_id` | Filter by service ID |
| `limit` | Number of tickets to return; default 20, maximum 100 |
| `offset` | Number of tickets to skip; default 0 |

Example: `GET /api/v1/tickets?status=waiting&limit=2`

**200 OK**

```json
{
  "items": [],
  "limit": 2,
  "offset": 0,
  "total": 0
}
```

**400 Bad Request**

Request: `GET /api/v1/tickets?status=nope`

```json
{
  "status": 400,
  "title": "Unknown status 'nope'."
}
```

### POST /api/v1/tickets

Join the queue. The customer must give a name, a valid Philippine mobile number, and an active service. Email is optional. A customer cannot have a second active ticket.

**Body**

```json
{
  "name": "API Docs Test User",
  "phone": "09981234569",
  "email": "",
  "service_id": 9
}
```

**201 Created** · `Location: /api/v1/tickets/3`

```json
{
  "assigned_counter": null,
  "called_at": null,
  "created_at": "2026-12-01T23:10:44.081993+00:00",
  "id": 3,
  "in_line": 1,
  "position": 1,
  "service": "API Docs Test Service",
  "service_id": 9,
  "status": "waiting"
}
```

**409 Conflict**

```json
{
  "errors": {
    "phone": "Use active ticket #2."
  },
  "status": 409,
  "title": "Customer already has an active ticket."
}
```

**422 Unprocessable Entity**

```json
{
  "errors": {
    "name": "Required, up to 80 characters.",
    "phone": "Enter a valid mobile number, like 09171234567."
  },
  "status": 422,
  "title": "Invalid ticket."
}
```

**400 Bad Request**

```json
{
  "status": 400,
  "title": "Body must be a JSON object."
}
```

### GET /api/v1/tickets/{ticket_id}

Read one ticket. The path parameter `ticket_id` is the ticket ID. The response includes its status, service, queue position, counter, and timestamps.

**200 OK**

```json
{
  "assigned_counter": null,
  "called_at": null,
  "created_at": "2026-12-01T23:10:44.081993+00:00",
  "id": 3,
  "in_line": 1,
  "position": 1,
  "service": "API Docs Test Service",
  "service_id": 9,
  "status": "waiting"
}
```

**404 Not Found**

```json
{
  "status": 404,
  "title": "Not Found"
}
```

### PATCH /api/v1/tickets/{ticket_id}

Change a ticket's status. From `waiting`, a ticket can move to `called`, `left`, or `no-show`. From `called`, it can move to `served` or `no-show`. The path parameter `ticket_id` is the ticket ID.

**Body**

```json
{
  "status": "left"
}
```

**200 OK**

```json
{
  "assigned_counter": null,
  "called_at": null,
  "created_at": "2026-12-01T23:10:44.081993+00:00",
  "id": 3,
  "in_line": null,
  "position": null,
  "service": "API Docs Test Service",
  "service_id": 9,
  "status": "left"
}
```

**409 Conflict**

Request body: `{"status": "served"}`

```json
{
  "status": 409,
  "title": "Cannot go from waiting to served."
}
```

**404 Not Found**

Request: `PATCH /api/v1/tickets/999999999`

```json
{
  "status": 404,
  "title": "Not Found"
}
```

**422 Unprocessable Entity**

Request body: `{"status": "unknown"}`

```json
{
  "errors": {
    "status": "Must be one of ['called', 'left', 'no-show', 'served', 'waiting']."
  },
  "status": 422,
  "title": "Invalid change."
}
```

### DELETE /api/v1/tickets/{ticket_id}

Delete a ticket created by mistake. This removes the ticket record. The path parameter `ticket_id` is the ticket ID.

**204 No Content**

The response has no body.

**404 Not Found**

```json
{
  "status": 404,
  "title": "Not Found"
}
```

### POST /api/v1/services/{service_id}/call-next

Call the oldest waiting ticket for a service. The API uses the same locked query as the web app. The path parameter `service_id` is the service ID.

**200 OK**

Request: `POST /api/v1/services/1/call-next`

```json
{
  "assigned_counter": 1,
  "called_at": "2026-12-01T18:03:19.136574+00:00",
  "created_at": "2026-12-01T17:59:30.126561+00:00",
  "id": 2,
  "in_line": null,
  "position": null,
  "service": "SIM & eSIM Registration",
  "service_id": 1,
  "status": "called"
}
```

**409 Conflict**

Request: `POST /api/v1/services/9/call-next`

```json
{
  "status": 409,
  "title": "A ticket is already being served."
}
```

**409 Conflict**

This response is returned when no ticket is waiting for this service.

```json
{
  "status": 409,
  "title": "No one is waiting for this service."
}
```

**404 Not Found**

Request: `POST /api/v1/services/999999999/call-next`

```json
{
  "status": 404,
  "title": "Not Found"
}
```
