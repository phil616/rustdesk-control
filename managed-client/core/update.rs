//! The managed release channel is independent of the RustDesk protocol version.
use crate::Result;
use reqwest::blocking::Client;
use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::{io::Read, path::Path, time::Duration};

pub const REPOSITORY: &str = "phil616/rustdesk-control";
pub const RELEASES_URL: &str = "https://github.com/phil616/rustdesk-control/releases";
pub const API_URL: &str = "https://api.github.com/repos/phil616/rustdesk-control/releases/latest";
pub const MSI_NAME: &str = "rustdesk-managed-windows-amd64.msi";

#[derive(Deserialize)]
struct Release {
    tag_name: String,
    html_url: String,
    draft: bool,
    prerelease: bool,
    assets: Vec<Asset>,
}

#[derive(Deserialize)]
struct Asset {
    name: String,
    browser_download_url: String,
    size: u64,
    digest: Option<String>,
    state: String,
}

#[derive(Clone, Debug)]
pub struct Update {
    pub tag: String,
    pub release_url: String,
    pub download_url: String,
    size: u64,
    sha256: String,
}

// Numeric triples also keep MSI's version ordering consistent with the channel.
fn version(value: &str) -> Result<[u32; 3]> {
    let parts: Vec<_> = value.split('.').collect();
    if parts.len() != 3 {
        return Err("expected major.minor.patch".into());
    }
    let mut result = [0; 3];
    for (i, limit) in [255, 255, 65535].into_iter().enumerate() {
        let number: u32 = parts[i].parse()?;
        if number > limit || number.to_string() != parts[i] {
            return Err("invalid managed version".into());
        }
        result[i] = number;
    }
    Ok(result)
}

pub fn select_update(bytes: &[u8], current: &str) -> Result<Option<Update>> {
    let release: Release = serde_json::from_slice(bytes)?;
    if release.draft || release.prerelease {
        return Ok(None);
    }
    let tag_version = release
        .tag_name
        .strip_prefix('v')
        .ok_or("missing v tag prefix")?;
    if version(tag_version)? <= version(current)? {
        return Ok(None);
    }
    let release_url = format!("{RELEASES_URL}/tag/{}", release.tag_name);
    if release.html_url != release_url {
        return Err("release is outside the managed repository".into());
    }
    let mut assets = release.assets.into_iter().filter(|a| a.name == MSI_NAME);
    let asset = assets.next().ok_or("managed MSI is missing")?;
    if assets.next().is_some() {
        return Err("duplicate managed MSI".into());
    }
    let download_url = format!("{RELEASES_URL}/download/{}/{MSI_NAME}", release.tag_name);
    if asset.browser_download_url != download_url || asset.state != "uploaded" || asset.size == 0 {
        return Err("invalid managed MSI asset".into());
    }
    let digest = asset.digest.ok_or("managed MSI has no SHA-256 digest")?;
    let sha256 = digest
        .strip_prefix("sha256:")
        .ok_or("unsupported asset digest")?;
    if sha256.len() != 64 || !sha256.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("invalid SHA-256 digest".into());
    }
    Ok(Some(Update {
        tag: release.tag_name,
        release_url,
        download_url,
        size: asset.size,
        sha256: sha256.to_ascii_lowercase(),
    }))
}

