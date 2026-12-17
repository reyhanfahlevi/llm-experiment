package main

import (
	"crypto/rand"
	"fmt"
	"strings"
	"sync"
	"time"
)

// generateID creates a random hex ID
func generateID() string {
	b := make([]byte, 16)
	rand.Read(b)
	return fmt.Sprintf("%x", b)
}

// Store is a thread-safe in-memory data store with pub/sub event broker.
type Store struct {
	mu         sync.RWMutex
	projects   map[string]Project
	issues     map[string]Issue
	comments   map[string]Comment
	milestones map[string]Milestone
	webhooks   map[string]Webhook

	// pub/sub
	subscribers []chan AuditEvent
}

// NewStore creates a new Store.
func NewStore() *Store {
	return &Store{
		projects:   make(map[string]Project),
		issues:     make(map[string]Issue),
		comments:   make(map[string]Comment),
		milestones: make(map[string]Milestone),
		webhooks:   make(map[string]Webhook),
	}
}

// ──────────────────────────────────────────────
// Pub/Sub Broker
// ──────────────────────────────────────────────

// Subscribe returns a channel that receives AuditEvents and an unsubscribe function.
func (s *Store) Subscribe() (<-chan AuditEvent, func()) {
	ch := make(chan AuditEvent, 64)
	s.mu.Lock()
	s.subscribers = append(s.subscribers, ch)
	s.mu.Unlock()

	unsubscribe := func() {
		s.mu.Lock()
		defer s.mu.Unlock()
		for i, sub := range s.subscribers {
			if sub == ch {
				s.subscribers = append(s.subscribers[:i], s.subscribers[i+1:]...)
				close(ch)
				return
			}
		}
	}
	return ch, unsubscribe
}

// Publish sends an AuditEvent to all subscribers.
func (s *Store) Publish(event AuditEvent) {
	s.mu.RLock()
	subs := make([]chan AuditEvent, len(s.subscribers))
	copy(subs, s.subscribers)
	s.mu.RUnlock()

	for _, ch := range subs {
		select {
		case ch <- event:
		default:
			// drop if full
		}
	}
}

// ──────────────────────────────────────────────
// Project CRUD
// ──────────────────────────────────────────────

func (s *Store) CreateProject(key, name, description string) (Project, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	// Check unique key
	for _, p := range s.projects {
		if strings.EqualFold(p.Key, key) {
			return Project{}, fmt.Errorf("project key %q already exists", key)
		}
	}

	p := Project{
		ID:          generateID(),
		Key:         strings.ToUpper(key),
		Name:        name,
		Description: description,
		CreatedAt:   time.Now().UTC(),
	}
	s.projects[p.ID] = p
	return p, nil
}

func (s *Store) GetProject(id string) (Project, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	p, ok := s.projects[id]
	return p, ok
}

func (s *Store) ListProjects(limit, offset int) ([]Project, int) {
	s.mu.RLock()
	defer s.mu.RUnlock()

	all := make([]Project, 0, len(s.projects))
	for _, p := range s.projects {
		all = append(all, p)
	}
	total := len(all)

	if offset >= total {
		return nil, total
	}
	all = all[offset:]
	if limit > 0 && limit < len(all) {
		all = all[:limit]
	}
	return all, total
}

func (s *Store) DeleteProject(id string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.projects[id]; !ok {
		return false
	}
	delete(s.projects, id)
	// Also delete associated issues, comments, milestones, webhooks
	for iid, issue := range s.issues {
		if issue.ProjectID == id {
			delete(s.issues, iid)
			for cid, c := range s.comments {
				if c.IssueID == iid {
					delete(s.comments, cid)
				}
			}
		}
	}
	for mid, m := range s.milestones {
		if m.ProjectID == id {
			delete(s.milestones, mid)
		}
	}
	for wid, w := range s.webhooks {
		if w.ProjectID == id {
			delete(s.webhooks, wid)
		}
	}
	return true
}

// ──────────────────────────────────────────────
// Issue CRUD
// ──────────────────────────────────────────────

