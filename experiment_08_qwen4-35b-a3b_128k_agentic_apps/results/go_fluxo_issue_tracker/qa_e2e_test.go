package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"
)

// ──────────────────────────────────────────────
// Helpers
// ──────────────────────────────────────────────

func setupTestServer(t *testing.T) *httptest.Server {
	t.Helper()
	app := NewApp()
	srv := httptest.NewServer(app)
	t.Cleanup(srv.Close)
	return srv
}

func doReq(t *testing.T, client *http.Client, method, url string, body interface{}, apiKey string) (*http.Response, []byte) {
	t.Helper()
	var reqBody io.Reader
	if body != nil {
		b, err := json.Marshal(body)
		if err != nil {
			t.Fatalf("marshal request body: %v", err)
		}
		reqBody = bytes.NewReader(b)
	}
	req, err := http.NewRequest(method, url, reqBody)
	if err != nil {
		t.Fatalf("create request: %v", err)
	}
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	if apiKey != "" {
		req.Header.Set("X-API-Key", apiKey)
	}
	resp, err := client.Do(req)
	if err != nil {
		t.Fatalf("do request %s %s: %v", method, url, err)
	}
	respBody, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	return resp, respBody
}

const adminKey = "dev-admin-key"
const memberKey = "dev-user-key"

// ──────────────────────────────────────────────
// QA-01: Health & OpenAPI/Swagger
// ──────────────────────────────────────────────

func TestQA01_HealthEndpoint(t *testing.T) {
	srv := setupTestServer(t)

	resp, body := doReq(t, srv.Client(), "GET", srv.URL+"/health", nil, "")
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d, body: %s", resp.StatusCode, body)
	}
	var hr HealthResponse
	if err := json.Unmarshal(body, &hr); err != nil {
		t.Fatalf("unmarshal health response: %v", err)
	}
	if hr.Status != "ok" {
		t.Errorf("expected status 'ok', got '%s'", hr.Status)
	}
}

func TestQA01_SwaggerDocs(t *testing.T) {
	srv := setupTestServer(t)

	resp, _ := doReq(t, srv.Client(), "GET", srv.URL+"/docs", nil, "")
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200 for /docs, got %d", resp.StatusCode)
	}
	
	// Verify that /api/v1/projects appears in the OpenAPI spec
	resp2, body2 := doReq(t, srv.Client(), "GET", srv.URL+"/openapi.json", nil, "")
	if resp2.StatusCode != 200 {
		t.Fatalf("expected 200 for /openapi.json, got %d", resp2.StatusCode)
	}
	
	// Check if /api/v1/projects is documented
	if !strings.Contains(string(body2), "/api/v1/projects") {
		t.Fatalf("expected /api/v1/projects to be documented in OpenAPI spec")
	}
}

// ──────────────────────────────────────────────
// QA-02: Security & RBAC
// ──────────────────────────────────────────────

func TestQA02_MissingAPIKey(t *testing.T) {
	srv := setupTestServer(t)

	resp, _ := doReq(t, srv.Client(), "GET", srv.URL+"/api/v1/projects", nil, "")
	if resp.StatusCode != 401 {
		t.Fatalf("expected 401 without API key, got %d", resp.StatusCode)
	}
}

func TestQA02_WrongAPIKey(t *testing.T) {
	srv := setupTestServer(t)

	resp, _ := doReq(t, srv.Client(), "GET", srv.URL+"/api/v1/projects", nil, "wrong-key")
	if resp.StatusCode != 401 {
		t.Fatalf("expected 401 with wrong API key, got %d", resp.StatusCode)
	}
}

