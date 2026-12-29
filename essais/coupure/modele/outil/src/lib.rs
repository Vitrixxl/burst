/// Appelé par la macro procédurale : un changement ici change le code que `prog` contient.
pub fn valeur() -> i32 {
    base() + 1
}
fn base() -> i32 { 41 }
