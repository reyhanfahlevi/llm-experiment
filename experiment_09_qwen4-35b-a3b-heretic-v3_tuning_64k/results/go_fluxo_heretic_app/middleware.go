package main

import (
	"github.com/gin-gonic/gin"
	"github.com/leviantech/fluxo"
)

// APIKeyAuthMiddleware returns a fluxo middleware that validates X-API-Key header.
func APIKeyAuthMiddleware() gin.HandlerFunc {
	return fluxo.Middleware[any](func(ctx *fluxo.Context, req any) error {
		apiKey := ctx.Request.Header.Get("X-API-Key")
		switch apiKey {
		case "dev-admin-key":
			ctx.SetAuthenticatedUser(User{
				ID:   "user-admin",
				Name: "Admin",
				Role: "admin",
			})
			return nil
		case "dev-user-key":
			ctx.SetAuthenticatedUser(User{
				ID:   "user-member",
				Name: "Member",
				Role: "member",
			})
			return nil
		default:
			return fluxo.Unauthorized("invalid or missing X-API-Key")
		}
	})
}