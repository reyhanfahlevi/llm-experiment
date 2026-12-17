use regex::Regex;
use serde_json::Value;
use std::sync::{OnceLock, RwLock};

static NUM_RE: OnceLock<Regex> = OnceLock::new();

pub fn extract_numeric_signature(text: &str) -> Vec<String> {
    let re = NUM_RE.get_or_init(|| Regex::new(r"\d+(?:[.,]\d+)*").expect("valid regex"));
    re.find_iter(text)
        .map(|m| m.as_str().replace(['.', ','], ""))
        .collect()
}

pub fn cosine_similarity(a: &[f32], b: &[f32]) -> f32 {
    if a.len() != b.len() || a.is_empty() {
        return 0.0;
    }
    a.iter().zip(b.iter()).map(|(x, y)| x * y).sum()
}

#[derive(Debug, Clone)]
pub struct CacheEntry {
    pub query_text: String,
    pub embedding: Vec<f32>,
    pub numeric_sig: Vec<String>,
    pub response: Value,
}

#[derive(Debug, Clone)]
pub enum CacheLookup {
    Hit {
        response: Value,
        similarity: f32,
        matched_query: String,
    },
    BypassNumericGuard {
        similarity: f32,
        cached_nums: Vec<String>,
        query_nums: Vec<String>,
    },
    Miss {
        best_similarity: f32,
    },
}

pub struct SemanticCache {
    entries: RwLock<Vec<CacheEntry>>,
    max_entries: usize,
    threshold: f32,
}

impl SemanticCache {
    pub fn new(max_entries: usize, threshold: f32) -> Self {
        Self {
            entries: RwLock::new(Vec::new()),
            max_entries,
            threshold,
        }
    }

    pub fn len(&self) -> usize {
        self.entries.read().map(|e| e.len()).unwrap_or(0)
    }

    pub fn threshold(&self) -> f32 {
        self.threshold
    }

    pub fn lookup(&self, query_embedding: &[f32], query_nums: &[String]) -> CacheLookup {
        let guard = match self.entries.read() {
            Ok(g) => g,
            Err(_) => return CacheLookup::Miss { best_similarity: 0.0 },
        };

        let mut best_sim: f32 = -1.0;
        let mut best_idx: Option<usize> = None;

        for (i, entry) in guard.iter().enumerate() {
            let sim = cosine_similarity(query_embedding, &entry.embedding);
            if sim > best_sim {
                best_sim = sim;
                best_idx = Some(i);
            }
        }

        if let Some(idx) = best_idx {
            if best_sim >= self.threshold {
                let entry = &guard[idx];
                // Numerical Guard: prevent returning cached answer for different numeric parameters
                if entry.numeric_sig != query_nums {
                    return CacheLookup::BypassNumericGuard {
                        similarity: best_sim,
                        cached_nums: entry.numeric_sig.clone(),
                        query_nums: query_nums.to_vec(),
                    };
                }
                return CacheLookup::Hit {
                    response: entry.response.clone(),
                    similarity: best_sim,
                    matched_query: entry.query_text.clone(),
                };
            }
        }

        CacheLookup::Miss {
            best_similarity: if best_sim < 0.0 { 0.0 } else { best_sim },
        }
    }

    pub fn insert(
        &self,
        query_text: String,
        embedding: Vec<f32>,
        numeric_sig: Vec<String>,
        response: Value,
    ) {
        if let Ok(mut guard) = self.entries.write() {
            if guard.len() >= self.max_entries {
                guard.remove(0);
            }
            guard.push(CacheEntry {
                query_text,
                embedding,
                numeric_sig,
                response,
            });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn extracts_normalized_numbers() {
        assert_eq!(
            extract_numeric_signature("Berapa PPN 11% dari 1.000.000 rupiah?"),
            vec!["11", "1000000"]
        );
        assert_eq!(
            extract_numeric_signature("Berapa PPN 11% dari 10.000.000 rupiah?"),
            vec!["11", "10000000"]
        );
    }

    #[test]
    fn semantic_cache_hit_and_numeric_guard_bypass() {
        let cache = SemanticCache::new(16, 0.90);
        let emb = vec![0.6, 0.8];
        cache.insert(
            "PPN 11% dari 1.000.000".into(),
            emb.clone(),
            extract_numeric_signature("PPN 11% dari 1.000.000"),
            json!({"answer": "110000"}),
        );

        // Same numeric signature -> Hit
        match cache.lookup(&emb, &extract_numeric_signature("PPN 11% untuk 1.000.000")) {
            CacheLookup::Hit { similarity, .. } => assert!(similarity > 0.99),
            other => panic!("expected Hit, got {other:?}"),
        }

        // Different numeric signature despite identical vector -> BypassNumericGuard
        match cache.lookup(&emb, &extract_numeric_signature("PPN 11% untuk 10.000.000")) {
            CacheLookup::BypassNumericGuard {
                cached_nums,
                query_nums,
                ..
            } => {
                assert_eq!(cached_nums, vec!["11", "1000000"]);
                assert_eq!(query_nums, vec!["11", "10000000"]);
            }
            other => panic!("expected BypassNumericGuard, got {other:?}"),
        }
    }
}
