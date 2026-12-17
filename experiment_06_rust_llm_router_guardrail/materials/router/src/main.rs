mod cache;
mod embedder;
mod guardrail;
mod router;

use axum::{
    body::Body,
    extract::State,
    http::{header, HeaderMap, HeaderValue, StatusCode},
    response::IntoResponse,
    routing::{get, post},
    Json, Router,
};
use cache::{extract_numeric_signature, CacheLookup, SemanticCache};
use embedder::OnnxEmbedder;
use guardrail::{block_response, inspect_response, inspect_text, GuardrailMode, GuardrailReport};
use router::{
    classify_expert_profile, classify_route, extract_last_user_text, is_valid_profile,
    RouteTarget, VALID_PROFILES,
};
use serde_json::{json, Value};
use std::{
    env, fs,
    path::PathBuf,
    sync::{
        atomic::{AtomicU64, Ordering},
        Arc,
    },
    time::Instant,
};
use tokio::sync::Mutex;

struct RouterMetrics {
    total_requests: AtomicU64,
    cache_hits: AtomicU64,
    cache_misses: AtomicU64,
    numeric_guard_bypasses: AtomicU64,
    routed_fast: AtomicU64,
    routed_heavy: AtomicU64,
    profile_switches: AtomicU64,
    guardrail_blocked: AtomicU64,
    guardrail_flagged: AtomicU64,
    embed_us_sum: AtomicU64,
    embed_count: AtomicU64,
}

impl RouterMetrics {
    fn new() -> Self {
        Self {
            total_requests: AtomicU64::new(0),
            cache_hits: AtomicU64::new(0),
            cache_misses: AtomicU64::new(0),
            numeric_guard_bypasses: AtomicU64::new(0),
            routed_fast: AtomicU64::new(0),
            routed_heavy: AtomicU64::new(0),
            profile_switches: AtomicU64::new(0),
            guardrail_blocked: AtomicU64::new(0),
            guardrail_flagged: AtomicU64::new(0),
            embed_us_sum: AtomicU64::new(0),
            embed_count: AtomicU64::new(0),
        }
    }
}

struct ProfileManager {
    profiles_dir: PathBuf,
    active_profile_path: PathBuf,
    heavy_model_file: String,
    auto_switch: bool,
    current_profile: Mutex<String>,
}

struct AppState {
    fast_backend: String,
    heavy_backend: String,
    embedder: OnnxEmbedder,
    cache: SemanticCache,
    client: reqwest::Client,
    metrics: RouterMetrics,
    profiles: ProfileManager,
    guardrail_mode: GuardrailMode,
}

async fn ensure_expert_profile(
    state: &AppState,
    desired: &str,
) -> Result<(bool, f64), String> {
    if !is_valid_profile(desired) {
        return Err(format!("unknown expert profile: {desired}"));
    }
    let mut guard = state.profiles.current_profile.lock().await;
    if guard.as_str() == desired {
        return Ok((false, 0.0));
    }

    let src = state.profiles.profiles_dir.join(format!("{desired}.f32"));
    if !src.exists() {
        return Err(format!("profile file not found: {}", src.display()));
    }
    fs::copy(&src, &state.profiles.active_profile_path).map_err(|e| {
        format!(
            "failed to copy {} -> {}: {e}",
            src.display(),
            state.profiles.active_profile_path.display()
        )
    })?;

    let t0 = Instant::now();
    let load_url = format!("{}/api/load", state.heavy_backend.trim_end_matches('/'));
    let resp = state
        .client
        .post(&load_url)
        .json(&json!({ "model": state.profiles.heavy_model_file }))
        .send()
        .await
        .map_err(|e| format!("POST {load_url} failed: {e}"))?;

    if !resp.status().is_success() {
        let code = resp.status();
        let body = resp.text().await.unwrap_or_default();
        return Err(format!("POST {load_url} returned {code}: {body}"));
    }

    let reload_ms = t0.elapsed().as_secs_f64() * 1000.0;
    *guard = desired.to_string();
    state
        .metrics
        .profile_switches
        .fetch_add(1, Ordering::Relaxed);
    eprintln!(
        "[llm-router] switched VRAM expert profile -> '{desired}' in {reload_ms:.1} ms"
    );
    Ok((true, reload_ms))
}

