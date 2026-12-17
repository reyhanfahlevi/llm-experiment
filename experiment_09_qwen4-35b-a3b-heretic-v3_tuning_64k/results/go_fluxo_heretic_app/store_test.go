package main

import (
	"sync"
	"testing"
)

func TestStore_ProjectCRUD(t *testing.T) {
	s := NewStore()

	// Create
	p, err := s.CreateProject("TEST", "Test Project", "desc")
	if err != nil {
		t.Fatal(err)
	}
	if p.Key != "TEST" {
		t.Fatalf("expected key TEST, got %s", p.Key)
	}

	// Duplicate key
	_, err = s.CreateProject("TEST", "Dup", "")
	if err == nil {
		t.Fatal("expected duplicate key error")
	}

	// Get
	got, ok := s.GetProject(p.ID)
	if !ok || got.ID != p.ID {
		t.Fatal("GetProject failed")
	}

	// List
	projects, total := s.ListProjects(10, 0)
	if total != 1 || len(projects) != 1 {
		t.Fatalf("expected 1 project, got %d (total=%d)", len(projects), total)
	}

	// Delete
	ok = s.DeleteProject(p.ID)
	if !ok {
		t.Fatal("DeleteProject failed")
	}
	_, ok = s.GetProject(p.ID)
	if ok {
		t.Fatal("project should be gone")
	}
}

func TestStore_IssueCRUD(t *testing.T) {
	s := NewStore()
	p, _ := s.CreateProject("ISS", "Issue Project", "")

	issue, ok := s.CreateIssue(p.ID, "Bug fix", "Fix the bug", "high", "dev1", []string{"bug"}, "admin")
	if !ok {
		t.Fatal("CreateIssue failed")
	}
	if issue.Status != "open" {
		t.Fatalf("expected status open, got %s", issue.Status)
	}

	// Get
	got, ok := s.GetIssue(issue.ID)
	if !ok || got.Title != "Bug fix" {
		t.Fatal("GetIssue failed")
	}

	// Update
	newTitle := "Fixed Bug"
	newStatus := "in_progress"
	updated, ok := s.UpdateIssue(issue.ID, IssueUpdateFields{
		Title:  &newTitle,
		Status: &newStatus,
	})
	if !ok {
		t.Fatal("UpdateIssue failed")
	}
	if updated.Title != "Fixed Bug" || updated.Status != "in_progress" {
		t.Fatal("update did not apply")
	}

	// Delete
	ok = s.DeleteIssue(issue.ID)
	if !ok {
		t.Fatal("DeleteIssue failed")
	}
	_, ok = s.GetIssue(issue.ID)
	if ok {
		t.Fatal("issue should be gone")
	}
}

func TestStore_IssueFiltering(t *testing.T) {
	s := NewStore()
	p, _ := s.CreateProject("FLT", "Filter Project", "")

	s.CreateIssue(p.ID, "Alpha task", "first", "low", "alice", nil, "admin")
	s.CreateIssue(p.ID, "Beta task", "second", "high", "bob", nil, "admin")
	s.CreateIssue(p.ID, "Gamma task", "third", "critical", "alice", nil, "admin")

	// Update second to in_progress
	status := "in_progress"
	s.UpdateIssue(getFirstIssueByTitle(s, p.ID, "Beta task").ID, IssueUpdateFields{Status: &status})

	// Filter by status
	_, total := s.ListIssues(IssueFilter{ProjectID: p.ID, Status: "open"})
	if total != 2 {
		t.Fatalf("expected 2 open issues, got %d", total)
	}

	// Filter by priority
	_, total = s.ListIssues(IssueFilter{ProjectID: p.ID, Priority: "high"})
	if total != 1 {
		t.Fatalf("expected 1 high priority issue, got %d", total)
	}

	// Filter by assignee
	_, total = s.ListIssues(IssueFilter{ProjectID: p.ID, Assignee: "alice"})
	if total != 2 {
		t.Fatalf("expected 2 issues for alice, got %d", total)
	}

	// Search
	_, total = s.ListIssues(IssueFilter{ProjectID: p.ID, Q: "alpha"})
	if total != 1 {
		t.Fatalf("expected 1 issue matching 'alpha', got %d", total)
	}
}

