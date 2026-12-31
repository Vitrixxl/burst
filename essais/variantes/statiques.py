#!/usr/bin/env python3
"""statiques.py <chaîne> [graines] : la collecte ne dépend plus de la valeur d'une statique, seulement de ce qu'elle désigne. Un programme et ses essais dont les statiques changent d'octets, de
références, ou de ligne, dans un ordre tiré au hasard : après chaque pas, mêmes sorties et mêmes symboles qu'à froid. Compte aussi les fois où la collecte a été reprise."""
import os, random, re, shutil, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = f"{R}/tc/{sys.argv[1]}/bin/rustc"; G = int(sys.argv[2]) if len(sys.argv) > 2 else 3
CHOIX = {  # chaque statique : ses valeurs possibles. Les fonctions f0…f5 ne servent qu'à travers elles.
 "OCTETS": ["static OCTETS: [u32; 3] = [1, 2, 3];", "static OCTETS: [u32; 3] = [1, 2, 4];", "static OCTETS: [u32; 3] = [9, 9, 9];"],
 "FN": [f"static FN: fn() -> u32 = f{i};" for i in range(3)],
 "PROFOND": ["static PROFOND: &[&[(u32, fn() -> u32)]] = &[&[(1, f3)], &[]];", "static PROFOND: &[&[(u32, fn() -> u32)]] = &[&[(2, f3)], &[]];", "static PROFOND: &[&[(u32, fn() -> u32)]] = &[&[(1, f3)], &[(7, f4)]];"],
 "TRAIT": ["static TRAIT: &(dyn T + Sync) = &A(1);", "static TRAIT: &(dyn T + Sync) = &A(2);", "static TRAIT: &(dyn T + Sync) = &B;"],
 "AUTRE": ["static AUTRE: &[u32; 3] = &OCTETS;", "static AUTRE: &[u32; 3] = &SECRET;", "static AUTRE: &[u32; 3] = &[5, 5, 5];"],
 "MUTABLE": ["static mut MUTABLE: &mut [fn() -> u32] = &mut [f0];", "static mut MUTABLE: &mut [fn() -> u32] = &mut [f0, f5];", "static mut MUTABLE: &mut [fn() -> u32] = &mut [f5];"],
 "FERMETURE": ["static FERMETURE: fn(u32) -> u32 = |x| x + 1;", "static FERMETURE: fn(u32) -> u32 = |x| x + 2;", "static FERMETURE: fn(u32) -> u32 = generique::<u8>;"],
 "PARESSEUSE": ["static PARESSEUSE: std::sync::LazyLock<u32> = std::sync::LazyLock::new(|| f1() + 1);", "static PARESSEUSE: std::sync::LazyLock<u32> = std::sync::LazyLock::new(f2);"],
 "FILETEE": ["thread_local!(static FILETEE: std::cell::Cell<fn() -> u32> = const { std::cell::Cell::new(f1) });", "thread_local!(static FILETEE: std::cell::Cell<fn() -> u32> = const { std::cell::Cell::new(f4) });"],
}
def source(e, lignes, essais):
    return "\n" * lignes + "#![allow(dead_code, static_mut_refs)]\n" + "\n".join(f"fn f{i}() -> u32 {{ {i} * 11 }}" for i in range(6)) + "\nstatic SECRET: [u32; 3] = [7, 7, 7];\ntrait T { fn t(&self) -> u32; }\nstruct A(u32); impl T for A { fn t(&self) -> u32 { self.0 } }\nstruct B; impl T for B { fn t(&self) -> u32 { 77 } }\nfn generique<X>(x: u32) -> u32 { x * 3 + size_of::<X>() as u32 }\n" \
        + "\n".join(CHOIX[k][e[k]] for k in CHOIX) + "\nfn tout() -> String { let m: Vec<u32> = unsafe { MUTABLE.iter().map(|f| f()).collect() }; format!(\"{:?} {} {:?} {} {:?} {m:?} {} {} {} l{}\", OCTETS, FN(), PROFOND.iter().map(|p| p.iter().map(|(a, f)| a + f()).collect::<Vec<_>>()).collect::<Vec<_>>(), TRAIT.t(), AUTRE, FERMETURE(4), *PARESSEUSE, FILETEE.with(|f| f.get()()), line!()) }\nfn main() { println!(\"{}\", tout()); }\n" \
        + "".join(f"#[test] fn essai_{i}() {{ println!(\"{{}} {i}\", tout()); }}\n" for i in range(essais))