func TestQA02_MemberCannotDeleteProject(t *testing.T) {
	srv := setupTestServer(t)
	base := srv.URL + "/api/v1"

	// Create a project as admin
	resp, body := doReq(t, srv.Client(), "POST", base+"/projects", map[string]string{
		"key":         "DEL",
		"name":        "Delete Me",
		"description": "to be deleted",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create project failed: %d %s", resp.StatusCode, body)
	}
	var cp CreateProjectResponse
	json.Unmarshal(body, &cp)

	// Try to delete as member
	resp2, _ := doReq(t, srv.Client(), "DELETE", base+"/projects/"+cp.Project.ID, nil, memberKey)
	if resp2.StatusCode != 403 {
		t.Fatalf("expected 403 for member deleting project, got %d", resp2.StatusCode)
	}

	// Delete as admin
	resp3, _ := doReq(t, srv.Client(), "DELETE", base+"/projects/"+cp.Project.ID, nil, adminKey)
	if resp3.StatusCode != 200 {
		t.Fatalf("expected 200 for admin deleting project, got %d", resp3.StatusCode)
	}
}

func TestQA02_MemberCannotCreateWebhook(t *testing.T) {
	srv := setupTestServer(t)
	base := srv.URL + "/api/v1"

	// Create a project as admin
	resp, body := doReq(t, srv.Client(), "POST", base+"/projects", map[string]string{
		"key":         "WHK",
		"name":        "Webhook Project",
		"description": "",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create project failed: %d %s", resp.StatusCode, body)
	}
	var cp CreateProjectResponse
	json.Unmarshal(body, &cp)

	// Try to create webhook as member
	resp2, _ := doReq(t, srv.Client(), "POST", base+"/projects/"+cp.Project.ID+"/webhooks", map[string]interface{}{
		"url":    "https://example.com/hook",
		"secret": "s3cret",
		"events": []string{"issue.created"},
	}, memberKey)
	if resp2.StatusCode != 403 {
		t.Fatalf("expected 403 for member creating webhook, got %d", resp2.StatusCode)
	}

	// Create webhook as admin
	resp3, _ := doReq(t, srv.Client(), "POST", base+"/projects/"+cp.Project.ID+"/webhooks", map[string]interface{}{
		"url":    "https://example.com/hook",
		"secret": "s3cret",
		"events": []string{"issue.created"},
	}, adminKey)
	if resp3.StatusCode != 200 {
		t.Fatalf("expected 200 for admin creating webhook, got %d", resp3.StatusCode)
	}
}

// ──────────────────────────────────────────────
// QA-03: Full Lifecycle E2E
// ──────────────────────────────────────────────

func TestQA03_FullLifecycle(t *testing.T) {
	srv := setupTestServer(t)
	base := srv.URL + "/api/v1"
	client := srv.Client()

	// 1. Create project
	resp, body := doReq(t, client, "POST", base+"/projects", map[string]string{
		"key":         "LIFE",
		"name":        "Lifecycle Project",
		"description": "Full lifecycle test",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create project: %d %s", resp.StatusCode, body)
	}
	var cp CreateProjectResponse
	json.Unmarshal(body, &cp)
	projectID := cp.Project.ID
	if projectID == "" {
		t.Fatal("empty project ID")
	}

	// 2. Create milestone
	resp, body = doReq(t, client, "POST", base+"/projects/"+projectID+"/milestones", map[string]string{
		"title":    "Sprint 1",
		"due_date": "2026-12-31",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create milestone: %d %s", resp.StatusCode, body)
	}
	var cm CreateMilestoneResponse
	json.Unmarshal(body, &cm)
	milestoneID := cm.Milestone.ID

	// 3. Create 3 issues linked to milestone
	issueIDs := make([]string, 3)
	priorities := []string{"high", "medium", "low"}
	for i, pri := range priorities {
		resp, body = doReq(t, client, "POST", base+"/projects/"+projectID+"/issues", map[string]interface{}{
			"title":        fmt.Sprintf("Issue %d", i+1),
			"description":  fmt.Sprintf("Description for issue %d", i+1),
			"priority":     pri,
			"assignee":     "dev1",
			"labels":       []string{"sprint1"},
			"milestone_id": milestoneID,
		}, adminKey)
		if resp.StatusCode != 200 {
			t.Fatalf("create issue %d: %d %s", i, resp.StatusCode, body)
		}
		var ci CreateIssueResponse
		json.Unmarshal(body, &ci)
		issueIDs[i] = ci.Issue.ID
	}

	// 4. List issues with filters
	// All issues
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/issues", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("list issues: %d %s", resp.StatusCode, body)
	}
	var li ListIssuesResponse
	json.Unmarshal(body, &li)
	if li.Total != 3 {
		t.Fatalf("expected 3 total issues, got %d", li.Total)
	}

	// Filter by priority
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/issues?priority=high", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("filter issues: %d %s", resp.StatusCode, body)
	}
	json.Unmarshal(body, &li)
	if li.Total != 1 {
		t.Fatalf("expected 1 high priority issue, got %d", li.Total)
	}

	// Filter by search query
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/issues?q=Issue+1", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("search issues: %d %s", resp.StatusCode, body)
	}
	json.Unmarshal(body, &li)
	if li.Total != 1 {
		t.Fatalf("expected 1 issue matching 'Issue 1', got %d", li.Total)
	}

	// Pagination
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/issues?limit=2&offset=0", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("paginated issues: %d %s", resp.StatusCode, body)
	}
	json.Unmarshal(body, &li)
	if len(li.Items) != 2 {
		t.Fatalf("expected 2 items with limit=2, got %d", len(li.Items))
	}

	// 5. Update issue status to done
	resp, body = doReq(t, client, "PATCH", base+"/issues/"+issueIDs[0], map[string]string{
		"status": "done",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("update issue: %d %s", resp.StatusCode, body)
	}
	var ui UpdateIssueResponse
	json.Unmarshal(body, &ui)
	if ui.Issue.Status != "done" {
		t.Fatalf("expected status 'done', got '%s'", ui.Issue.Status)
	}

	// 6. Verify milestone progress
	resp, body = doReq(t, client, "GET", base+"/milestones/"+milestoneID+"/progress", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("milestone progress: %d %s", resp.StatusCode, body)
	}
	var mp GetMilestoneProgressResponse
	json.Unmarshal(body, &mp)
	if mp.Progress.TotalIssues != 3 {
		t.Fatalf("expected 3 total issues in milestone, got %d", mp.Progress.TotalIssues)
	}
	if mp.Progress.DoneIssues != 1 {
		t.Fatalf("expected 1 done issue, got %d", mp.Progress.DoneIssues)
	}
	if mp.Progress.CompletionPct < 33.0 || mp.Progress.CompletionPct > 34.0 {
		t.Fatalf("expected ~33.33%% completion, got %f", mp.Progress.CompletionPct)
	}

	// 7. Verify project stats
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/stats", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("project stats: %d %s", resp.StatusCode, body)
	}
	var ps GetProjectStatsResponse
	json.Unmarshal(body, &ps)
	if ps.Stats.TotalIssues != 3 {
		t.Fatalf("expected 3 total issues in stats, got %d", ps.Stats.TotalIssues)
	}
	if ps.Stats.StatusCounts.Done != 1 {
		t.Fatalf("expected 1 done in stats, got %d", ps.Stats.StatusCounts.Done)
	}
	if ps.Stats.StatusCounts.Open != 2 {
		t.Fatalf("expected 2 open in stats, got %d", ps.Stats.StatusCounts.Open)
	}

	// 8. Add & list comments
	resp, body = doReq(t, client, "POST", base+"/issues/"+issueIDs[0]+"/comments", map[string]string{
		"body": "This is a test comment",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create comment: %d %s", resp.StatusCode, body)
	}
	var cc CreateCommentResponse
	json.Unmarshal(body, &cc)
	if cc.Comment.Body != "This is a test comment" {
		t.Fatalf("expected comment body, got '%s'", cc.Comment.Body)
	}

	resp, body = doReq(t, client, "GET", base+"/issues/"+issueIDs[0]+"/comments", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("list comments: %d %s", resp.StatusCode, body)
	}
	var lc ListCommentsResponse
	json.Unmarshal(body, &lc)
	if len(lc.Comments) != 1 {
		t.Fatalf("expected 1 comment, got %d", len(lc.Comments))
	}

	// 9. Export JSON
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/export?format=json", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("export JSON: %d %s", resp.StatusCode, body)
	}
	var exp ExportProjectData
	if err := json.Unmarshal(body, &exp); err != nil {
		t.Fatalf("unmarshal export: %v", err)
	}
	if exp.Project.ID != projectID {
		t.Fatalf("export project ID mismatch")
	}
	if len(exp.Issues) != 3 {
		t.Fatalf("expected 3 issues in export, got %d", len(exp.Issues))
	}
	if len(exp.Milestones) != 1 {
		t.Fatalf("expected 1 milestone in export, got %d", len(exp.Milestones))
	}

	// 10. Export CSV
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/export?format=csv", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("export CSV: %d %s", resp.StatusCode, body)
	}
	csvContent := string(body)
	if !strings.Contains(csvContent, "id,title,status,priority,assignee,created_by,created_at") {
		t.Fatalf("CSV missing header, got: %s", csvContent[:minInt(200, len(csvContent))])
	}
	lines := strings.Split(strings.TrimSpace(csvContent), "\n")
	if len(lines) != 4 { // header + 3 issues
		t.Fatalf("expected 4 CSV lines (header+3), got %d: %v", len(lines), lines)
	}

	// 11. Verify metrics counters > 0
	resp, body = doReq(t, client, "GET", base+"/metrics", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("metrics: %d %s", resp.StatusCode, body)
	}
	var mr MetricsResponse
	json.Unmarshal(body, &mr)
	if mr.TotalRequests <= 0 {
		t.Fatalf("expected total requests > 0, got %d", mr.TotalRequests)
	}

	// 12. Delete issue
	resp, body = doReq(t, client, "DELETE", base+"/issues/"+issueIDs[0], nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("delete issue: %d %s", resp.StatusCode, body)
	}

	// 13. Delete project
	resp, body = doReq(t, client, "DELETE", base+"/projects/"+projectID, nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("delete project: %d %s", resp.StatusCode, body)
	}

	// Verify project is gone
	resp, _ = doReq(t, client, "GET", base+"/projects/"+projectID, nil, adminKey)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404 after delete, got %d", resp.StatusCode)
	}
}

