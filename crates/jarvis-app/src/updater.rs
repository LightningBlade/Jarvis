use anyhow::{Context, Result};
use self_update::backends::github::ReleaseList;
use self_update::cargo_crate_version;
use std::path::PathBuf;

pub const REPO_OWNER: &str = "LightningBlade";
pub const REPO_NAME: &str = "Jarvis";
pub const ASSET_BIN_NAME: &str = "jarvis.exe";

#[derive(Debug, Clone)]
pub struct UpdateCheck {
    pub current_version: String,
    pub latest_version: String,
    pub update_available: bool,
    pub download_url: Option<String>,
}

pub fn check_github_release() -> Result<UpdateCheck> {
    let current = cargo_crate_version!().to_string();
    let releases = ReleaseList::configure()
        .repo_owner(REPO_OWNER)
        .repo_name(REPO_NAME)
        .build()?
        .fetch()?;

    let latest = releases
        .into_iter()
        .find(|r| !r.draft && !r.prerelease)
        .context("no published GitHub release found")?;

    let target = self_update::get_target();
    let asset = latest
        .assets
        .iter()
        .find(|a| a.name.contains(target) || a.name.ends_with(".zip") || a.name == ASSET_BIN_NAME);

    let update_available = self_update::version::bump_is_greater(&current, &latest.version)
        .unwrap_or(latest.version != current);

    Ok(UpdateCheck {
        current_version: current,
        latest_version: latest.version,
        update_available,
        download_url: asset.map(|a| a.download_url.clone()),
    })
}

pub fn apply_github_update() -> Result<String> {
    let check = check_github_release()?;
    if !check.update_available {
        return Ok(format!("Already up to date ({})", check.current_version));
    }

    let tmp_dir = tempfile::tempdir().context("failed to create temp update directory")?;
    let target = self_update::get_target();

    let releases = ReleaseList::configure()
        .repo_owner(REPO_OWNER)
        .repo_name(REPO_NAME)
        .build()?
        .fetch()?;

    let latest = releases
        .into_iter()
        .find(|r| !r.draft && !r.prerelease)
        .context("no published GitHub release found")?;

    let asset = latest
        .assets
        .iter()
        .find(|a| a.name.contains(target) || a.name.ends_with(".zip") || a.name == ASSET_BIN_NAME)
        .context("no compatible Windows release asset found")?;

    let archive_path: PathBuf = tmp_dir.path().join(&asset.name);
    self_update::Download::from_url(&asset.download_url)
        .set_header(reqwest::header::USER_AGENT, "cloud-jarvis-rs-updater")
        .download_to(&archive_path)?;

    let staged_exe: PathBuf = if asset.name.ends_with(".zip") {
        self_update::Extract::from_source(&archive_path)
            .extract_into(tmp_dir.path(), ASSET_BIN_NAME)?;
        tmp_dir.path().join(ASSET_BIN_NAME)
    } else {
        archive_path
    };

    self_replace::self_replace(&staged_exe)
        .context("failed to replace running executable; close other jarvis instances and retry")?;

    Ok(format!(
        "Updated {} -> {} (restart jarvis.exe to run the new build)",
        check.current_version, check.latest_version
    ))
}
