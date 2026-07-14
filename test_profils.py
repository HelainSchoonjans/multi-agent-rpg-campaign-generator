import json
from tests.conftest import FakeLLM
from adaptation.agents.profils import extraire_profil, noeud_profils

REPONSE_VALIDE = json.dumps({
    "nom": "Aldric",
    "objectifs": ["Réparer ses erreurs"],
    "relations": [{"avec": "Mira", "nature": "sœur"}],
    "peurs_ou_secrets": ["A démissionné après une bavure"],
    "fils_non_resolus": ["Le magistrat corrompu est toujours en poste"],
    "themes_personnels": ["rédemption"],
})


def test_extraire_profil_appelle_le_llm_et_parse_le_json(tmp_path, monkeypatch):
    llm = FakeLLM(REPONSE_VALIDE)
    monkeypatch.setattr("adaptation.agents.profils.get_llm", lambda role, temperature=0.2: llm)

    profil = extraire_profil("aldric", "Une biographie brute.", str(tmp_path))

    assert profil["nom"] == "Aldric"
    assert profil["fils_non_resolus"] == ["Le magistrat corrompu est toujours en poste"]
    assert len(llm.appels) == 1


def test_extraire_profil_utilise_le_cache_si_texte_inchange(tmp_path, monkeypatch):
    llm = FakeLLM(REPONSE_VALIDE)
    monkeypatch.setattr("adaptation.agents.profils.get_llm", lambda role, temperature=0.2: llm)

    extraire_profil("aldric", "Texte identique", str(tmp_path))
    extraire_profil("aldric", "Texte identique", str(tmp_path))

    assert len(llm.appels) == 1  # deuxième appel servi depuis le cache


def test_extraire_profil_invalide_le_cache_si_texte_modifie(tmp_path, monkeypatch):
    llm = FakeLLM(REPONSE_VALIDE)
    monkeypatch.setattr("adaptation.agents.profils.get_llm", lambda role, temperature=0.2: llm)

    extraire_profil("aldric", "Version 1", str(tmp_path))
    extraire_profil("aldric", "Version 2 très différente", str(tmp_path))

    assert len(llm.appels) == 2


def test_extraire_profil_gere_json_invalide(tmp_path, monkeypatch):
    llm = FakeLLM("réponse qui n'est pas du JSON")
    monkeypatch.setattr("adaptation.agents.profils.get_llm", lambda role, temperature=0.2: llm)

    profil = extraire_profil("seraphine", "Bio", str(tmp_path))

    assert profil["erreur_extraction"] is True


def test_noeud_profils_traite_tous_les_personnages(tmp_path, monkeypatch):
    llm = FakeLLM(REPONSE_VALIDE)
    monkeypatch.setattr("adaptation.agents.profils.get_llm", lambda role, temperature=0.2: llm)

    state = {
        "config": {"dossier_personnages": str(tmp_path)},
        "personnages_bruts": {"aldric": "bio A", "seraphine": "bio B"},
    }
    resultat = noeud_profils(state)

    assert len(resultat["profils_personnages"]) == 2
