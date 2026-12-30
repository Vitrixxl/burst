# rustc-rapide

Patches that make `rustc` and `cargo` **1.100.1** compile faster while asking for less CPU and memory, without changing what the language
accepts or what programs do. The goal is 4 times less waiting on real projects.

> **Status: work in progress, nothing to install yet.** In a crate of 106,000 lines, a build after adding one line takes 3.6 s instead of 14.4 s,
> with less than half of the CPU time and of the memory, and one from scratch 17.8 s instead of 67. A project of 300 crates builds in 12.6 s instead
> of 33.6. Other cases are between 1.4 and 3.6 times faster. See [docs/ETAT.md](docs/ETAT.md) (in French) for what is measured, what is not, and what comes next.

## What the patches do

`patches/uni.patch` is everything, as one patch on top of the official 1.100.1 sources. The other series are steps on the way.

- **Cranelift** generates code for development builds, and goes back to LLVM inside the same process when a crate needs something it lacks.
- **Speculative front end**: helper threads run ahead of the main one, which still does everything in the order of a single thread. The output is the
  same, byte for byte, whatever the number of threads.
- **Incremental**: caches and dependency graph are extended instead of written again, and positions are relative, so that adding a line does not
  invalidate what comes after it.
- **Cutoff**: when the interface of a crate has not changed, the crates that depend on it are not compiled again; executables are only linked again.
- **Shared store and worktree seeding** in Cargo: dependencies compiled once for all projects, and the first build of a new worktree starts from what
  its neighbour has compiled.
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