async fn health_handler(State(state): State<Arc<AppState>>) -> impl IntoResponse {
    let active_profile = state.profiles.current_profile.lock().await.clone();
    Json(json!({
        "status": "ok",
        "embedder": "ort/multilingual-e5-small-int8",
        "embedding_dim": state.embedder.dim(),
        "cache_entries": state.cache.len(),
        "cache_threshold": state.cache.threshold(),
        "fast_backend": state.fast_backend,
        "heavy_backend": state.heavy_backend,
        "active_expert_profile": active_profile,
        "auto_switch_profile": state.profiles.auto_switch,
        "guardrail_mode": state.guardrail_mode.as_str(),
    }))
}

async fn models_handler() -> impl IntoResponse {
    Json(json!({
        "object": "list",
        "data": [
            {"id": "router-auto", "object": "model", "owned_by": "local-llm-router"},
            {"id": "fast-9b", "object": "model", "owned_by": "local-llm-router"},
            {"id": "heavy-35b", "object": "model", "owned_by": "local-llm-router"},
        ]
    }))
}

async fn stats_handler(State(state): State<Arc<AppState>>) -> impl IntoResponse {
    let embed_n = state.metrics.embed_count.load(Ordering::Relaxed);
    let embed_us = state.metrics.embed_us_sum.load(Ordering::Relaxed);
    let avg_embed_ms = if embed_n > 0 {
        (embed_us as f64 / embed_n as f64) / 1000.0
    } else {
        0.0
    };
    let active_profile = state.profiles.current_profile.lock().await.clone();
    Json(json!({
        "total_requests": state.metrics.total_requests.load(Ordering::Relaxed),
        "cache_hits": state.metrics.cache_hits.load(Ordering::Relaxed),
        "cache_misses": state.metrics.cache_misses.load(Ordering::Relaxed),
        "numeric_guard_bypasses": state.metrics.numeric_guard_bypasses.load(Ordering::Relaxed),
        "routed_fast": state.metrics.routed_fast.load(Ordering::Relaxed),
        "routed_heavy": state.metrics.routed_heavy.load(Ordering::Relaxed),
        "profile_switches": state.metrics.profile_switches.load(Ordering::Relaxed),
        "guardrail_blocked": state.metrics.guardrail_blocked.load(Ordering::Relaxed),
        "guardrail_flagged": state.metrics.guardrail_flagged.load(Ordering::Relaxed),
        "guardrail_mode": state.guardrail_mode.as_str(),
        "active_expert_profile": active_profile,
        "cache_entries": state.cache.len(),
        "avg_embed_ms": (avg_embed_ms * 100.0).round() / 100.0,
    }))
}

async fn get_profile_handler(State(state): State<Arc<AppState>>) -> impl IntoResponse {
    let active_profile = state.profiles.current_profile.lock().await.clone();
    Json(json!({
        "active_profile": active_profile,
        "auto_switch": state.profiles.auto_switch,
        "available_profiles": VALID_PROFILES,
    }))
}

async fn set_profile_handler(
    State(state): State<Arc<AppState>>,
    Json(body): Json<Value>,
) -> impl IntoResponse {
    let desired = match body.get("profile").and_then(|v| v.as_str()) {
        Some(p) => p,
        None => {
            return (
                StatusCode::BAD_REQUEST,
                Json(json!({ "error": "missing 'profile' field", "available": VALID_PROFILES })),
            )
                .into_response();
        }
    };
    match ensure_expert_profile(&state, desired).await {
        Ok((switched, reload_ms)) => Json(json!({
            "active_profile": desired,
            "switched": switched,
            "reload_ms": (reload_ms * 10.0).round() / 10.0,
        }))
        .into_response(),
        Err(e) => (
            StatusCode::BAD_GATEWAY,
            Json(json!({ "error": e, "available": VALID_PROFILES })),
        )
            .into_response(),
    }
}

async fn guardrail_check_handler(
    State(state): State<Arc<AppState>>,
    Json(body): Json<Value>,
) -> impl IntoResponse {
    let report = if let Some(text) = body.get("text").and_then(|v| v.as_str()) {
        let findings = inspect_text(text, "text");
        GuardrailReport {
            safe: findings.is_empty(),
            findings,
        }
    } else {
        inspect_response(&body)
    };
    Json(json!({
        "mode": state.guardrail_mode.as_str(),
        "safe": report.safe,
        "findings": report.findings,
    }))
}

