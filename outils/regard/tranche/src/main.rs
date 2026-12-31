//! tranche <liste> [--compte] : vide les corps des fonctions que le programme ne peut pas appeler, d'après les noms.
//! liste : une ligne par paquet, « r<TAB>dossier » (registre, à trancher) ou « l<TAB>dossier » (espace de travail, racine de tout).
//! Un corps vit si son nom est cité par du code qui vit, et si son type l'est aussi. Tout ce qui n'est pas compris vit.
use proc_macro2::{Delimiter, TokenStream, TokenTree};
use quote::ToTokens;
use std::{collections::{HashMap, HashSet}, env, fs, ops::Range, path::{Path, PathBuf}};
use syn::{spanned::Spanned, Attribute, Item};

const STD: &str = "Add AddAssign Sub SubAssign Mul MulAssign Div DivAssign Rem RemAssign Neg Not BitAnd BitAndAssign BitOr BitOrAssign BitXor BitXorAssign Shl ShlAssign Shr ShrAssign Index IndexMut Deref DerefMut Drop Fn FnMut FnOnce RangeBounds Try FromResidual Clone Copy PartialEq Eq PartialOrd Ord Hash Hasher BuildHasher Default From Into TryFrom TryInto AsRef AsMut Borrow BorrowMut ToOwned ToString FromStr Iterator IntoIterator DoubleEndedIterator ExactSizeIterator FusedIterator Extend FromIterator Sum Product Debug Display LowerHex UpperHex Octal Binary Pointer LowerExp UpperExp Write Read Seek BufRead Error Future IntoFuture Wake GlobalAlloc Any Pattern Step Termination ToSocketAddrs UnwindSafe RefUnwindSafe Allocator SliceIndex CoerceUnsized ToTokens";

