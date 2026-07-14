import pytest
from adaptation.agents.intake import noeud_intake_adaptation

ETAT_SCRIPT1_FACTICE = {
    "config": {"univers": "Terre d'Ombre", "systeme": "D&D 5.0"},
    "arcs": [{"titre": "Arc 1", "resume": "Un début."}],
    "bible": {"arcs_resumes": ["Un début."]},
    "sessions": [], "pnjs": [{"titre": "Fenn", "contenu": "Un tavernier."}],
    "lieux": [], "rencontres": [], "recompenses": [],
}


def test_intake_leve_erreur_si_dossier_campagne_manquant():
    with pytest.raises(ValueError, match="dossier_campagne"):
        noeud_intake_adaptation({"config": {}})


def test_intake_leve_erreur_si_campagne_inexistante(tmp_path):
    with pytest.raises(ValueError):
        noeud_intake_adaptation({"config": {"dossier_campagne": str(tmp_path / "absent")}})


def test_intake_leve_erreur_si_entrees_manquantes(tmp_path, monkeypatch):
    import json
    dossier = tmp_path / "campagne"
    dossier.mkdir()
    (dossier / "campagne_config.json").write_text(json.dumps({"univers": "X"}), encoding="utf-8")
    # pas de dossier personnages/ ni sessions_jouees/

    with pytest.raises(ValueError, match="Entrées manquantes"):
        noeud_intake_adaptation({"config": {"dossier_campagne": str(dossier)}})


def test_intake_succes_charge_tout(dossier_campagne_valide, monkeypatch):
    monkeypatch.setattr(
        "adaptation.agents.intake._charger_etat_script1",
        lambda dossier_campagne: ETAT_SCRIPT1_FACTICE,
    )

    resultat = noeud_intake_adaptation({"config": {"dossier_campagne": str(dossier_campagne_valide)}})

    assert "aldric" in resultat["personnages_bruts"]
    assert "session_01_la_taverne" in resultat["sessions_jouees_brutes"]
    assert resultat["bible_campagne"]["config"]["univers"] == "Terre d'Ombre"
    assert resultat["contenu_existant"]["pnjs"][0]["titre"] == "Fenn"
    assert resultat["statut_global"] == "en_cours"


def test_intake_erreur_si_etat_script1_absent(dossier_campagne_valide, monkeypatch):
    def leve_erreur(dossier_campagne):
        raise ValueError("Aucun état de campagne trouvé pour ce dossier.")

    monkeypatch.setattr("adaptation.agents.intake._charger_etat_script1", leve_erreur)

    with pytest.raises(ValueError, match="Aucun état"):
        noeud_intake_adaptation({"config": {"dossier_campagne": str(dossier_campagne_valide)}})