async fn route_dry_run_handler(
    State(state): State<Arc<AppState>>,
    Json(body): Json<Value>,
) -> impl IntoResponse {
    let decision = classify_route(&body);
    let user_text = extract_last_user_text(&body);
    let expert_profile = classify_expert_profile(&user_text);
    let nums = extract_numeric_signature(&user_text);

    let t0 = Instant::now();
    let emb_res = state.embedder.embed(&user_text);
    let embed_ms = t0.elapsed().as_secs_f64() * 1000.0;

    let (cache_status, similarity) = match emb_res {
        Ok(vec) => match state.cache.lookup(&vec, &nums) {
            CacheLookup::Hit { similarity, .. } => ("HIT", similarity),
            CacheLookup::BypassNumericGuard { similarity, .. } => ("BYPASS_NUMERIC_GUARD", similarity),
            CacheLookup::Miss { best_similarity } => ("MISS", best_similarity),
        },
        Err(_) => ("EMBED_ERROR", 0.0),
    };

    Json(json!({
        "target": decision.target.as_str(),
        "reason": decision.reason,
        "expert_profile": expert_profile,
        "cache_status": cache_status,
        "similarity": (similarity * 10000.0).round() / 10000.0,
        "numeric_signature": nums,
        "embed_ms": (embed_ms * 100.0).round() / 100.0,
    }))
}

fn is_cacheable(body: &Value) -> bool {
    let is_stream = body.get("stream").and_then(|v| v.as_bool()).unwrap_or(false);
    let has_tools = body
        .get("tools")
        .and_then(|v| v.as_array())
        .map(|a| !a.is_empty())
        .unwrap_or(false);
    let has_response_format = body.get("response_format").is_some();
    let temp = body.get("temperature").and_then(|v| v.as_f64()).unwrap_or(0.0);
    !is_stream && !has_tools && !has_response_format && temp <= 0.3
}

