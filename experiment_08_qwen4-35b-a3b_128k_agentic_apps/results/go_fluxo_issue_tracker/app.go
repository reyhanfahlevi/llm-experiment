package main

import (
	"net/http"

	"github.com/leviantech/fluxo"
)

// NewApp creates and configures the fluxo application.
func NewApp() *fluxo.App {
	store := NewStore()
	metrics := NewMetricsCollector()

	app := fluxo.New().WithSwagger("Fluxo Issue Tracker API", "1.0.0")

	// Metrics middleware
	app.Use(MetricsMiddleware(metrics))

	// Public routes
	RegisterHealthRoute(app)

	// Protected API routes - register directly on app for Swagger documentation
	RegisterProjectRoutes(app, store)
	RegisterIssueRoutes(app, store)
	RegisterCommentRoutes(app, store)
	RegisterEventRoutes(app, store)
	RegisterMilestoneRoutes(app, store)
	RegisterWebhookRoutes(app, store)
	RegisterMetricsRoutes(app, metrics)
	RegisterExportRoutes(app, store)

	// Mount static frontend at /ui
	app.Mount("/ui", http.StripPrefix("/ui", http.FileServer(http.Dir("frontend"))))

	return app
}