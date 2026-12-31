mod updater;

use anyhow::Result;
use jarvis_llm::OpenRouterClient;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

#[tokio::main]
async fn main() -> Result<()> {
    let killed = Arc::new(AtomicBool::new(false));
    let kill_flag = killed.clone();

    tokio::spawn(async move {
        if tokio::signal::ctrl_c().await.is_ok() {
            kill_flag.store(true, Ordering::SeqCst);
        }
    });

    let mut args = std::env::args().skip(1);
    match args.next().as_deref() {
        Some("--version") => {
            println!("jarvis {}", env!("CARGO_PKG_VERSION"));
            return Ok(());
        }
        Some("--check-update") => {
            let info = updater::check_github_release()?;
            println!(
                "current={} latest={} update_available={}",
                info.current_version, info.latest_version, info.update_available
            );
            return Ok(());
        }
        Some("--update") => {
            let msg = updater::apply_github_update()?;
            println!("{msg}");
            return Ok(());
        }
        Some("--list-free-models") => {
            let client = OpenRouterClient::from_env()?;
            let models = client.fetch_free_models(true).await?;
            for m in models {
                println!("{}", m.id);
            }
            return Ok(());
        }
        _ => {}
    }

    if killed.load(Ordering::SeqCst) {
        return Ok(());
    }

    let client = OpenRouterClient::from_env()?;
    let prompt = std::env::args().skip(1).collect::<Vec<_>>().join(" ");
    let prompt = if prompt.is_empty() {
        "Reply with READY in one word.".to_string()
    } else {
        prompt
    };

    let reply = client.chat_with_fallback("openrouter/free", &prompt).await?;
    println!("{reply}");
    Ok(())
}
