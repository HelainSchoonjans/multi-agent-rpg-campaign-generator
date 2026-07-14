import json
import time
from adaptation.appliquer import (
    extraire_cibles, trouver_derniere_proposition, charger_propositions,
    charger_adaptations_appliquees, sauvegarder_adaptations_appliquees,
    lister_pour_selection,
)


def test_extraire_cibles_une_puce():
    proposition = {
        "contenu": "- [Cible: Le magistrat Orven] Il connaît la sœur d'Aldric.",
        "personnage": "Aldric", "type": "lien_personnel", "titre": "T",
    }
    cibles = extraire_cibles(proposition)
    assert len(cibles) == 1
    assert cibles[0]["cible"] == "Le magistrat Orven"
    assert "sœur d'Aldric" in cibles[0]["note"]
    assert cibles[0]["personnage"] == "Aldric"


def test_extraire_cibles_plusieurs_puces():
    proposition = {
        "contenu": (
            "- [Cible: PNJ A] Modification 1.\n"
            "- [Cible: PNJ B] Modification 2.\n"
        ),
        "personnage": None, "type": "consequence_choix", "titre": "T",
    }
    cibles = extraire_cibles(proposition)
    assert len(cibles) == 2
    assert cibles[0]["cible"] == "PNJ A"
    assert cibles[1]["cible"] == "PNJ B"


def test_extraire_cibles_accepte_asterisque_comme_puce():
    proposition = {"contenu": "* [Cible: X] Une note.", "personnage": None, "type": "t", "titre": "T"}
    cibles = extraire_cibles(proposition)
    assert cibles[0]["cible"] == "X"


def test_extraire_cibles_filet_de_securite_sans_format_attendu():
    proposition = {"contenu": "Du texte libre sans balise de cible.", "personnage": None, "type": "t", "titre": "T"}
    cibles = extraire_cibles(proposition)
    assert len(cibles) == 1
    assert "non identifiée" in cibles[0]["cible"]


def test_trouver_derniere_proposition_prend_la_plus_recente(tmp_path):
    import os
    ancien = tmp_path / "proposition_20260101_1000.json"
    ancien.write_text("[]", encoding="utf-8")
    recent = tmp_path / "proposition_20260102_1000.json"
    recent.write_text("[]", encoding="utf-8")

    # mtime explicite plutôt qu'un sleep() : certains systèmes de fichiers
    # n'ont qu'une résolution à la seconde, ce qui rendrait le test flaky.
    maintenant = time.time()
    os.utime(ancien, (maintenant - 100, maintenant - 100))
    os.utime(recent, (maintenant, maintenant))

    trouve = trouver_derniere_proposition(str(tmp_path))
    assert trouve == recent


def test_charger_propositions(tmp_path):
    chemin = tmp_path / "proposition_x.json"
    chemin.write_text(json.dumps([{"tache_id": "t1"}]), encoding="utf-8")
    assert charger_propositions(str(chemin)) == [{"tache_id": "t1"}]


def test_sauvegarder_adaptations_appliquees_dedoublonne(tmp_path):
    dossier_campagne = tmp_path
    nouvelles = [{"cible": "X", "note": "Une note.", "personnage": None, "type": "t", "titre_proposition": "T"}]

    sauvegarder_adaptations_appliquees(str(dossier_campagne), nouvelles)
    resultat = sauvegarder_adaptations_appliquees(str(dossier_campagne), nouvelles)  # même contenu, deux fois

    assert len(resultat) == 1


def test_sauvegarder_adaptations_appliquees_ajoute_les_nouvelles(tmp_path):
    dossier_campagne = tmp_path
    sauvegarder_adaptations_appliquees(str(dossier_campagne), [{"cible": "X", "note": "N1"}])
    resultat = sauvegarder_adaptations_appliquees(str(dossier_campagne), [{"cible": "Y", "note": "N2"}])

    assert len(resultat) == 2
    assert {a["cible"] for a in resultat} == {"X", "Y"}


def test_charger_adaptations_appliquees_vide_si_absent(tmp_path):
    assert charger_adaptations_appliquees(str(tmp_path)) == []


def test_lister_pour_selection_aplati_toutes_les_propositions(capsys):
    propositions = [
        {"contenu": "- [Cible: A] Note A.", "personnage": "Aldric", "type": "lien_personnel", "titre": "T1"},
        {"contenu": "- [Cible: B] Note B.\n- [Cible: C] Note C.", "personnage": None, "type": "consequence_choix", "titre": "T2"},
    ]
    items = lister_pour_selection(propositions)
    assert len(items) == 3
    assert [i["cible"] for i in items] == ["A", "B", "C"]
