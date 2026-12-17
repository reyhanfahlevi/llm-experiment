package main

import (
	"net/http"

	"github.com/leviantech/fluxo"
)

// NewApp creates and wires the fluxo application with all routes.
func NewApp() *fluxo.App {
	app := fluxo.New().WithSwagger("Fluxo Issue Tracker API", "1.0.0")

	store := NewStore()

	// Public routes
	app.GET("/health", fluxo.Handle[any, HealthResponse](
		func(ctx *fluxo.Context, req any) (HealthResponse, error) {
			return HealthResponse{Status: "ok"}, nil
		},
	))

	// Protected API routes - middleware applied per route
	registerProjectRoutes(app, store)
	registerIssueRoutes(app, store)
	registerCommentRoutes(app, store)
	registerEventRoutes(app, store)

	// Mount frontend UI
	app.Mount("/ui", http.StripPrefix("/ui", http.FileServer(http.Dir("frontend"))))

	return app
}