# Fluxo Issue Tracker API

A production-style, type-safe Go REST API built with [fluxo](https://github.com/leviantech/fluxo) v0.4.0.

## Authentication

All `/api/v1/*` routes require an `X-API-Key` header:

| Key | Role | User |
|-----|------|------|
| `dev-admin-key` | admin | Admin |
| `dev-user-key` | member | Member |

## API Endpoints

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/health` | Health check | Public |
| GET | `/docs` | Swagger UI | Public |
| POST | `/api/v1/projects` | Create project | ✓ |
| GET | `/api/v1/projects` | List projects | ✓ |
| GET | `/api/v1/projects/:id` | Get project | ✓ |
| DELETE | `/api/v1/projects/:id` | Delete project | Admin only |
| GET | `/api/v1/projects/:id/stats` | Project statistics | ✓ |
| POST | `/api/v1/projects/:project_id/issues` | Create issue | ✓ |
| GET | `/api/v1/projects/:project_id/issues` | List issues (filter/paginate) | ✓ |
| GET | `/api/v1/issues/:id` | Get issue | ✓ |
| PATCH | `/api/v1/issues/:id` | Update issue | ✓ |
| DELETE | `/api/v1/issues/:id` | Delete issue | ✓ |
| POST | `/api/v1/issues/:id/comments` | Create comment | ✓ |
| GET | `/api/v1/issues/:id/comments` | List comments | ✓ |
| GET | `/api/v1/events` | SSE event stream | ✓ |

## Issue Query Parameters

- `status` — filter by `open`, `in_progress`, `review`, `done`
- `priority` — filter by `low`, `medium`, `high`, `critical`
- `assignee` — filter by assignee name
- `q` — substring search on title/description
- `limit` — page size (default 50, max 100)
- `offset` — pagination offset

## SSE Events

`GET /api/v1/events` streams Server-Sent Events. Optional query param `?max_events=N` closes the stream after N events.

Event types: `project.created`, `project.deleted`, `issue.created`, `issue.updated`, `issue.deleted`, `comment.created`

## Curl Examples

```bash
# Health check
curl http://localhost:8090/health

# Create project
curl -X POST http://localhost:8090/api/v1/projects \
  -H "X-API-Key: dev-admin-key" \
  -H "Content-Type: application/json" \
  -d '{"key":"DEMO","name":"Demo Project","description":"A demo"}'

# List projects
curl http://localhost:8090/api/v1/projects -H "X-API-Key: dev-admin-key"

# Create issue
curl -X POST http://localhost:8090/api/v1/projects/{project_id}/issues \
  -H "X-API-Key: dev-user-key" \
  -H "Content-Type: application/json" \
  -d '{"project_id":"<id>","title":"Fix bug","priority":"high","assignee":"dev","labels":["bug"]}'

# List issues with filters
curl "http://localhost:8090/api/v1/projects/{project_id}/issues?status=open&priority=high&limit=10" \
  -H "X-API-Key: dev-admin-key"

# Update issue
curl -X PATCH http://localhost:8090/api/v1/issues/{issue_id} \
  -H "X-API-Key: dev-admin-key" \
  -H "Content-Type: application/json" \
  -d '{"status":"in_progress"}'

# Add comment
curl -X POST http://localhost:8090/api/v1/issues/{issue_id}/comments \
  -H "X-API-Key: dev-user-key" \
  -H "Content-Type: application/json" \
  -d '{"id":"<issue_id>","body":"Working on this now"}'

# Project stats
curl http://localhost:8090/api/v1/projects/{project_id}/stats -H "X-API-Key: dev-admin-key"

# Delete project (admin only)
curl -X DELETE http://localhost:8090/api/v1/projects/{project_id} -H "X-API-Key: dev-admin-key"

# SSE events (bounded)
curl "http://localhost:8090/api/v1/events?max_events=5" -H "X-API-Key: dev-admin-key" -H "Accept: text/event-stream"
```

## Running

```bash
go run .
# Server starts on :8090
# Swagger UI at http://localhost:8090/docs
```

## Testing

```bash
go test -v ./...
```