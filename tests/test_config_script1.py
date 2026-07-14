import json
import pytest
from pydantic import ValidationError

from config import CampagneConfig, detecter_reprise, CHAMPS_OBLIGATOIRES


def test_campagne_config_valide(tmp_path):
    cfg = CampagneConfig(
        univers="Test", niveau_min=1, niveau_max=5,
        nb_joueurs=4, longueur_sessions=6, dossier_destination=str(tmp_path),
    )
    assert cfg.systeme == "D&D 5.0"  # valeur par défaut


def test_campagne_config_rejette_niveau_hors_plage(tmp_path):
    with pytest.raises(ValidationError):
        CampagneConfig(
            univers="Test", niveau_min=0, niveau_max=25,
            nb_joueurs=4, longueur_sessions=6, dossier_destination=str(tmp_path),
        )


def test_sauvegarder_ecrit_le_json(tmp_path):
    dossier = tmp_path / "campagne"
    cfg = CampagneConfig(
        univers="Test", niveau_min=1, niveau_max=5,
        nb_joueurs=4, longueur_sessions=6, dossier_destination=str(dossier),
    )
    cfg.sauvegarder()
    chemin = dossier / "campagne_config.json"
    assert chemin.exists()
    data = json.loads(chemin.read_text(encoding="utf-8"))
    assert data["univers"] == "Test"


def test_detecter_reprise_dossier_absent(tmp_path):
    assert detecter_reprise(str(tmp_path / "inexistant")) is None


def test_detecter_reprise_sans_config(tmp_path):
    dossier = tmp_path / "vide"
    dossier.mkdir()
    assert detecter_reprise(str(dossier)) is None


def test_detecter_reprise_avec_config_et_artefacts(tmp_path):
    dossier = tmp_path / "campagne"
    cfg = CampagneConfig(
        univers="Test", niveau_min=1, niveau_max=5,
        nb_joueurs=4, longueur_sessions=6, dossier_destination=str(dossier),
    )
    cfg.sauvegarder()

    (dossier / "arcs").mkdir()
    (dossier / "arcs" / "arc1.md").write_text("contenu", encoding="utf-8")

    reprise = detecter_reprise(str(dossier))
    assert reprise is not None
    assert reprise["config"]["univers"] == "Test"
    assert reprise["artefacts"]["arcs"] == ["arc1.md"]
    assert reprise["artefacts"]["latex_genere"] is False


def test_champs_obligatoires_couvre_les_champs_requis():
    # Garde-fou : si un champ requis est ajouté au modèle sans mettre à jour
    # la liste, l'IntakeAgent ne le détecterait plus comme manquant.
    for champ in CHAMPS_OBLIGATOIRES:
        assert champ in CampagneConfig.model_fields
