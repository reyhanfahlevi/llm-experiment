package main

import (
	"github.com/leviantech/fluxo"
)

func RegisterProjectRoutes(app *fluxo.App, store *Store) {
	app.POST("/api/v1/projects", fluxo.Handle[CreateProjectRequest, CreateProjectResponse](
		func(ctx *fluxo.Context, req CreateProjectRequest) (CreateProjectResponse, error) {
			project, err := store.CreateProject(req.Key, req.Name, req.Description)
			if err != nil {
				return CreateProjectResponse{}, fluxo.BadRequest(err.Error())
			}
			store.Publish(AuditEvent{
				Type:      "project.created",
				ProjectID: project.ID,
				Actor:     "system",
				Data:      project,
			})
			return CreateProjectResponse{Project: project}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/projects", fluxo.Handle[ListProjectsRequest, ListProjectsResponse](
		func(ctx *fluxo.Context, req ListProjectsRequest) (ListProjectsResponse, error) {
			limit := req.Limit
			if limit <= 0 {
				limit = 20
			}
			items, total := store.ListProjects(limit, req.Offset)
			if items == nil {
				items = []Project{}
			}
			return ListProjectsResponse{
				Items:  items,
				Total:  total,
				Limit:  limit,
				Offset: req.Offset,
			}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/projects/:id", fluxo.Handle[GetProjectRequest, GetProjectResponse](
		func(ctx *fluxo.Context, req GetProjectRequest) (GetProjectResponse, error) {
			project, ok := store.GetProject(req.ID)
			if !ok {
				return GetProjectResponse{}, fluxo.NotFound("project not found")
			}
			return GetProjectResponse{Project: project}, nil
		},
	), APIKeyAuthMiddleware())

	app.DELETE("/api/v1/projects/:id", fluxo.Handle[DeleteProjectRequest, DeleteProjectResponse](
		func(ctx *fluxo.Context, req DeleteProjectRequest) (DeleteProjectResponse, error) {
			user := getAuthenticatedUser(ctx)
			if user.Role != "admin" {
				return DeleteProjectResponse{}, fluxo.Forbidden("admin role required")
			}
			ok := store.DeleteProject(req.ID)
			if !ok {
				return DeleteProjectResponse{}, fluxo.NotFound("project not found")
			}
			store.Publish(AuditEvent{
				Type:      "project.deleted",
				ProjectID: req.ID,
				Actor:     user.Name,
			})
			return DeleteProjectResponse{Message: "project deleted"}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/projects/:id/stats", fluxo.Handle[GetProjectStatsRequest, GetProjectStatsResponse](
		func(ctx *fluxo.Context, req GetProjectStatsRequest) (GetProjectStatsResponse, error) {
			stats, ok := store.GetProjectStats(req.ID)
			if !ok {
				return GetProjectStatsResponse{}, fluxo.NotFound("project not found")
			}
			return GetProjectStatsResponse{Stats: stats}, nil
		},
	), APIKeyAuthMiddleware())
}

func getAuthenticatedUser(ctx *fluxo.Context) User {
	var user User
	ctx.GetAuthenticatedUser(&user)
	return user
}