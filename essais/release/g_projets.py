"""Petits espaces de travail tirés au hasard, et des modifications : module, projet, modifie. Repris de la relecture (t9.py)."""
import os, random, re
MODES = {}
def ecrit(r, f):
    for n, c in f.items(): p = os.path.join(r, n); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(c)

def module(H, k, m, faute):
    d = H.choice(['', 'let inutile = 1;']); v = H.randrange(1000)
    t = f'''#[derive(Debug, Clone, PartialEq, Eq, Hash, Default, PartialOrd, Ord)] pub struct S{k} {{ pub a: u32, pub b: Vec<String>, pub c: Option<Box<S{k}>> }}
#[derive(Debug, Clone, Copy, PartialEq)] pub enum E{k} {{ Un, Deux(u8), Trois {{ x: i64 }} }}
pub trait T{k} {{ type Sortie: std::fmt::Debug; const C: usize; fn fait(&self, n: u32) -> Self::Sortie; fn defaut(&self) -> String {{ format!("{{:?}}{{}}", self.fait(3), Self::C) }} }}
impl T{k} for S{k} {{ type Sortie = (u32, E{k}); const C: usize = const_{k}({v % 20}) as usize; fn fait(&self, n: u32) -> Self::Sortie {{ {d} (self.a + n, if n > 2 {{ E{k}::Trois {{ x: n as i64 }} }} else {{ E{k}::Deux(1) }}) }} }}
pub const fn const_{k}(n: u64) -> u64 {{ if n < 2 {{ 1 }} else {{ const_{k}(n - 1) + n }} }} pub static ST{k}: [u64; {k % 5 + 1}] = [const_{k}(9); {k % 5 + 1}]; pub static LZ{k}: std::sync::LazyLock<String> = std::sync::LazyLock::new(|| gen{k}(4u8, |x| x + 1));
pub fn gen{k}<A: std::fmt::Debug + Clone, F: Fn(u32) -> u32>(a: A, f: F) -> String {{ let v: Vec<A> = vec![a.clone(); 2]; let s: u32 = (0..4).map(|i| f(i)).filter(|i| i % 2 == 0).sum(); format!("{{v:?}} {{s}} {v}") }}
pub fn opaque{k}(n: u32) -> impl Iterator<Item = u32> + Clone {{ (0..n).chain({k}..n + 9).map(move |x| x ^ n) }} pub async fn asynchrone{k}(n: u32) -> Result<S{k}, String> {{ let s = S{k} {{ a: n, ..Default::default() }}; if n > 9 {{ Err(s.defaut()) }} else {{ Ok(s) }} }}
pub fn objet{k}(n: u32) -> Box<dyn Fn(u32) -> String + Send> {{ let s = S{k} {{ a: n, b: vec!["x".into()], c: None }}; Box::new(move |x| format!("{{}} {{}} {{}}", s.defaut(), x, opaque{k}(x).count())) }}
'''
    if k and m == 'croise': t += f'pub fn aller{k}(n: u32) -> u32 {{ if n == 0 {{ 0 }} else {{ super::m{k - 1}::retour{k - 1}(n - 1) }} }}\n'
    t += f'pub fn retour{k}(n: u32) -> u32 {{ if n == 0 {{ 1 }} else {{ super::m{k}::gen{k}(n, |x| x).len() as u32 }} }}\n#[cfg(test)] mod essais {{ use super::*; #[test] fn un() {{ assert!(!objet{k}(2)(3).is_empty()); }} #[test] fn deux() {{ assert_eq!(opaque{k}(3).clone().count(), opaque{k}(3).count()); }} }}\n'
    if faute == 'type': t += f'pub fn faux{k}() -> u32 {{ "non" }}\n'
    elif faute == 'nom': t += f'pub fn faux{k}() {{ inconnu{k}(); }}\n'
    elif faute == 'emprunt': t += f'pub fn faux{k}() -> String {{ let s = String::new(); let t = s; drop(t); s }}\n'
    elif faute == 'cycle': t += f'pub const CY{k}: u32 = CZ{k} + 1; pub const CZ{k}: u32 = CY{k}; pub fn rec{k}() -> impl std::fmt::Debug {{ if true {{ return rec{k}(); }} rec{k}() }}\n'
    elif faute == 'eval': t += f'pub const EV{k}: u32 = [1u32, 2][{k} + 2]; pub static EW{k}: u32 = EV{k};\n'
    return t

def projet(H, racine, mode, n, m, caisses, faute):
    f = {'Cargo.toml': '[workspace]\nmembers = [' + ', '.join(f'"l{i}"' for i in range(caisses)) + ', "x", "y"]\nresolver = "2"\n[profile.release]\n' + MODES[mode][1]}
    for i in range(caisses):
        f[f'l{i}/Cargo.toml'] = f'[package]\nname = "l{i}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(i))
        dep = ''.join(f'pub fn bas{i}_{k}(x: u32) -> String {{ l{i-1}::m{k}::gen{k}(x as u16, |v| v * {i}) + &l{i-1}::m{k}::objet{k}(x)(2) }}\n' for k in range(n)) if i else ''
        f[f'l{i}/src/lib.rs'] = ''.join(f'pub mod m{k};\n' for k in range(n)) + dep
        for k in range(n): f[f'l{i}/src/m{k}.rs'] = module(random.Random(H.random()), k, m, faute if i == caisses - 1 and k == n // 2 else '')
    for p in 'xy':
        f[f'{p}/Cargo.toml'] = f'[package]\nname = "{p}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(caisses))
        f[f'{p}/src/main.rs'] = 'fn main() { ' + ' '.join(f'println!("{{}} {{}}", l{caisses-1}::m{k}::objet{k}({k})(1), *l{caisses-1}::m{k}::LZ{k});' for k in range(n)) + ' }'
    ecrit(racine, f); return f

def modifie(H, racine, f):
    for _ in range(H.choice([1, 1, 2, 4])):
        nom = H.choice([x for x in f if x.endswith('.rs')]); c = f[nom]; q = H.randrange(4)
        if q == 0: c = '// une ligne de plus\n' + c
        elif q == 1: c = re.sub(r'n > \d+', lambda _: f'n > {H.randrange(2, 99)}', c, count=1)
        elif q == 2: c += f'pub fn nouvelle{H.randrange(10**6)}(x: u32) -> String {{ format!("{{x}}") }}\n'
        else: c = c.replace('#[derive(Debug, Clone, PartialEq, Eq, Hash, Default, PartialOrd, Ord)]', '#[derive(Debug, Clone, PartialEq, Eq, Hash, Default, PartialOrd, Ord)] #[allow(dead_code)]', 1)
        f[nom] = c; ecrit(racine, {nom: c})

