use ort::{
    session::{builder::GraphOptimizationLevel, Session},
    value::Tensor,
};
use std::{path::Path, sync::Mutex};
use tokenizers::Tokenizer;

pub struct OnnxEmbedder {
    session: Mutex<Session>,
    tokenizer: Tokenizer,
    has_token_type_ids: bool,
    dim: usize,
}

impl OnnxEmbedder {
    pub fn load(model_dir: &Path) -> Result<Self, Box<dyn std::error::Error + Send + Sync>> {
        let model_path = model_dir.join("onnx").join("model_int8.onnx");
        let tok_path = model_dir.join("tokenizer.json");

        let dll_path = std::env::var("ORT_DYLIB_PATH")
            .map(std::path::PathBuf::from)
            .unwrap_or_else(|_| {
                std::env::current_exe()
                    .ok()
                    .and_then(|p| p.parent().map(|d| d.join("onnxruntime.dll")))
                    .unwrap_or_else(|| std::path::PathBuf::from("onnxruntime.dll"))
            });
        let env = ort::init_from(&dll_path)
            .map_err(|e| format!("failed to load {}: {e}", dll_path.display()))?
            .build()
            .map_err(|e| e.to_string())?;
        let session = Session::builder(&env)
            .map_err(|e| e.to_string())?
            .with_optimization_level(GraphOptimizationLevel::Level3)
            .map_err(|e| e.to_string())?
            .with_intra_threads(4)
            .map_err(|e| e.to_string())?
            .commit_from_file(&model_path)
            .map_err(|e| e.to_string())?;

        let has_token_type_ids = session
            .inputs()
            .iter()
            .any(|inp| inp.name() == "token_type_ids");

        let tokenizer = Tokenizer::from_file(&tok_path)
            .map_err(|e| format!("failed to load tokenizer {}: {e}", tok_path.display()))?;

        let mut embedder = Self {
            session: Mutex::new(session),
            tokenizer,
            has_token_type_ids,
            dim: 384,
        };
        let sample = embedder.embed("warmup")?;
        embedder.dim = sample.len();
        Ok(embedder)
    }

    pub fn dim(&self) -> usize {
        self.dim
    }

    pub fn embed(&self, text: &str) -> Result<Vec<f32>, Box<dyn std::error::Error + Send + Sync>> {
        let prefixed = format!("query: {text}");
        let encoding = self
            .tokenizer
            .encode(prefixed, true)
            .map_err(|e| format!("tokenize error: {e}"))?;

        let max_len = 256usize;
        let ids_raw = encoding.get_ids();
        let mask_raw = encoding.get_attention_mask();
        let type_raw = encoding.get_type_ids();
        let seq_len = ids_raw.len().min(max_len).max(1);

        let ids: Vec<i64> = ids_raw.iter().take(seq_len).map(|&v| v as i64).collect();
        let mask: Vec<i64> = mask_raw.iter().take(seq_len).map(|&v| v as i64).collect();
        let types: Vec<i64> = type_raw.iter().take(seq_len).map(|&v| v as i64).collect();

        let ids_t = Tensor::from_array(([1usize, seq_len], ids))?;
        let mask_t = Tensor::from_array(([1usize, seq_len], mask.clone()))?;

        let mut session = self
            .session
            .lock()
            .map_err(|_| "ORT session mutex poisoned")?;

        let outputs = if self.has_token_type_ids {
            let type_t = Tensor::from_array(([1usize, seq_len], types))?;
            session.run(ort::inputs![
                "input_ids" => ids_t,
                "attention_mask" => mask_t,
                "token_type_ids" => type_t,
            ])?
        } else {
            session.run(ort::inputs![
                "input_ids" => ids_t,
                "attention_mask" => mask_t,
            ])?
        };

        let (shape, data) = outputs[0].try_extract_tensor::<f32>()?;
        let hidden = shape[shape.len() - 1] as usize;

        let mut pooled = vec![0.0f32; hidden];
        let mut mask_sum = 0.0f32;

        for t in 0..seq_len {
            let m = mask[t] as f32;
            if m > 0.0 {
                mask_sum += m;
                let row_offset = t * hidden;
                for h in 0..hidden {
                    pooled[h] += data[row_offset + h] * m;
                }
            }
        }
        let denom = mask_sum.max(1e-9);
        for v in &mut pooled {
            *v /= denom;
        }

        let norm: f32 = pooled.iter().map(|v| v * v).sum::<f32>().sqrt().max(1e-9);
        for v in &mut pooled {
            *v /= norm;
        }
        Ok(pooled)
    }
}
