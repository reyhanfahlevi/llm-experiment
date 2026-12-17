package main

import (
	"github.com/leviantech/fluxo"
)

func RegisterMilestoneRoutes(app *fluxo.App, store *Store) {
	app.POST("/api/v1/projects/:id/milestones", fluxo.Handle[CreateMilestoneRequest, CreateMilestoneResponse](
		func(ctx *fluxo.Context, req CreateMilestoneRequest) (CreateMilestoneResponse, error) {
			user := getAuthenticatedUser(ctx)
			milestone, ok := store.CreateMilestone(req.ProjectID, req.Title, req.DueDate)
			if !ok {
				return CreateMilestoneResponse{}, fluxo.NotFound("project not found")
			}
			store.Publish(AuditEvent{
				Type:      "milestone.created",
				ProjectID: milestone.ProjectID,
				Actor:     user.Name,
				Data:      milestone,
			})
			return CreateMilestoneResponse{Milestone: milestone}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/projects/:id/milestones", fluxo.Handle[ListMilestonesRequest, ListMilestonesResponse](
		func(ctx *fluxo.Context, req ListMilestonesRequest) (ListMilestonesResponse, error) {
			milestones := store.ListMilestones(req.ProjectID)
			if milestones == nil {
				milestones = []Milestone{}
			}
			return ListMilestonesResponse{Milestones: milestones}, nil
		},
	), APIKeyAuthMiddleware())

	app.PATCH("/api/v1/milestones/:id", fluxo.Handle[UpdateMilestoneRequest, UpdateMilestoneResponse](
		func(ctx *fluxo.Context, req UpdateMilestoneRequest) (UpdateMilestoneResponse, error) {
			user := getAuthenticatedUser(ctx)
			updates := make(map[string]interface{})
			if req.Title != nil {
				updates["title"] = *req.Title
			}
			if req.DueDate != nil {
				updates["due_date"] = *req.DueDate
			}
			if req.Status != nil {
				updates["status"] = *req.Status
			}
			milestone, ok := store.UpdateMilestone(req.ID, updates)
			if !ok {
				return UpdateMilestoneResponse{}, fluxo.NotFound("milestone not found")
			}
			store.Publish(AuditEvent{
				Type:      "milestone.updated",
				ProjectID: milestone.ProjectID,
				Actor:     user.Name,
				Data:      milestone,
			})
			return UpdateMilestoneResponse{Milestone: milestone}, nil
		},
	), APIKeyAuthMiddleware())

	app.DELETE("/api/v1/milestones/:id", fluxo.Handle[DeleteMilestoneRequest, DeleteMilestoneResponse](
		func(ctx *fluxo.Context, req DeleteMilestoneRequest) (DeleteMilestoneResponse, error) {
			user := getAuthenticatedUser(ctx)
			ok := store.DeleteMilestone(req.ID)
			if !ok {
				return DeleteMilestoneResponse{}, fluxo.NotFound("milestone not found")
			}
			store.Publish(AuditEvent{
				Type:    "milestone.deleted",
				Actor:   user.Name,
			})
			return DeleteMilestoneResponse{Message: "milestone deleted"}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/milestones/:id/progress", fluxo.Handle[GetMilestoneProgressRequest, GetMilestoneProgressResponse](
		func(ctx *fluxo.Context, req GetMilestoneProgressRequest) (GetMilestoneProgressResponse, error) {
			progress, ok := store.GetMilestoneProgress(req.ID)
			if !ok {
				return GetMilestoneProgressResponse{}, fluxo.NotFound("milestone not found")
			}
			return GetMilestoneProgressResponse{Progress: progress}, nil
		},
	), APIKeyAuthMiddleware())
}