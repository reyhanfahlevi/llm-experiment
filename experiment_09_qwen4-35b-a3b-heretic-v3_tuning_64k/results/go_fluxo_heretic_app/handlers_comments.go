package main

import (
	"github.com/leviantech/fluxo"
)

func registerCommentRoutes(app *fluxo.App, store *Store) {
	app.POST("/api/v1/issues/:id/comments", APIKeyAuthMiddleware(), fluxo.Handle[CreateCommentRequest, CreateCommentResponse](
		func(ctx *fluxo.Context, req CreateCommentRequest) (CreateCommentResponse, error) {
			user := getUser(ctx)
			comment, ok := store.CreateComment(req.ID, user.Name, req.Body)
			if !ok {
				return CreateCommentResponse{}, fluxo.NotFound("issue not found")
			}
			store.Publish(AuditEvent{
				Type:      "comment.created",
				IssueID:   comment.IssueID,
				CommentID: comment.ID,
				Actor:     user.Name,
				Data:      comment.Body,
			})
			return CreateCommentResponse{Comment: *comment}, nil
		},
	))

	app.GET("/api/v1/issues/:id/comments", APIKeyAuthMiddleware(), fluxo.Handle[ListCommentsRequest, ListCommentsResponse](
		func(ctx *fluxo.Context, req ListCommentsRequest) (ListCommentsResponse, error) {
			items := store.ListComments(req.ID)
			if items == nil {
				items = []Comment{}
			}
			return ListCommentsResponse{Items: items, Total: len(items)}, nil
		},
	))
}