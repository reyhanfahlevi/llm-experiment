use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum RouteTarget {
    Fast,
    Heavy,
}

impl RouteTarget {
    pub fn as_str(&self) -> &'static str {
        match self {
            RouteTarget::Fast => "fast",
            RouteTarget::Heavy => "heavy",
        }
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct RouteDecision {
    pub target: RouteTarget,
    pub reason: String,
}

const HEAVY_KEYWORDS: &[&str] = &[
    "architecture",
    "refactor",
    "proof",
    "debug",
    "analisis mendalam",
    "bandingkan",
    "sql",
    "rust",
    "golang",
    "concurrency",
];

pub fn extract_last_user_text(body: &Value) -> String {
    if let Some(prompt) = body.get("prompt").and_then(|v| v.as_str()) {
        return prompt.to_string();
    }
    if let Some(msgs) = body.get("messages").and_then(|v| v.as_array()) {
        for msg in msgs.iter().rev() {
            if msg.get("role").and_then(|v| v.as_str()) == Some("user") {
                if let Some(s) = msg.get("content").and_then(|v| v.as_str()) {
                    return s.to_string();
                }
                if let Some(parts) = msg.get("content").and_then(|v| v.as_array()) {
                    let joined: Vec<&str> = parts
                        .iter()
                        .filter_map(|p| p.get("text").and_then(|t| t.as_str()))
                        .collect();
                    if !joined.is_empty() {
                        return joined.join("\n");
                    }
                }
            }
        }
    }
    String::new()
}

pub fn classify_route(body: &Value) -> RouteDecision {
    if let Some(model) = body.get("model").and_then(|v| v.as_str()) {
        let m = model.to_lowercase();
        if m == "fast-9b" || m == "fast" {
            return RouteDecision {
                target: RouteTarget::Fast,
                reason: "explicit model override (fast-9b)".to_string(),
            };
        }
        if m == "heavy-35b" || m == "heavy" {
            return RouteDecision {
                target: RouteTarget::Heavy,
                reason: "explicit model override (heavy-35b)".to_string(),
            };
        }
    }

    // Phase 2.1 finding: llama-cuda has ~0% grammar penalty vs RustingStrata ~5x penalty
    if body.get("response_format").is_some() {
        return RouteDecision {
            target: RouteTarget::Fast,
            reason: "structured response_format routed to llama-cuda fast path (0% GBNF penalty)".to_string(),
        };
    }

    let user_text = extract_last_user_text(body);
    let char_len = user_text.chars().count();
    let lower = user_text.to_lowercase();

    let has_tools = body
        .get("tools")
        .and_then(|v| v.as_array())
        .map(|a| !a.is_empty())
        .unwrap_or(false);
    if has_tools && char_len <= 400 {
        return RouteDecision {
            target: RouteTarget::Fast,
            reason: "tool-calling workflow routed to low-latency llama-cuda fast path".to_string(),
        };
    }

    if char_len > 400 {
        return RouteDecision {
            target: RouteTarget::Heavy,
            reason: format!("prompt length ({char_len} chars > 400) routed to heavy 35B-A3B"),
        };
    }

    for kw in HEAVY_KEYWORDS {
        if lower.contains(kw) {
            return RouteDecision {
                target: RouteTarget::Heavy,
                reason: format!("heavy keyword '{kw}' detected -> routed to heavy 35B-A3B"),
            };
        }
    }

    RouteDecision {
        target: RouteTarget::Fast,
        reason: "default lightweight query -> fast 9B full-VRAM path".to_string(),
    }
}

pub const VALID_PROFILES: &[&str] = &[
    "coding-backend",
    "coding-web",
    "sre-devops",
    "general-id",
    "reasoning-arch",
    "default",
];

pub fn is_valid_profile(name: &str) -> bool {
    VALID_PROFILES.contains(&name)
}

pub fn classify_expert_profile(text: &str) -> &'static str {
    let lower = text.to_lowercase();

