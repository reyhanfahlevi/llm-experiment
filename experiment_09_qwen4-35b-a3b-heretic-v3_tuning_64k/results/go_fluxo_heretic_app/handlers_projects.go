package main

import (
	"strings"

	"github.com/leviantech/fluxo"
)

func registerProjectRoutes(app *fluxo.App, store *Store) {
	app.POST("/api/v1/projects", APIKeyAuthMiddleware(), fluxo.Handle[CreateProjectRequest, CreateProjectResponse](
		func(ctx *fluxo.Context, req CreateProjectRequest) (CreateProjectResponse, error) {
			user := getUser(ctx)
			key := strings.ToUpper(req.Key)
			if len(key) < 2 || len(key) > 10 {
				return CreateProjectResponse{}, fluxo.BadRequest("project key must be 2-10 characters")
			}
			project, err := store.CreateProject(key, req.Name, req.Description)
			if err != nil {
				if _, ok := err.(*DuplicateKeyError); ok {
					return CreateProjectResponse{}, fluxo.BadRequest("project key already exists: " + key)
				}
				return CreateProjectResponse{}, fluxo.InternalServerError(err.Error())
			}
			store.Publish(AuditEvent{
				Type:      "project.created",
				ProjectID: project.ID,
				Actor:     user.Name,
				Data:      project.Key,
			})
			return CreateProjectResponse{Project: *project}, nil
		},
	))

	app.GET("/api/v1/projects", APIKeyAuthMiddleware(), fluxo.Handle[ListProjectsRequest, ListProjectsResponse](
		func(ctx *fluxo.Context, req ListProjectsRequest) (ListProjectsResponse, error) {
			limit := req.Limit
			if limit <= 0 {
				limit = 50
			}
			items, total := store.ListProjects(limit, req.Offset)
			return ListProjectsResponse{Items: items, Total: total}, nil
		},
	))

	app.GET("/api/v1/projects/:id", APIKeyAuthMiddleware(), fluxo.Handle[GetProjectRequest, GetProjectResponse](
		func(ctx *fluxo.Context, req GetProjectRequest) (GetProjectResponse, error) {
			project, ok := store.GetProject(req.ID)
			if !ok {
				return GetProjectResponse{}, fluxo.NotFound("project not found")
			}
			return GetProjectResponse{Project: *project}, nil
		},
	))

	app.DELETE("/api/v1/projects/:id", APIKeyAuthMiddleware(), fluxo.Handle[DeleteProjectRequest, DeleteProjectResponse](
		func(ctx *fluxo.Context, req DeleteProjectRequest) (DeleteProjectResponse, error) {
			user := getUser(ctx)
			if user.Role != "admin" {
				return DeleteProjectResponse{}, fluxo.Forbidden("only admins can delete projects")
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
	))

	app.GET("/api/v1/projects/:id/stats", APIKeyAuthMiddleware(), fluxo.Handle[GetProjectStatsRequest, GetProjectStatsResponse](
		func(ctx *fluxo.Context, req GetProjectStatsRequest) (GetProjectStatsResponse, error) {
			stats, ok := store.GetProjectStats(req.ID)
			if !ok {
				return GetProjectStatsResponse{}, fluxo.NotFound("project not found")
			}
			return GetProjectStatsResponse{Stats: *stats}, nil
		},
	))
}

func getUser(ctx *fluxo.Context) User {
	var user User
	ctx.GetAuthenticatedUser(&user)
	return user
}