from agents.generation import (
    noeud_generation_pnj, noeud_generation_lieu,
    noeud_generation_scenario, noeud_generation_recompense,
)

CONFIG_BASE = {
    "systeme": "D&D 5.0", "univers": "Test", "niveau_min": 1, "niveau_max": 5,
    "nb_joueurs": 4, "longueur_sessions": 6, "dossier_destination": "/tmp/x",
}
STATE_BASE = {"config": CONFIG_BASE, "bible": {"arcs_resumes": ["Un début."]}}
TACHE = {"id": "t1", "titre": "Le tavernier"}


def test_generation_pnj(monkeypatch, fake_llm_factory):
    monkeypatch.setattr("agents.generation.get_llm", fake_llm_factory("Fenn, tavernier bourru."))
    resultat = noeud_generation_pnj(STATE_BASE, TACHE)
    assert resultat["pnjs"][0]["tache_id"] == "t1"
    assert resultat["pnjs"][0]["contenu"] == "Fenn, tavernier bourru."


def test_generation_lieu(monkeypatch, fake_llm_factory):
    monkeypatch.setattr("agents.generation.get_llm", fake_llm_factory("Une salle humide."))
    resultat = noeud_generation_lieu(STATE_BASE, TACHE)
    assert resultat["lieux"][0]["titre"] == "Le tavernier"


def test_generation_scenario(monkeypatch, fake_llm_factory):
    monkeypatch.setattr("agents.generation.get_llm", fake_llm_factory("Un dilemme moral."))
    resultat = noeud_generation_scenario(STATE_BASE, TACHE)
    assert resultat["sessions"][0]["type"] == "scenario"


def test_generation_recompense(monkeypatch, fake_llm_factory):
    monkeypatch.setattr("agents.generation.get_llm", fake_llm_factory("Une bourse de 50 po."))
    resultat = noeud_generation_recompense(STATE_BASE, TACHE)
    assert "50 po" in resultat["recompenses"][0]["contenu"]
