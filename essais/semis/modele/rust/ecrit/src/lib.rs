pub const PAGE: &str = include_str!("../../../dist/page.txt");
pub fn a_cote() -> String {
    let programme = std::env::current_exe().unwrap();
    std::fs::read_to_string(programme.with_file_name("a-cote.txt")).unwrap_or("PERDU".into())
}
