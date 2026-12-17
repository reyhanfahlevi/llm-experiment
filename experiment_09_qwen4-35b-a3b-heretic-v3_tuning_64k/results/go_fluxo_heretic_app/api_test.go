package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
)

func setupApp() *httptest.Server {
	app := NewApp()
	return httptest.NewServer(app)
}

func doRequest(t *testing.T, method, url, apiKey string, body interface{}) *http.Response {
	t.Helper()
	var buf bytes.Buffer
	if body != nil {
		json.NewEncoder(&buf).Encode(body)
	}
	req, err := http.NewRequest(method, url, &buf)
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Content-Type", "application/json")
	if apiKey != "" {
		req.Header.Set("X-API-Key", apiKey)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	return resp
}

func TestHealth(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	resp := doRequest(t, "GET", ts.URL+"/health", "", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var hr HealthResponse
	json.NewDecoder(resp.Body).Decode(&hr)
	if hr.Status != "ok" {
		t.Fatalf("expected ok, got %s", hr.Status)
	}
}

func TestDocs(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	resp := doRequest(t, "GET", ts.URL+"/docs", "", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200 for /docs, got %d", resp.StatusCode)
	}
}

func TestAuth_MissingKey(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	resp := doRequest(t, "GET", ts.URL+"/api/v1/projects", "", nil)
	if resp.StatusCode != 401 {
		t.Fatalf("expected 401, got %d", resp.StatusCode)
	}
}

func TestAuth_InvalidKey(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	resp := doRequest(t, "GET", ts.URL+"/api/v1/projects", "bad-key", nil)
	if resp.StatusCode != 401 {
		t.Fatalf("expected 401, got %d", resp.StatusCode)
	}
}

func TestProjects_CRUD(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	// Create project (member can create)
	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-user-key", CreateProjectRequest{
		Key:         "PROJ",
		Name:        "My Project",
		Description: "A test project",
	})
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var createRes CreateProjectResponse
	json.NewDecoder(resp.Body).Decode(&createRes)
	projectID := createRes.Project.ID
	if projectID == "" {
		t.Fatal("empty project ID")
	}

	// List projects
	resp = doRequest(t, "GET", ts.URL+"/api/v1/projects", "dev-admin-key", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var listRes ListProjectsResponse
	json.NewDecoder(resp.Body).Decode(&listRes)
	if listRes.Total != 1 {
		t.Fatalf("expected 1 project, got %d", listRes.Total)
	}

	// Get project
	resp = doRequest(t, "GET", ts.URL+"/api/v1/projects/"+projectID, "dev-admin-key", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var getRes GetProjectResponse
	json.NewDecoder(resp.Body).Decode(&getRes)
	if getRes.Project.Key != "PROJ" {
		t.Fatalf("expected key PROJ, got %s", getRes.Project.Key)
	}

	// Get project not found
	resp = doRequest(t, "GET", ts.URL+"/api/v1/projects/nonexistent", "dev-admin-key", nil)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404, got %d", resp.StatusCode)
	}

	// Delete project - member gets 403
	resp = doRequest(t, "DELETE", ts.URL+"/api/v1/projects/"+projectID, "dev-user-key", nil)
	if resp.StatusCode != 403 {
		t.Fatalf("expected 403 for member delete, got %d", resp.StatusCode)
	}

	// Delete project - admin succeeds
	resp = doRequest(t, "DELETE", ts.URL+"/api/v1/projects/"+projectID, "dev-admin-key", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200 for admin delete, got %d", resp.StatusCode)
	}
}

func TestProjects_Validation(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	// Missing name
	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", map[string]string{
		"key": "VAL",
	})
	if resp.StatusCode != 400 {
		t.Fatalf("expected 400, got %d", resp.StatusCode)
	}
}

func TestProjects_DuplicateKey(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "DUP", Name: "First",
	})
	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "DUP", Name: "Second",
	})
	if resp.StatusCode != 400 {
		t.Fatalf("expected 400 for duplicate key, got %d", resp.StatusCode)
	}
}

