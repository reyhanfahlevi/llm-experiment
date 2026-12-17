package main

import (
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

var idCounter uint64

func generateID() string {
	n := atomic.AddUint64(&idCounter, 1)
	b := make([]byte, 8)
	rand.Read(b)
	return hex.EncodeToString(b) + "-" + hex.EncodeToString([]byte(fmt.Sprintf("%08x", n)))
}

// Store is a thread-safe in-memory store for projects, issues, comments, and an event broker.
type Store struct {
	mu       sync.RWMutex
	projects map[string]*Project
	issues   map[string]*Issue
	comments map[string]*Comment

	// Event broker
	subscribers []chan AuditEvent
}

// NewStore creates a new Store.
func NewStore() *Store {
	return &Store{
		projects: make(map[string]*Project),
		issues:   make(map[string]*Issue),
		comments: make(map[string]*Comment),
	}
}

// ─── Event Broker ────────────────────────────────────────────────────────────

// Subscribe returns a channel that receives AuditEvents and an unsubscribe function.
func (s *Store) Subscribe() (<-chan AuditEvent, func()) {
	ch := make(chan AuditEvent, 64)
	s.mu.Lock()
	s.subscribers = append(s.subscribers, ch)
	s.mu.Unlock()

	unsubscribe := func() {
		s.mu.Lock()
		for i, sub := range s.subscribers {
			if sub == ch {
				s.subscribers = append(s.subscribers[:i], s.subscribers[i+1:]...)
				break
			}
		}
		close(ch)
		s.mu.Unlock()
	}
	return ch, unsubscribe
}

// Publish sends an event to all subscribers.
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

// ─── Projects CRUD ───────────────────────────────────────────────────────────

func (s *Store) CreateProject(key, name, description string) (*Project, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	// Check unique key
	for _, p := range s.projects {
		if p.Key == key {
			return nil, &DuplicateKeyError{Key: key}
		}
	}

	p := &Project{
		ID:          generateID(),
		Key:         key,
		Name:        name,
		Description: description,
		CreatedAt:   time.Now().UTC(),
	}
	s.projects[p.ID] = p
	return p, nil
}

func (s *Store) GetProject(id string) (*Project, bool) {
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
		all = append(all, *p)
	}
	total := len(all)
	return paginate(all, limit, offset), total
}

func (s *Store) DeleteProject(id string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.projects[id]; !ok {
		return false
	}
	delete(s.projects, id)
	// cascade delete issues & comments
	for iid, issue := range s.issues {
		if issue.ProjectID == id {
			for cid, c := range s.comments {
				if c.IssueID == iid {
					delete(s.comments, cid)
				}
			}
			delete(s.issues, iid)
		}
	}
	return true
}

// ─── Issues CRUD ─────────────────────────────────────────────────────────────

func (s *Store) CreateIssue(projectID, title, description, priority, assignee string, labels []string, createdBy string) (*Issue, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.projects[projectID]; !ok {
		return nil, false
	}
	now := time.Now().UTC()
	issue := &Issue{
		ID:          generateID(),
		ProjectID:   projectID,
		Title:       title,
		Description: description,
		Status:      "open",
		Priority:    priority,
		Assignee:    assignee,
		Labels:      labels,
		CreatedBy:   createdBy,
		CreatedAt:   now,
		UpdatedAt:   now,
	}
	s.issues[issue.ID] = issue
	return issue, true
}

func (s *Store) GetIssue(id string) (*Issue, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	issue, ok := s.issues[id]
	return issue, ok
}

type IssueFilter struct {
	ProjectID string
	Status    string
	Priority  string
	Assignee  string
	Q         string
	Limit     int
	Offset    int
}

func (s *Store) ListIssues(f IssueFilter) ([]Issue, int) {
	s.mu.RLock()
	defer s.mu.RUnlock()

	var filtered []Issue
	for _, issue := range s.issues {
		if issue.ProjectID != f.ProjectID {
			continue
		}
		if f.Status != "" && issue.Status != f.Status {
			continue
		}
		if f.Priority != "" && issue.Priority != f.Priority {
			continue
		}
		if f.Assignee != "" && issue.Assignee != f.Assignee {
			continue
		}
		if f.Q != "" {
			q := strings.ToLower(f.Q)
			if !strings.Contains(strings.ToLower(issue.Title), q) && !strings.Contains(strings.ToLower(issue.Description), q) {
				continue
			}
		}
		filtered = append(filtered, *issue)
	}
	total := len(filtered)
	return paginate(filtered, f.Limit, f.Offset), total
}

func (s *Store) UpdateIssue(id string, updates IssueUpdateFields) (*Issue, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	issue, ok := s.issues[id]
	if !ok {
		return nil, false
	}
	if updates.Title != nil {
		issue.Title = *updates.Title
	}
	if updates.Description != nil {
		issue.Description = *updates.Description
	}
	if updates.Status != nil {
		issue.Status = *updates.Status
	}
	if updates.Priority != nil {
		issue.Priority = *updates.Priority
	}
	if updates.Assignee != nil {
		issue.Assignee = *updates.Assignee
	}
	if updates.Labels != nil {
		issue.Labels = updates.Labels
	}
	issue.UpdatedAt = time.Now().UTC()
	return issue, true
}

type IssueUpdateFields struct {
	Title       *string
	Description *string
	Status      *string
	Priority    *string
	Assignee    *string
	Labels      []string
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

// ─── Comments CRUD ───────────────────────────────────────────────────────────

func (s *Store) CreateComment(issueID, author, body string) (*Comment, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.issues[issueID]; !ok {
		return nil, false
	}
	c := &Comment{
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
			result = append(result, *c)
		}
	}
	return result
}

// ─── Stats ───────────────────────────────────────────────────────────────────

func (s *Store) GetProjectStats(projectID string) (*ProjectStats, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	if _, ok := s.projects[projectID]; !ok {
		return nil, false
	}
	stats := &ProjectStats{ProjectID: projectID}
	for _, issue := range s.issues {
		if issue.ProjectID != projectID {
			continue
		}
		stats.Total++
		switch issue.Status {
		case "open":
			stats.ByStatus.Open++
		case "in_progress":
			stats.ByStatus.InProgress++
		case "review":
			stats.ByStatus.Review++
		case "done":
			stats.ByStatus.Done++
		}
		switch issue.Priority {
		case "low":
			stats.ByPriority.Low++
		case "medium":
			stats.ByPriority.Medium++
		case "high":
			stats.ByPriority.High++
		case "critical":
			stats.ByPriority.Critical++
		}
	}
	return stats, true
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

func paginate[T any](items []T, limit, offset int) []T {
	if offset >= len(items) {
		return []T{}
	}
	items = items[offset:]
	if limit > 0 && limit < len(items) {
		items = items[:limit]
	}
	return items
}

// DuplicateKeyError is returned when a project key already exists.
type DuplicateKeyError struct {
	Key string
}

func (e *DuplicateKeyError) Error() string {
	return "project key already exists: " + e.Key
}