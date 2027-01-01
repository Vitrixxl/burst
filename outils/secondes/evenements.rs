//! evenements <min µs> <fichier.mm_profdata…> : les intervalles d'un -Zself-profile, un par ligne : pid, fil, début et fin en µs depuis 1970, sorte, nom, premier argument
use std::io::Write;
use std::time::{Duration, UNIX_EPOCH};

fn main() {
    let mut args = std::env::args().skip(1);
    let min = Duration::from_micros(args.next().unwrap().parse().unwrap());
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for f in args {
        let data = match analyzeme::ProfilingData::new(std::path::Path::new(&f)) {
            Ok(data) => data,
            Err(e) => { eprintln!("{f} : {e}"); std::process::exit(1) }
        };
        let pid = data.metadata().process_id;
        for light in data.iter() {
            let Some(d) = light.duration() else { continue };
            if d < min { continue }
            let e = data.to_full_event(&light);
            let us = |t: std::time::SystemTime| t.duration_since(UNIX_EPOCH).unwrap().as_micros();
            let arg = e.additional_data.first().map(|s| s.replace(['\t', '\n'], " ")).unwrap_or_default();
            writeln!(out, "{pid}\t{}\t{}\t{}\t{}\t{}\t{}", e.thread_id, us(light.start().unwrap()), us(light.end().unwrap()), e.event_kind, e.label, arg).unwrap();
        }
    }
}