def sh(*a, **k): return subprocess.run(a, capture_output=True, text=True, env={**os.environ, "RUSTC_BOOTSTRAP": "1"}, **k)
def symboles(p): return sorted({re.sub(r"\.llvm\.\d+", "", l.split(maxsplit=1)[1]) for l in sh("nm", "--defined-only", "--format=just-symbols", p).stdout.splitlines() for l in ["x " + l] if "statiques" in l and "anon" not in l})
mal = pas = repris = refaits = 0
for g in range(G):
    al = random.Random(g); d = tempfile.mkdtemp(prefix="statiques-", dir=R + "/target"); e = dict.fromkeys(CHOIX, 0); lignes, essais = 0, 3
    try:
        for n in range(14):
            if n:
                for _ in range(al.choice((1, 1, 2, 3))):
                    q = al.random()
                    if q < .3: lignes = al.randrange(5)
                    elif q < .4: essais = al.randrange(1, 6)
                    else: k = al.choice(list(CHOIX)); e[k] = al.randrange(len(CHOIX[k]))
            open(d + "/statiques.rs", "w").write(source(e, lignes, essais))
            for mode in (["--test"], []):
                m = "t" if mode else "p"; base = [T, *mode, "--edition=2024", "-Clinker-features=-lld", "-Cembed-bitcode=no", "-Cmetadata=x", d + "/statiques.rs"]
                a = sh(*base, f"-Cincremental={d}/inc-{m}", "-Zself-profile=" + d + "/prof", "-o", f"{d}/a-{m}"); b = sh(*base, f"-Cincremental={d}/froid-{m}", "-o", f"{d}/b-{m}"); shutil.rmtree(f"{d}/froid-{m}", ignore_errors=True); pas += 1
                if a.returncode or b.returncode: print(f"graine {g} pas {n} : {a.stderr[-1500:]}{b.stderr[-1500:]}"); mal += 1; continue
                x, y = [re.sub(r"finished in.*", "", sh(f"{d}/{c}-{m}", *(["--nocapture", "--test-threads=1"] if mode else [])).stdout) for c in "ab"]; sx, sy = symboles(f"{d}/a-{m}"), symboles(f"{d}/b-{m}")
                if x != y or sx != sy: mal += 1; print(f"graine {g} pas {n} {m} : ÉCART\n{x}\n--- à froid\n{y}\nen trop {[s for s in sx if s not in sy][:5]} en moins {[s for s in sy if s not in sx][:5]}")
                if n:
                    f = [x for x in os.listdir(d + "/prof") if x.endswith(".mm_profdata")]; t = sh(os.path.expanduser("~/.cache/rustc-rapide/summarize"), "summarize", d + "/prof/" + f[0]).stdout if f else ""
                    c = re.search(r"^\| collect_and_partition_mono_items \S*\s*\|[^|]*\|[^|]*\|[^|]*\| (\d+)", t, re.M); repris += bool(c) and c[1] == "0"; refaits += bool(c) and c[1] != "0"
                shutil.rmtree(d + "/prof", ignore_errors=True)
    finally: shutil.rmtree(d, ignore_errors=True)
print(f"{pas} builds comparés, {mal} écarts ; collecte reprise {repris} fois, refaite {refaits} fois"); sys.exit(bool(mal))
