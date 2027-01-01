#!/bin/bash
# incbin.sh <chaînes…> : un fichier lu par l'assembleur (.incbin) change seul, en --release. Dans la crate, dans une fonction #[inline] d'un autre module, et dans une dépendance, avec les quatre réglages de LTO.
R=${RAPIDE:-$HOME/.cache/rustc-rapide}; mal=0
un() { c=$1; d=$(mktemp -d -p $R); cd $d; mkdir -p src dep/src; printf '[package]\nname = "e"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\ndep = { path = "dep" }\n[profile.release]\nlto = %s\ncodegen-units = 8\n[workspace]\n' "$2" > Cargo.toml
  printf '[package]\nname = "dep"\nversion = "0.1.0"\nedition = "2024"\n' > dep/Cargo.toml; G='fn main() { println!("cargo:rerun-if-changed=PROG"); let s = std::fs::read_to_string("PROG").unwrap(); std::fs::write("data.bin", s.trim()).unwrap(); }'; echo "${G//PROG/prog}" > build.rs; echo "${G//PROG/../prog}" > dep/build.rs
  cat > src/a.rs <<'F'
std::arch::global_asm!(".pushsection .rodata", ".globl octets", "octets: .incbin \"data.bin\"", ".byte 0", ".popsection");
unsafe extern "C" { static octets: u8; }
pub fn lit() -> u8 { unsafe { std::ptr::read_volatile(&raw const octets) } }
F
  cat > src/m.rs <<'F'
std::arch::global_asm!(r#"
.macro lit mot
octets2: .\mot\()bin "data.bin"
.endm
.pushsection .rodata
.globl octets2
lit inc
.byte 0
.popsection
"#);
unsafe extern "C" { static octets2: u8; }
pub fn lit2() -> u8 { unsafe { std::ptr::read_volatile(&raw const octets2) } }
F
  L='#[inline] pub fn en_ligne() -> u8 { let p: *const u8; unsafe { std::arch::asm!("lea {0}, [rip + 77f]", ".pushsection .rodata", "77: .INCBIN \"CHEMIN\"", ".byte 0", ".popsection", out(reg) p); std::ptr::read_volatile(p) } }'
  echo "${L/CHEMIN/data.bin}" > src/b.rs; echo "${L/CHEMIN/$d/dep/data.bin}" > dep/src/lib.rs; echo 'pub fn deux() -> u8 { crate::b::en_ligne() }' > src/c.rs
  echo 'mod a; mod m; mod b; mod c; fn main() { println!("{}{}{}{}{}", a::lit() as char, m::lit2() as char, b::en_ligne() as char, c::deux() as char, dep::en_ligne() as char) }' > src/main.rs
  T=$R/tc/$c; r=; for n in 1 2 3 2; do echo $n > prog; r="$r $(env RUSTC=$T/bin/rustc RUSTC_WRAPPER= CARGO_BUILD_RUSTC_WRAPPER= CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_TARGET_DIR=$d/target $T/bin/cargo run -q --release --offline 2>&1 | tail -1)"; done
  cd $R; rm -rf "${d:?}"; if [ "$r" = " 11111 22222 33333 22222" ]; then echo "ok    $c lto=$2"; else echo "FAUX  $c lto=$2 :$r"; return 1; fi; }
for c in "$@"; do for l in false '"thin"' '"fat"' '"off"'; do un $c "$l" & done; done; for p in $(jobs -p); do wait $p || mal=1; done; exit $mal
