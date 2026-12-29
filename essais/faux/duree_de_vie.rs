pub fn q<'a>(a: &'a str, b: &str) -> &'a str { if a.is_empty() { b } else { a } }
