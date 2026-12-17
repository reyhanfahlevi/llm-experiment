package main

import "time"

// ──────────────────────────────────────────────
// Domain Models
// ──────────────────────────────────────────────

type User struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	Role string `json:"role"`
}

type Project struct {
	ID          string    `json:"id"`
	Key         string    `json:"key"`
	Name        string    `json:"name"`
	Description string    `json:"description"`
	CreatedAt   time.Time `json:"created_at"`
}

type Milestone struct {
	ID        string    `json:"id"`
	ProjectID string    `json:"project_id"`
	Title     string    `json:"title"`
	DueDate   string    `json:"due_date"`
	Status    string    `json:"status"` // open|closed
	CreatedAt time.Time `json:"created_at"`
}

type Issue struct {
	ID          string    `json:"id"`
	ProjectID   string    `json:"project_id"`
	Title       string    `json:"title"`
	Description string    `json:"description"`
	Status      string    `json:"status"`
	Priority    string    `json:"priority"`
	Assignee    string    `json:"assignee"`
	Labels      []string  `json:"labels"`
	MilestoneID *string   `json:"milestone_id,omitempty"`
	CreatedBy   string    `json:"created_by"`
	CreatedAt   time.Time `json:"created_at"`
	UpdatedAt   time.Time `json:"updated_at"`
}

type Comment struct {
	ID        string    `json:"id"`
	IssueID   string    `json:"issue_id"`
	Author    string    `json:"author"`
	Body      string    `json:"body"`
	CreatedAt time.Time `json:"created_at"`
}

type Webhook struct {
	ID        string    `json:"id"`
	ProjectID string    `json:"project_id"`
	URL       string    `json:"url"`
	Secret    string    `json:"secret"`
	Events    []string  `json:"events"`
	Active    bool      `json:"active"`
	CreatedAt time.Time `json:"created_at"`
}

type StatusCounts struct {
	Open       int `json:"open"`
	InProgress int `json:"in_progress"`
	Review     int `json:"review"`
	Done       int `json:"done"`
}

type PriorityCounts struct {
	Low      int `json:"low"`
	Medium   int `json:"medium"`
	High     int `json:"high"`
	Critical int `json:"critical"`
}

type ProjectStats struct {
	ProjectID      string         `json:"project_id"`
	TotalIssues    int            `json:"total_issues"`
	StatusCounts   StatusCounts   `json:"status_counts"`
	PriorityCounts PriorityCounts `json:"priority_counts"`
}

type AuditEvent struct {
	Type      string      `json:"type"`
	ProjectID string      `json:"project_id,omitempty"`
	IssueID   string      `json:"issue_id,omitempty"`
	Actor     string      `json:"actor"`
	Data      interface{} `json:"data,omitempty"`
	Timestamp time.Time   `json:"timestamp"`
}

// ──────────────────────────────────────────────
// Request / Response DTOs
// ──────────────────────────────────────────────

// Projects

type CreateProjectRequest struct {
	Key         string `json:"key" validate:"required,min=2,max=10"`
	Name        string `json:"name" validate:"required"`
	Description string `json:"description"`
}

type CreateProjectResponse struct {
	Project Project `json:"project"`
}

type ListProjectsRequest struct {
	Limit  int `form:"limit" validate:"omitempty,min=1,max=100"`
	Offset int `form:"offset" validate:"omitempty,min=0"`
}

type ListProjectsResponse struct {
	Items  []Project `json:"items"`
	Total  int       `json:"total"`
	Limit  int       `json:"limit"`
	Offset int       `json:"offset"`
}

type GetProjectRequest struct {
	ID string `uri:"id" validate:"required"`
}

type GetProjectResponse struct {
	Project Project `json:"project"`
}

type DeleteProjectRequest struct {
	ID string `uri:"id" validate:"required"`
}

type DeleteProjectResponse struct {
	Message string `json:"message"`
}

type GetProjectStatsRequest struct {
	ID string `uri:"id" validate:"required"`
}

type GetProjectStatsResponse struct {
	Stats ProjectStats `json:"stats"`
}

// Issues

type CreateIssueRequest struct {
	ProjectID   string   `uri:"id" validate:"required"`
	Title       string   `json:"title" validate:"required"`
	Description string   `json:"description"`
	Priority    string   `json:"priority" validate:"required,oneof=low medium high critical"`
	Assignee    string   `json:"assignee"`
	Labels      []string `json:"labels"`
	MilestoneID *string  `json:"milestone_id"`
}

type CreateIssueResponse struct {
	Issue Issue `json:"issue"`
}

