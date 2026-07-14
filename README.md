# Réseau multi-agent — génération de campagnes JdR (D&D 5.0, LangGraph + Ollama)

## Architecture

Le système suit un pattern **deep agent** : un plan global (todo-list de tâches
typées) est produit une fois, puis chaque tâche est distribuée à un agent
spécialisé, vérifiée, et replanifiée si nécessaire — plutôt qu'une simple
chaîne linéaire d'agents.

```
intake ──► planificateur ──► dispatch ──► verification ─┬─► dispatch (tâche suivante)
                  ▲                                       ├─► planificateur (replan si échecs)
                  └───────────────────────────────────────┴─► latex_builder ──► FIN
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

## Checkpointing / reprise

- **LangGraph** : `SqliteSaver` (`<dossier>/checkpoints.sqlite`) — reprend exactement au noeud interrompu.
- **Fichiers texte** : chaque artefact est aussi lisible en Markdown/JSON dans le dossier destination (`config.py`, `tools/file_store.py`) — reprise possible même si le checkpoint est corrompu.
- Le `thread_id` LangGraph = chemin du dossier destination : relancer la même commande `main.py` reprend automatiquement.

## Installation

```bash
pip install -r requirements.txt
ollama pull llama3.1:8b
ollama pull llama3.1:70b      # si tu as la VRAM ; sinon adapte agents/base.py
ollama pull nomic-embed-text  # pour la variété/RAG
```

## Lancer une campagne

```bash
python main.py --dossier ./campagnes/tombeau_oublie \
  --univers "Ruines de l'ancien empire" \
  --niveau-min 3 --niveau-max 7 --joueurs 5 --sessions 8
```

Si des infos manquent, l'IntakeAgent lève une erreur explicite listant les
champs requis — à relancer en les complétant.

## Extensions prévues (pas encore implémentées ici)

- **Multi-système** : `config.systeme` existe déjà comme champ libre ; il
  faudra rendre `xp_budget.py` et les prompts d'`encounter_balancer.py`
  conditionnels au système plutôt que codés en dur pour D&D 5.0.
- **RulesLookupAgent actif dans la boucle** : aujourd'hui `srd_rag.py` est un
  outil disponible mais pas encore appelé automatiquement par les agents de
  génération — à brancher comme outil LangChain (`@tool`) sur `planner.py`
  et `encounter_balancer.py`.
- **Parallélisation** : les tâches indépendantes d'un même arc pourraient
  s'exécuter en parallèle (LangGraph `Send`) plutôt que séquentiellement.
