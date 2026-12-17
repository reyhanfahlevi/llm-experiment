package main

import (
	"time"

	"github.com/leviantech/fluxo"
)

func RegisterEventRoutes(app *fluxo.App, store *Store) {
	app.GET("/api/v1/events", fluxo.HandleSSE[EventsRequest](
		func(ctx *fluxo.Context, req EventsRequest, stream *fluxo.SSEStream) error {
			events, unsubscribe := store.Subscribe()
			defer unsubscribe()

			count := 0
			for {
				select {
				case event, ok := <-events:
					if !ok {
						return nil
					}
					// Send the event directly - fluxo's stream.Send will JSON-marshal it
					stream.Send("audit", event)
					count++
					if req.MaxEvents > 0 && count >= req.MaxEvents {
						return nil
					}
				case <-stream.Done():
					return nil
				case <-time.After(30 * time.Second):
					stream.Ping()
				}
			}
		},
	), APIKeyAuthMiddleware())
}

// HealthResponse is the response for the health check endpoint.
type HealthResponse struct {
	Status string `json:"status"`
}

func RegisterHealthRoute(app *fluxo.App) {
	app.GET("/health", fluxo.Handle[struct{}, HealthResponse](
		func(ctx *fluxo.Context, req struct{}) (HealthResponse, error) {
			return HealthResponse{Status: "ok"}, nil
		},
	))
}