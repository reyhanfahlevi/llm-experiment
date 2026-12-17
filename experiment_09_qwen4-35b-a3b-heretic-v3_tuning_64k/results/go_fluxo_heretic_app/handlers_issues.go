package main

import (
	"github.com/leviantech/fluxo"
)

func registerIssueRoutes(app *fluxo.App, store *Store) {
	app.POST("/api/v1/projects/:id/issues", APIKeyAuthMiddleware(), fluxo.Handle[CreateIssueRequest, CreateIssueResponse](
		func(ctx *fluxo.Context, req CreateIssueRequest) (CreateIssueResponse, error) {
			user := getUser(ctx)
			issue, ok := store.CreateIssue(req.ProjectID, req.Title, req.Description, req.Priority, req.Assignee, req.Labels, user.Name)
			if !ok {
				return CreateIssueResponse{}, fluxo.NotFound("project not found")
			}
			store.Publish(AuditEvent{
				Type:      "issue.created",
				ProjectID: issue.ProjectID,
				IssueID:   issue.ID,
				Actor:     user.Name,
				Data:      issue.Title,
			})
			return CreateIssueResponse{Issue: *issue}, nil
		},
	))

	app.GET("/api/v1/projects/:id/issues", APIKeyAuthMiddleware(), fluxo.Handle[ListIssuesRequest, ListIssuesResponse](
		func(ctx *fluxo.Context, req ListIssuesRequest) (ListIssuesResponse, error) {
			limit := req.Limit
			if limit <= 0 {
				limit = 50
			}
			items, total := store.ListIssues(IssueFilter{
				ProjectID: req.ProjectID,
				Status:    req.Status,
				Priority:  req.Priority,
				Assignee:  req.Assignee,
				Q:         req.Q,
				Limit:     limit,
				Offset:    req.Offset,
			})
			return ListIssuesResponse{Items: items, Total: total}, nil
		},
	))

	app.GET("/api/v1/issues/:id", APIKeyAuthMiddleware(), fluxo.Handle[GetIssueRequest, GetIssueResponse](
		func(ctx *fluxo.Context, req GetIssueRequest) (GetIssueResponse, error) {
			issue, ok := store.GetIssue(req.ID)
			if !ok {
				return GetIssueResponse{}, fluxo.NotFound("issue not found")
			}
			return GetIssueResponse{Issue: *issue}, nil
		},
	))

	app.PATCH("/api/v1/issues/:id", APIKeyAuthMiddleware(), fluxo.Handle[UpdateIssueRequest, UpdateIssueResponse](
		func(ctx *fluxo.Context, req UpdateIssueRequest) (UpdateIssueResponse, error) {
			user := getUser(ctx)
			issue, ok := store.UpdateIssue(req.ID, IssueUpdateFields{
				Title:       req.Title,
				Description: req.Description,
				Status:      req.Status,
				Priority:    req.Priority,
				Assignee:    req.Assignee,
				Labels:      req.Labels,
			})
			if !ok {
				return UpdateIssueResponse{}, fluxo.NotFound("issue not found")
			}
			store.Publish(AuditEvent{
				Type:      "issue.updated",
				ProjectID: issue.ProjectID,
				IssueID:   issue.ID,
				Actor:     user.Name,
				Data:      issue.Status,
			})
			return UpdateIssueResponse{Issue: *issue}, nil
		},
	))

	app.DELETE("/api/v1/issues/:id", APIKeyAuthMiddleware(), fluxo.Handle[DeleteIssueRequest, DeleteIssueResponse](
		func(ctx *fluxo.Context, req DeleteIssueRequest) (DeleteIssueResponse, error) {
			user := getUser(ctx)
			ok := store.DeleteIssue(req.ID)
			if !ok {
				return DeleteIssueResponse{}, fluxo.NotFound("issue not found")
			}
			store.Publish(AuditEvent{
				Type:    "issue.deleted",
				IssueID: req.ID,
				Actor:   user.Name,
			})
			return DeleteIssueResponse{Message: "issue deleted"}, nil
		},
	))
}