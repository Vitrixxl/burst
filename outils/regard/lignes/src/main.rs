//! lignes <préfixe des sources> <binaires…> : les « fichier:ligne » du registre dont il reste du code dans ces binaires
use gimli::{EndianSlice, LittleEndian, };
use object::{Object, ObjectSection};
use std::{collections::BTreeSet, env, fs};
fn main() {
    let a: Vec<String> = env::args().collect(); let mut t: BTreeSet<(String, u64)> = BTreeSet::new(); let mut morts = 0; let mut n = 0;
    for f in &a[2..] {
        let Ok(d) = fs::read(f) else { continue }; let Ok(o) = object::File::parse(&d[..]) else { continue };
        let txt: Vec<(u64, u64)> = o.sections().filter(|s| s.kind() == object::SectionKind::Text).map(|s| (s.address(), s.address() + s.size())).collect();
        let sec = |id: gimli::SectionId| -> Result<EndianSlice<'_, LittleEndian>, gimli::Error> { Ok(EndianSlice::new(match o.section_by_name(id.name()) { Some(s) => Box::leak(s.uncompressed_data().unwrap().into_owned().into_boxed_slice()), None => &[] }, LittleEndian)) };
        let dw = gimli::Dwarf::load(sec).unwrap(); let mut it = dw.units();
        while let Ok(Some(h)) = it.next() {
            let Ok(u) = dw.unit(h) else { continue }; let Some(p) = u.line_program.clone() else { continue }; let mut noms: Vec<Option<Option<String>>> = vec![];
            let Ok((p, seq)) = p.sequences() else { continue };
            for s in seq {
                if !txt.iter().any(|&(x, y)| s.start >= x && s.start < y) { morts += 1; continue } n += 1;
                let mut r = p.resume_from(&s);
                while let Ok(Some((h, row))) = r.next_row() {
                    let i = row.file_index() as usize; if noms.len() <= i { noms.resize(i + 1, None) }
                    if noms[i].is_none() { noms[i] = Some((|| { let f = row.file(h)?; let mut q = String::new(); if let Some(d) = f.directory(h) { let d = dw.attr_string(&u, d).ok()?; q = d.to_string_lossy().into_owned() } let b = dw.attr_string(&u, f.path_name()).ok()?; let b = b.to_string_lossy().into_owned(); let mut q = if b.starts_with('/') { b } else if q.is_empty() { b } else { format!("{q}/{b}") }; if !q.starts_with('/') { if let Some(c) = u.comp_dir { q = format!("{}/{q}", c.to_string_lossy()) } } q.find(&a[1]).map(|k| q[k..].to_string()) })()) }
                    if let (Some(Some(q)), Some(l)) = (&noms[i], row.line()) { if !t.contains(&(q.clone(), l.get())) { t.insert((q.clone(), l.get())); } }
                }
            }
        }
    }
    eprintln!("{n} suites vivantes, {morts} mortes, {} lignes", t.len()); for (f, l) in t { println!("{f}:{l}") }
}
