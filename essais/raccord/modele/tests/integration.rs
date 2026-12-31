#[test]
fn calcule() { assert_eq!(outil::calcule(1) % 2, 1); println!("calcule {}", outil::calcule(1)); }
#[test]
#[should_panic]
fn casse() { outil::casse(9); }
