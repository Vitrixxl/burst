# rustc-rapide

Patches that make `rustc` and `cargo` **1.100.1** compile faster while asking for less CPU and memory, without changing what the language
accepts or what programs do. The goal is 4 times less waiting on real projects.

> **Status: work in progress, nothing to install yet.** The first healthy build passes its correctness checks but is far from the goal, and no
> clean timing exists yet. See [docs/ETAT.md](docs/ETAT.md) (in French) for what is measured, what is not, and what comes next.

## What the patches do

| Series | What it changes | State |
|---|---|---|
| `patches/rapide` | Development builds generate code with Cranelift, and go back to LLVM inside the same process when a crate needs something Cranelift lacks; panics unwind as usual. Large crates use 8 front-end threads. `cargo check` is pipelined, and Cargo starts the largest crates first | builds, passes the checks |
| `patches/incremental` | After an edit in a large crate: reuse the collection and partitioning of code, the output of derives known to be pure, and the unchanged parts of the on-disk caches | see `docs/incremental.md` |
| `patches/coupure` | An edit in the body of a private function no longer recompiles the crates that depend on it | see `docs/coupure.md` |
| `patches/final` | Lets bootstrap build the compiler itself with PGO, LTO and BOLT, without touching the standard library | written, never run to the end |

## Try it

```sh
outils/sources.sh        # downloads the official 1.100.1 sources, checks them, makes one git branch per series
```

`docs/ETAT.md` says how to build and check them. Building takes about 10 minutes on 12 threads, and up to 700 MB of memory per job.

## Checks

- `outils/juste.sh`: programs whose behaviour a faster backend could silently break (panics, destructors, vector instructions, wide integers).
- `outils/faux.sh`: 20 broken programs compiled 8 ways; messages must be identical to those of the unmodified compiler, and it must not crash.

## License

The patches follow the licenses of the projects they modify, Rust and Cargo: MIT or Apache-2.0, at your option. This project is not affiliated
with the Rust project.
