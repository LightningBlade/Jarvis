use anyhow::Result;
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Deserialize)]
pub struct ModelPricing {
    pub prompt: Option<String>,
    pub completion: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct OpenRouterModel {
    pub id: String,
    pub name: Option<String>,
    pub context_length: Option<u64>,
    pub pricing: Option<ModelPricing>,
}

#[derive(Deserialize)]
struct ModelsResponse {
    data: Vec<OpenRouterModel>,
}

#[derive(Serialize)]
struct ChatMessage<'a> {
    role: &'a str,
    content: &'a str,
}

#[derive(Serialize)]
struct ChatRequest<'a> {
    model: &'a str,
    messages: Vec<ChatMessage<'a>>,
}

#[derive(Deserialize)]
struct Choice {
    message: ResponseMessage,
}

#[derive(Deserialize)]
struct ResponseMessage {
    content: Option<String>,
}

#[derive(Deserialize)]
struct ChatResponse {
    choices: Vec<Choice>,
}

pub struct OpenRouterClient {
    http: reqwest::Client,
    api_key: String,
}

impl OpenRouterClient {
    pub fn from_env() -> Result<Self> {
        let api_key = jarvis_vault::load_openrouter_api_key()?;
        let http = reqwest::Client::builder()
            .user_agent("cloud-jarvis-rs/0.1.0")
            .build()?;
        Ok(Self { http, api_key })
    }

    pub async fn fetch_free_models(&self, exclude_google: bool) -> Result<Vec<OpenRouterModel>> {
        let res: ModelsResponse = self
            .http
            .get("https://openrouter.ai/api/v1/models")
            .send()
            .await?
            .error_for_status()?
            .json()
            .await?;

        let mut models: Vec<OpenRouterModel> = res
            .data
            .into_iter()
            .filter(|m| {
                if exclude_google && m.id.starts_with("google/") {
                    return false;
                }
                let zero_price = m.pricing.as_ref().is_some_and(|p| {
                    p.prompt.as_deref() == Some("0") && p.completion.as_deref() == Some("0")
                });
                m.id == "openrouter/free" || m.id.ends_with(":free") || zero_price
            })
            .collect();

        models.sort_by(|a, b| a.id.cmp(&b.id));
        Ok(models)
    }

    pub async fn chat_with_fallback(&self, primary_model: &str, prompt: &str) -> Result<String> {
        match self.chat_once(primary_model, prompt).await {
            Ok(text) => Ok(text),
            Err(_) if primary_model != "openrouter/free" => {
                self.chat_once("openrouter/free", prompt).await
            }
            Err(err) => Err(err),
        }
    }

    async fn chat_once(&self, model: &str, prompt: &str) -> Result<String> {
        let body = ChatRequest {
            model,
            messages: vec![ChatMessage {
                role: "user",
                content: prompt,
            }],
        };

        let res: ChatResponse = self
            .http
            .post("https://openrouter.ai/api/v1/chat/completions")
            .bearer_auth(&self.api_key)
            .json(&body)
            .send()
            .await?
            .error_for_status()?
            .json()
            .await?;

        Ok(res
            .choices
            .into_iter()
            .next()
            .and_then(|c| c.message.content)
            .unwrap_or_default())
    }
}
