# Reprise : ne pas recompiler les crates dépendantes (branche `coupure`)

Arrêté le 29/12/2026 à 15:36, sur demande de l'utilisateur. Aucun processus à moi ne tourne plus sur `archlinux`.

## En bref
Quand on change le corps d'une fonction, seules la crate et les exécutables sont refaits. Sur 87 scénarios, le résultat est toujours
celui d'un build à froid. **Il manque trois choses** : le dernier correctif n'est pas testé, les suites officielles (Cargo,
`tests/incremental`) n'ont **jamais** tourné, et il n'y a **aucune mesure propre** de temps, CPU ou RAM.

## Commits (sur `rapide` à 18fb408 ; tout est committé, arbre propre)
| Commit | Contenu | État |
|---|---|---|
| `eb85cc4` rustc | `rmeta/interface.rs` (nouveau), encodeur, décodeur, `RUSTC_INTERFACE_USES` | Construit et testé dans `tc/coupure4`, **sauf** le dernier correctif, `Interface::is_up_to_date` (ne réutilise un ancien `.rmeta` que s'il a les faits demandés) : `rustc_metadata` a compilé, le build a été coupé ensuite, rien n'est testé |
| `675e0fb` Cargo | `fingerprint/interface.rs` (nouveau), `Job::settle`, dates transitives, essais `tests/testsuite/interface.rs` | Code construit et testé dans `tc/coupure4`. Les 7 essais de `interface.rs` n'ont **jamais été compilés** |

`archlinux`, `src/rustc-1.100.1-src` (HEAD détaché `f197e30`) a exactement l'arbre de `675e0fb`. Le `build/` y est à moitié reconstruit.
`tc/coupure4` = tout sauf `is_up_to_date`. `tc/avant` = `rapide` à 421acfc.

## Comment ça marche
- **Hachage strict** (inchangé, tous les octets) : sert au cache incrémental en aval. Aucune position périmée ne peut y entrer.
- **Hachage d'interface** : tout ce qui passe par l'encodeur, sauf exception écrite dans `interface.rs`. En tête du `.rmeta`, à une place fixe
  (version de format 111). C'est lui que rustc compare entre crates (E0460).
- **Faits** : un hachage par MIR, constante, position, macro exportée, instance générique partagée. Chaque crate note ceux qu'elle a lus (fichier `uses-*`
  du dossier d'empreintes).
- **Cargo** saute l'unité si l'interface et tous ces faits sont les mêmes, et si ses avertissements ne citent aucun fichier d'une dépendance.
- Hachage complet pour les macros procédurales ; `global_asm!` ajoute le hachage de tout le HIR à l'interface.
- `CARGO_SPARE_UNITS=0` coupe le mécanisme : c'est le « avant » des mesures.

## Résultats (`tc/coupure4`, journaux dans `reprise/coupure-journaux/`)
| Essai | Résultat |
|---|---|
| `juste.sh` | 11 sur 11 |
| `essai/coupure/coupure.py` : 67 modifications + 20 enchaînements (builds partiels, erreurs, builds tués) | **87 cas, 0 échec** |
| `coupure.py --hasard 12` (4 suites de 12 pas) | 4 sur 4 |
| `faux.sh`, sans puis avec `RUSTC_INTERFACE_USES` | 160 sur 160 les deux fois. Référence sur `archlinux` : le 1.100.1 officiel, **pas** le `tc/base` d'`ows` |
| Hub, `reel.py --verifie` (avec `coupure3`, 4 modifications de `schema`) | 5 à 7 bibliothèques sautées puis refaites de force, **aucun objet différent** |
| Cargo `freshness`, `check`, `interface` ; `tests/incremental` | **Pas exécutés** |

Chaque cas de `coupure.py` compare programme, lignes des paniques et des piles, messages, `build` et `check` avec un build à froid, puis les objets des crates sautées.

### Crates recompilées (espace d'essai `bas` ← `milieu` ← `haut` ← `prog`)
Avant : 4 à chaque fois, vérifié avec `tc/avant` sur les 28 premiers cas seulement.

| Modification dans `bas` | Après (`build`) |
|---|---|
| Corps privé ou public, fermeture ajoutée, statique, documentation, signature privée, `async fn` cachée | 2 : `bas`, `prog` |
| Corps générique, fermeture renvoyée | 2 |
| Corps `#[inline]`, `const fn`, méthode par défaut, macro exportée | 3 (+ `haut`, qui s'en sert) |
| Constante d'un corps générique | 3 (+ `milieu`) |
| `const`, impl ajouté, champ privé, `impl Trait` d'un autre type, `async fn` publique, attribut, dépendance, fonctionnalité | 4 |
| Ligne ajoutée au-dessus de code dont les autres lisent les lignes | 4 |

### Temps, CPU, RAM : rien de publiable
Une seule répétition, machine chargée (18 à 45), avec `coupure3` et le défaut que corrige `is_up_to_date`. Hub, une valeur changée dans `schema` :
12,3 s → 9,5 s, CPU 11,2 → 9,9 s, RAM 984 → 891 Mo. À refaire. Dans un essai direct, toutes les bibliothèques étaient sautées : il ne restait que `schema` et 6 exécutables.

## Cas laissés de côté
- **Interface qui change pour rien** (pas faux, mais recompile) : fermeture dans une fonction de `interne.rs`, `use` ajouté sur la même ligne, méthode privée,
  struct dans un corps. Exemple réduit : `essai/coupure/imprecision.rs`. Cause **non trouvée**.
- **Exécutables** : rustc refait tout le frontal avant de relier, 0,4 à 1,4 s chacun, dont 0,15 à 0,41 s de vraie édition de liens (`profil-executables.log`,
  machine chargée). `choose_backend` (branche `rapide`) y prend 0,08 à 0,52 s. Piste non essayée : `-Zno-link` / `-Zlink-only`.
- **En `build`, le `.rmeta` ne peut pas précéder la vérification des corps** : il contient `exported_generic_symbols`, qui dépend de tous.
- `rustdoc`, tests, dylibs, macros procédurales : toujours refaits.

## Risques
- **Cargo** : des essais attendent encore « the dependency `x` was rebuilt » (`freshness_mtime.rs` 179, 182, 207 ; `freshness_checksum.rs` ; `doc.rs`). Certains échoueront
  peut-être à raison : juger chacun, ne pas changer l'attendu en bloc.
- **Un fait lu sans être noté** donnerait un programme faux sans rien dire. Toute lecture d'une table de `FACTS` ou `POSITIONS` doit passer par la requête du même nom ou par
  `note_table_read`. Exceptions voulues, pour les messages seulement : `def_span_untracked` et `opt_item_ident`.
- **DWARF 5** : l'empreinte du fichier source dans le débogage d'une crate sautée peut être ancienne (raisonnement, pas testé).
- `tests/run-make` (`crate-hash-*`, `proc-macro-*-crate-hash`, `metadata-stub-incremental-reuse`) : concernés, pas exécutés.
- Clippy et natif : pas essayés avec la coupure.

## Prochaine étape exacte (de nuit, sur `archlinux`, dans `~/.cache/rustc-rapide`)
1. `git log --oneline coupure..rapide` : rebaser si `rapide` a avancé, puis `./pousse-svh.sh` depuis `ows`.
2. `nohup bash suis.sh v7 coupure5 compiler library src/tools/cargo > logs/suis-v7.log 2>&1 &` : construit, fige `tc/coupure5`, passe `juste.sh` (3 à 7 min).
3. `nohup bash essais.sh coupure5 &` : 87 cas, hasard, `faux.sh` deux fois. Bilan dans `logs/essais-coupure5.log`.
4. `nohup bash officiels.sh c5 &` : Cargo, puis `tests/incremental`. Pour chaque échec, comparer avec `rapide` avant d'accuser la coupure.
5. Machine calme : `python3 essai/coupure/reel.py coupure5 hub:crates/schema/src/lib.rs:crates/coeur/src/commandes.rs -n 5`, puis avec `--verifie`, puis `--sous check`.
   Donne temps, CPU et RAM, sans puis avec. Types : V valeur, L ligne, F fermeture, P fonction publique.
6. Ensuite seulement, l'imprécision : `python3 diag2.py coupure5` (que change chaque modification ?), `ddmin.py` (réduit l'exemple).

`iface.py a.rmeta b.rmeta` compare deux interfaces ; `iface.py -u uses-…` montre les faits lus ; `CARGO_LOG=cargo::compiler::fingerprint=debug` dit pourquoi une crate n'est pas sautée.
Attention : `faux.sh` doit être lancé par son chemin absolu, sinon il affiche « 0 identiques sur 0 » sans rien tester.
À supprimer si la place manque sur `archlinux` : `target/reel-coupure3` (2,2 Go), `tc/coupure3`, `target/juste-coupure*`.
