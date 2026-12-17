package main

import (
	"sync"
	"testing"
)

func TestStore_ProjectCRUD(t *testing.T) {
	store := NewStore()

	// Create
	p, err := store.CreateProject("TEST", "Test Project", "A test project")
	if err != nil {
		t.Fatalf("CreateProject failed: %v", err)
	}
	if p.Key != "TEST" {
		t.Errorf("expected key TEST, got %s", p.Key)
	}
	if p.ID == "" {
		t.Error("expected non-empty ID")
	}

	// Duplicate key
	_, err = store.CreateProject("test", "Dup", "")
	if err == nil {
		t.Error("expected error for duplicate key")
	}

	// Get
	got, ok := store.GetProject(p.ID)
	if !ok {
		t.Fatal("GetProject failed")
	}
	if got.Name != "Test Project" {
		t.Errorf("expected 'Test Project', got %s", got.Name)
	}

	// List
	projects, total := store.ListProjects(10, 0)
	if total != 1 {
		t.Errorf("expected total 1, got %d", total)
	}
	if len(projects) != 1 {
		t.Errorf("expected 1 project, got %d", len(projects))
	}

	// Delete
	ok = store.DeleteProject(p.ID)
	if !ok {
		t.Fatal("DeleteProject failed")
	}
	_, ok = store.GetProject(p.ID)
	if ok {
		t.Error("project should be deleted")
	}
}

func TestStore_IssueCRUD(t *testing.T) {
	store := NewStore()

	p, _ := store.CreateProject("ISS", "Issue Project", "")

	// Create issue
	issue, ok := store.CreateIssue(p.ID, "Bug 1", "Found a bug", "high", "dev1", "admin", []string{"bug", "urgent"}, nil)
	if !ok {
		t.Fatal("CreateIssue failed")
	}
	if issue.Status != "open" {
		t.Errorf("expected status open, got %s", issue.Status)
	}
	if issue.Priority != "high" {
		t.Errorf("expected priority high, got %s", issue.Priority)
	}
	if issue.CreatedBy != "admin" {
		t.Errorf("expected createdBy admin, got %s", issue.CreatedBy)
	}

	// Get issue
	got, ok := store.GetIssue(issue.ID)
	if !ok {
		t.Fatal("GetIssue failed")
	}
	if got.Title != "Bug 1" {
		t.Errorf("expected title 'Bug 1', got %s", got.Title)
	}

	// Update issue
	newTitle := "Bug 1 Fixed"
	newStatus := "in_progress"
	updated, ok := store.UpdateIssue(issue.ID, map[string]interface{}{
		"title":  newTitle,
		"status": newStatus,
	})
	if !ok {
		t.Fatal("UpdateIssue failed")
	}
	if updated.Title != newTitle {
		t.Errorf("expected title %s, got %s", newTitle, updated.Title)
	}
	if updated.Status != newStatus {
		t.Errorf("expected status %s, got %s", newStatus, updated.Status)
	}

	// Delete issue
	ok = store.DeleteIssue(issue.ID)
	if !ok {
		t.Fatal("DeleteIssue failed")
	}
	_, ok = store.GetIssue(issue.ID)
	if ok {
		t.Error("issue should be deleted")
	}

	// Create issue for non-existent project
	_, ok = store.CreateIssue("nonexistent", "Title", "", "low", "", "user", nil, nil)
	if ok {
		t.Error("expected failure for non-existent project")
	}
}

func TestStore_IssueFiltering(t *testing.T) {
	store := NewStore()

	p, _ := store.CreateProject("FLT", "Filter Project", "")

	store.CreateIssue(p.ID, "Login bug", "Cannot login", "high", "alice", "admin", nil, nil)
	store.CreateIssue(p.ID, "Signup bug", "Cannot signup", "low", "bob", "admin", nil, nil)
	store.CreateIssue(p.ID, "Feature request", "Dark mode", "medium", "alice", "admin", nil, nil)

	// Update one to in_progress
	store.UpdateIssue(p.ID, map[string]interface{}{}) // no-op to verify it doesn't crash

	// Filter by assignee
	issues, total := store.ListIssues(p.ID, "", "", "alice", "", "", 20, 0)
	if total != 2 {
		t.Errorf("expected 2 issues for alice, got %d", total)
	}
	if len(issues) != 2 {
		t.Errorf("expected 2 items, got %d", len(issues))
	}

	// Filter by priority
	issues, total = store.ListIssues(p.ID, "", "high", "", "", "", 20, 0)
	if total != 1 {
		t.Errorf("expected 1 high priority issue, got %d", total)
	}

	// Search by title
	issues, total = store.ListIssues(p.ID, "", "", "", "login", "", 20, 0)
	if total != 1 {
		t.Errorf("expected 1 issue matching 'login', got %d", total)
	}

	// Search by description
	issues, total = store.ListIssues(p.ID, "", "", "", "signup", "", 20, 0)
	if total != 1 {
		t.Errorf("expected 1 issue matching 'signup', got %d", total)
	}
}

