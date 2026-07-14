import json
from agents.planner import noeud_planificateur

CONFIG_BASE = {
    "systeme": "D&D 5.0", "univers": "Test", "niveau_min": 1, "niveau_max": 5,
    "nb_joueurs": 4, "longueur_sessions": 6, "dossier_destination": "/tmp/x",
}


def test_planificateur_parse_json_valide(monkeypatch, fake_llm_factory):
    reponse_llm = json.dumps({
        "arcs": [{"titre": "Arc 1", "resume": "Un début.", "sessions_estimees": 2}],
        "taches": [
            {"titre": "Créer le PNJ du village", "agent": "npc_generator"},
            {"titre": "Décrire la place centrale", "agent": "description"},
        ],
    })
    monkeypatch.setattr("agents.planner.get_llm", fake_llm_factory(reponse_llm))

    resultat = noeud_planificateur({"config": CONFIG_BASE})

    assert len(resultat["arcs"]) == 1
    assert len(resultat["plan"]) == 2
    assert resultat["plan"][0]["agent"] == "npc_generator"
    assert resultat["plan"][0]["statut"] == "a_faire"
    assert resultat["plan"][0]["tentatives"] == 0
    assert resultat["bible"]["arcs_resumes"] == ["Un début."]
    # chaque tâche a un id unique
    assert resultat["plan"][0]["id"] != resultat["plan"][1]["id"]


def test_planificateur_gere_json_invalide(monkeypatch, fake_llm_factory):
    monkeypatch.setattr("agents.planner.get_llm", fake_llm_factory("ceci n'est pas du JSON"))

    resultat = noeud_planificateur({"config": CONFIG_BASE})

    assert resultat["rapports_verification"][0]["ok"] is False
    assert "plan" not in resultat
    assert resultat["statut_global"] == "en_cours"
