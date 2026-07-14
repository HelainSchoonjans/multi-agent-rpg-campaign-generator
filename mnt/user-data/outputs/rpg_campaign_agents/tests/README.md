# Suite de tests

## Installation

```bash
pip install -r requirements-test.txt
```

## Lancer les tests

```bash
pytest
# ou, avec le détail de chaque test :
pytest -v
```

## Principe

**Aucun test n'appelle un vrai serveur Ollama.** Chaque agent qui invoque un
LLM (`get_llm(...)`) est testé avec un faux client (`FakeLLM`, défini dans
`tests/conftest.py`) dont la réponse est fixée par le test — cela permet de
vérifier la logique d'orchestration (parsing JSON, calcul du budget XP avant
l'appel LLM, cache disque, dédoublonnage, routage du graphe) indépendamment
de la qualité réelle des générations, et sans dépendance réseau.

De la même façon, les appels à `OllamaEmbeddings` (variété, hook weaver) sont
remplacés par de faux vecteurs déterministes dans les tests concernés.

## Structure

```
tests/
├── conftest.py                  # FakeLLM, fixtures communes (dossier de campagne factice, etc.)
├── test_xp_budget.py            # calcul pur des seuils XP (aucun mock nécessaire)
├── test_config_script1.py       # CampagneConfig, détection de reprise
├── test_intake_script1.py       # IntakeAgent (script 1)
├── test_planner_script1.py      # PlannerAgent (parsing JSON, erreurs)
├── test_encounter_balancer.py   # budget + intégration LLM
├── test_generation_script1.py   # PNJ / lieux / scénarios / récompenses
├── test_continuite_variete.py   # ContinuityAgent + VarietyCheckerAgent
├── test_verifier_script1.py     # boucle vérification/replanification
├── test_latex_builder.py        # échappement + rendu du template
├── test_graph_script1.py        # routage du graphe, construction
└── adaptation/
    ├── test_config.py           # validation de campagne existante
    ├── test_intake.py           # IntakeAgent (script 2), état script 1 simulé
    ├── test_profils.py          # ProfilAgent + cache disque
    ├── test_choix_extraction.py # ChoixExtractionAgent + cache + routage scénario_cible
    ├── test_planner.py          # planificateur déterministe
    ├── test_hook_weaver.py      # sélection par embeddings + proposition
    ├── test_choice_consequence.py
    ├── test_verifier.py
    ├── test_proposal_writer.py  # assemblage du document final
    ├── test_appliquer.py        # extraction des cibles, dédoublonnage
    └── test_graph.py            # routage et construction du graphe d'adaptation

exemples/campagne_demo/          # personnages et sessions jouées de démonstration,
                                  # utilisés comme référence de format (voir son README)
```

## Ce qui n'est PAS testé ici

- La qualité réelle des générations créatives (hors du périmètre de tests
  automatisés — c'est un jugement humain).
- L'intégration bout-en-bout avec un vrai serveur Ollama (nécessiterait un
  environnement dédié ; à faire manuellement avant une mise en production).
- La compilation LaTeX réelle via `latexmk` (le code tolère son absence ;
  si tu veux vérifier la compilation, installe une distribution LaTeX et
  inspecte `latex/campagne.tex` généré par `test_latex_builder.py`).