func (s *Store) CreateIssue(projectID, title, description, priority, assignee, createdBy string, labels []string, milestoneID *string) (Issue, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()

	if _, ok := s.projects[projectID]; !ok {
		return Issue{}, false
	}

	now := time.Now().UTC()
	issue := Issue{
		ID:          generateID(),
		ProjectID:   projectID,
		Title:       title,
		Description: description,
		Status:      "open",
		Priority:    priority,
		Assignee:    assignee,
		Labels:      labels,
		MilestoneID: milestoneID,
		CreatedBy:   createdBy,
		CreatedAt:   now,
		UpdatedAt:   now,
	}
	s.issues[issue.ID] = issue
	return issue, true
}

func (s *Store) GetIssue(id string) (Issue, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	issue, ok := s.issues[id]
	return issue, ok
}

// ListIssues filters and paginates issues for a project.
func (s *Store) ListIssues(projectID, status, priority, assignee, q, milestoneID string, limit, offset int) ([]Issue, int) {
	s.mu.RLock()
	defer s.mu.RUnlock()

	var filtered []Issue
	for _, issue := range s.issues {
		if issue.ProjectID != projectID {
			continue
		}
		if status != "" && issue.Status != status {
			continue
		}
		if priority != "" && issue.Priority != priority {
			continue
		}
		if assignee != "" && issue.Assignee != assignee {
			continue
		}
		if milestoneID != "" {
			if issue.MilestoneID == nil || *issue.MilestoneID != milestoneID {
				continue
			}
		}
		if q != "" {
			qLower := strings.ToLower(q)
			if !strings.Contains(strings.ToLower(issue.Title), qLower) &&
				!strings.Contains(strings.ToLower(issue.Description), qLower) {
				continue
			}
		}
		filtered = append(filtered, issue)
	}

	total := len(filtered)
	if offset >= total {
		return nil, total
	}
	filtered = filtered[offset:]
	if limit > 0 && limit < len(filtered) {
		filtered = filtered[:limit]
	}
	return filtered, total
}

func (s *Store) UpdateIssue(id string, updates map[string]interface{}) (Issue, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()

	issue, ok := s.issues[id]
	if !ok {
		return Issue{}, false
	}

	if v, ok := updates["title"].(string); ok {
		issue.Title = v
	}
	if v, ok := updates["description"].(string); ok {
		issue.Description = v
	}
	if v, ok := updates["status"].(string); ok {
		issue.Status = v
	}
	if v, ok := updates["priority"].(string); ok {
		issue.Priority = v
	}
	if v, ok := updates["assignee"].(string); ok {
		issue.Assignee = v
	}
	if v, ok := updates["labels"].([]string); ok {
		issue.Labels = v
	}
	if v, ok := updates["milestone_id"].(*string); ok {
		issue.MilestoneID = v
	}
	issue.UpdatedAt = time.Now().UTC()
	s.issues[id] = issue
	return issue, true
}

func (s *Store) DeleteIssue(id string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.issues[id]; !ok {
		return false
	}
	delete(s.issues, id)
	for cid, c := range s.comments {
		if c.IssueID == id {
			delete(s.comments, cid)
		}
	}
	return true
}

// ──────────────────────────────────────────────
// Comment CRUD
// ──────────────────────────────────────────────

func (s *Store) CreateComment(issueID, author, body string) (Comment, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()

	if _, ok := s.issues[issueID]; !ok {
		return Comment{}, false
	}

	c := Comment{
		ID:        generateID(),
		IssueID:   issueID,
		Author:    author,
		Body:      body,
		CreatedAt: time.Now().UTC(),
	}
	s.comments[c.ID] = c
	return c, true
}

func (s *Store) ListComments(issueID string) []Comment {
	s.mu.RLock()
	defer s.mu.RUnlock()

	var result []Comment
	for _, c := range s.comments {
		if c.IssueID == issueID {
			result = append(result, c)
		}
	}
	return result
}

// ──────────────────────────────────────────────
// Milestone CRUD
// ──────────────────────────────────────────────

func (s *Store) CreateMilestone(projectID, title, dueDate string) (Milestone, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()

	if _, ok := s.projects[projectID]; !ok {
		return Milestone{}, false
	}

	m := Milestone{
		ID:        generateID(),
		ProjectID: projectID,
		Title:     title,
		DueDate:   dueDate,
		Status:    "open",
		CreatedAt: time.Now().UTC(),
	}
	s.milestones[m.ID] = m
	return m, true
}