// ──────────────────────────────────────────────
// QA-04: Negative & Edge Cases
// ──────────────────────────────────────────────

func TestQA04_MalformedJSON(t *testing.T) {
	srv := setupTestServer(t)

	req, _ := http.NewRequest("POST", srv.URL+"/api/v1/projects", strings.NewReader("{invalid json"))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-API-Key", adminKey)
	resp, err := srv.Client().Do(req)
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != 400 {
		t.Fatalf("expected 400 for malformed JSON, got %d", resp.StatusCode)
	}
}

func TestQA04_EmptyTitle(t *testing.T) {
	srv := setupTestServer(t)

	resp, _ := doReq(t, srv.Client(), "POST", srv.URL+"/api/v1/projects", map[string]string{
		"key":         "EMP",
		"name":        "",
		"description": "",
	}, adminKey)
	if resp.StatusCode != 400 {
		t.Fatalf("expected 400 for empty name, got %d", resp.StatusCode)
	}
}

func TestQA04_InvalidPriority(t *testing.T) {
	srv := setupTestServer(t)
	base := srv.URL + "/api/v1"

	// Create a project first
	resp, body := doReq(t, srv.Client(), "POST", base+"/projects", map[string]string{
		"key":         "INV",
		"name":        "Invalid Priority Project",
		"description": "",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create project: %d %s", resp.StatusCode, body)
	}
	var cp CreateProjectResponse
	json.Unmarshal(body, &cp)

	// Try to create issue with invalid priority
	resp2, _ := doReq(t, srv.Client(), "POST", base+"/projects/"+cp.Project.ID+"/issues", map[string]interface{}{
		"title":    "Bad Priority",
		"priority": "ultra-mega",
	}, adminKey)
	if resp2.StatusCode != 400 {
		t.Fatalf("expected 400 for invalid priority, got %d", resp2.StatusCode)
	}
}

func TestQA04_DuplicateProjectKey(t *testing.T) {
	srv := setupTestServer(t)
	base := srv.URL + "/api/v1"

	// Create first project
	resp, _ := doReq(t, srv.Client(), "POST", base+"/projects", map[string]string{
		"key":         "DUP",
		"name":        "First",
		"description": "",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create first project: %d", resp.StatusCode)
	}

	// Try duplicate key (case-insensitive)
	resp2, _ := doReq(t, srv.Client(), "POST", base+"/projects", map[string]string{
		"key":         "dup",
		"name":        "Second",
		"description": "",
	}, adminKey)
	if resp2.StatusCode != 400 {
		t.Fatalf("expected 400 for duplicate key, got %d", resp2.StatusCode)
	}
}

func TestQA04_NonExistentIDs(t *testing.T) {
	srv := setupTestServer(t)
	base := srv.URL + "/api/v1"
	client := srv.Client()

	// GET non-existent project
	resp, _ := doReq(t, client, "GET", base+"/projects/nonexistent-id", nil, adminKey)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404 for non-existent project, got %d", resp.StatusCode)
	}

	// GET non-existent issue
	resp, _ = doReq(t, client, "GET", base+"/issues/nonexistent-id", nil, adminKey)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404 for non-existent issue, got %d", resp.StatusCode)
	}

	// PATCH non-existent issue
	resp, _ = doReq(t, client, "PATCH", base+"/issues/nonexistent-id", map[string]string{"title": "x"}, adminKey)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404 for PATCH non-existent issue, got %d", resp.StatusCode)
	}

	// DELETE non-existent issue
	resp, _ = doReq(t, client, "DELETE", base+"/issues/nonexistent-id", nil, adminKey)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404 for DELETE non-existent issue, got %d", resp.StatusCode)
	}

	// PATCH non-existent milestone
	resp, _ = doReq(t, client, "PATCH", base+"/milestones/nonexistent-id", map[string]string{"title": "x"}, adminKey)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404 for PATCH non-existent milestone, got %d", resp.StatusCode)
	}

	// DELETE non-existent milestone
	resp, _ = doReq(t, client, "DELETE", base+"/milestones/nonexistent-id", nil, adminKey)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404 for DELETE non-existent milestone, got %d", resp.StatusCode)
	}

	// GET non-existent milestone progress
	resp, _ = doReq(t, client, "GET", base+"/milestones/nonexistent-id/progress", nil, adminKey)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404 for non-existent milestone progress, got %d", resp.StatusCode)
	}
}

