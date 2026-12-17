package main

import (
	"sync"
	"sync/atomic"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/leviantech/fluxo"
)

// MetricsCollector tracks request counts and latency.
type MetricsCollector struct {
	mu            sync.RWMutex
	totalRequests int64
	totalErrors   int64
	byMethod      map[string]*int64
	latencies     []time.Duration
}

// NewMetricsCollector creates a new MetricsCollector.
func NewMetricsCollector() *MetricsCollector {
	return &MetricsCollector{
		byMethod: make(map[string]*int64),
		latencies: make([]time.Duration, 0, 1000),
	}
}

// Record records a request with the given method and latency.
func (m *MetricsCollector) Record(method string, latency time.Duration, isError bool) {
	atomic.AddInt64(&m.totalRequests, 1)
	if isError {
		atomic.AddInt64(&m.totalErrors, 1)
	}

	m.mu.Lock()
	if _, ok := m.byMethod[method]; !ok {
		m.byMethod[method] = new(int64)
	}
	atomic.AddInt64(m.byMethod[method], 1)
	m.latencies = append(m.latencies, latency)
	m.mu.Unlock()
}

// GetMetrics returns current metrics snapshot.
func (m *MetricsCollector) GetMetrics() MetricsResponse {
	m.mu.RLock()
	defer m.mu.RUnlock()

	total := atomic.LoadInt64(&m.totalRequests)
	errors := atomic.LoadInt64(&m.totalErrors)

	var avgLatency float64
	if len(m.latencies) > 0 {
		var sum time.Duration
		for _, l := range m.latencies {
			sum += l
		}
		avgLatency = float64(sum) / float64(len(m.latencies)) / float64(time.Millisecond)
	}

	byMethod := make(map[string]int)
	for method, count := range m.byMethod {
		byMethod[method] = int(atomic.LoadInt64(count))
	}

	return MetricsResponse{
		TotalRequests: int(total),
		TotalErrors:   int(errors),
		AvgLatencyMs:  avgLatency,
		ByMethod:      byMethod,
	}
}

// MetricsMiddleware returns a gin.HandlerFunc that records metrics.
func MetricsMiddleware(collector *MetricsCollector) gin.HandlerFunc {
	return func(c *gin.Context) {
		start := time.Now()
		c.Next()
		latency := time.Since(start)
		isError := c.Writer.Status() >= 400
		collector.Record(c.Request.Method, latency, isError)
	}
}

// RegisterMetricsRoutes registers the metrics endpoint.
func RegisterMetricsRoutes(app *fluxo.App, collector *MetricsCollector) {
	app.GET("/api/v1/metrics", fluxo.Handle[struct{}, MetricsResponse](
		func(ctx *fluxo.Context, req struct{}) (MetricsResponse, error) {
			return collector.GetMetrics(), nil
		},
	), APIKeyAuthMiddleware())
}