#[derive(Default)]
struct Noms { m: HashMap<String, u32>, v: Vec<String> }
impl Noms {
    fn id(&mut self, s: &str) -> u32 {
        let s = s.strip_prefix("r#").unwrap_or(s);
        if let Some(&i) = self.m.get(s) { return i }
        let i = self.v.len() as u32; self.m.insert(s.into(), i); self.v.push(s.into()); i
    }
}
struct Noeud { tous: Vec<u32>, cite: Vec<u32>, corps: Option<(usize, Range<usize>)>, nom: String, lignes: (usize, usize), constante: bool }
#[derive(Default)]
struct Tout { n: Noms, noeuds: Vec<Noeud>, racines: HashSet<u32>, traits: HashSet<u32>, fichiers: Vec<PathBuf>, hors: Vec<PathBuf>, octets: usize, corps: usize, gardes: HashMap<&'static str, usize> }

fn mots(n: &mut Noms, t: TokenStream, attr: bool, v: &mut Vec<u32>) {
    for x in t { match x {
        TokenTree::Ident(i) => v.push(n.id(&i.to_string())),
        TokenTree::Group(g) => mots(n, g.stream(), attr, v),
        // Un nom peut être écrit dans une chaîne : `#[serde(with = "module")]`
        TokenTree::Literal(l) if attr => { let s = l.to_string(); if s.contains('"') { for w in s.split(|c: char| !c.is_alphanumeric() && c != '_') { if !w.is_empty() { v.push(n.id(w)) } } } }
        _ => {}
    } }
}
fn contient(t: TokenStream, noms: &[&str]) -> bool {
    t.into_iter().any(|x| match x { TokenTree::Ident(i) => noms.iter().any(|n| i == n), TokenTree::Group(g) => contient(g.stream(), noms), _ => false })
}
/// Some(false) si la condition est sûrement fausse ici ; None si on ne sait pas
fn cfg(m: &[TokenTree]) -> Option<bool> {
    match m {
        [TokenTree::Ident(i)] => match i.to_string().as_str() { "test" | "windows" | "miri" | "loom" | "kani" | "doc" | "docsrs" | "doctest" => Some(false), "unix" => Some(true), _ => None },
        [TokenTree::Ident(i), TokenTree::Group(g)] => {
            let l: Vec<TokenTree> = g.stream().into_iter().collect();
            let mut r = l.split(|t| matches!(t, TokenTree::Punct(p) if p.as_char() == ',')).filter(|x| !x.is_empty()).map(cfg);
            match i.to_string().as_str() {
                "not" => r.next()?.map(|b| !b),
                "all" => { let v: Vec<_> = r.collect(); if v.contains(&Some(false)) { Some(false) } else if v.contains(&None) { None } else { Some(true) } }
                "any" => { let v: Vec<_> = r.collect(); if v.contains(&Some(true)) { Some(true) } else if v.contains(&None) { None } else { Some(false) } }
                _ => None,
            }
        }
        [TokenTree::Ident(i), TokenTree::Punct(_), TokenTree::Literal(l)] => {
            let v = l.to_string(); let v = v.trim_matches('"');
            match i.to_string().as_str() { "target_os" => Some(v == "linux"), "target_arch" => Some(v == "x86_64"), "target_family" => Some(v == "unix"), "target_env" => Some(v == "gnu"), "target_vendor" => Some(v == "unknown"), "target_pointer_width" => Some(v == "64"), "target_endian" => Some(v == "little"), _ => None }
        }
        _ => None,
    }
}
fn mort(a: &[Attribute]) -> bool {
    a.iter().any(|a| a.path().is_ident("cfg") && match &a.meta { syn::Meta::List(l) => cfg(&l.tokens.clone().into_iter().collect::<Vec<_>>()) == Some(false), _ => false })
}
fn exporte(a: &[Attribute]) -> bool {
    a.iter().any(|a| contient(a.meta.to_token_stream(), &["no_mangle", "export_name", "proc_macro", "proc_macro_derive", "proc_macro_attribute", "panic_handler", "global_allocator", "naked", "link_section", "used", "alloc_error_handler", "ctor", "wasm_bindgen"]))
}
impl Tout {
    fn mots(&mut self, t: TokenStream) -> Vec<u32> { let mut v = vec![]; mots(&mut self.n, t, false, &mut v); v }
    fn mots_attr(&mut self, a: &[Attribute], v: &mut Vec<u32>) { for a in a { if !a.path().is_ident("doc") { mots(&mut self.n, a.meta.to_token_stream(), true, v) } } }
    fn noeud(&mut self, nom: &str, tous: Vec<u32>, mut cite: Vec<u32>, corps: Option<(usize, Range<usize>)>) { cite.sort(); cite.dedup(); self.noeuds.push(Noeud { tous, cite, corps, nom: nom.into(), lignes: (0, 0), constante: false }) }
    fn garde(&mut self, r: &'static str) { *self.gardes.entry(r).or_default() += 1 }
    /// Une fonction : sa signature et son corps vivent ensemble. `tous` : ce qui doit être cité pour qu'elle vive
    fn fonction(&mut self, f: usize, tranche: bool, attrs: &[Attribute], sig: &syn::Signature, b: Option<&syn::Block>, mut tous: Vec<u32>, meme: &[u32]) {
        let mut c = meme.to_vec(); let nom = sig.ident.to_string();
        c.extend(self.mots(sig.to_token_stream())); self.mots_attr(attrs, &mut c);
        let mut r = None;
        if let Some(b) = b {
            let t = b.to_token_stream(); c.extend(self.mots(t.clone())); let o = b.brace_token.span.join().byte_range(); self.octets += o.len(); self.corps += 1;
            let garde = if !tranche { Some("local") } else if exporte(attrs) { Some("exportée") } else if contient(sig.output.to_token_stream(), &["impl"]) { Some("-> impl") }
                else if contient(t.clone(), &["impl", "macro_rules", "extern"]) || attrs.iter().any(|a| !connu(a)) { Some("contient impl, ou attribut inconnu") } else if b.stmts.is_empty() { Some("vide") } else { None };
            match garde { Some(g) => self.garde(g), None => r = Some((f, o)) }
        }
        if exporte(attrs) { tous.clear() }
        self.noeud(&nom, tous, c, r); let n = self.noeuds.last_mut().unwrap(); n.constante = sig.constness.is_some() || attrs.iter().any(|a| a.path().is_ident("inline") && contient(a.meta.to_token_stream(), &["always"]));
        if let Some(b) = b { n.lignes = (sig.span().start().line, b.brace_token.span.join().end().line) }
    }
    fn items(&mut self, f: usize, tr: bool, dir: &Path, l: &[Item]) {
        for i in l { match i {
            Item::Fn(x) => { if mort(&x.attrs) { continue } let n = self.n.id(&x.sig.ident.to_string()); let t = if x.sig.ident == "main" { vec![] } else { vec![n] }; self.fonction(f, tr, &x.attrs, &x.sig, Some(&x.block), t, &[]) }
            Item::Impl(x) => {
                if mort(&x.attrs) { continue }
                let gen: Vec<String> = x.generics.type_params().map(|p| p.ident.to_string()).collect();
                let ty = match nu(&x.self_ty) { syn::Type::Path(p) => p.path.segments.last().map(|s| s.ident.to_string()).filter(|s| !gen.contains(s)), _ => None };
                let tid: Vec<u32> = ty.iter().map(|t| self.n.id(t)).collect();
                let mut tete = self.mots(x.self_ty.to_token_stream()); tete.extend(self.mots(x.generics.to_token_stream())); tete.extend(self.mots(x.generics.where_clause.to_token_stream()));
                if let Some((_, p, _)) = &x.trait_ { tete.extend(self.mots(p.to_token_stream())) }
                self.mots_attr(&x.attrs, &mut tete);
                // Un trait qui n'est pas des nôtres peut être appelé par du code qu'on ne voit pas : la suite le marque
                let tr_id = x.trait_.as_ref().and_then(|(_, p, _)| p.segments.last().map(|s| s.ident.to_string())).map(|s| self.n.id(&s));
                self.noeud("impl", tid.clone(), tete, None);
                for y in &x.items { match y {
                    syn::ImplItem::Fn(m) => { if mort(&m.attrs) { continue } let n = self.n.id(&m.sig.ident.to_string()); let mut t = tid.clone(); t.push(n);
                        if let Some(tr_id) = tr_id { t.push(tr_id | 1 << 31) } // marque : le trait
                        self.fonction(f, tr, &m.attrs, &m.sig, Some(&m.block), t, &[]) }
                    y => { let c = self.mots(y.to_token_stream()); self.noeud("impl item", tid.clone(), c, None) }
                } }
            }
            Item::Trait(x) => {
                if mort(&x.attrs) { continue }
                let n = self.n.id(&x.ident.to_string()); self.traits.insert(n); let mut c = self.mots(x.generics.to_token_stream()); c.extend(self.mots(x.supertraits.to_token_stream())); self.mots_attr(&x.attrs, &mut c);
                self.noeud("trait", vec![n], c, None);
                for y in &x.items { match y {
                    syn::TraitItem::Fn(m) => { if mort(&m.attrs) { continue } let k = self.n.id(&m.sig.ident.to_string()); self.fonction(f, tr, &m.attrs, &m.sig, m.default.as_ref(), vec![k], &[]) }
                    y => { let c = self.mots(y.to_token_stream()); self.noeud("trait item", vec![n], c, None) }
                } }
            }
            Item::Mod(x) => { let m = mort(&x.attrs); match &x.content { Some((_, l)) => if !m { self.items(f, tr, &dir.join(x.ident.to_string()), l) }, None => if m { let p = dir.join(x.ident.to_string()); self.hors.push(p.with_extension("rs")); self.hors.push(p) } } }
            Item::Use(x) => alias(self, &x.tree),
            Item::Struct(syn::ItemStruct { ident, attrs, .. }) | Item::Enum(syn::ItemEnum { ident, attrs, .. }) | Item::Union(syn::ItemUnion { ident, attrs, .. }) | Item::Type(syn::ItemType { ident, attrs, .. }) | Item::Const(syn::ItemConst { ident, attrs, .. }) | Item::Static(syn::ItemStatic { ident, attrs, .. }) => {
                if mort(attrs) { continue } let n = self.n.id(&ident.to_string()); let mut c = self.mots(i.to_token_stream()); self.mots_attr(attrs, &mut c);
                let t = if ident == "_" || exporte(attrs) { vec![] } else { vec![n] };
                // Une variante d'enum ou une constante se cite par son nom : elle fait vivre son type
                if let Item::Enum(e) = i { for v in &e.variants { let k = self.n.id(&v.ident.to_string()); self.noeud("variante", vec![k], vec![n], None) } }
                self.noeud("type", t, c, None)
            }
            Item::Macro(x) => { if mort(&x.attrs) { continue } let mut c = vec![]; mots(&mut self.n, x.mac.to_token_stream(), true, &mut c); let t = match &x.ident { Some(i) => vec![self.n.id(&i.to_string())], None => vec![] }; self.noeud("macro", t, c, None) }
            Item::ExternCrate(x) => if let Some((_, a)) = &x.rename { let (a, b) = (self.n.id(&a.to_string()), self.n.id(&x.ident.to_string())); self.noeud("alias", vec![a], vec![b], None) },
            i => { let c = self.mots(i.to_token_stream()); self.noeud("autre", vec![], c, None) }
        } }
    }
}
fn nu(t: &syn::Type) -> &syn::Type { match t { syn::Type::Reference(r) => nu(&r.elem), syn::Type::Paren(r) => nu(&r.elem), syn::Type::Group(r) => nu(&r.elem), t => t } }
fn connu(a: &Attribute) -> bool {
    let s = a.path().segments.last().map(|s| s.ident.to_string()).unwrap_or_default();
    ["doc", "inline", "cfg", "cfg_attr", "must_use", "allow", "warn", "deny", "expect", "deprecated", "cold", "track_caller", "target_feature", "test", "automatically_derived", "rustfmt", "skip", "stable", "unstable", "rustversion", "since", "tracing", "instrument", "diagnostic", "no_panic", "optimize", "coverage"].contains(&s.as_str())
}
fn alias(t: &mut Tout, u: &syn::UseTree) {
    match u { syn::UseTree::Path(p) => alias(t, &p.tree), syn::UseTree::Group(g) => g.items.iter().for_each(|x| alias(t, x)),
        syn::UseTree::Rename(r) => { let (a, b) = (t.n.id(&r.rename.to_string()), t.n.id(&r.ident.to_string())); t.noeud("alias", vec![a], vec![b], None) } _ => {} }
}
fn liste(d: &Path, v: &mut Vec<PathBuf>) {
    let Ok(r) = fs::read_dir(d) else { return }; let mut r: Vec<_> = r.flatten().map(|e| e.path()).collect(); r.sort();
    for p in r { if p.is_dir() { let n = p.file_name().unwrap().to_string_lossy().to_string(); if !["target", ".git", "tests", "benches", "examples"].contains(&n.as_str()) { liste(&p, v) } } else if p.extension().is_some_and(|e| e == "rs") { v.push(p) } }
}
fn main() {
    let a: Vec<String> = env::args().collect(); let ecrit = !a.iter().any(|x| x == "--compte"); let mut t = Tout::default();
    for l in fs::read_to_string(&a[1]).unwrap().lines() {
        let (k, d) = l.split_once('\t').unwrap(); let mut v = vec![]; liste(Path::new(d), &mut v); t.hors.clear();
        // Les modules coupés par un cfg se voient en lisant leur parent : du plus haut au plus bas
        v.sort_by_key(|p| (p.components().count(), p.file_name().map(|n| n != "lib.rs" && n != "main.rs"), p.clone()));
        for p in v {
            if t.hors.iter().any(|h| p.starts_with(h)) { continue }
            let Ok(s) = fs::read_to_string(&p) else { continue }; let f = t.fichiers.len(); t.fichiers.push(p.clone());
            let n = p.file_stem().unwrap().to_string_lossy().to_string(); let dir = p.parent().unwrap(); let dir = if ["lib", "main", "mod", "build"].contains(&n.as_str()) { dir.to_path_buf() } else { dir.join(&n) };
            if k == "l" || n == "build" { match s.parse::<TokenStream>() { Ok(x) => { let mut c = vec![]; mots(&mut t.n, x, true, &mut c); t.racines.extend(c) } Err(e) => eprintln!("illisible : {} {e}", p.display()) } continue }
            match syn::parse_file(&s) {
                Ok(x) => if mort(&x.attrs) { t.hors.push(dir) } else { t.items(f, true, &dir, &x.items) },
                Err(_) => if let Ok(x) = s.parse::<TokenStream>() { let mut c = vec![]; mots(&mut t.n, x, true, &mut c); t.racines.extend(c) }
            }
        }
    }
    let std: HashSet<u32> = STD.split(' ').map(|s| t.n.id(s)).collect();
    let mut attend: HashMap<u32, Vec<usize>> = HashMap::new(); let mut reste = vec![0usize; t.noeuds.len()]; let mut file: Vec<u32> = t.racines.iter().copied().collect(); let mut vifs: HashSet<u32> = t.racines.clone(); let mut vit = vec![false; t.noeuds.len()]; let mut prets = vec![];
    for (i, n) in t.noeuds.iter_mut().enumerate() {
        if let Some(p) = n.tous.iter().position(|x| x >> 31 == 1) { let x = n.tous.remove(p) & !(1 << 31); if std.contains(&x) || !t.traits.contains(&x) { n.tous.pop(); } }
        n.tous.sort(); n.tous.dedup(); reste[i] = n.tous.len(); if n.tous.is_empty() { prets.push(i) } for &x in &n.tous { attend.entry(x).or_default().push(i) }
    }
    loop {
        while let Some(i) = prets.pop() { if std::mem::replace(&mut vit[i], true) { continue } for &x in &t.noeuds[i].cite { if vifs.insert(x) { file.push(x) } } }
        let Some(x) = file.pop() else { break };
        for &i in attend.get(&x).map(|v| &v[..]).unwrap_or(&[]) { reste[i] -= 1; if reste[i] == 0 { prets.push(i) } }
    }
    // --vus : le vrai plafond, d'après les lignes dont il reste du code dans les programmes ; les fonctions `const` restent
    if let Some(p) = a.iter().position(|x| x == "--vus") {
        let mut vus: HashMap<String, Vec<usize>> = HashMap::new(); let cle = |s: &str| { let k = s.find("/sources/").unwrap() + 9; let s = &s[k..]; s[s.find('/').unwrap()..].to_string() };
        for l in fs::read_to_string(&a[p + 1]).unwrap().lines() { let (f, l) = l.rsplit_once(':').unwrap(); vus.entry(cle(f)).or_default().push(l.parse().unwrap()) }
        for v in vus.values_mut() { v.sort() }
        let mut accord = [0; 4];
        for (i, n) in t.noeuds.iter().enumerate() { let Some((f, _)) = &n.corps else { continue }; let vu = vus.get(&cle(t.fichiers[*f].to_str().unwrap())).is_some_and(|v| { let k = v.partition_point(|&x| x < n.lignes.0); v.get(k).is_some_and(|&x| x <= n.lignes.1) });
            accord[vit[i] as usize * 2 + vu as usize] += 1; if vu && !vit[i] { eprintln!("raté par les noms : {} {}:{}", n.nom, t.fichiers[*f].display(), n.lignes.0) } vit[i] = vu || n.constante; }
        println!("noms contre réalité : mort et inutile {}, mort mais utile {}, vif mais inutile {}, vif et utile {}", accord[0], accord[1], accord[2], accord[3]);
    }
    let mut c: HashMap<usize, Vec<(Range<usize>, &str)>> = HashMap::new(); let (mut nb, mut oct) = (0, 0);
    for (i, n) in t.noeuds.iter().enumerate() { if let (false, Some((f, r))) = (vit[i], &n.corps) { nb += 1; oct += r.len(); c.entry(*f).or_default().push((r.clone(), &n.nom)) } }
    println!("{} fichiers, {} corps ({} Ko), vidés {nb} ({} %) soit {} Ko ({} %) ; gardés d'office {:?} ; noms vifs {} sur {}", t.fichiers.len(), t.corps, t.octets / 1024, 100 * nb / t.corps, oct / 1024, 100 * oct / t.octets, t.gardes, vifs.len(), t.n.v.len());
    let mut journal = String::new();
    for (f, mut r) in c {
        r.sort_by_key(|x| x.0.start); let p = &t.fichiers[f]; let s = fs::read_to_string(p).unwrap(); let mut o = String::with_capacity(s.len()); let mut d = 0;
        let bom = if s.starts_with('\u{feff}') { 3 } else { 0 };
        for (r, nom) in r { let r = r.start + bom..r.end + bom; assert!(s[r.clone()].starts_with('{') && s[r.clone()].ends_with('}'), "{} {r:?}", p.display()); if r.start < d { continue }
            o.push_str(&s[d..r.start]); o.push_str("{ loop {}"); o.extend(s[r.clone()].bytes().filter(|&b| b == b'\n').map(|_| '\n')); o.push('}'); d = r.end; journal.push_str(&format!("{}:{}\t{nom}\n", p.display(), s[..r.start].lines().count())) }
        o.push_str(&s[d..]); if ecrit { fs::write(p, o).unwrap() }
    }
    if ecrit { fs::write("vides.tsv", journal).unwrap() }
    let _ = Delimiter::None; let _ = proc_macro2::Span::call_site().span();
}