func TestStore_Pagination(t *testing.T) {
	store := NewStore()

	p, _ := store.CreateProject("PGN", "Pagination Project", "")

	for i := 0; i < 10; i++ {
		store.CreateIssue(p.ID, "Issue", "desc", "low", "", "admin", nil, nil)
	}

	// Page 1
	issues, total := store.ListIssues(p.ID, "", "", "", "", "", 3, 0)
	if total != 10 {
		t.Errorf("expected total 10, got %d", total)
	}
	if len(issues) != 3 {
		t.Errorf("expected 3 items, got %d", len(issues))
	}

	// Page 2
	issues, total = store.ListIssues(p.ID, "", "", "", "", "", 3, 3)
	if total != 10 {
		t.Errorf("expected total 10, got %d", total)
	}
	if len(issues) != 3 {
		t.Errorf("expected 3 items, got %d", len(issues))
	}

	// Offset beyond total
	issues, total = store.ListIssues(p.ID, "", "", "", "", "", 3, 100)
	if total != 10 {
		t.Errorf("expected total 10, got %d", total)
	}
	if len(issues) != 0 {
		t.Errorf("expected 0 items, got %d", len(issues))
	}
}

func TestStore_Stats(t *testing.T) {
	store := NewStore()

	p, _ := store.CreateProject("STT", "Stats Project", "")

	i1, _ := store.CreateIssue(p.ID, "I1", "", "low", "", "admin", nil, nil)
	store.CreateIssue(p.ID, "I2", "", "high", "", "admin", nil, nil)
	store.CreateIssue(p.ID, "I3", "", "critical", "", "admin", nil, nil)

	// Update statuses
	store.UpdateIssue(i1.ID, map[string]interface{}{"status": "done"})

	stats, ok := store.GetProjectStats(p.ID)
	if !ok {
		t.Fatal("GetProjectStats failed")
	}
	if stats.TotalIssues != 3 {
		t.Errorf("expected 3 total issues, got %d", stats.TotalIssues)
	}
	if stats.StatusCounts.Done != 1 {
		t.Errorf("expected 1 done, got %d", stats.StatusCounts.Done)
	}
	if stats.StatusCounts.Open != 2 {
		t.Errorf("expected 2 open, got %d", stats.StatusCounts.Open)
	}
	if stats.PriorityCounts.Low != 1 {
		t.Errorf("expected 1 low, got %d", stats.PriorityCounts.Low)
	}
	if stats.PriorityCounts.High != 1 {
		t.Errorf("expected 1 high, got %d", stats.PriorityCounts.High)
	}
	if stats.PriorityCounts.Critical != 1 {
		t.Errorf("expected 1 critical, got %d", stats.PriorityCounts.Critical)
	}

	// Non-existent project
	_, ok = store.GetProjectStats("nonexistent")
	if ok {
		t.Error("expected false for non-existent project")
	}
}

func TestStore_Comments(t *testing.T) {
	store := NewStore()

	p, _ := store.CreateProject("CMT", "Comment Project", "")
	issue, _ := store.CreateIssue(p.ID, "Issue", "", "low", "", "admin", nil, nil)

	c1, ok := store.CreateComment(issue.ID, "alice", "First comment")
	if !ok {
		t.Fatal("CreateComment failed")
	}
	if c1.Author != "alice" {
		t.Errorf("expected author alice, got %s", c1.Author)
	}

	store.CreateComment(issue.ID, "bob", "Second comment")

	comments := store.ListComments(issue.ID)
	if len(comments) != 2 {
		t.Errorf("expected 2 comments, got %d", len(comments))
	}

	// Comment on non-existent issue
	_, ok = store.CreateComment("nonexistent", "user", "body")
	if ok {
		t.Error("expected failure for non-existent issue")
	}
}

