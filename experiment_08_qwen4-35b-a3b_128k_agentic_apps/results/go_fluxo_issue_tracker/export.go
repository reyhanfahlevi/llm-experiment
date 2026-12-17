package main

import (
	"encoding/csv"
	"encoding/json"
	"fmt"
	"strings"

	"github.com/gin-gonic/gin"
	"github.com/leviantech/fluxo"
)

// ExportProjectData holds all project data for export.
type ExportProjectData struct {
	Project    Project     `json:"project"`
	Issues     []Issue     `json:"issues"`
	Milestones []Milestone `json:"milestones"`
	Comments   []Comment   `json:"comments"`
}

// RegisterExportRoutes registers the export endpoint.
func RegisterExportRoutes(app *fluxo.App, store *Store) {
	app.GET("/api/v1/projects/:id/export", fluxo.Handle[ExportProjectRequest, ExportProjectData](
		func(ctx *fluxo.Context, req ExportProjectRequest) (ExportProjectData, error) {
			if req.Format == "" {
				req.Format = "json"
			}

			project, ok := store.GetProject(req.ID)
			if !ok {
				return ExportProjectData{}, fluxo.NotFound("project not found")
			}

			if req.Format == "csv" {
				// For CSV, we need to write directly to the response
				// This is a bit tricky with fluxo's typed handlers, so we'll handle it in a separate endpoint
				return ExportProjectData{}, fluxo.BadRequest("CSV format not supported in this endpoint")
			}

			// JSON export
			issues := store.GetProjectIssues(req.ID)
			milestones := store.GetProjectMilestones(req.ID)
			var comments []Comment
			for _, issue := range issues {
				comments = append(comments, store.GetIssueComments(issue.ID)...)
			}

			return ExportProjectData{
				Project:    project,
				Issues:     issues,
				Milestones: milestones,
				Comments:   comments,
			}, nil
		},
	), APIKeyAuthMiddleware())
}

func exportProjectCSV(c *gin.Context, store *Store, project Project) {
	issues := store.GetProjectIssues(project.ID)

	c.Header("Content-Type", "text/csv")
	c.Header("Content-Disposition", fmt.Sprintf("attachment; filename=project_%s_issues.csv", project.Key))

	writer := csv.NewWriter(c.Writer)
	defer writer.Flush()

	// Write header
	writer.Write([]string{"id", "title", "status", "priority", "assignee", "created_by", "created_at"})

	for _, issue := range issues {
		record := []string{
			issue.ID,
			issue.Title,
			issue.Status,
			issue.Priority,
			issue.Assignee,
			issue.CreatedBy,
			issue.CreatedAt.Format("2006-01-02T15:04:05Z"),
		}
		writer.Write(record)
	}
}

// ExportProjectJSON is a helper for testing JSON export.
func ExportProjectJSON(store *Store, projectID string) ([]byte, error) {
	project, ok := store.GetProject(projectID)
	if !ok {
		return nil, fmt.Errorf("project not found")
	}

	issues := store.GetProjectIssues(projectID)
	milestones := store.GetProjectMilestones(projectID)
	var comments []Comment
	for _, issue := range issues {
		comments = append(comments, store.GetIssueComments(issue.ID)...)
	}

	data := ExportProjectData{
		Project:    project,
		Issues:     issues,
		Milestones: milestones,
		Comments:   comments,
	}

	return json.Marshal(data)
}

// ExportProjectCSV is a helper for testing CSV export.
func ExportProjectCSV(store *Store, projectID string) (string, error) {
	_, ok := store.GetProject(projectID)
	if !ok {
		return "", fmt.Errorf("project not found")
	}

	issues := store.GetProjectIssues(projectID)

	var sb strings.Builder
	sb.WriteString("id,title,status,priority,assignee,created_by,created_at\n")

	for _, issue := range issues {
		sb.WriteString(fmt.Sprintf("%s,%s,%s,%s,%s,%s,%s\n",
			issue.ID,
			issue.Title,
			issue.Status,
			issue.Priority,
			issue.Assignee,
			issue.CreatedBy,
			issue.CreatedAt.Format("2006-01-02T15:04:05Z"),
		))
	}

	return sb.String(), nil
}