func TestProjects_Stats(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	// Create project
	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "STA", Name: "Stats Project",
	})
	var createRes CreateProjectResponse
	json.NewDecoder(resp.Body).Decode(&createRes)
	pid := createRes.Project.ID

	// Create issues
	doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", CreateIssueRequest{
		ProjectID: pid, Title: "Bug", Priority: "high",
	})
	doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", CreateIssueRequest{
		ProjectID: pid, Title: "Feature", Priority: "low",
	})

	// Get stats
	resp = doRequest(t, "GET", ts.URL+"/api/v1/projects/"+pid+"/stats", "dev-admin-key", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var statsRes GetProjectStatsResponse
	json.NewDecoder(resp.Body).Decode(&statsRes)
	if statsRes.Stats.Total != 2 {
		t.Fatalf("expected 2 total, got %d", statsRes.Stats.Total)
	}
	if statsRes.Stats.ByPriority.High != 1 || statsRes.Stats.ByPriority.Low != 1 {
		t.Fatalf("unexpected priority stats: %+v", statsRes.Stats.ByPriority)
	}
}

func TestIssues_CRUD(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	// Create project
	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "ISS", Name: "Issue Project",
	})
	var projRes CreateProjectResponse
	json.NewDecoder(resp.Body).Decode(&projRes)
	pid := projRes.Project.ID

	// Create issue
	resp = doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", CreateIssueRequest{
		ProjectID: pid,
		Title:     "Test Issue",
		Priority:  "medium",
		Assignee:  "dev",
		Labels:    []string{"test"},
	})
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var issueRes CreateIssueResponse
	json.NewDecoder(resp.Body).Decode(&issueRes)
	issueID := issueRes.Issue.ID
	if issueRes.Issue.Status != "open" {
		t.Fatalf("expected open, got %s", issueRes.Issue.Status)
	}
	if issueRes.Issue.CreatedBy != "Admin" {
		t.Fatalf("expected Admin, got %s", issueRes.Issue.CreatedBy)
	}

	// Get issue
	resp = doRequest(t, "GET", ts.URL+"/api/v1/issues/"+issueID, "dev-admin-key", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}

	// Update issue
	resp = doRequest(t, "PATCH", ts.URL+"/api/v1/issues/"+issueID, "dev-admin-key", map[string]interface{}{
		"status": "in_progress",
		"title":  "Updated Issue",
	})
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var updateRes UpdateIssueResponse
	json.NewDecoder(resp.Body).Decode(&updateRes)
	if updateRes.Issue.Status != "in_progress" {
		t.Fatalf("expected in_progress, got %s", updateRes.Issue.Status)
	}
	if updateRes.Issue.Title != "Updated Issue" {
		t.Fatalf("expected Updated Issue, got %s", updateRes.Issue.Title)
	}

	// Delete issue
	resp = doRequest(t, "DELETE", ts.URL+"/api/v1/issues/"+issueID, "dev-admin-key", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}

	// Get deleted issue -> 404
	resp = doRequest(t, "GET", ts.URL+"/api/v1/issues/"+issueID, "dev-admin-key", nil)
	if resp.StatusCode != 404 {
		t.Fatalf("expected 404, got %d", resp.StatusCode)
	}
}

