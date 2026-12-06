# Help Desk SaaS

Cloud Computing — Practical Work 6

## Project Description

Help Desk SaaS is a small multi-tenant application
for managing technical support tickets.
Two independent organisations use the same
application and database while having access
only to their own records.

## Technologies

- Python 3.12
- FastAPI
- SQLite
- Docker
- Swagger UI

## Subscription Plans

| Organisation | Plan | Ticket limit | API token |
|---|---|---:|---|
| Organisation A | Basic | 3 | token-a |
| Organisation B | Premium | 10 | token-b |

Closed tickets are included in the ticket limit.

## Build and Run

Build the Docker image:

```bash
sudo docker build -t helpdesk-saas:1.0 .
```

Create a persistent database volume:

```bash
sudo docker volume create helpdesk-data
```

Run the application:

```bash
sudo docker run -d \
  --name helpdesk-saas \
  -p 127.0.0.1:8000:8000 \
  -v helpdesk-data:/data \
  helpdesk-saas:1.0
```

Check the container:

```bash
sudo docker ps
sudo docker logs helpdesk-saas
```

## Test Data Initialisation

The SQLite database and two test organisations
are created automatically when the application
starts for the first time.

Tickets are created manually through the API.
The Docker volume preserves stored data.

## API Documentation

Open Swagger UI:

http://localhost:8000/docs

Click Authorize and enter token-a or token-b.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | / | Service status |
| GET | /tenant | Organisation and plan information |
| POST | /tickets | Create a ticket |
| GET | /tickets | List own tickets |
| GET | /tickets/{ticket_id} | Get a ticket |
| PATCH | /tickets/{ticket_id}/close | Close a ticket |

## Example Requests

Get information about Organisation A:

```bash
curl -H "Authorization: Bearer token-a" \
  http://localhost:8000/tenant
```

Get information about Organisation B:

```bash
curl -H "Authorization: Bearer token-b" \
  http://localhost:8000/tenant
```

Create a ticket:

```bash
curl -X POST http://localhost:8000/tickets \
  -H "Authorization: Bearer token-a" \
  -H "Content-Type: application/json" \
  -d '{"title":"Printer problem","description":"Printer is unavailable."}'
```

List tickets:

```bash
curl -H "Authorization: Bearer token-a" \
  http://localhost:8000/tickets
```

Get a ticket by ID:

```bash
curl -H "Authorization: Bearer token-a" \
  http://localhost:8000/tickets/1
```

Close a ticket:

```bash
curl -X PATCH \
  -H "Authorization: Bearer token-a" \
  http://localhost:8000/tickets/1/close
```

Use token-b instead of token-a to perform
operations as Organisation B. Use the actual
ticket ID returned by the creation request.

## Tenant Isolation

The server identifies the organisation using
its API token. Each ticket contains a tenant_id.

All ticket operations are restricted to the
authenticated organisation.

Requests for another organisation's tickets
return HTTP 404 Not Found.

## Plan Limit Enforcement

Before creating a ticket, the server counts
the tickets belonging to the authenticated
organisation.

The count and insertion are performed inside
a database write transaction.

When the plan limit is reached, the server
returns HTTP 403 Forbidden and does not
create a new ticket.

## Acceptance Test Results

| Test | Expected result | Actual result |
|---|---|---|
| Normal Use | Both organisations complete the workflow | PASSED |
| Tenant Isolation | Access to another tenant's ticket is denied | PASSED |
| Plan Limit | A cannot create a fourth ticket, while B can | PASSED |

Final ticket counts after testing:

- Organisation A: 3 out of 3 tickets.
- Organisation B: 4 out of 10 tickets.

## Changes from Practical Work 5

The original service design, tenant isolation
mechanism and subscription limits were retained.

A persistent Docker volume was used to preserve
the SQLite database between container restarts.

## Limitations

This application is an educational prototype.
It uses synthetic data and predefined test tokens.
It is intended for local use, not production
deployment.

## Stop and Restart

Stop the application:

```bash
sudo docker stop helpdesk-saas
```

Restart the existing container:

```bash
sudo docker start helpdesk-saas
```
