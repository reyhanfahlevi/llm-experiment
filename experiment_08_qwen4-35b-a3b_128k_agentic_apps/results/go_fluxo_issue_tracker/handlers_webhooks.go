package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"

	"github.com/leviantech/fluxo"
)

// SignWebhookPayload computes HMAC-SHA256 signature for webhook payload.
func SignWebhookPayload(secret string, payload []byte) string {
	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write(payload)
	return fmt.Sprintf("sha256=%s", hex.EncodeToString(mac.Sum(nil)))
}

func RegisterWebhookRoutes(app *fluxo.App, store *Store) {
	app.POST("/api/v1/projects/:id/webhooks", fluxo.Handle[CreateWebhookRequest, CreateWebhookResponse](
		func(ctx *fluxo.Context, req CreateWebhookRequest) (CreateWebhookResponse, error) {
			user := getAuthenticatedUser(ctx)
			if user.Role != "admin" {
				return CreateWebhookResponse{}, fluxo.Forbidden("admin role required")
			}
			webhook, ok := store.CreateWebhook(req.ProjectID, req.URL, req.Secret, req.Events)
			if !ok {
				return CreateWebhookResponse{}, fluxo.NotFound("project not found")
			}
			store.Publish(AuditEvent{
				Type:      "webhook.created",
				ProjectID: webhook.ProjectID,
				Actor:     user.Name,
				Data:      webhook,
			})
			return CreateWebhookResponse{Webhook: webhook}, nil
		},
	), APIKeyAuthMiddleware())

	app.GET("/api/v1/projects/:id/webhooks", fluxo.Handle[ListWebhooksRequest, ListWebhooksResponse](
		func(ctx *fluxo.Context, req ListWebhooksRequest) (ListWebhooksResponse, error) {
			webhooks := store.ListWebhooks(req.ProjectID)
			if webhooks == nil {
				webhooks = []Webhook{}
			}
			return ListWebhooksResponse{Webhooks: webhooks}, nil
		},
	), APIKeyAuthMiddleware())

	app.DELETE("/api/v1/webhooks/:id", fluxo.Handle[DeleteWebhookRequest, DeleteWebhookResponse](
		func(ctx *fluxo.Context, req DeleteWebhookRequest) (DeleteWebhookResponse, error) {
			user := getAuthenticatedUser(ctx)
			if user.Role != "admin" {
				return DeleteWebhookResponse{}, fluxo.Forbidden("admin role required")
			}
			ok := store.DeleteWebhook(req.ID)
			if !ok {
				return DeleteWebhookResponse{}, fluxo.NotFound("webhook not found")
			}
			store.Publish(AuditEvent{
				Type:    "webhook.deleted",
				Actor:   user.Name,
			})
			return DeleteWebhookResponse{Message: "webhook deleted"}, nil
		},
	), APIKeyAuthMiddleware())
}

// DeliverWebhook sends a webhook payload to the URL with HMAC signature.
// This is a helper for testing; in production you'd use an async worker.
func DeliverWebhook(url string, secret string, event interface{}) error {
	payload, err := json.Marshal(event)
	if err != nil {
		return err
	}
	signature := SignWebhookPayload(secret, payload)
	// In a real implementation, you'd make an HTTP POST request here.
	// For testing purposes, we just return the signature.
	_ = signature
	return nil
}