async fn chat_completions_handler(
    State(state): State<Arc<AppState>>,
    req_headers: HeaderMap,
    Json(mut body): Json<Value>,
) -> impl IntoResponse {
    state.metrics.total_requests.fetch_add(1, Ordering::Relaxed);
    let decision = classify_route(&body);
    let user_text = extract_last_user_text(&body);

    // Resolve desired expert profile: header > JSON body field > auto-classifier
    let explicit_profile: Option<String> = req_headers
        .get("x-expert-profile")
        .and_then(|v| v.to_str().ok())
        .map(|s| s.trim().to_lowercase())
        .filter(|s| is_valid_profile(s))
        .or_else(|| {
            body.as_object_mut()
                .and_then(|m| m.remove("expert_profile"))
                .and_then(|v| v.as_str().map(|s| s.trim().to_lowercase()))
                .filter(|s| is_valid_profile(s))
        });
    let desired_profile = explicit_profile
        .as_deref()
        .unwrap_or_else(|| classify_expert_profile(&user_text));

    let nums = extract_numeric_signature(&user_text);
    let cacheable = is_cacheable(&body) && !user_text.trim().is_empty();

    let mut headers = HeaderMap::new();
    headers.insert(
        "x-router-target",
        HeaderValue::from_static(decision.target.as_str()),
    );
    if let Ok(v) = HeaderValue::from_str(&decision.reason) {
        headers.insert("x-router-reason", v);
    }
    if let Ok(v) = HeaderValue::from_str(desired_profile) {
        headers.insert("x-router-expert-profile", v);
    }

    let mut query_embedding: Option<Vec<f32>> = None;
    let mut cache_status_str = "SKIP";
    let mut sim_val: f32 = 0.0;

    if cacheable {
        let t0 = Instant::now();
        if let Ok(emb) = state.embedder.embed(&user_text) {
            let us = t0.elapsed().as_micros() as u64;
            state.metrics.embed_us_sum.fetch_add(us, Ordering::Relaxed);
            state.metrics.embed_count.fetch_add(1, Ordering::Relaxed);
            let ms = us as f64 / 1000.0;
            if let Ok(v) = HeaderValue::from_str(&format!("{ms:.2}")) {
                headers.insert("x-router-embed-ms", v);
            }

            match state.cache.lookup(&emb, &nums) {
                CacheLookup::Hit {
                    response,
                    similarity,
                    ..
                } => {
                    state.metrics.cache_hits.fetch_add(1, Ordering::Relaxed);
                    headers.insert("x-router-cache", HeaderValue::from_static("HIT"));
                    if let Ok(v) = HeaderValue::from_str(&format!("{similarity:.4}")) {
                        headers.insert("x-router-similarity", v);
                    }
                    return (StatusCode::OK, headers, Json(response)).into_response();
                }
                CacheLookup::BypassNumericGuard { similarity, .. } => {
                    state
                        .metrics
                        .numeric_guard_bypasses
                        .fetch_add(1, Ordering::Relaxed);
                    state.metrics.cache_misses.fetch_add(1, Ordering::Relaxed);
                    cache_status_str = "BYPASS_NUMERIC_GUARD";
                    sim_val = similarity;
                }
                CacheLookup::Miss { best_similarity } => {
                    state.metrics.cache_misses.fetch_add(1, Ordering::Relaxed);
                    cache_status_str = "MISS";
                    sim_val = best_similarity;
                }
            }
            query_embedding = Some(emb);
        }
    }

    headers.insert("x-router-cache", HeaderValue::from_static(cache_status_str));
    if let Ok(v) = HeaderValue::from_str(&format!("{sim_val:.4}")) {
        headers.insert("x-router-similarity", v);
    }

    let is_heavy_backend = decision.target == RouteTarget::Heavy
        || state.fast_backend == state.heavy_backend;

    if is_heavy_backend && state.profiles.auto_switch {
        match ensure_expert_profile(&state, desired_profile).await {
            Ok((switched, reload_ms)) => {
                headers.insert(
                    "x-router-profile-switched",
                    HeaderValue::from_static(if switched { "true" } else { "false" }),
                );
                if switched {
                    if let Ok(v) = HeaderValue::from_str(&format!("{reload_ms:.1}")) {
                        headers.insert("x-router-profile-reload-ms", v);
                    }
                }
            }
            Err(e) => {
                eprintln!("[llm-router] warning: profile switch failed: {e}");
                headers.insert(
                    "x-router-profile-switched",
                    HeaderValue::from_static("error"),
                );
            }
        }
    }

    let upstream_base = match decision.target {
        RouteTarget::Fast => {
            state.metrics.routed_fast.fetch_add(1, Ordering::Relaxed);
            &state.fast_backend
        }
        RouteTarget::Heavy => {
            state.metrics.routed_heavy.fetch_add(1, Ordering::Relaxed);
            &state.heavy_backend
        }
    };

    let is_stream = body.get("stream").and_then(|v| v.as_bool()).unwrap_or(false);
    let url = format!("{}/v1/chat/completions", upstream_base.trim_end_matches('/'));
    match state.client.post(&url).json(&body).send().await {
        Ok(resp) => {
            let status = StatusCode::from_u16(resp.status().as_u16())
                .unwrap_or(StatusCode::BAD_GATEWAY);
            if is_stream {
                if let Some(ct) = resp.headers().get(header::CONTENT_TYPE) {
                    headers.insert(header::CONTENT_TYPE, ct.clone());
                } else {
                    headers.insert(
                        header::CONTENT_TYPE,
                        HeaderValue::from_static("text/event-stream; charset=utf-8"),
                    );
                }
                headers.insert(header::CACHE_CONTROL, HeaderValue::from_static("no-cache"));
                let body_stream = Body::from_stream(resp.bytes_stream());
                return (status, headers, body_stream).into_response();
            }
            match resp.json::<Value>().await {
                Ok(mut val) => {
                    let mut guardrail_blocked = false;
                    if status.is_success() && state.guardrail_mode != GuardrailMode::Off {
                        let report = inspect_response(&val);
                        if !report.safe {
                            let mut rule_ids: Vec<&str> = report
                                .findings
                                .iter()
                                .map(|f| f.rule_id.as_str())
                                .collect();
                            rule_ids.sort_unstable();
                            rule_ids.dedup();
                            if let Ok(v) = HeaderValue::from_str(&rule_ids.join(",")) {
                                headers.insert("x-guardrail-rules", v);
                            }
                            match state.guardrail_mode {
                                GuardrailMode::Block => {
                                    guardrail_blocked = true;
                                    state
                                        .metrics
                                        .guardrail_blocked
                                        .fetch_add(1, Ordering::Relaxed);
                                    headers.insert(
                                        "x-guardrail-status",
                                        HeaderValue::from_static("BLOCKED"),
                                    );
                                    eprintln!(
                                        "[llm-router] GUARDRAIL BLOCKED rules=[{}]",
                                        rule_ids.join(",")
                                    );
                                    block_response(&mut val, &report);
                                }
                                GuardrailMode::Warn => {
                                    state
                                        .metrics
                                        .guardrail_flagged
                                        .fetch_add(1, Ordering::Relaxed);
                                    headers.insert(
                                        "x-guardrail-status",
                                        HeaderValue::from_static("FLAGGED"),
                                    );
                                    eprintln!(
                                        "[llm-router] GUARDRAIL FLAGGED (warn) rules=[{}]",
                                        rule_ids.join(",")
                                    );
                                }
                                GuardrailMode::Off => {}
                            }
                        } else {
                            headers.insert(
                                "x-guardrail-status",
                                HeaderValue::from_static("PASS"),
                            );
                        }
                    }
                    if status.is_success() && !guardrail_blocked {
                        if let Some(emb) = query_embedding {
                            state.cache.insert(user_text, emb, nums, val.clone());
                        }
                    }
                    (status, headers, Json(val)).into_response()
                }
                Err(e) => (
                    StatusCode::BAD_GATEWAY,
                    headers,
                    Json(json!({"error": format!("invalid upstream json: {e}")})),
                )
                    .into_response(),
            }
        }
        Err(e) => (
            StatusCode::BAD_GATEWAY,
            headers,
            Json(json!({"error": format!("upstream request failed ({url}): {e}")})),
        )
            .into_response(),
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let addr = env::var("ROUTER_ADDR").unwrap_or_else(|_| "127.0.0.1:8000".to_string());
    let fast_backend =
        env::var("FAST_BACKEND_URL").unwrap_or_else(|_| "http://127.0.0.1:8081".to_string());
    let heavy_backend =
        env::var("HEAVY_BACKEND_URL").unwrap_or_else(|_| "http://127.0.0.1:8082".to_string());
    let embed_dir = PathBuf::from(env::var("EMBED_MODEL_DIR").unwrap_or_else(|_| {
        r"D:\Project\llm-experiments\models\embeddings\multilingual-e5-small".to_string()
    }));
    let threshold: f32 = env::var("CACHE_THRESHOLD")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(0.90);

    eprintln!("[llm-router] loading ONNX embedder from {}", embed_dir.display());
    let embedder = OnnxEmbedder::load(&embed_dir)?;
    eprintln!(
        "[llm-router] embedder ready (dim={}) | fast={} | heavy={} | threshold={}",
        embedder.dim(),
        fast_backend,
        heavy_backend,
        threshold
    );

    let client = reqwest::Client::builder()
        .no_proxy()
        .timeout(std::time::Duration::from_secs(180))
        .build()?;

    let profiles_dir = PathBuf::from(env::var("EXPERT_PROFILES_DIR").unwrap_or_else(|_| {
        r"D:\Project\llm-experiments\profiles".to_string()
    }));
    let default_active = env::var("LOCALAPPDATA")
        .map(|d| PathBuf::from(d).join(r"rusting_strata\profile-qwen35moe-40x256-733.f32"))
        .unwrap_or_else(|_| PathBuf::from("profile-qwen35moe-40x256-733.f32"));
    let active_profile_path = env::var("ACTIVE_EXPERT_PROFILE")
        .map(PathBuf::from)
        .unwrap_or(default_active);
    let heavy_model_file = env::var("HEAVY_MODEL_FILE")
        .unwrap_or_else(|_| "Qwen3.6-35B-A3B-UD-IQ4_XS.gguf".to_string());
    let initial_profile = env::var("INITIAL_EXPERT_PROFILE")
        .unwrap_or_else(|_| "coding-backend".to_string());
    let auto_switch = env::var("AUTO_SWITCH_PROFILE")
        .map(|v| v != "0" && v.to_lowercase() != "false")
        .unwrap_or(true);
    let guardrail_mode = env::var("GUARDRAIL_MODE")
        .map(|v| GuardrailMode::from_env_str(&v))
        .unwrap_or(GuardrailMode::Block);
    eprintln!(
        "[llm-router] guardrail_mode={} | auto_switch={}",
        guardrail_mode.as_str(),
        auto_switch
    );

    let state = Arc::new(AppState {
        fast_backend,
        heavy_backend,
        embedder,
        cache: SemanticCache::new(256, threshold),
        client,
        metrics: RouterMetrics::new(),
        profiles: ProfileManager {
            profiles_dir,
            active_profile_path,
            heavy_model_file,
            auto_switch,
            current_profile: Mutex::new(initial_profile),
        },
        guardrail_mode,
    });

    let app = Router::new()
        .route("/health", get(health_handler))
        .route("/v1/models", get(models_handler))
        .route("/v1/stats", get(stats_handler))
        .route("/v1/profile", get(get_profile_handler).post(set_profile_handler))
        .route("/v1/route", post(route_dry_run_handler))
        .route("/v1/guardrail/check", post(guardrail_check_handler))
        .route("/v1/chat/completions", post(chat_completions_handler))
        .with_state(state);

    let listener = tokio::net::TcpListener::bind(&addr).await?;
    eprintln!("[llm-router] listening on http://{addr}");
    axum::serve(listener, app).await?;
    Ok(())
}
