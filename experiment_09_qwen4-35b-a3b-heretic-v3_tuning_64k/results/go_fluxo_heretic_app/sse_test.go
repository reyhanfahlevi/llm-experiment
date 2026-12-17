package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestSSE_Events(t *testing.T) {
	ts := setupApp()
	defer ts.Close()

	// Create a project first
	resp := doRequest(t, "POST", ts.URL+"/api/v1/projects", "dev-admin-key", CreateProjectRequest{
		Key: "SSE", Name: "SSE Project",
	})
	var projRes CreateProjectResponse
	json.NewDecoder(resp.Body).Decode(&projRes)
	pid := projRes.Project.ID

	// Connect to SSE endpoint with max_events=2
	sseURL := ts.URL + "/api/v1/events?max_events=2"
	req, _ := http.NewRequest("GET", sseURL, nil)
	req.Header.Set("X-API-Key", "dev-admin-key")
	req.Header.Set("Accept", "text/event-stream")

	client := &http.Client{Timeout: 10 * time.Second}
	sseResp, err := client.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer sseResp.Body.Close()

	if sseResp.StatusCode != 200 {
		t.Fatalf("expected 200, got %d", sseResp.StatusCode)
	}

	// Create issues in a goroutine to trigger events
	var wg sync.WaitGroup
	wg.Add(1)
	go func() {
		defer wg.Done()
		time.Sleep(50 * time.Millisecond)
		doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", CreateIssueRequest{
			ProjectID: pid, Title: "SSE Issue 1", Priority: "high",
		})
		time.Sleep(50 * time.Millisecond)
		doRequest(t, "POST", ts.URL+"/api/v1/projects/"+pid+"/issues", "dev-admin-key", CreateIssueRequest{
			ProjectID: pid, Title: "SSE Issue 2", Priority: "low",
		})
	}()

	// Read SSE frames
	scanner := bufio.NewScanner(sseResp.Body)
	eventCount := 0
	var dataLines []string

	for scanner.Scan() {
		line := scanner.Text()
		if strings.HasPrefix(line, "data:") {
			dataLines = append(dataLines, strings.TrimPrefix(line, "data:"))
			eventCount++
			if eventCount >= 2 {
				break
			}
		}
	}

	wg.Wait()

	if eventCount < 2 {
		t.Fatalf("expected at least 2 SSE events, got %d (lines: %v)", eventCount, dataLines)
	}

	// Verify first event is valid JSON
	var event AuditEvent
	err = json.Unmarshal([]byte(strings.TrimSpace(dataLines[0])), &event)
	if err != nil {
		t.Fatalf("failed to parse SSE event JSON: %v (data: %s)", err, dataLines[0])
	}
	if event.Type == "" {
		t.Fatal("expected non-empty event type")
	}

	fmt.Printf("SSE test passed: received %d events, first type=%s\n", eventCount, event.Type)
}