func TestIssues_Filtering(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	// Create project
	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "FIL", Name: "Filter Project",
	})
	var projRes CreateProjectResponse
	json.NewDecoder(resp.Body).Decode(&projRes)
	pid := projRes.Project.ID

	// Create multiple issues
	for i, p := range []string{"low", "high", "critical"} {
		doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", CreateIssueRequest{
			ProjectID: pid,
			Title:     fmt.Sprintf("Issue %d", i),
			Priority:  p,
			Assignee:  "dev",
		})
	}

	// Filter by priority
	resp = doRequest(t, "GET", ts.URL+"/api/v1/projects/"+pid+"/issues?priority=high", "dev-admin-key", nil)
	var listRes ListIssuesResponse
	json.NewDecoder(resp.Body).Decode(&listRes)
	if listRes.Total != 1 {
		t.Fatalf("expected 1 high priority issue, got %d", listRes.Total)
	}

	// Search
	resp = doRequest(t, "GET", ts.URL+"/api/v1/projects/"+pid+"/issues?q=Issue+1", "dev-admin-key", nil)
	json.NewDecoder(resp.Body).Decode(&listRes)
	if listRes.Total != 1 {
		t.Fatalf("expected 1 issue matching 'Issue 1', got %d", listRes.Total)
	}

	// Pagination
	resp = doRequest(t, "GET", ts.URL+"/api/v1/projects/"+pid+"/issues?limit=2&offset=0", "dev-admin-key", nil)
	json.NewDecoder(resp.Body).Decode(&listRes)
	if listRes.Total != 3 || len(listRes.Items) != 2 {
		t.Fatalf("expected total=3, items=2, got total=%d items=%d", listRes.Total, len(listRes.Items))
	}
}

func TestIssues_Validation(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "IVL", Name: "Validation Project",
	})
	var projRes CreateProjectResponse
	json.NewDecoder(resp.Body).Decode(&projRes)
	pid := projRes.Project.ID

	// Missing title
	resp = doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", map[string]interface{}{
		"project_id": pid,
		"priority":   "low",
	})
	if resp.StatusCode != 400 {
		t.Fatalf("expected 400, got %d", resp.StatusCode)
	}

	// Invalid priority
	resp = doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", map[string]interface{}{
		"project_id": pid,
		"title":      "Test",
		"priority":   "invalid",
	})
	if resp.StatusCode != 400 {
		t.Fatalf("expected 400 for invalid priority, got %d", resp.StatusCode)
	}
}

func TestComments_CRUD(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	// Create project + issue
	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "CMT", Name: "Comment Project",
	})
	var projRes CreateProjectResponse
	json.NewDecoder(resp.Body).Decode(&projRes)
	pid := projRes.Project.ID

	resp = doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", CreateIssueRequest{
		ProjectID: pid, Title: "Issue for comments", Priority: "low",
	})
	var issueRes CreateIssueResponse
	json.NewDecoder(resp.Body).Decode(&issueRes)
	issueID := issueRes.Issue.ID

	// Create comment
	resp = doRequest(t, "POST", ts.URL+"/api/v1/issues/"+issueID+"/comments", "dev-user-key", CreateCommentRequest{
		ID:   issueID,
		Body: "This is a comment",
	})
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var commentRes CreateCommentResponse
	json.NewDecoder(resp.Body).Decode(&commentRes)
	if commentRes.Comment.Author != "Member" {
		t.Fatalf("expected Member, got %s", commentRes.Comment.Author)
	}

	// List comments
	resp = doRequest(t, "GET", ts.URL+"/api/v1/issues/"+issueID+"/comments", "dev-admin-key", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var listRes ListCommentsResponse
	json.NewDecoder(resp.Body).Decode(&listRes)
	if listRes.Total != 1 {
		t.Fatalf("expected 1 comment, got %d", listRes.Total)
	}
}

func TestComments_Validation(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "CMV", Name: "Comment Validation",
	})
	var projRes CreateProjectResponse
	json.NewDecoder(resp.Body).Decode(&projRes)
	pid := projRes.Project.ID

	resp = doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", CreateIssueRequest{
		ProjectID: pid, Title: "Issue", Priority: "low",
	})
	var issueRes CreateIssueResponse
	json.NewDecoder(resp.Body).Decode(&issueRes)

	// Missing body
	resp = doRequest(t, "POST", ts.URL+"/api/v1/issues/"+issueRes.Issue.ID+"/comments", "dev-admin-key", map[string]string{
		"id": issueRes.Issue.ID,
	})
	if resp.StatusCode != 400 {
		t.Fatalf("expected 400, got %d", resp.StatusCode)
	}
}