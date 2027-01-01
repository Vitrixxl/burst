"""Blocage : builds à froid répétés, une minute au plus par chaîne ; un rustc sans calcul pendant 25 s est bloqué. arguments : chaîne, secondes, CARGO_PROGRAMS (0 ou 1)"""
from outil import *
import signal
priorite(); tc, duree, commun = sys.argv[1], float(sys.argv[2]), sys.argv[3]; TC.setdefault(tc, R + '/tc/' + tc)
w = dossier('bloque-' + tc + commun); s = w + '/src'; n = 5
f = {'Cargo.toml': '[workspace]\nmembers = [' + ', '.join(f'"l{i}"' for i in range(n)) + ', "x", "y"]\nresolver = "2"\n[profile.release]\nlto = "thin"\n'}
for i in range(n):
    dep = ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(i))
    f[f'l{i}/Cargo.toml'] = f'[package]\nname = "l{i}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n{dep}'
    f[f'l{i}/src/lib.rs'] = 'use std::collections::BTreeMap;\n' + ''.join(f'pub fn f{k}(x: u32) -> String {{ let mut m = BTreeMap::new(); m.insert(x, format!("{{x}}-{{:?}}", vec![{k}u8])); ' + (f'm.insert(x + 1, l{i-1}::f{k}(x)); ' if i else '') + f'let _h: std::collections::HashMap<u32, Vec<String>> = Default::default(); format!("{{m:?}}{{}}", g{k}(x)) }} fn g{k}(x: u32) -> u64 {{ (0..x as u64 % 9).map(|a| a ^ {k}).sum() }}\npub static T{k}: [fn(u32) -> String; 1] = [f{k}];\n' for k in range(12))
for p in 'xy': f[f'{p}/Cargo.toml'] = f'[package]\nname = "{p}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(n)); f[f'{p}/src/main.rs'] = 'fn main() { ' + ' '.join(f'println!("{{}}", l{n-1}::f{k}({k}));' for k in range(12)) + ' }'
ecrit(s, f); debut = time.time(); faits = bloques = rustcs = 0
def cpu(pg):
    t = 0
    for q in glob.glob('/proc/[0-9]*/stat'):
        try: c = open(q).read().rsplit(')', 1)[1].split()
        except OSError: continue
        if int(c[2]) == pg: t += int(c[11]) + int(c[12]) + int(c[13]) + int(c[14])
    return t
def piles(pid):
    "Image mémoire de ce rustc bloqué, lue par eu-stack puis effacée ; seulement le premier."
    dest = f'{D}/piles/{tc}.txt'
    if os.path.exists(dest) or not shutil.which('eu-stack'): return
    os.makedirs(D + '/piles', exist_ok=True); subprocess.run(['prlimit', '--pid', str(pid), '--core=unlimited']); os.kill(pid, signal.SIGABRT); time.sleep(3)
    for c in glob.glob(s + '/core*'): open(dest, 'w').write(subprocess.run(['eu-stack', '--core', c, '-e', TC[tc] + '/bin/rustc', '-n', '60'], capture_output=True, text=True, errors='replace').stdout); os.remove(c)
while time.time() - debut < duree:
    shutil.rmtree(w + '/t', ignore_errors=True)
    p = subprocess.Popen(['nice', '-n', '19', TC[tc] + '/bin/cargo', 'build', '--release', '--workspace', '--offline', '-j', J], cwd=s, env=env(tc, CARGO_TARGET_DIR=w + '/t', CARGO_PROGRAMS=commun), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, process_group=0)
    avant, calme = -1, time.time()
    while p.poll() is None:
        time.sleep(.2); c = cpu(p.pid)
        if c != avant: avant, calme = c, time.time()
        elif time.time() - calme > 25:
            bloques += 1
            for q in glob.glob('/proc/[0-9]*/stat'):
                try: d = open(q).read(); e = d.rsplit(')', 1)[1].split()
                except OSError: continue
                if int(e[2]) == p.pid and '(rustc)' in d: a = open(os.path.dirname(q) + '/cmdline').read().split('\0'); print('bloqué :', e[0], a[2], flush=True); piles(int(os.path.basename(os.path.dirname(q))))
            os.killpg(p.pid, signal.SIGKILL); p.wait(); break
    faits += 1
print(f'{tc}, CARGO_PROGRAMS={commun} : {faits} builds, {bloques} bloqués, {round(time.time() - debut)} s'); shutil.rmtree(w); sys.exit(bloques > 0)