type ListIssuesRequest struct {
	ProjectID   string `uri:"id" validate:"required"`
	Status      string `form:"status" validate:"omitempty,oneof=open in_progress review done"`
	Priority    string `form:"priority" validate:"omitempty,oneof=low medium high critical"`
	Assignee    string `form:"assignee"`
	Q           string `form:"q"`
	Limit       int    `form:"limit" validate:"omitempty,min=1,max=100"`
	Offset      int    `form:"offset" validate:"omitempty,min=0"`
	MilestoneID string `form:"milestone_id"`
}

type ListIssuesResponse struct {
	Items  []Issue `json:"items"`
	Total  int     `json:"total"`
	Limit  int     `json:"limit"`
	Offset int     `json:"offset"`
}

type GetIssueRequest struct {
	ID string `uri:"id" validate:"required"`
}

type GetIssueResponse struct {
	Issue Issue `json:"issue"`
}

type UpdateIssueRequest struct {
	ID          string   `uri:"id" validate:"required"`
	Title       *string  `json:"title"`
	Description *string  `json:"description"`
	Status      *string  `json:"status" validate:"omitempty,oneof=open in_progress review done"`
	Priority    *string  `json:"priority" validate:"omitempty,oneof=low medium high critical"`
	Assignee    *string  `json:"assignee"`
	Labels      []string `json:"labels"`
	MilestoneID *string  `json:"milestone_id"`
}

type UpdateIssueResponse struct {
	Issue Issue `json:"issue"`
}

type DeleteIssueRequest struct {
	ID string `uri:"id" validate:"required"`
}

type DeleteIssueResponse struct {
	Message string `json:"message"`
}

// Comments

type CreateCommentRequest struct {
	ID   string `uri:"id" validate:"required"`
	Body string `json:"body" validate:"required"`
}

type CreateCommentResponse struct {
	Comment Comment `json:"comment"`
}

type ListCommentsRequest struct {
	ID string `uri:"id" validate:"required"`
}

type ListCommentsResponse struct {
	Comments []Comment `json:"comments"`
}

// Events (SSE)

type EventsRequest struct {
	MaxEvents int `form:"max_events" validate:"omitempty,min=1"`
}

// Milestones

type CreateMilestoneRequest struct {
	ProjectID string `uri:"id" validate:"required"`
	Title     string `json:"title" validate:"required"`
	DueDate   string `json:"due_date"`
}

type CreateMilestoneResponse struct {
	Milestone Milestone `json:"milestone"`
}

type ListMilestonesRequest struct {
	ProjectID string `uri:"id" validate:"required"`
}

type ListMilestonesResponse struct {
	Milestones []Milestone `json:"milestones"`
}

type UpdateMilestoneRequest struct {
	ID      string  `uri:"id" validate:"required"`
	Title   *string `json:"title"`
	DueDate *string `json:"due_date"`
	Status  *string `json:"status" validate:"omitempty,oneof=open closed"`
}

type UpdateMilestoneResponse struct {
	Milestone Milestone `json:"milestone"`
}

type DeleteMilestoneRequest struct {
	ID string `uri:"id" validate:"required"`
}

type DeleteMilestoneResponse struct {
	Message string `json:"message"`
}

type GetMilestoneProgressRequest struct {
	ID string `uri:"id" validate:"required"`
}

type MilestoneProgress struct {
	TotalIssues   int     `json:"total_issues"`
	DoneIssues    int     `json:"done_issues"`
	CompletionPct float64 `json:"completion_pct"`
}

type GetMilestoneProgressResponse struct {
	Progress MilestoneProgress `json:"progress"`
}

// Webhooks

type CreateWebhookRequest struct {
	ProjectID string   `uri:"id" validate:"required"`
	URL       string   `json:"url" validate:"required"`
	Secret    string   `json:"secret" validate:"required"`
	Events    []string `json:"events" validate:"required"`
}

type CreateWebhookResponse struct {
	Webhook Webhook `json:"webhook"`
}

type ListWebhooksRequest struct {
	ProjectID string `uri:"id" validate:"required"`
}

type ListWebhooksResponse struct {
	Webhooks []Webhook `json:"webhooks"`
}

type DeleteWebhookRequest struct {
	ID string `uri:"id" validate:"required"`
}

type DeleteWebhookResponse struct {
	Message string `json:"message"`
}

// Metrics

type MetricsResponse struct {
	TotalRequests int            `json:"total_requests"`
	TotalErrors   int            `json:"total_errors"`
	AvgLatencyMs  float64        `json:"avg_latency_ms"`
	ByMethod      map[string]int `json:"by_method"`
}

// Export

type ExportProjectRequest struct {
	ID     string `uri:"id" validate:"required"`
	Format string `form:"format" validate:"omitempty,oneof=json csv"`
}