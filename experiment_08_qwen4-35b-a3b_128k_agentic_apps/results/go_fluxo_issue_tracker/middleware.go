package main

import (
	"github.com/gin-gonic/gin"
	"github.com/leviantech/fluxo"
)

// APIKeyAuthMiddleware returns a gin.HandlerFunc that validates the X-API-Key header.
func APIKeyAuthMiddleware() gin.HandlerFunc {
	return fluxo.Middleware[interface{}](func(ctx *fluxo.Context, req interface{}) error {
		apiKey := ctx.Request.Header.Get("X-API-Key")

		switch apiKey {
		case "dev-admin-key":
			ctx.SetAuthenticatedUser(User{
				ID:   "admin-1",
				Name: "Admin",
				Role: "admin",
			})
			return nil
		case "dev-user-key":
			ctx.SetAuthenticatedUser(User{
				ID:   "user-1",
				Name: "Member",
				Role: "member",
			})
			return nil
		default:
			return fluxo.Unauthorized("invalid or missing X-API-Key")
		}
	})
}