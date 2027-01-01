"""Outils communs : écrit un espace de travail, le construit par notre Cargo et par l'officiel, lance et compare."""
import json, os, re, shutil, subprocess, sys, time, glob
R = os.path.expanduser('~/.cache/rustc-rapide'); D = R + '/relecture-programmes'
TC = {'p2': os.environ.get('CHAINE', D + '/tc/p2'), 'off': R + '/tc/1.100.1'}
J = os.environ.get('J', '4')

def priorite():
    "u9* et v9* passent devant : attend qu'il n'y en ait plus en cours ici, et renonce après 40 minutes."
    for _ in range(240):
        actif = []
        for d in glob.glob(R + '/taches/[uv]9*'):
            if os.path.exists(d + '/sid') and not os.path.exists(d + '/code'):
                try: os.kill(int(open(d + '/sid').read()), 0); actif.append(os.path.basename(d))
                except (OSError, ValueError): pass
        if not actif: return
        print('attend', *actif, flush=True); time.sleep(10)
    print('toujours occupé : rien lancé'); sys.exit(75)

def ecrit(racine, fichiers):
    for nom, contenu in fichiers.items():
        p = os.path.join(racine, nom); os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
        open(p, 'w').write(contenu)

def env(tc, **plus):
    e = {k: v for k, v in os.environ.items() if not k.startswith(('CARGO_', 'RUST'))}
    e.update(RUSTC=TC[tc] + '/bin/rustc', RUSTDOC=TC['off'] + '/bin/rustdoc', CARGO_BUILD_RUSTC_WRAPPER='', CARGO_MAGASIN='0', CARGO_SEMIS='0', CARGO_TERM_COLOR='never',
             RUSTFLAGS='-Clinker-features=-lld', LC_ALL='C')
    e.update(plus); return e

def cargo(tc, src, cible, args, **plus):
    "Rend code, stdout, stderr et le nombre de compilations communes et de liaisons (par -vv)."
    e = env(tc, CARGO_TARGET_DIR=cible, **plus)
    r = subprocess.run(['nice', '-n', '19', TC[tc] + '/bin/cargo', *args, '--offline', '-j', J], cwd=src, env=e, capture_output=True, text=True, errors='replace')
    r.commun = len(re.findall(r'Running.*RUSTC_PROGRAMS=', r.stderr)); r.liens = len(re.findall(r'Running.*RUSTC_LINK_PROGRAM=', r.stderr)); return r

def propre(t):
    return re.sub(r"(thread '[^']*') \(\d+\)", r'\1', t)

def lance(p, *args, **plus):
    if not os.path.exists(p): return 'ABSENT'
    e = {**os.environ, **plus}
    try: r = subprocess.run([p, *args], capture_output=True, text=True, errors='replace', timeout=20, env=e)
    except subprocess.TimeoutExpired: return 'BLOQUÉ'
    return propre(f'code {r.returncode}\n{r.stdout}--\n{r.stderr}')

def messages(r):
    "Les lignes que l'utilisateur lit, sans les commandes ni les durées."
    sauf = re.compile(r'^\s*(Running|Compiling|Fresh|Dirty|Finished|Blocking|Locking|Adding|Process didn|process didn|Caused by)|build failed, waiting')
    return [propre(l) for l in r.stderr.splitlines() if l.strip() and not sauf.search(l)]

bilan = []
def verdict(nom, ok, detail=''):
    bilan.append((nom, ok)); print(('✓ ' if ok else '✗ ') + nom + (' : ' + detail if detail and not ok else ''), flush=True)

def dossier(nom):
    p = os.environ.get('W', D + '/w') + '/' + nom; shutil.rmtree(p, ignore_errors=True); os.makedirs(p); return p

def fin():
    n = sum(not ok for _, ok in bilan); print(f'{len(bilan)} contrôles, {n} écarts'); sys.exit(n > 0)
