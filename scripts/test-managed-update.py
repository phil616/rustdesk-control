#!/usr/bin/env python3
"""Compile the actual update hooks with stub platform/network calls, without GUI libraries.

Run after scripts/prepare-client.sh. This is not a Windows installation test.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / 'rustdesk-managed-client'
CORE = ROOT / 'managed-client/core'


def between(text, start, end):
    return text.split(start, 1)[1].split(end, 1)[0]


def main():
    # Validate the durable patch against pristine files from the pinned upstream.
    patch = ROOT / 'managed-client/patches/rustdesk.patch'
    with tempfile.TemporaryDirectory() as tmp:
        for line in patch.read_text().splitlines():
            if line.startswith('--- a/'):
                name = line[6:]
                dest = Path(tmp) / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(subprocess.check_output(['git', '-C', str(CLIENT), 'show', f'HEAD:{name}']))
        subprocess.run(['git', 'apply', '--check', str(patch)], cwd=tmp, check=True)
        subprocess.run(['git', 'apply', str(patch)], cwd=tmp, check=True)
        subprocess.run(['git', 'apply', '--reverse', '--check', str(patch)], cwd=tmp, check=True)

    target = Path(os.environ.get('CARGO_TARGET_DIR', str(CORE / 'target'))).resolve()
    env = {**os.environ, 'CARGO_TARGET_DIR': str(target)}
    # Cargo reports the exact library path; do not select stale cached rlibs.
    result = subprocess.check_output(['cargo', 'build', '--locked', '--manifest-path', str(CORE / 'Cargo.toml'),
                                      '--message-format=json'], env=env, text=True)
    library = next(filename for line in result.splitlines() if line.startswith('{')
                   for artifact in [json.loads(line)] if artifact.get('target', {}).get('name') == 'managed_control_core'
                   for filename in artifact.get('filenames', []) if filename.endswith('.rlib'))
    serde = next(filename for line in result.splitlines() if line.startswith('{')
                 for artifact in [json.loads(line)] if artifact.get('target', {}).get('name') == 'serde_json'
                 for filename in artifact.get('filenames', []) if filename.endswith('.rlib'))
    adapter = (CORE / 'mod.rs').read_text()
    adapter = 'static MANAGED_UPDATE:' + between(adapter, 'static MANAGED_UPDATE:', '// Copy only')
    common = (CLIENT / 'src/common.rs').read_text()
    common = between(common, '// Managed builds never call', '#[cfg(not(feature = "managed-control"))]')
    common = common[common.index('#[cfg(feature = "managed-control")]'):]
    updater = (CLIENT / 'src/updater.rs').read_text()
    updater = between(updater, '#[cfg(feature = "managed-control")]\nfn check_update', '#[cfg(not(feature = "managed-control"))]')
    # Compile the Windows body on Linux against platform stubs.
    updater = ('pub fn check_update' + updater).replace('target_os = "windows"', 'feature = "test-windows"')
    ffi = (CLIENT / 'src/flutter_ffi.rs').read_text()
    ffi = 'pub fn main_get_common(key: String) -> String {' + between(
        ffi, 'pub fn main_get_common(key: String) -> String {', '    if key == "is-printer-installed"') + 'String::new()\n}'
    ffi = ffi.replace('target_os = "windows"', 'feature = "test-windows"')
    harness = r'''
extern crate self as hbb_common;
extern crate managed_control_core as real_core;
pub type ResultType<T> = real_core::Result<T>;
#[macro_export]
macro_rules! error { ($($arg:tt)*) => {{ let e: Box<dyn std::error::Error + Send + Sync> = format!($($arg)*).into(); e }}; }
#[macro_export]
macro_rules! bail { ($($arg:tt)*) => { return Err(crate::error!($($arg)*)) }; }
pub mod anyhow { pub use crate::error as anyhow; }
use std::sync::{Mutex, atomic::{AtomicBool, AtomicUsize, Ordering}};
static AUTO: AtomicBool = AtomicBool::new(false);
static MSI: AtomicBool = AtomicBool::new(true);
static CHECKS: AtomicUsize = AtomicUsize::new(0);
static RESPONSE: Mutex<Option<Vec<u8>>> = Mutex::new(None);
static EVENTS: Mutex<Vec<String>> = Mutex::new(Vec::new());
mod flutter {
    pub const APP_TYPE_MAIN: &str = "main";
    pub fn push_global_event(_: &str, data: String) -> crate::ResultType<()> {
        crate::EVENTS.lock().unwrap().push(data);
        Ok(())
    }
}
pub mod config {
    pub struct Config;
    impl Config { pub fn get_bool_option(_: &str) -> bool { super::AUTO.load(super::Ordering::SeqCst) } }
    pub mod keys { pub const OPTION_ALLOW_AUTO_UPDATE: &str = "allow-auto-update"; }
}
mod managed_control_core {
    pub use crate::real_core::{VERSION, SOURCE_URL};
    pub mod update {
        pub use crate::real_core::update::{Update, MSI_NAME};
        pub fn check() -> crate::ResultType<Option<Update>> {
            crate::CHECKS.fetch_add(1, crate::Ordering::SeqCst);
            match crate::RESPONSE.lock().unwrap().as_ref() {
                Some(bytes) => crate::real_core::update::select_update(bytes, "1.4.10"),
                None => Err("network unavailable".into()),
            }
        }
    }
}
mod platform {
    pub fn is_msi_installed() -> crate::ResultType<bool> { Ok(crate::MSI.load(crate::Ordering::SeqCst)) }
    pub fn update_me_msi(_: &str, _: bool) -> crate::ResultType<()> { panic!("must never install an unverified update") }
}
mod managed_control {
    use crate::managed_control_core;
    pub fn notice() -> String { String::new() }
    ADAPTER
}
mod common {
    pub static SOFTWARE_UPDATE_URL: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());
    COMMON
}
mod updater {
    use crate::{common::do_check_software_update, config, ResultType};
    fn has_no_active_conns() -> bool { true }
    UPDATER
}
mod ffi {
    use crate::managed_control_core;
    FFI
}
fn fixture() -> Vec<u8> {
    br#"{"tag_name":"v1.4.11","html_url":"https://github.com/phil616/rustdesk-control/releases/tag/v1.4.11",
        "draft":false,"prerelease":false,"assets":[{"name":"rustdesk-managed-windows-amd64.msi",
        "browser_download_url":"https://github.com/phil616/rustdesk-control/releases/download/v1.4.11/rustdesk-managed-windows-amd64.msi",
        "size":3,"state":"uploaded","digest":"sha256:THIS_DIGEST"}]}"#.to_vec()
}
#[test]
fn update_hooks_enforce_the_managed_channel() {
    *RESPONSE.lock().unwrap() = Some(fixture());
    common::do_check_software_update().unwrap();
    let selected = managed_control::current_update().unwrap();
    assert_eq!(*common::SOFTWARE_UPDATE_URL.lock().unwrap(), selected.release_url);
    let event: serde_json::Value = serde_json::from_str(EVENTS.lock().unwrap().last().unwrap()).unwrap();
    assert_eq!(event["url"], selected.release_url);
    assert!(managed_control::update_download_path("https://github.com/rustdesk/rustdesk/releases/download/99/rustdesk.exe").is_none());
    let path = managed_control::update_download_path(&selected.download_url).unwrap();
    assert_eq!(ffi::main_get_common("download-file-v1.4.11".into()), real_core::update::MSI_NAME);
    assert_eq!(ffi::main_get_common("managed-control-version".into()), real_core::VERSION);
    std::fs::write(&path, b"MSI").unwrap();
    managed_control::verify_update(&selected.download_url).unwrap();
    std::fs::write(&path, b"BAD").unwrap();
    assert!(managed_control::verify_update(&selected.download_url).is_err());
    assert!(!path.exists());
    // A failed check must clear stale notices/metadata; there is no official fallback.
    *RESPONSE.lock().unwrap() = None;
    assert!(common::do_check_software_update().is_err());
    assert!(common::SOFTWARE_UPDATE_URL.lock().unwrap().is_empty());
    let event: serde_json::Value = serde_json::from_str(EVENTS.lock().unwrap().last().unwrap()).unwrap();
    assert_eq!(event["url"], "");
    assert!(managed_control::current_update().is_none());
    assert!(managed_control::update_download_path(&selected.download_url).is_none());
    // An upstream release injected into the response is rejected by the real parser.
    *RESPONSE.lock().unwrap() = Some(String::from_utf8(fixture()).unwrap().replace("phil616/rustdesk-control", "rustdesk/rustdesk").into_bytes());
    assert!(common::do_check_software_update().is_err());
    let before = CHECKS.load(Ordering::SeqCst);
    updater::check_update(false).unwrap();
    assert_eq!(CHECKS.load(Ordering::SeqCst), before);
    MSI.store(false, Ordering::SeqCst);
    assert!(updater::check_update(true).is_err());
    assert_eq!(CHECKS.load(Ordering::SeqCst), before);
    MSI.store(true, Ordering::SeqCst);
    assert!(updater::check_update(true).is_err());
    assert_eq!(CHECKS.load(Ordering::SeqCst), before + 1);
}
'''
    import hashlib
    harness = harness.replace('THIS_DIGEST', hashlib.sha256(b'MSI').hexdigest())
    for marker, code in [('ADAPTER', adapter), ('COMMON', common), ('UPDATER', updater), ('FFI', ffi)]:
        harness = harness.replace(marker, code)
    with tempfile.TemporaryDirectory() as tmp:
        test = Path(tmp) / 'hooks.rs'
        binary = Path(tmp) / ('hooks.exe' if os.name == 'nt' else 'hooks')
        test.write_text(harness)
        subprocess.run(['rustc', '--edition=2021', '--test', '--cfg', 'feature="managed-control"',
                        '--cfg', 'feature="flutter"',
                        '--cfg', 'feature="test-windows"', '-L', f'dependency={Path(library).parent / "deps"}',
                        '--extern', f'managed_control_core={library}', '--extern', f'serde_json={serde}',
                        str(test), '-o', str(binary)], check=True)
        # Keep temporary MSI files inside the fixture, never in a real updater's cache.
        subprocess.run([str(binary)], env={**os.environ, 'TMPDIR': tmp, 'TMP': tmp, 'TEMP': tmp}, check=True)
    print('Pristine patch application and compiled managed update hooks passed')


if __name__ == '__main__':
    main()
