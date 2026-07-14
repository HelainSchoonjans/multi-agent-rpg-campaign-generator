import json
from tests.conftest import FakeLLM
from adaptation.agents.choix_extraction import extraire_choix, noeud_extraction_choix

REPONSE_VALIDE = json.dumps({
    "choix": [
        {
            "description": "Voler le fragment de grimoire plutôt que livrer la cargaison intacte",
            "consequence_immediate_observee": "Old Fenn se méfie du groupe",
            "personnages_impliques": ["Séraphine"],
        }
    ]
})


def test_extraire_choix_parse_et_tague_la_session(tmp_path, monkeypatch):
    llm = FakeLLM(REPONSE_VALIDE)
    monkeypatch.setattr("adaptation.agents.choix_extraction.get_llm", lambda role, temperature=0.1: llm)

    choix = extraire_choix("session_02", "Compte-rendu brut...", str(tmp_path))

    assert len(choix) == 1
    assert choix[0]["session"] == "session_02"
    assert "grimoire" in choix[0]["description"]


def test_extraire_choix_cache(tmp_path, monkeypatch):
    llm = FakeLLM(REPONSE_VALIDE)
    monkeypatch.setattr("adaptation.agents.choix_extraction.get_llm", lambda role, temperature=0.1: llm)

    extraire_choix("s1", "texte", str(tmp_path))
    extraire_choix("s1", "texte", str(tmp_path))

    assert len(llm.appels) == 1


def test_extraire_choix_json_invalide_retourne_liste_vide(tmp_path, monkeypatch):
    llm = FakeLLM("pas du json")
    monkeypatch.setattr("adaptation.agents.choix_extraction.get_llm", lambda role, temperature=0.1: llm)

    assert extraire_choix("s1", "texte", str(tmp_path)) == []


def test_extraire_choix_aucun_choix_notable(tmp_path, monkeypatch):
    llm = FakeLLM(json.dumps({"choix": []}))
    monkeypatch.setattr("adaptation.agents.choix_extraction.get_llm", lambda role, temperature=0.1: llm)

    assert extraire_choix("s1", "texte", str(tmp_path)) == []


def test_noeud_extraction_choix_avec_scenario_cible(tmp_path, monkeypatch):
    llm = FakeLLM(REPONSE_VALIDE)
    monkeypatch.setattr("adaptation.agents.choix_extraction.get_llm", lambda role, temperature=0.1: llm)

    state = {
        "config": {"dossier_sessions_jouees": str(tmp_path), "scenario_cible": "session_02_le_marche_noir.md"},
        "sessions_jouees_brutes": {
            "session_01_la_taverne": "...",
            "session_02_le_marche_noir": "...",
        },
    }
    resultat = noeud_extraction_choix(state)

    # un seul appel LLM : uniquement pour la session ciblée
    assert len(llm.appels) == 1
    assert len(resultat["choix_extraits"]) == 1


def test_noeud_extraction_choix_sans_scenario_cible_traite_tout(tmp_path, monkeypatch):
    llm = FakeLLM(REPONSE_VALIDE)
    monkeypatch.setattr("adaptation.agents.choix_extraction.get_llm", lambda role, temperature=0.1: llm)

    state = {
        "config": {"dossier_sessions_jouees": str(tmp_path), "scenario_cible": None},
        "sessions_jouees_brutes": {"session_01": "...", "session_02": "..."},
    }
    resultat = noeud_extraction_choix(state)

    assert len(llm.appels) == 2
    assert len(resultat["choix_extraits"]) == 2


def test_noeud_extraction_choix_scenario_cible_introuvable(tmp_path):
    state = {
        "config": {"dossier_sessions_jouees": str(tmp_path), "scenario_cible": "absent.md"},
        "sessions_jouees_brutes": {"session_01": "..."},
    }
    resultat = noeud_extraction_choix(state)
    assert resultat["choix_extraits"] == []
