package main

import (
	"github.com/leviantech/fluxo"
)

func registerEventRoutes(app *fluxo.App, store *Store) {
	app.GET("/api/v1/events", APIKeyAuthMiddleware(), fluxo.HandleSSE[EventsRequest](
		func(ctx *fluxo.Context, req EventsRequest, stream *fluxo.SSEStream) error {
			events, unsubscribe := store.Subscribe()
			defer unsubscribe()

			stream.Comment("connected")

			count := 0
			for {
				select {
				case event, ok := <-events:
					if !ok {
						return nil
					}
					stream.Send("audit", event)
					count++
					if req.MaxEvents > 0 && count >= req.MaxEvents {
						return nil
					}
				case <-stream.Done():
					return nil
				}
			}
		},
	))
}