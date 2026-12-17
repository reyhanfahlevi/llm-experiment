Build a clean dark-mode vanilla HTML/CSS/JS frontend (`frontend/index.html`, `frontend/style.css`, `frontend/app.js`) for the Go + `github.com/leviantech/fluxo` Project & Issue Tracker API in this workspace:
1. Read `app.go`, `models.go`, and `handlers_projects.go` / `handlers_issues.go` / `handlers_comments.go` / `handlers_events.go` first so your API paths and JSON payloads match 100%.
2. Build `frontend/index.html`, `frontend/style.css`, and `frontend/app.js` supporting:
   - API Key selector (`dev-admin-key` / `dev-user-key`, persisted in `localStorage`)
   - Projects sidebar (create, list, select, delete)
   - Issues panel (create, filter by status/priority/search, update status, delete, and view/add Comments)
   - Live SSE Activity Feed (streaming `/api/v1/events` with `X-API-Key` header via `fetch`)
   - Link to `/docs` Swagger UI
3. Mount the frontend in `app.go` at `/ui` using `fluxo`'s `app.Mount("/ui", http.StripPrefix("/ui", http.FileServer(http.Dir("frontend"))))`.
4. Run `go test -v ./...` and `go build -o fluxo-heretic.exe .` and verify both pass with exit code 0 before finishing.
