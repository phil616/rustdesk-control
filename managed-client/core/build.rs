fn main() {
    println!("cargo:rerun-if-changed=VERSION");
    let version = include_str!("VERSION").trim();
    let parts: Vec<_> = version.split('.').collect();
    assert!(parts.len() == 3, "VERSION must contain major.minor.patch");
    for (part, limit) in parts.iter().zip([255_u32, 255, 65535]) {
        let number: u32 = part.parse().expect("VERSION must be numeric");
        assert!(
            number <= limit && number.to_string() == *part,
            "Invalid MSI version"
        );
    }
    println!("cargo:rustc-env=RUSTDESK_MANAGED_VERSION={version}");
    for name in ["RUSTDESK_CONTROL_URL", "RUSTDESK_MANAGED_SOURCE_URL"] {
        println!("cargo:rerun-if-env-changed={name}");
        match std::env::var(name) {
            Ok(value) => {
                assert!(
                    value.starts_with("https://")
                        && value.len() > 8
                        && !value.chars().any(char::is_whitespace),
                    "{name} must use HTTPS"
                );
                println!("cargo:rustc-env={name}={value}");
            }
            Err(_) if std::env::var("PROFILE").as_deref() == Ok("release") => {
                panic!("{name} is required for managed release builds")
            }
            Err(_) => println!("cargo:rustc-env={name}=https://unconfigured.invalid"),
        }
    }
}