func TestStore_Concurrency(t *testing.T) {
	store := NewStore()

	p, _ := store.CreateProject("CON", "Concurrency Project", "")

	var wg sync.WaitGroup
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func(n int) {
			defer wg.Done()
			store.CreateIssue(p.ID, "Issue", "desc", "low", "", "admin", nil, nil)
		}(i)
	}
	wg.Wait()

	_, total := store.ListIssues(p.ID, "", "", "", "", "", 100, 0)
	if total != 50 {
		t.Errorf("expected 50 issues, got %d", total)
	}

	// Concurrent reads
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			store.ListIssues(p.ID, "", "", "", "", "", 10, 0)
			store.GetProjectStats(p.ID)
		}()
	}
	wg.Wait()
}

func TestStore_PubSub(t *testing.T) {
	store := NewStore()

	ch, unsub := store.Subscribe()
	defer unsub()

	event := AuditEvent{
		Type:  "test.event",
		Actor: "tester",
	}
	store.Publish(event)

	received := <-ch
	if received.Type != "test.event" {
		t.Errorf("expected test.event, got %s", received.Type)
	}
	if received.Actor != "tester" {
		t.Errorf("expected tester, got %s", received.Actor)
	}
}

func TestStore_Milestones(t *testing.T) {
	store := NewStore()

	p, _ := store.CreateProject("MLS", "Milestone Project", "")

	m, ok := store.CreateMilestone(p.ID, "Sprint 1", "2026-12-31")
	if !ok {
		t.Fatal("CreateMilestone failed")
	}
	if m.Status != "open" {
		t.Errorf("expected status open, got %s", m.Status)
	}

	// Create issue with milestone
	issue, _ := store.CreateIssue(p.ID, "Issue 1", "", "high", "", "admin", nil, &m.ID)
	store.CreateIssue(p.ID, "Issue 2", "", "low", "", "admin", nil, &m.ID)

	// Update issue to done
	store.UpdateIssue(issue.ID, map[string]interface{}{"status": "done"})

	progress, ok := store.GetMilestoneProgress(m.ID)
	if !ok {
		t.Fatal("GetMilestoneProgress failed")
	}
	if progress.TotalIssues != 2 {
		t.Errorf("expected 2 total issues, got %d", progress.TotalIssues)
	}
	if progress.DoneIssues != 1 {
		t.Errorf("expected 1 done issue, got %d", progress.DoneIssues)
	}
	if progress.CompletionPct != 50.0 {
		t.Errorf("expected 50%% completion, got %f", progress.CompletionPct)
	}

	// List milestones
	milestones := store.ListMilestones(p.ID)
	if len(milestones) != 1 {
		t.Errorf("expected 1 milestone, got %d", len(milestones))
	}

	// Update milestone
	newTitle := "Sprint 1 Updated"
	updated, ok := store.UpdateMilestone(m.ID, map[string]interface{}{"title": newTitle})
	if !ok {
		t.Fatal("UpdateMilestone failed")
	}
	if updated.Title != newTitle {
		t.Errorf("expected title %s, got %s", newTitle, updated.Title)
	}

	// Delete milestone
	ok = store.DeleteMilestone(m.ID)
	if !ok {
		t.Fatal("DeleteMilestone failed")
	}
}

func TestStore_Webhooks(t *testing.T) {
	store := NewStore()

	p, _ := store.CreateProject("WBH", "Webhook Project", "")

	w, ok := store.CreateWebhook(p.ID, "https://example.com/hook", "secret123", []string{"issue.created"})
	if !ok {
		t.Fatal("CreateWebhook failed")
	}
	if !w.Active {
		t.Error("expected webhook to be active")
	}

	webhooks := store.ListWebhooks(p.ID)
	if len(webhooks) != 1 {
		t.Errorf("expected 1 webhook, got %d", len(webhooks))
	}

	// Delete webhook
	ok = store.DeleteWebhook(w.ID)
	if !ok {
		t.Fatal("DeleteWebhook failed")
	}

	webhooks = store.ListWebhooks(p.ID)
	if len(webhooks) != 0 {
		t.Errorf("expected 0 webhooks after delete, got %d", len(webhooks))
	}
}