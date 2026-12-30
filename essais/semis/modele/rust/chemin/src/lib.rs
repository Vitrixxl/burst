pub const DOSSIER: &str = env!("CARGO_MANIFEST_DIR");
pub const LONGUEUR: usize = env!("CARGO_MANIFEST_DIR").len();
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
pub const ABSOLU: &str = include_str!(concat!(env!("CARGO_MANIFEST_DIR"), "/texte.txt"));
