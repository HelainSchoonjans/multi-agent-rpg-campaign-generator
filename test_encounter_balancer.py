from tests.conftest import FakeLLM
from agents.encounter_balancer import noeud_equilibrage_rencontre

CONFIG_BASE = {
    "systeme": "D&D 5.0", "univers": "Test", "niveau_min": 3, "niveau_max": 3,
    "nb_joueurs": 4, "longueur_sessions": 6, "dossier_destination": "/tmp/x",
}


def test_equilibrage_rencontre_calcule_le_budget_avant_appel_llm(monkeypatch, fake_llm_factory):
    monkeypatch.setattr(
        "agents.encounter_balancer.get_llm",
        fake_llm_factory("2 gobelins (50 XP chacun) en éclaireurs."),
    )

    tache = {"id": "abc123", "titre": "Embuscade sur la route"}
    resultat = noeud_equilibrage_rencontre({"config": CONFIG_BASE}, tache, difficulte_cible="moyen")

    rencontre = resultat["rencontres"][0]
    assert rencontre["tache_id"] == "abc123"
    assert rencontre["difficulte_cible"] == "moyen"
    # budget pour 4 personnages niveau 3 : seuils (75,150,225,400) x4
    assert rencontre["budget"]["facile"] == 300
    assert rencontre["budget"]["moyen"] == 600
    assert "gobelins" in rencontre["description"]


def test_equilibrage_rencontre_prompt_contient_le_budget_calcule(monkeypatch):
    instance = FakeLLM("ok")
    monkeypatch.setattr("agents.encounter_balancer.get_llm", lambda role, temperature=0.8: instance)

    tache = {"id": "x", "titre": "Embuscade"}
    noeud_equilibrage_rencontre({"config": CONFIG_BASE}, tache, difficulte_cible="difficile")

    assert len(instance.appels) == 1
    prompt = instance.appels[0]
    assert "difficile" in prompt
    assert "600" in prompt          # budget moyen pour 4 x niveau 3
    assert "Embuscade" in prompt
