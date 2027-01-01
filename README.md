# burst

Patches that make `rustc` and `cargo` **1.100.1** compile faster while asking for less CPU and memory, without changing what the language
accepts or what programs do. The goal is 4 times less waiting on real projects: reached for `--release` after a change, not everywhere yet.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/Vitrixxl/burst/main/install.sh | sh
```

That is all: `cargo build` is now burst, in every project. It is for your user only, needs no root, and never touches the Rust you already have.

- **With rustup**, burst is a toolchain named `burst` and becomes the default one. `cargo +stable build` and `rust-toolchain.toml` work as before.
- **Without rustup**, `cargo`, `rustc`, `rustdoc`, clippy and rustfmt are links in `~/.local/bin`.

| | |
|---|---|
| `burst` | says whether it is on |
| `burst off`, `burst on` | back to the Rust you had, and back to burst |
| `burst update` | gets the latest version |
| `burst uninstall` | removes it |

It needs Linux on x86-64, a processor with AVX2 (Intel since 2013, AMD since 2015), glibc 2.39 or later (Ubuntu 24.04, Debian 13, Fedora 40, Arch…), a C
compiler like any Rust, `zstd`, and 800 MB. The installer checks all that, checks the archive, compiles a small program in debug and in `--release`, and only then
turns burst on. To do it by hand, unpack the archive of the [latest release](https://github.com/Vitrixxl/burst/releases/latest) and run `burst/bin/burst on`.

**Good to know**
- In development builds, a debugger shows functions and lines but not variables. `RUSTC_DEV_BACKEND=llvm cargo build` gives them back, more slowly.
- If your crate includes files from assembly (`.incbin`, `.include`) and builds in `--release`, set `CARGO_MODULE_CACHE=0`: burst 10 can keep the old content
  of such a file. This is fixed in the next version.
- It compiles for x86-64 (glibc and musl) and i686. For WebAssembly, ARM or another target, use your usual Rust: `cargo +stable build --target …`, or `burst off`.
- Dependencies compiled once are kept for all your projects in `~/.cargo/magasin`, 20 GB at most.

## What it gives

burst 10 against the unmodified rustc 1.100.1 of a Linux distribution, same machine, 20 threads, no shared cache. Instructions are for all processes together.
`test --no-run` from scratch and the native program were measured with burst 10; the other rows with burst 9, which burst 10 matches within 3 %.

| | From scratch | Instructions | After a change | Instructions |
|---|---|---|---|---|
| Crate of 106,000 lines, `build` | 64.9 → 18.1 s | ÷ 2.1 | 7.24 → 2.24 s | ÷ 2.5 |
| `check` | 36.1 → 14.5 s | ÷ 1.6 | 4.71 → 1.70 s | ÷ 1.9 |
| `test --no-run` | 76.2 → 34.0 s | ÷ 2.2 | 8.95 → 2.90 s | ÷ 2.7 |
| `build --release` | 129.9 → 78.5 s | ÷ 1.3 | 89.8 → 20.6 s | ÷ 6.8 |
| Project of 300 crates, `build` | 25.3 → 9.0 s | ÷ 2.4 | 1.40 → 0.36 s | ÷ 10 |
| `check` | 14.3 → 6.2 s | ÷ 1.6 | 0.60 → 0.25 s | ÷ 3.5 |
| `build --release` | 45.2 → 31.4 s | ÷ 1.4 | 12.0 → 2.36 s | ÷ 13 |
| A native program, `--release` with thin LTO | 185 → 44 s | ÷ 2.4 | 146 → 15.6 s | ÷ 9.8 |

Memory at its peak goes down in every case measured (by 5 % to 84 %), except for `check` of the large crate from scratch (+2 %).

See [docs/ETAT.md](docs/ETAT.md) (in French) for what is measured, what is not, and what comes next.

## What the patches do

`patches/uni.patch` is everything, as one patch on top of the official 1.100.1 sources. The other series are steps on the way.

- **A one-pass x86-64 code generator** for development builds: it writes machine code straight from rustc's own representation, for more than 99 % of functions.
  Cranelift does the others, and a crate that needs something neither has goes to LLVM inside the same process. `--release` always uses LLVM.
- **Speculative front end**: helper threads run ahead of the main one, which still does everything in the order of a single thread. The output is the
  same, byte for byte, whatever the number of threads.
- **Incremental**: caches and dependency graph are extended instead of written again, and positions are relative, so that adding a line does not
  invalidate what comes after it.
- **Cutoff**: when the interface of a crate has not changed, the crates that depend on it are not compiled again; executables are only linked again.
- **Shared store and worktree seeding** in Cargo: dependencies compiled once for all projects, and the first build of a new worktree starts from what
  its neighbour has compiled (the second is off for now).
- The compiler itself can be built with PGO, ThinLTO and BOLT.

## Try it

```sh
outils/sources.sh        # downloads the official 1.100.1 sources, checks them, makes one git branch per series, and `uni` with everything
```

`docs/ETAT.md` says how to build and check them. Building takes about 10 minutes on 12 threads, and up to 700 MB of memory per job.

## Checks

Besides the official test suites (results in `docs/ETAT.md`):

- `outils/juste.sh`: programs whose behaviour a faster backend could silently break (panics, destructors, vector instructions, wide integers).
- `outils/faux.sh`: 20 broken programs compiled 8 ways; messages must be identical to those of the unmodified compiler, and it must not crash.
- `essais/fils`: 18,000 programs compiled with one and with four threads must give the same messages, in the same order, and the same bytes.
- `essais/coupure`, `essais/positions`: an incremental build must give what a clean one gives, down to the debug information.

## License

The patches follow the licenses of the projects they modify, Rust and Cargo: MIT or Apache-2.0, at your option. This project is not affiliated
with the Rust project.
