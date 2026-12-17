package main

import (
	"github.com/leviantech/fluxo"
)

func RegisterIssueRoutes(app *fluxo.App, store *Store) {
	app.POST("/api/v1/projects/:id/issues", fluxo.Handle[CreateIssueRequest, CreateIssueResponse](
		func(ctx *fluxo.Context, req CreateIssueRequest) (CreateIssueResponse, error) {
			user := getAuthenticatedUser(ctx)
			issue, ok := store.CreateIssue(req.ProjectID, req.Title, req.Description, req.Priority, req.Assignee, user.Name, req.Labels, req.MilestoneID)
			if !ok {
				return CreateIssueResponse{}, fluxo.NotFound("project not found")
			}
			store.Publish(AuditEvent{
				Type:      "issue.created",
				ProjectID: issue.ProjectID,
				IssueID:   issue.ID,
				Actor:     user.Name,
				Data:      issue,
			})
			return CreateIssueResponse{Issue: issue}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/projects/:id/issues", fluxo.Handle[ListIssuesRequest, ListIssuesResponse](
		func(ctx *fluxo.Context, req ListIssuesRequest) (ListIssuesResponse, error) {
			limit := req.Limit
			if limit <= 0 {
				limit = 20
			}
			items, total := store.ListIssues(req.ProjectID, req.Status, req.Priority, req.Assignee, req.Q, req.MilestoneID, limit, req.Offset)
			if items == nil {
				items = []Issue{}
			}
			return ListIssuesResponse{
				Items:  items,
				Total:  total,
				Limit:  limit,
				Offset: req.Offset,
			}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/issues/:id", fluxo.Handle[GetIssueRequest, GetIssueResponse](
		func(ctx *fluxo.Context, req GetIssueRequest) (GetIssueResponse, error) {
			issue, ok := store.GetIssue(req.ID)
			if !ok {
				return GetIssueResponse{}, fluxo.NotFound("issue not found")
			}
			return GetIssueResponse{Issue: issue}, nil
		},
	), APIKeyAuthMiddleware())

	app.PATCH("/api/v1/issues/:id", fluxo.Handle[UpdateIssueRequest, UpdateIssueResponse](
		func(ctx *fluxo.Context, req UpdateIssueRequest) (UpdateIssueResponse, error) {
			user := getAuthenticatedUser(ctx)
			updates := make(map[string]interface{})
			if req.Title != nil {
				updates["title"] = *req.Title
			}
			if req.Description != nil {
				updates["description"] = *req.Description
			}
			if req.Status != nil {
				updates["status"] = *req.Status
			}
			if req.Priority != nil {
				updates["priority"] = *req.Priority
			}
			if req.Assignee != nil {
				updates["assignee"] = *req.Assignee
			}
			if req.Labels != nil {
				updates["labels"] = req.Labels
			}
			if req.MilestoneID != nil {
				updates["milestone_id"] = req.MilestoneID
			}
			issue, ok := store.UpdateIssue(req.ID, updates)
			if !ok {
				return UpdateIssueResponse{}, fluxo.NotFound("issue not found")
			}
			store.Publish(AuditEvent{
				Type:      "issue.updated",
				ProjectID: issue.ProjectID,
				IssueID:   issue.ID,
				Actor:     user.Name,
				Data:      issue,
			})
			return UpdateIssueResponse{Issue: issue}, nil
		},
	), APIKeyAuthMiddleware())

	app.DELETE("/api/v1/issues/:id", fluxo.Handle[DeleteIssueRequest, DeleteIssueResponse](
		func(ctx *fluxo.Context, req DeleteIssueRequest) (DeleteIssueResponse, error) {
			user := getAuthenticatedUser(ctx)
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
	), APIKeyAuthMiddleware())
}