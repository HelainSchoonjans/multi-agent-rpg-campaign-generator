import json
from adaptation.agents.proposal_writer import noeud_ecriture_propositions


def test_ecriture_propositions_cree_les_fichiers(tmp_path):
    dossier_propositions = tmp_path / "propositions"
    state = {
        "config": {"scenario_cible": "session_02.md", "dossier_propositions": str(dossier_propositions)},
        "bible_campagne": {"config": {"univers": "Terre d'Ombre", "systeme": "D&D 5.0"}},
        "propositions": [
            {"tache_id": "t1", "type": "lien_personnel", "personnage": "Aldric",
             "titre": "Tisser des liens pour Aldric", "contenu": "- [Cible: X] ..."},
            {"tache_id": "t2", "type": "consequence_choix", "personnage": None,
             "titre": "Conséquences", "contenu": "- [Cible: Y] ..."},
        ],
    }

    resultat = noeud_ecriture_propositions(state)

    fichiers_md = list(dossier_propositions.glob("proposition_*.md"))
    fichiers_json = list(dossier_propositions.glob("proposition_*.json"))
    assert len(fichiers_md) == 1
    assert len(fichiers_json) == 1

    contenu_md = fichiers_md[0].read_text(encoding="utf-8")
    assert "Terre d'Ombre" in contenu_md
    assert "session_02.md" in contenu_md
    assert "Tisser des liens pour Aldric" in contenu_md
    assert "Conséquences" in contenu_md

    contenu_json = json.loads(fichiers_json[0].read_text(encoding="utf-8"))
    assert len(contenu_json) == 2
    assert resultat["statut_global"] == "termine"


def test_ecriture_propositions_ignore_les_propositions_vides(tmp_path):
    dossier_propositions = tmp_path / "propositions"
    state = {
        "config": {"scenario_cible": None, "dossier_propositions": str(dossier_propositions)},
        "bible_campagne": {"config": {"univers": "Test", "systeme": "D&D 5.0"}},
        "propositions": [{"tache_id": "t1", "type": "lien_personnel", "personnage": "X", "titre": "T", "contenu": ""}],
    }
    noeud_ecriture_propositions(state)

    fichiers_json = list(dossier_propositions.glob("proposition_*.json"))
    contenu_json = json.loads(fichiers_json[0].read_text(encoding="utf-8"))
    assert contenu_json == []


def test_ecriture_propositions_separe_bien_les_deux_sections(tmp_path):
    dossier_propositions = tmp_path / "propositions"
    state = {
        "config": {"scenario_cible": None, "dossier_propositions": str(dossier_propositions)},
        "bible_campagne": {"config": {"univers": "Test", "systeme": "D&D 5.0"}},
        "propositions": [
            {"tache_id": "t1", "type": "lien_personnel", "personnage": "Aldric", "titre": "Lien Aldric", "contenu": "contenu A"},
        ],
    }
    noeud_ecriture_propositions(state)
    contenu_md = list(dossier_propositions.glob("proposition_*.md"))[0].read_text(encoding="utf-8")

    assert "Aucune proposition dans cette catégorie." in contenu_md  # section conséquences vide
    assert "Lien Aldric" in contenu_md
