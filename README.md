# Cloud Jarvis (Rust Edition)

Standalone Windows `.exe` Computer-Use Agent (CUA) workspace powered exclusively by **OpenRouter** (`:free` models + `openrouter/free` fallback) with **no Google AI Studio**.

## Workspace Layout
- `crates/jarvis-app`: CLI, kill-switch hook, and OpenRouter free-model runner.
- `crates/jarvis-llm`: Dynamic OpenRouter `/models` `:free` switcher (with `google/*` exclusion toggle) and fallback chat client.
- `crates/jarvis-cua`: On-demand screen capture and WebP compression config.
- `crates/jarvis-overlay`: Click-through Win32 overlay state types.
- `crates/jarvis-mcp`: On-demand MCP & webhook connector definitions.
- `crates/jarvis-vault`: Environment-based secret loader (`OPENROUTER_API_KEY`) rejecting empty or placeholder values.

## Runtime Secret Setup (PowerShell)
```powershell
setx OPENROUTER_API_KEY "your-rotated-openrouter-key"
```
Open a **new** PowerShell window after `setx`, then build:
```powershell
cargo build --release -p jarvis-app
.\target\release\jarvis-app.exe --version
.\target\release\jarvis-app.exe --list-free-models
```