    const WEB_KW: &[&str] = &[
        "react", "next.js", "nextjs", "typescript", "tsx", "jsx", "tailwind",
        "css", "html", "frontend", "dom", "useeffect", "usestate", "zod",
        "node.js", "nodejs", "vite", "vue", "svelte", "webpack", "browser",
    ];
    const SRE_KW: &[&str] = &[
        "kubernetes", "k8s", "kubectl", "docker", "dockerfile", "nginx",
        "prometheus", "grafana", "yaml", "helm", "terraform", "linux",
        "systemd", "bash", "shell", "pod", "container", "oom", "502",
        "devops", "sre", "incident", "runbook", "webhook", "ansible",
    ];
    const BACKEND_KW: &[&str] = &[
        "golang", "goroutine", "rust", "axum", "tokio", "cargo", "python",
        "fastapi", "postgres", "postgresql", "sql", "query", "mutex",
        "channel", "struct", "trait", "endpoint", "grpc", "redis", "api",
        "backend", "microservice", "refactor", "lru cache", "rate limiter",
    ];
    const REASONING_KW: &[&str] = &[
        "architecture", "arsitektur", "proof", "buktikan", "makespan",
        "bandwidth", "throughput", "hitung", "kalkulasi", "math",
        "algoritma", "algorithm", "complexity", "big-o", "trade-off",
        "tradeoff", "thundering herd", "distributed", "bottleneck", "analisis mendalam",
    ];

    let score = |kws: &[&str]| -> usize {
        kws.iter().filter(|&&kw| lower.contains(kw)).count()
    };

    let s_web = score(WEB_KW);
    let s_sre = score(SRE_KW);
    let s_backend = score(BACKEND_KW);
    let s_reason = score(REASONING_KW);

    let max_score = s_web.max(s_sre).max(s_backend).max(s_reason);
    if max_score == 0 {
        return "general-id";
    }
    if s_web == max_score {
        "coding-web"
    } else if s_sre == max_score {
        "sre-devops"
    } else if s_backend == max_score {
        "coding-backend"
    } else {
        "reasoning-arch"
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn routes_json_schema_to_fast() {
        let req = json!({
            "model": "router-auto",
            "response_format": {"type": "json_schema"},
            "messages": [{"role": "user", "content": "Refactor this architecture in rust"}]
        });
        assert_eq!(classify_route(&req).target, RouteTarget::Fast);
    }

    #[test]
    fn routes_refactor_keyword_to_heavy() {
        let req = json!({
            "model": "router-auto",
            "messages": [{"role": "user", "content": "Tolong refactor handler Go ini"}]
        });
        assert_eq!(classify_route(&req).target, RouteTarget::Heavy);
    }

    #[test]
    fn routes_long_prompt_to_heavy() {
        let long_txt = "a".repeat(450);
        let req = json!({
            "model": "router-auto",
            "messages": [{"role": "user", "content": long_txt}]
        });
        assert_eq!(classify_route(&req).target, RouteTarget::Heavy);
    }

    #[test]
    fn routes_short_general_to_fast() {
        let req = json!({
            "model": "router-auto",
            "messages": [{"role": "user", "content": "Apa fungsi KV Cache?"}]
        });
        assert_eq!(classify_route(&req).target, RouteTarget::Fast);
    }

    #[test]
    fn honors_explicit_override() {
        let req = json!({
            "model": "heavy-35b",
            "messages": [{"role": "user", "content": "Halo"}]
        });
        assert_eq!(classify_route(&req).target, RouteTarget::Heavy);
    }

    #[test]
    fn classifies_all_five_expert_profiles() {
        assert_eq!(
            classify_expert_profile("Write a Rust Axum handler with tokio and PostgreSQL query"),
            "coding-backend"
        );
        assert_eq!(
            classify_expert_profile("Build a React TypeScript component using Next.js and Tailwind CSS"),
            "coding-web"
        );
        assert_eq!(
            classify_expert_profile("Debug Kubernetes pod OOM crashloop with kubectl and Dockerfile"),
            "sre-devops"
        );
        assert_eq!(
            classify_expert_profile("Buktikan minimum makespan dan hitung throughput bottleneck distributed system"),
            "reasoning-arch"
        );
        assert_eq!(
            classify_expert_profile("Tolong buatkan ringkasan rapat produk minggu ini dalam Bahasa Indonesia"),
            "general-id"
        );
    }
}
