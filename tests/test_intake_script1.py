import pytest
from agents.intake import noeud_intake


def test_intake_leve_erreur_si_dossier_manquant():
    with pytest.raises(ValueError, match="dossier_destination"):
        noeud_intake({"config": {}})


def test_intake_leve_erreur_si_champs_manquants(tmp_path):
    state = {"config": {"dossier_destination": str(tmp_path / "nouvelle")}}
    with pytest.raises(ValueError, match="Informations manquantes"):
        noeud_intake(state)


def test_intake_premiere_iteration_succes(tmp_path):
    dossier = tmp_path / "nouvelle_campagne"
    state = {
        "config": {
            "dossier_destination": str(dossier),
            "univers": "Test",
            "systeme": "D&D 5.0",
            "niveau_min": 1,
            "niveau_max": 5,
            "nb_joueurs": 4,
            "longueur_sessions": 6,
        }
    }
    resultat = noeud_intake(state)
    assert resultat["config"]["univers"] == "Test"
    assert resultat["bible"]["reprise_detectee"] is False
    assert (dossier / "campagne_config.json").exists()


def test_intake_reprise_fusionne_avec_config_existante(tmp_path):
    dossier = tmp_path / "campagne"
    premiere_config = {
        "dossier_destination": str(dossier),
        "univers": "Univers original",
        "systeme": "D&D 5.0",
        "niveau_min": 1,
        "niveau_max": 5,
        "nb_joueurs": 4,
        "longueur_sessions": 6,
    }
    noeud_intake({"config": premiere_config})

    # deuxième lancement : seul dossier_destination est refourni explicitement
    resultat = noeud_intake({"config": {"dossier_destination": str(dossier)}})
    assert resultat["bible"]["reprise_detectee"] is True
    assert resultat["config"]["univers"] == "Univers original"


def test_intake_reprise_erreur_si_champs_toujours_manquants(tmp_path):
    # simule un campagne_config.json corrompu ou incomplet écrit par un tiers
    dossier = tmp_path / "campagne_incomplete"
    dossier.mkdir()
    import json
    (dossier / "campagne_config.json").write_text(
        json.dumps({"dossier_destination": str(dossier), "univers": "X"}), encoding="utf-8"
    )
    with pytest.raises(ValueError):
        noeud_intake({"config": {"dossier_destination": str(dossier)}})
