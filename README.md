# Réseau multi-agent — génération et adaptation de campagnes JdR (D&D 5.0, LangGraph + Ollama)

Ce projet contient deux scripts indépendants mais complémentaires :

- **Script 1** (`main.py`) — génère une campagne complète à partir de paramètres de haut niveau.
- **Script 2** (`adaptation/main.py`) — adapte la campagne générée aux personnages et aux choix réels des joueurs.
- **afficher_campagne**: affiche le contenu de la campagne en cours de génération ex: python afficher_campagne.py --campagne pierrenoire --section sessions --complet
- **tools/monitor/status.py et watch.py: scripts pour montrer la progression ou watch le status de la génération

## Architecture

### Script 1 — Génération

Pattern **deep agent** : un plan global (todo-list de tâches typées) est produit une fois,
puis chaque tâche est distribuée à un agent spécialisé, vérifiée, et replanifiée si
nécessaire — plutôt qu'une simple chaîne linéaire.

```
intake ──► planificateur ──► dispatch ──► [agent spécialisé] ──► verification ─┬─► dispatch (tâche suivante)
                  ▲                                                               ├─► planificateur (replan si échecs)
                  └───────────────────────────────────────────────────────────────┴─► latex_builder ──► FIN
```

| Agent | Fichier | Rôle |
|---|---|---|
| Intake | `agents/intake.py` | Vérifie niveau, longueur, univers, système ; détecte une reprise dans le dossier destination |
| Planificateur | `agents/planner.py` | Découpe la campagne en arcs + liste de tâches |
| Encounter Balancer | `agents/encounter_balancer.py` | Calcule le budget XP réel (`tools/xp_budget.py`) puis propose des monstres cohérents |
| Générateurs (PNJ/lieux/scénarios/récompenses) | `agents/generation.py` | Contenu narratif |
| Continuité & Variété | `agents/continuite_variete.py` | Détecte contradictions avec la bible + redondance par similarité d'embeddings |
| Vérificateur | `agents/verifier.py` | Valide chaque tâche, marque échec/réussite, plafonne les tentatives |
| LaTeX Builder | `agents/latex_builder.py` | Assemble tout en `.tex` (template Jinja2), échappe les caractères spéciaux, tente `latexmk` |
| Règles (RAG) | `tools/srd_rag.py` | Consultation locale du SRD (à alimenter dans `srd_docs/`) |

### Script 2 — Adaptation

Prend en entrée la campagne générée par le script 1 et l'enrichit selon les
personnages et les choix réels de la table.

```
intake ─► profils ─► extraction_choix ─► planificateur ─► dispatch ─► verification ─┬─► dispatch (tâche suivante)
                                                                                      └─► ecriture_propositions ─► FIN
```

| Agent | Fichier | Rôle |
|---|---|---|
| Intake | `adaptation/agents/intake.py` | Valide la campagne existante, charge l'état du script 1, lit les biographies et comptes-rendus |
| Profils | `adaptation/agents/profils.py` | Extrait les objectifs, relations et fils narratifs non résolus de chaque PJ |
| Extraction choix | `adaptation/agents/choix_extraction.py` | Identifie les choix marquants dans un compte-rendu de session |
| Planificateur | `adaptation/agents/planner.py` | Crée une tâche de tissage par PJ + une tâche de conséquences si un scénario est ciblé |
| Hook Weaver | `adaptation/agents/hook_weaver.py` | Tisse des liens entre les fils narratifs des PJ et le contenu existant |
| Choice Consequence | `adaptation/agents/choice_consequence.py` | Propose des conséquences en jeu pour les choix identifiés |
| Vérificateur | `adaptation/agents/verifier.py` | Même logique que le script 1 : continuité + variété |
| Proposal Writer | `adaptation/agents/proposal_writer.py` | Écrit les propositions en Markdown dans `propositions/` |

Un troisième script (`adaptation/appliquer_main.py`) permet de sélectionner
interactivement quelles propositions appliquer et de régénérer le LaTeX.

## Checkpointing / reprise

- **LangGraph** : `SqliteSaver` avec connexion SQLite directe — reprend exactement au nœud interrompu.
  - Script 1 : `<dossier>/checkpoints.sqlite`
  - Script 2 : `<dossier>/adaptation_checkpoints.sqlite`
- **Fichiers texte** : chaque artefact est aussi lisible en Markdown/JSON dans le dossier
  destination (`config.py`, `tools/file_store.py`) — reprise possible même si le checkpoint est corrompu.
