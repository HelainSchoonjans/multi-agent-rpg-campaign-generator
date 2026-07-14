"""Fixtures partagées par toute la suite de tests.

Principe général : aucun test n'appelle un vrai serveur Ollama. Les agents
qui invoquent un LLM reçoivent un faux client (`FakeLLM`) injecté via
`monkeypatch`, dont la réponse est contrôlée par le test. Cela permet de
tester la logique d'orchestration (parsing JSON, routage, cache, dédoublonnage)
indépendamment de la qualité réelle des générations.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path
import pytest

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))


class FakeMessage:
    def __init__(self, content: str):
        self.content = content


class FakeLLM:
    """Remplace un ChatOllama : `reponses` peut être une chaîne unique
    (toujours la même réponse) ou une liste consommée dans l'ordre des
    appels successifs à .invoke()."""

    def __init__(self, reponses):
        self._reponses = reponses if isinstance(reponses, list) else [reponses]
        self._index = 0
        self.appels = []  # historique des prompts reçus, utile pour des assertions

    def invoke(self, prompt: str) -> FakeMessage:
        self.appels.append(prompt)
        contenu = self._reponses[min(self._index, len(self._reponses) - 1)]
        self._index += 1
        return FakeMessage(contenu)


@pytest.fixture
def fake_llm_factory():
    """Retourne une fabrique `(role, temperature=...) -> FakeLLM` à utiliser
    avec `monkeypatch.setattr(module, "get_llm", fabrique)`."""
    def _fabrique(reponses):
        def get_llm(role: str, temperature: float = 0.8):
            return FakeLLM(reponses)
        return get_llm
    return _fabrique


@pytest.fixture
def dossier_campagne_valide(tmp_path) -> Path:
    """Dossier de campagne minimal tel que le script 1 le laisserait après
    une génération terminée : campagne_config.json présent, quelques
    personnages et une session jouée."""
    dossier = tmp_path / "campagne_test"
    dossier.mkdir()

    config = {
        "systeme": "D&D 5.0",
        "univers": "Ruines de l'ancien empire",
        "niveau_min": 3,
        "niveau_max": 7,
        "nb_joueurs": 4,
        "longueur_sessions": 6,
        "ton": None,
        "dossier_destination": str(dossier),
    }
    (dossier / "campagne_config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")

    personnages = dossier / "personnages"
    personnages.mkdir()
    (personnages / "aldric.md").write_text(
        "# Aldric\n\n## Fils non résolus\n- Un magistrat corrompu toujours en poste.\n",
        encoding="utf-8",
    )

    sessions = dossier / "sessions_jouees"
    sessions.mkdir()
    (sessions / "session_01_la_taverne.md").write_text(
        "# Session 1\n\nLe groupe se rencontre à la taverne et repousse une attaque.\n",
        encoding="utf-8",
    )

    return dossier
