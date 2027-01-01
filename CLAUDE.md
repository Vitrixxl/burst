# burst (dossier local : rustc-rapide)

rustc et cargo 1.100.1 modifiés pour compiler plus vite. Lis [docs/ETAT.md](docs/ETAT.md) d'abord, puis `LOCAL.md` (pas dans git : machines, chemins,
projets mesurés) et la note du chantier que tu reprends.

## Ce que veut l'utilisateur
Diviser par 4 le temps des compilations Rust, avec **moins de CPU et moins de RAM** aussi. Aucun des trois ne doit empirer. Un programme faux ou une
erreur mal affichée est pire qu'une compilation lente. Réponses courtes, en français, en le tutoyant ; chiffres mauvais donnés comme les bons.

## Charge : la règle la plus importante
L'utilisateur a arrêté le premier jour parce que ce travail prenait trop de calcul sur ses machines. Il relance l'agent la nuit.

- **Le jour (7 h – 23 h, `date`) : aucun calcul.** Ni construction, ni mesure, ni essai, sur aucune machine. Lire et écrire du code, c'est tout.
- **La nuit : à basse charge.** Une seule tâche lourde à la fois en tout, sur la machine la plus calme (`uptime`, RAM libre). Pas d'équipe d'agents.
  Toujours `nice -n 19 ionice -c3`, au plus la moitié des fils (`-j 6` sur 12), et au moins 4 Go de RAM laissés libres.
- Si la machine est déjà chargée par autre chose, ou si l'utilisateur s'en sert : attends ou change de machine, n'insiste pas.
- N'arrête jamais un processus que tu n'as pas lancé. À la fin et avant 7 h, plus aucun processus à toi : `pgrep -af rustc-rapide` sur chaque machine.
- Avant de lancer quelque chose de long : l'état est commité et poussé, car l'utilisateur peut couper à tout moment.

## Règles
- Base : les sources exactes de la 1.100.1, jamais une nightly (la 1.103 refuse `asn1-rs` 0.6.2, que des projets réels utilisent).
- Avant toute mesure et avant tout commit « prêt » : `juste.sh` et `faux.sh` passent tous les deux. « 0 sur 0 » n'est pas un succès.
- CPU : comptez les **instructions** (`compte.c`), que la charge des autres ne fausse presque pas. Des secondes prises sur une machine chargée ne valent rien :
  elles ont déjà fait croire à une régression qui n'existait pas.
- Un correctif par commit, en français. Après chaque avancée : `outils/exporte.sh`, `docs/ETAT.md` à jour, commit, push.
- **Ce dépôt est public.** Jamais de code, de nom ni de chemin des projets privés mesurés, ni d'adresse, ni de secret : ça va dans `LOCAL.md`.
- N'installe rien et ne change pas `~/.cargo/config.toml` sans l'accord de l'utilisateur. Ne pousse rien dans les autres dépôts.
