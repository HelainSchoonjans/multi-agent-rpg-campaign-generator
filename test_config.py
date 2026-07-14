import pytest
from adaptation.config import AdaptationConfig, valider_campagne_existante, lister_fichiers_manquants


def test_valider_campagne_existante_leve_erreur_si_dossier_absent(tmp_path):
    with pytest.raises(ValueError, match="campagne_config.json"):
        valider_campagne_existante(str(tmp_path / "inexistant"))


def test_valider_campagne_existante_leve_erreur_sans_config(tmp_path):
    dossier = tmp_path / "vide"
    dossier.mkdir()
    with pytest.raises(ValueError):
        valider_campagne_existante(str(dossier))


def test_valider_campagne_existante_ok(dossier_campagne_valide):
    config = valider_campagne_existante(str(dossier_campagne_valide))
    assert config["univers"] == "Ruines de l'ancien empire"


def test_adaptation_config_deduit_les_dossiers_par_defaut(tmp_path):
    cfg = AdaptationConfig(dossier_campagne=str(tmp_path))
    assert cfg.dossier_personnages == str(tmp_path / "personnages")
    assert cfg.dossier_sessions_jouees == str(tmp_path / "sessions_jouees")
    assert cfg.dossier_propositions == str(tmp_path / "propositions")


def test_adaptation_config_respecte_les_dossiers_explicites(tmp_path):
    cfg = AdaptationConfig(
        dossier_campagne=str(tmp_path),
        dossier_personnages=str(tmp_path / "autres_personnages"),
    )
    assert cfg.dossier_personnages == str(tmp_path / "autres_personnages")
    # les dossiers non précisés restent déduits normalement
    assert cfg.dossier_sessions_jouees == str(tmp_path / "sessions_jouees")


def test_lister_fichiers_manquants_tout_present(dossier_campagne_valide):
    cfg = AdaptationConfig(dossier_campagne=str(dossier_campagne_valide))
    assert lister_fichiers_manquants(cfg) == []


def test_lister_fichiers_manquants_signale_personnages_absents(tmp_path):
    dossier = tmp_path / "campagne"
    dossier.mkdir()
    (dossier / "sessions_jouees").mkdir()
    (dossier / "sessions_jouees" / "s1.md").write_text("...", encoding="utf-8")

    cfg = AdaptationConfig(dossier_campagne=str(dossier))
    problemes = lister_fichiers_manquants(cfg)
    assert any("personnages" in p for p in problemes)


def test_lister_fichiers_manquants_signale_scenario_cible_introuvable(dossier_campagne_valide):
    cfg = AdaptationConfig(
        dossier_campagne=str(dossier_campagne_valide),
        scenario_cible="session_inexistante.md",
    )
    problemes = lister_fichiers_manquants(cfg)
    assert any("scenario_cible" in p for p in problemes)
