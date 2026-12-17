package main

import (
	"github.com/leviantech/fluxo"
)

func RegisterCommentRoutes(app *fluxo.App, store *Store) {
	app.POST("/api/v1/issues/:id/comments", fluxo.Handle[CreateCommentRequest, CreateCommentResponse](
		func(ctx *fluxo.Context, req CreateCommentRequest) (CreateCommentResponse, error) {
			user := getAuthenticatedUser(ctx)
			comment, ok := store.CreateComment(req.ID, user.Name, req.Body)
			if !ok {
				return CreateCommentResponse{}, fluxo.NotFound("issue not found")
			}
			store.Publish(AuditEvent{
				Type:    "comment.created",
				IssueID: comment.IssueID,
				Actor:   user.Name,
				Data:    comment,
			})
			return CreateCommentResponse{Comment: comment}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/issues/:id/comments", fluxo.Handle[ListCommentsRequest, ListCommentsResponse](
		func(ctx *fluxo.Context, req ListCommentsRequest) (ListCommentsResponse, error) {
			comments := store.ListComments(req.ID)
			if comments == nil {
				comments = []Comment{}
			}
			return ListCommentsResponse{Comments: comments}, nil
		},
	), APIKeyAuthMiddleware())
}