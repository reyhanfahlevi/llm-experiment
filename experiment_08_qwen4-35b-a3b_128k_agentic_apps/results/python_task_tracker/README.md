# Task Tracker REST API

A minimal, SQLite-backed Task Tracker REST API built entirely with the **Python 3 standard library** (`http.server`, `sqlite3`, `json`, `urllib`, `unittest`, `threading`).

## Quick Start

```bash
# Start the server (defaults to 127.0.0.1:8080)
python -c "from app import create_server; s = create_server('127.0.0.1', 8080, 'tasks.db'); print('Listening on 8080'); s.serve_forever()"

# Run tests
python -m unittest discover -v
```

## Endpoints

| Method | Path            | Description                          | Status Codes |
|--------|-----------------|--------------------------------------|--------------|
| GET    | `/health`       | Health check                         | 200          |
| GET    | `/tasks`        | List all tasks (`?done=true\|false`) | 200          |
| POST   | `/tasks`        | Create a task                        | 201, 400     |
| PATCH  | `/tasks/<id>`   | Update a task                        | 200, 404     |
| DELETE | `/tasks/<id>`   | Delete a task                        | 200, 404     |

## Request / Response Examples

### Create a Task

```bash
curl -X POST http://127.0.0.1:8080/tasks \
  -H "Content-Type: application/json" \
  -d '{"title": "Buy groceries", "priority": "high"}'
```

**Response (201):**
```json
{"id": 1, "title": "Buy groceries", "done": false, "priority": "high"}
```

### List Tasks (with filter)

```bash
curl http://127.0.0.1:8080/tasks?done=false
```

### Update a Task

```bash
curl -X PATCH http://127.0.0.1:8080/tasks/1 \
  -H "Content-Type: application/json" \
  -d '{"done": true}'
```

### Delete a Task

```bash
curl -X DELETE http://127.0.0.1:8080/tasks/1
```

## Task Schema

| Field      | Type   | Description                              |
|------------|--------|------------------------------------------|
| `id`       | int    | Auto-generated primary key               |
| `title`    | string | Required, non-empty                      |
| `done`     | bool   | Completion flag (default `false`)        |
| `priority` | string | `low`, `medium`, or `high` (default `medium`) |

## Project Structure

```
app.py          # TaskStore class + HTTP server factory
test_app.py     # unittest suite (spins up server on random port)
README.md       # This file
```