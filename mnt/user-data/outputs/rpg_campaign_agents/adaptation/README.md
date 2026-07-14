# Script 2 — Adaptation personnalisée de campagne

Prend une campagne **déjà générée par le script 1**, lit les biographies des
personnages et les comptes-rendus de sessions réellement jouées, et propose
(sans jamais écraser automatiquement) des adaptations qui :

1. **tissent du lien personnel** — un PNJ, un lieu ou une rencontre existante
   devient concrètement rattaché au passé d'un personnage (`hook_weaver`) ;
2. **font vivre les choix des joueurs** — un scénario précis est analysé pour
   ses décisions marquantes, et les arcs suivants sont ajustés en conséquence
   (`choice_consequence`).

## Pourquoi des propositions, pas des modifications directes ?

La continuité d'une campagne est fragile. Ce script écrit un document
Markdown + JSON dans `propositions/` que le MJ relit et intègre lui-même —
jamais de ré-écriture silencieuse des fichiers du script 1.

## Architecture

```
intake ─► profils ─► extraction_choix ─► planificateur ─► dispatch ─► verification ─┬─► dispatch
                                                                                      └─► ecriture ─► FIN
```

| Agent | Fichier | Rôle |
|---|---|---|
| Intake | `agents/intake.py` | Valide la campagne existante, récupère son état via le checkpointer du script 1, lit personnages/sessions jouées |
| Profils | `agents/profils.py` | Biographie brute → profil structuré (objectifs, fils non résolus, thèmes) — mis en cache par hash |
| Extraction des choix | `agents/choix_extraction.py` | Compte-rendu brut → choix marquants structurés — mis en cache |
| Planificateur | `agents/planner.py` | Une tâche par personnage + une tâche de conséquences si `--scenario-cible` |
| Hook Weaver | `agents/hook_weaver.py` | Similarité d'embeddings pour cibler le contenu existant le plus pertinent, puis proposition concrète |
| Choice Consequence | `agents/choice_consequence.py` | Adapte les arcs prévus après le scénario ciblé |
| Vérificateur | `agents/verifier.py` | Réutilise la continuité/variété du script 1 sur chaque proposition |
| Écriture | `agents/proposal_writer.py` | Assemble un `.md` + `.json` de propositions, horodaté |

## Dossiers attendus dans `dossier_campagne/`

```
personnages/
  aldric.md
  seraphine.md
sessions_jouees/
  session_01_la_taverne.md
  session_02_le_marche_noir.md
```

## Utilisation

```bash
# Tissage narratif personnel, sans cibler un scénario précis
python -m adaptation.main --dossier-campagne ./campagnes/tombeau_oublie

# + conséquences des choix d'une session précise
python -m adaptation.main --dossier-campagne ./campagnes/tombeau_oublie \
  --scenario-cible session_02_le_marche_noir.md
```

Résultat : `campagnes/tombeau_oublie/propositions/proposition_<date>.md`

## Fusion assistée (`appliquer_main.py`)

Après avoir relu le document de propositions, applique celles que tu retiens
via un outil dédié — jamais automatique, toujours une sélection explicite :

```bash
# Choix interactif parmi la proposition la plus récente
python -m adaptation.appliquer_main --dossier-campagne ./campagnes/tombeau_oublie

# Sélection scriptée (CI, automatisation)
python -m adaptation.appliquer_main --dossier-campagne ./campagnes/tombeau_oublie \
  --proposition ./campagnes/tombeau_oublie/propositions/proposition_20260713_1200.json \
  --indices 0,2 --regenerer-latex
```

**Pourquoi un addendum plutôt qu'une réécriture des fichiers du script 1 ?**
Les listes d'état du script 1 (`pnjs`, `lieux`, `rencontres`...) utilisent des
reducers LangGraph `operator.add` : les modifier via `update_state()`
les additionnerait plutôt que de les remplacer, ce qui dupliquerait du
contenu silencieusement. `appliquer.py` évite ce piège en traitant chaque
modification retenue comme une entrée d'un changelog traçable
(`adaptations_appliquees.json`) : le contenu original n'est jamais réécrit,
seulement complété par un chapitre "Adaptations appliquées" en fin de
document LaTeX (`--regenerer-latex`). Chaque puce `[Cible: ...]` générée
par `hook_weaver` ou `choice_consequence` devient une modification
sélectionnable individuellement.

## Limites connues

- Le `HookWeaverAgent` compare les fils non résolus à `pnjs`, `lieux`,
  `sessions` du script 1 — si celui-ci n'a pas encore produit de contenu
  pour ces catégories (campagne interrompue avant la fin), les propositions
  seront pauvres. Lance ce script après une génération allée à son terme
  (`statut_global == "termine"`).
- La correspondance entre une puce `[Cible: X]` et l'élément réel de la
  campagne se fait par titre affiché dans le chapitre d'adaptations — elle
  n'est pas automatiquement fusionnée *dans* la section d'origine (le MJ voit
  les deux : le contenu original et la note qui le complète, à la suite).