func TestQA04_MissingRequiredFields(t *testing.T) {
	srv := setupTestServer(t)

	// Create project without key
	resp, _ := doReq(t, srv.Client(), "POST", srv.URL+"/api/v1/projects", map[string]string{
		"name": "No Key Project",
	}, adminKey)
	if resp.StatusCode != 400 {
		t.Fatalf("expected 400 for missing key, got %d", resp.StatusCode)
	}
}

// ──────────────────────────────────────────────
// QA-05: Live SSE Streaming
// ──────────────────────────────────────────────

func TestQA05_SSEStreaming(t *testing.T) {
	srv := setupTestServer(t)
	base := srv.URL + "/api/v1"
	client := srv.Client()

	// Create a project first
	resp, body := doReq(t, client, "POST", base+"/projects", map[string]string{
		"key":         "SSE",
		"name":        "SSE Test Project",
		"description": "",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create project: %d %s", resp.StatusCode, body)
	}
	var cp CreateProjectResponse
	json.Unmarshal(body, &cp)
	projectID := cp.Project.ID

	// Connect to SSE endpoint
	sseURL := base + "/events?max_events=2"
	req, _ := http.NewRequest("GET", sseURL, nil)
	req.Header.Set("X-API-Key", adminKey)
	req.Header.Set("Accept", "text/event-stream")

	sseResp, err := client.Do(req)
	if err != nil {
		t.Fatalf("SSE connection failed: %v", err)
	}
	defer sseResp.Body.Close()

	if sseResp.StatusCode != 200 {
		bodyBytes, _ := io.ReadAll(sseResp.Body)
		t.Fatalf("expected 200 for SSE, got %d, body: %s", sseResp.StatusCode, bodyBytes)
	}

	// Trigger 2 mutations in a goroutine after a short delay
	go func() {
		time.Sleep(150 * time.Millisecond)
		doReq(t, client, "POST", base+"/projects/"+projectID+"/issues", map[string]interface{}{
			"title":    "SSE Issue 1",
			"priority": "high",
		}, adminKey)
		time.Sleep(150 * time.Millisecond)
		doReq(t, client, "POST", base+"/projects/"+projectID+"/issues", map[string]interface{}{
			"title":    "SSE Issue 2",
			"priority": "low",
		}, adminKey)
	}()

	// Read SSE events with timeout
	scanner := bufio.NewScanner(sseResp.Body)
	deadline := time.After(10 * time.Second)
	dataLines := make([]string, 0)

	for len(dataLines) < 2 {
		select {
		case <-deadline:
			t.Fatalf("timed out waiting for SSE events, got %d data lines", len(dataLines))
			return
		default:
			if !scanner.Scan() {
				break
			}
			line := scanner.Text()
			if strings.HasPrefix(line, "data:") {
				dataLines = append(dataLines, strings.TrimPrefix(line, "data:"))
			}
		}
	}

	if len(dataLines) < 2 {
		t.Fatalf("expected at least 2 SSE data events, got %d", len(dataLines))
	}

	// Verify the events are valid JSON with expected structure
	for i, data := range dataLines {
		var event AuditEvent
		if err := json.Unmarshal([]byte(data), &event); err != nil {
			t.Fatalf("SSE event %d is not valid JSON: %v (data: %s)", i, err, data)
		}
		if event.Type == "" {
			t.Errorf("SSE event %d has empty type", i)
		}
	}
}

// ──────────────────────────────────────────────
// QA-06: Concurrent Load QA
// ──────────────────────────────────────────────

func TestQA06_ConcurrentLoad(t *testing.T) {
	srv := setupTestServer(t)
	base := srv.URL + "/api/v1"
	client := srv.Client()

	// Create a project
	resp, body := doReq(t, client, "POST", base+"/projects", map[string]string{
		"key":         "LOAD",
		"name":        "Load Test Project",
		"description": "",
	}, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("create project: %d %s", resp.StatusCode, body)
	}
	var cp CreateProjectResponse
	json.Unmarshal(body, &cp)
	projectID := cp.Project.ID

	var wg sync.WaitGroup
	var mu sync.Mutex
	errCount := 0
	issueIDs := make([]string, 0, 15)

	// 15 concurrent goroutines creating issues
	for i := 0; i < 15; i++ {
		wg.Add(1)
		go func(n int) {
			defer wg.Done()
			resp, body := doReq(t, client, "POST", base+"/projects/"+projectID+"/issues", map[string]interface{}{
				"title":       fmt.Sprintf("Concurrent Issue %d", n),
				"description": "load test",
				"priority":    "medium",
			}, adminKey)
			if resp.StatusCode != 200 {
				mu.Lock()
				errCount++
				mu.Unlock()
				return
			}
			var ci CreateIssueResponse
			json.Unmarshal(body, &ci)
			mu.Lock()
			issueIDs = append(issueIDs, ci.Issue.ID)
			mu.Unlock()
		}(i)
	}
	wg.Wait()

	if errCount > 0 {
		t.Fatalf("expected 0 errors during concurrent creates, got %d", errCount)
	}

	// Verify all 15 issues were created
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/issues?limit=100", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("list issues: %d %s", resp.StatusCode, body)
	}
	var li ListIssuesResponse
	json.Unmarshal(body, &li)
	if li.Total != 15 {
		t.Fatalf("expected 15 total issues, got %d", li.Total)
	}

	// Concurrent reads and updates
	errCount = 0
	for i := 0; i < 15; i++ {
		wg.Add(1)
		go func(n int) {
			defer wg.Done()
			// Read
			resp, _ := doReq(t, client, "GET", base+"/projects/"+projectID+"/issues?limit=100", nil, adminKey)
			if resp.StatusCode != 200 {
				mu.Lock()
				errCount++
				mu.Unlock()
				return
			}
			// Update
			mu.Lock()
			id := issueIDs[n%len(issueIDs)]
			mu.Unlock()
			resp2, _ := doReq(t, client, "PATCH", base+"/issues/"+id, map[string]string{
				"status": "in_progress",
			}, adminKey)
			if resp2.StatusCode != 200 {
				mu.Lock()
				errCount++
				mu.Unlock()
			}
		}(i)
	}
	wg.Wait()

	if errCount > 0 {
		t.Fatalf("expected 0 errors during concurrent reads/updates, got %d", errCount)
	}

	// Verify stats are consistent
	resp, body = doReq(t, client, "GET", base+"/projects/"+projectID+"/stats", nil, adminKey)
	if resp.StatusCode != 200 {
		t.Fatalf("stats: %d %s", resp.StatusCode, body)
	}
	var ps GetProjectStatsResponse
	json.Unmarshal(body, &ps)
	if ps.Stats.TotalIssues != 15 {
		t.Fatalf("expected 15 total issues in stats, got %d", ps.Stats.TotalIssues)
	}
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}