- Le `thread_id` LangGraph = chemin du dossier destination : relancer la même commande reprend
  automatiquement.

## Prérequis

- Python 3.11+
- [Ollama](https://ollama.com/) installé et en cours d'exécution
- (Optionnel) `latexmk` pour compiler le `.tex` produit en PDF

## Installation

```bash
pip install -r requirements.txt
ollama pull llama3.1:8b
ollama pull llama3.1:70b      # si tu as la VRAM ; sinon adapte agents/base.py
ollama pull nomic-embed-text  # pour la variété/RAG
```

Pour les tests uniquement :

```bash
pip install -r requirements-test.txt
```

## Lancer le script 1 — Génération

```bash
python main.py --dossier ./campagnes/tombeau_oublie \
  --univers "Ruines de l'ancien empire" \
  --niveau-min 3 --niveau-max 7 --joueurs 5 --sessions 8
```

Si des infos manquent, l'IntakeAgent lève une erreur explicite listant les
champs requis — relance la commande en les complétant.

Résultat dans `./campagnes/tombeau_oublie/` :
- `campagne_config.json` — configuration validée
- `arcs/`, `sessions/`, `npcs/`, `lieux/`, `rencontres/`, `recompenses/` — artefacts par catégorie
- `latex/campagne.tex` (et `campagne.pdf` si `latexmk` est disponible)
- `checkpoints.sqlite` — état LangGraph pour la reprise

## Lancer le script 2 — Adaptation

Prépare d'abord dans le dossier de campagne :
- `personnages/*.md` — une biographie par PJ (format Markdown libre)
- `sessions_jouees/*.md` — comptes-rendus réels de ce qui s'est passé en jeu

```bash
# Tissage narratif personnel uniquement
python -m adaptation.main --dossier-campagne ./campagnes/tombeau_oublie

# + conséquences des choix d'une session précise
python -m adaptation.main --dossier-campagne ./campagnes/tombeau_oublie \
  --scenario-cible session_05_le_marche_noir.md
```

Résultat dans `./campagnes/tombeau_oublie/propositions/proposition_XXXXXXXX.json`.

## Appliquer les propositions

```bash
# Sélection interactive
python -m adaptation.appliquer_main --dossier-campagne ./campagnes/tombeau_oublie

# Appliquer les propositions 0 et 2, régénérer le LaTeX
python -m adaptation.appliquer_main --dossier-campagne ./campagnes/tombeau_oublie \
  --indices 0,2 --regenerer-latex

# Tout appliquer sans prompt
python -m adaptation.appliquer_main --dossier-campagne ./campagnes/tombeau_oublie \
  --tous --regenerer-latex
```

## Tests

```bash
python -m pytest tests/ -v
```

107 tests, aucun appel réseau (tout LLM est mocké par `FakeLLM` dans `tests/conftest.py`).

## Structure du dossier de campagne

```
campagnes/tombeau_oublie/
├── campagne_config.json          # config validée par le script 1
├── checkpoints.sqlite            # checkpoint LangGraph script 1
├── adaptation_checkpoints.sqlite # checkpoint LangGraph script 2
├── arcs/
├── sessions/
├── npcs/
├── lieux/
├── rencontres/
├── recompenses/
├── latex/campagne.tex
├── personnages/                  # input script 2 : biographies PJ
├── sessions_jouees/              # input script 2 : comptes-rendus réels
├── propositions/                 # output script 2
└── adaptations_appliquees.json   # suivi des propositions retenues
```

## Exemples

Le dossier `exemples/campagne_demo/` contient une structure d'exemple avec
deux personnages (`aldric.md`, `seraphine.md`) et deux sessions jouées.

## Extensions prévues (pas encore implémentées)

- **Multi-système** : `config.systeme` existe déjà comme champ libre ; il
  faudra rendre `xp_budget.py` et les prompts d'`encounter_balancer.py`
  conditionnels au système plutôt que codés en dur pour D&D 5.0.
- **RulesLookupAgent actif dans la boucle** : `srd_rag.py` est un outil
  disponible mais pas encore appelé automatiquement par les agents de
  génération. À alimenter avec des fichiers Markdown/txt dans `srd_docs/`
  et à brancher comme outil LangChain (`@tool`) sur `planner.py` et
  `encounter_balancer.py`.
- **Parallélisation** : les tâches indépendantes d'un même arc pourraient
  s'exécuter en parallèle (LangGraph `Send`) plutôt que séquentiellement.