func TestStore_Pagination(t *testing.T) {
	s := NewStore()
	p, _ := s.CreateProject("PGN", "Pagination Project", "")

	for i := 0; i < 10; i++ {
		s.CreateIssue(p.ID, "Issue", "desc", "low", "", nil, "admin")
	}

	items, total := s.ListIssues(IssueFilter{ProjectID: p.ID, Limit: 3, Offset: 0})
	if total != 10 || len(items) != 3 {
		t.Fatalf("expected 10 total, 3 items, got total=%d items=%d", total, len(items))
	}

	items, total = s.ListIssues(IssueFilter{ProjectID: p.ID, Limit: 5, Offset: 7})
	if total != 10 || len(items) != 3 {
		t.Fatalf("expected 10 total, 3 items (offset=7), got total=%d items=%d", total, len(items))
	}
}

func TestStore_Stats(t *testing.T) {
	s := NewStore()
	p, _ := s.CreateProject("STT", "Stats Project", "")

	s.CreateIssue(p.ID, "A", "", "low", "", nil, "admin")
	s.CreateIssue(p.ID, "B", "", "high", "", nil, "admin")
	s.CreateIssue(p.ID, "C", "", "critical", "", nil, "admin")

	status := "done"
	s.UpdateIssue(getFirstIssueByTitle(s, p.ID, "A").ID, IssueUpdateFields{Status: &status})

	stats, ok := s.GetProjectStats(p.ID)
	if !ok {
		t.Fatal("GetProjectStats failed")
	}
	if stats.Total != 3 {
		t.Fatalf("expected total 3, got %d", stats.Total)
	}
	if stats.ByStatus.Done != 1 || stats.ByStatus.Open != 2 {
		t.Fatalf("unexpected status counts: %+v", stats.ByStatus)
	}
	if stats.ByPriority.Low != 1 || stats.ByPriority.High != 1 || stats.ByPriority.Critical != 1 {
		t.Fatalf("unexpected priority counts: %+v", stats.ByPriority)
	}
}

func TestStore_Concurrency(t *testing.T) {
	s := NewStore()
	p, _ := s.CreateProject("CON", "Concurrency Project", "")

	var wg sync.WaitGroup
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func(n int) {
			defer wg.Done()
			s.CreateIssue(p.ID, "Concurrent", "issue", "medium", "", nil, "admin")
			s.ListIssues(IssueFilter{ProjectID: p.ID})
			s.GetProjectStats(p.ID)
		}(i)
	}
	wg.Wait()

	items, total := s.ListIssues(IssueFilter{ProjectID: p.ID})
	if total != 50 {
		t.Fatalf("expected 50 issues, got %d", total)
	}
	if len(items) != 50 {
		t.Fatalf("expected 50 items returned, got %d", len(items))
	}
}

func TestStore_Comments(t *testing.T) {
	s := NewStore()
	p, _ := s.CreateProject("CMT", "Comment Project", "")
	issue, _ := s.CreateIssue(p.ID, "Issue", "", "low", "", nil, "admin")

	c, ok := s.CreateComment(issue.ID, "admin", "First comment")
	if !ok {
		t.Fatal("CreateComment failed")
	}
	if c.Body != "First comment" {
		t.Fatal("wrong body")
	}

	comments := s.ListComments(issue.ID)
	if len(comments) != 1 {
		t.Fatalf("expected 1 comment, got %d", len(comments))
	}
}

func TestStore_Events(t *testing.T) {
	s := NewStore()
	ch, unsub := s.Subscribe()
	defer unsub()

	s.Publish(AuditEvent{Type: "test.event", Actor: "tester"})

	event := <-ch
	if event.Type != "test.event" {
		t.Fatalf("expected test.event, got %s", event.Type)
	}
}

func getFirstIssueByTitle(s *Store, projectID, title string) *Issue {
	items, _ := s.ListIssues(IssueFilter{ProjectID: projectID, Q: title})
	for _, i := range items {
		if i.Title == title {
			return &i
		}
	}
	return nil
}