func (s *Store) GetMilestone(id string) (Milestone, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	m, ok := s.milestones[id]
	return m, ok
}

func (s *Store) ListMilestones(projectID string) []Milestone {
	s.mu.RLock()
	defer s.mu.RUnlock()

	var result []Milestone
	for _, m := range s.milestones {
		if m.ProjectID == projectID {
			result = append(result, m)
		}
	}
	return result
}

func (s *Store) UpdateMilestone(id string, updates map[string]interface{}) (Milestone, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()

	m, ok := s.milestones[id]
	if !ok {
		return Milestone{}, false
	}

	if v, ok := updates["title"].(string); ok {
		m.Title = v
	}
	if v, ok := updates["due_date"].(string); ok {
		m.DueDate = v
	}
	if v, ok := updates["status"].(string); ok {
		m.Status = v
	}
	s.milestones[id] = m
	return m, true
}

func (s *Store) DeleteMilestone(id string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.milestones[id]; !ok {
		return false
	}
	delete(s.milestones, id)
	return true
}

func (s *Store) GetMilestoneProgress(id string) (MilestoneProgress, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()

	if _, ok := s.milestones[id]; !ok {
		return MilestoneProgress{}, false
	}

	progress := MilestoneProgress{}
	for _, issue := range s.issues {
		if issue.MilestoneID != nil && *issue.MilestoneID == id {
			progress.TotalIssues++
			if issue.Status == "done" {
				progress.DoneIssues++
			}
		}
	}
	if progress.TotalIssues > 0 {
		progress.CompletionPct = float64(progress.DoneIssues) / float64(progress.TotalIssues) * 100
	}
	return progress, true
}

// ──────────────────────────────────────────────
// Webhook CRUD
// ──────────────────────────────────────────────

func (s *Store) CreateWebhook(projectID, url, secret string, events []string) (Webhook, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()

	if _, ok := s.projects[projectID]; !ok {
		return Webhook{}, false
	}

	w := Webhook{
		ID:        generateID(),
		ProjectID: projectID,
		URL:       url,
		Secret:    secret,
		Events:    events,
		Active:    true,
		CreatedAt: time.Now().UTC(),
	}
	s.webhooks[w.ID] = w
	return w, true
}

func (s *Store) ListWebhooks(projectID string) []Webhook {
	s.mu.RLock()
	defer s.mu.RUnlock()

	var result []Webhook
	for _, w := range s.webhooks {
		if w.ProjectID == projectID {
			result = append(result, w)
		}
	}
	return result
}

func (s *Store) DeleteWebhook(id string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.webhooks[id]; !ok {
		return false
	}
	delete(s.webhooks, id)
	return true
}

// ──────────────────────────────────────────────
// Stats
// ──────────────────────────────────────────────

func (s *Store) GetProjectStats(projectID string) (ProjectStats, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()

	if _, ok := s.projects[projectID]; !ok {
		return ProjectStats{}, false
	}

	stats := ProjectStats{ProjectID: projectID}
	for _, issue := range s.issues {
		if issue.ProjectID != projectID {
			continue
		}
		stats.TotalIssues++
		switch issue.Status {
		case "open":
			stats.StatusCounts.Open++
		case "in_progress":
			stats.StatusCounts.InProgress++
		case "review":
			stats.StatusCounts.Review++
		case "done":
			stats.StatusCounts.Done++
		}
		switch issue.Priority {
		case "low":
			stats.PriorityCounts.Low++
		case "medium":
			stats.PriorityCounts.Medium++
		case "high":
			stats.PriorityCounts.High++
		case "critical":
			stats.PriorityCounts.Critical++
		}
	}
	return stats, true
}

// ──────────────────────────────────────────────
// Export helpers
// ──────────────────────────────────────────────

func (s *Store) GetProjectIssues(projectID string) []Issue {
	s.mu.RLock()
	defer s.mu.RUnlock()

	var result []Issue
	for _, issue := range s.issues {
		if issue.ProjectID == projectID {
			result = append(result, issue)
		}
	}
	return result
}

func (s *Store) GetProjectMilestones(projectID string) []Milestone {
	return s.ListMilestones(projectID)
}

func (s *Store) GetIssueComments(issueID string) []Comment {
	return s.ListComments(issueID)
}