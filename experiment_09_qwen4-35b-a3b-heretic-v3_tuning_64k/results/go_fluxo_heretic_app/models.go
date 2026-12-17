package main

import (
	"time"
)

// ─── Domain Models ───────────────────────────────────────────────────────────

type User struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	Role string `json:"role"` // "admin" | "member"
}

type Project struct {
	ID          string    `json:"id"`
	Key         string    `json:"key"`
	Name        string    `json:"name"`
	Description string    `json:"description"`
	CreatedAt   time.Time `json:"created_at"`
}

type Issue struct {
	ID          string    `json:"id"`
	ProjectID   string    `json:"project_id"`
	Title       string    `json:"title"`
	Description string    `json:"description"`
	Status      string    `json:"status"`   // open|in_progress|review|done
	Priority    string    `json:"priority"` // low|medium|high|critical
	Assignee    string    `json:"assignee"`
	Labels      []string  `json:"labels"`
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
	ProjectID  string         `json:"project_id"`
	Total      int            `json:"total"`
	ByStatus   StatusCounts   `json:"by_status"`
	ByPriority PriorityCounts `json:"by_priority"`
}

type AuditEvent struct {
	Type      string    `json:"type"`
	ProjectID string    `json:"project_id,omitempty"`
	IssueID   string    `json:"issue_id,omitempty"`
	CommentID string    `json:"comment_id,omitempty"`
	Actor     string    `json:"actor"`
	Data      string    `json:"data,omitempty"`
	Timestamp time.Time `json:"timestamp"`
}

// ─── Request / Response DTOs ─────────────────────────────────────────────────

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
	Items []Project `json:"items"`
	Total int       `json:"total"`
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
}

type CreateIssueResponse struct {
	Issue Issue `json:"issue"`
}

type ListIssuesRequest struct {
	ProjectID string `uri:"id" validate:"required"`
	Status    string `form:"status" validate:"omitempty,oneof=open in_progress review done"`
	Priority  string `form:"priority" validate:"omitempty,oneof=low medium high critical"`
	Assignee  string `form:"assignee"`
	Q         string `form:"q"`
	Limit     int    `form:"limit" validate:"omitempty,min=1,max=100"`
	Offset    int    `form:"offset" validate:"omitempty,min=0"`
}

type ListIssuesResponse struct {
	Items []Issue `json:"items"`
	Total int     `json:"total"`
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
	Items []Comment `json:"items"`
	Total int       `json:"total"`
}

// Events (SSE)

type EventsRequest struct {
	MaxEvents int `form:"max_events" validate:"omitempty,min=1"`
}

// Health

type HealthResponse struct {
	Status string `json:"status"`
}