pub fn check() -> Result<Option<Update>> {
    // Do not follow API redirects, including redirects caused by a repository move.
    let client = Client::builder()
        .https_only(true)
        .redirect(reqwest::redirect::Policy::none())
        .connect_timeout(Duration::from_secs(10))
        .timeout(Duration::from_secs(30))
        .user_agent(concat!(
            "rustdesk-control/",
            env!("RUSTDESK_MANAGED_VERSION")
        ))
        .build()?;
    let response = client
        .get(API_URL)
        .header("Accept", "application/vnd.github+json")
        .send()?;
    if response.status() == reqwest::StatusCode::NOT_FOUND {
        return Ok(None);
    }
    if response.status() != reqwest::StatusCode::OK {
        return Err(format!("managed release check failed: {}", response.status()).into());
    }
    let mut bytes = Vec::new();
    response.take(1024 * 1024 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > 1024 * 1024 {
        return Err("release response too large".into());
    }
    select_update(&bytes, crate::VERSION)
}

impl Update {
    pub fn verify_file(&self, path: &Path) -> Result<()> {
        let mut file = std::fs::File::open(path)?;
        if file.metadata()?.len() != self.size {
            return Err("managed MSI size mismatch".into());
        }
        let mut hash = Sha256::new();
        let mut buffer = [0_u8; 65536];
        loop {
            let count = file.read(&mut buffer)?;
            if count == 0 {
                break;
            }
            hash.update(&buffer[..count]);
        }
        if format!("{:x}", hash.finalize()) != self.sha256 {
            return Err("managed MSI SHA-256 mismatch".into());
        }
        Ok(())
    }

    pub fn download(&self, path: &Path) -> Result<()> {
        // GitHub redirects binary downloads to its asset CDN; no third party hosts.
        let client = Client::builder()
            .https_only(true)
            .redirect(reqwest::redirect::Policy::custom(|attempt| {
                let url = attempt.url();
                if attempt.previous().len() < 5
                    && url.scheme() == "https"
                    && matches!(
                        url.host_str(),
                        Some(
                            "github.com"
                                | "release-assets.githubusercontent.com"
                                | "objects.githubusercontent.com"
                        )
                    )
                {
                    attempt.follow()
                } else {
                    attempt.error("untrusted managed update redirect")
                }
            }))
            .connect_timeout(Duration::from_secs(10))
            .timeout(Duration::from_secs(30 * 60))
            .build()?;
        // Always overwrite stale/partial caches; size alone does not establish integrity.
        let result = (|| -> Result<()> {
            let mut response = client.get(&self.download_url).send()?.error_for_status()?;
            let mut file = std::fs::File::create(path)?;
            std::io::copy(&mut response, &mut file)?;
            drop(file);
            self.verify_file(path)
        })();
        if result.is_err() {
            let _ = std::fs::remove_file(path);
        }
        result
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};
    fn release() -> Value {
        json!({"tag_name":"v1.4.11", "html_url":format!("{RELEASES_URL}/tag/v1.4.11"),
            "draft":false, "prerelease":false, "assets":[{"name":MSI_NAME,
            "browser_download_url":format!("{RELEASES_URL}/download/v1.4.11/{MSI_NAME}"),
            "size":3,"state":"uploaded", "digest":format!("sha256:{:x}",Sha256::digest(b"MSI"))}]})
    }
    fn select(value: &Value) -> Result<Option<Update>> {
        select_update(&serde_json::to_vec(value)?, "1.4.10")
    }
    #[test]
    fn uses_managed_version_not_upstream_version() {
        assert_eq!(select(&release()).unwrap().unwrap().tag, "v1.4.11");
        assert!(
            select_update(&serde_json::to_vec(&release()).unwrap(), "1.4.11")
                .unwrap()
                .is_none()
        );
        assert!(
            select_update(&serde_json::to_vec(&release()).unwrap(), "2.0.0")
                .unwrap()
                .is_none()
        );
        assert!(version("1.10.0").unwrap() > version("1.9.99").unwrap());
    }
    #[test]
    fn rejects_official_and_other_sources() {
        for base in [
            "http://github.com/phil616/rustdesk-control/releases",
            "https://github.com/rustdesk/rustdesk/releases",
            "https://github.com/other/rustdesk-control/releases",
            "https://github.com.evil.test/phil616/rustdesk-control/releases",
        ] {
            let mut data = release();
            data["html_url"] = json!(format!("{base}/tag/v1.4.11"));
            assert!(select(&data).is_err());
            let mut data = release();
            data["assets"][0]["browser_download_url"] =
                json!(format!("{base}/download/v1.4.11/{MSI_NAME}"));
            assert!(select(&data).is_err());
        }
    }
    #[test]
    fn ignores_drafts_and_prereleases() {
        for flag in ["draft", "prerelease"] {
            let mut data = release();
            data[flag] = json!(true);
            assert!(select(&data).unwrap().is_none());
        }
    }
    #[test]
    fn rejects_incomplete_assets_and_unsafe_tags() {
        for tag in [
            "v1.4.12-rc.1",
            "1.4.12",
            "v1.4.12?x",
            "v1.04.12",
            "v1.4.65536",
            "v1.4.12/../../x",
        ] {
            let mut data = release();
            data["tag_name"] = json!(tag);
            assert!(select(&data).is_err());
        }
        for (key, value) in [
            ("digest", Value::Null),
            ("digest", json!("sha256:bad")),
            ("size", json!(0)),
            ("state", json!("new")),
            ("name", json!("rustdesk-1.4.11-x86_64.exe")),
        ] {
            let mut data = release();
            data["assets"][0][key] = value;
            assert!(select(&data).is_err());
        }
        let mut data = release();
        data["assets"] = json!([]);
        assert!(select(&data).is_err());
        let mut data = release();
        let asset = data["assets"][0].clone();
        data["assets"].as_array_mut().unwrap().push(asset);
        assert!(select(&data).is_err());
    }
    #[test]
    fn detects_same_size_tampering_and_truncation() {
        let update = select(&release()).unwrap().unwrap();
        let path = std::env::temp_dir().join(format!("rdc-update-{}", uuid::Uuid::new_v4()));
        std::fs::write(&path, b"MSI").unwrap();
        assert!(update.verify_file(&path).is_ok());
        std::fs::write(&path, b"BAD").unwrap();
        assert!(update.verify_file(&path).is_err());
        std::fs::write(&path, b"MS").unwrap();
        assert!(update.verify_file(&path).is_err());
        std::fs::remove_file(path).unwrap();
    }
}
