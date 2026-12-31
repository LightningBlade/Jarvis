use anyhow::{Context, Result};

pub fn load_openrouter_api_key() -> Result<String> {
    let key = std::env::var("OPENROUTER_API_KEY")
        .context("OPENROUTER_API_KEY is not set; restart PowerShell after setx")?;
    let trimmed = key.trim().to_string();
    if trimmed.is_empty() || trimmed == "YOUR_NEW_ROTATED_KEY" {
        anyhow::bail!("OPENROUTER_API_KEY contains a placeholder or empty value");
    }
    Ok(trimmed)
}
