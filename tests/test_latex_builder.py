from agents.latex_builder import echapper_latex, noeud_construction_latex


def test_echapper_latex_caracteres_speciaux():
    assert echapper_latex("100% & réussite") == r"100\% \& réussite"
    assert echapper_latex("prix: $50") == r"prix: \$50"
    assert echapper_latex("") == ""
    assert echapper_latex(None) == ""


def test_echapper_latex_ne_double_pas_les_antislashs():
    resultat = echapper_latex("50% de chance")
    assert resultat.count("\\") == 1


def test_construction_latex_ecrit_le_fichier(tmp_path):
    dossier = tmp_path / "campagne"
    state = {
        "config": {"univers": "Terre d'Ombre", "systeme": "D&D 5.0", "dossier_destination": str(dossier)},
        "arcs": [{"titre": "Arc 1", "resume": "Un début simple."}],
        "sessions": [{"titre": "Session A", "contenu": "Contenu de session", "arc_titre": "Arc 1"}],
        "pnjs": [{"titre": "Fenn", "contenu": "Un tavernier."}],
        "lieux": [{"titre": "La taverne", "contenu": "Chaude et bruyante."}],
        "rencontres": [{"titre": "Embuscade", "difficulte_cible": "moyen", "description": "2 gobelins."}],
        "recompenses": [{"titre": "Butin", "contenu": "50 po."}],
    }

    resultat = noeud_construction_latex(state)

    chemin_tex = dossier / "latex" / "campagne.tex"
    assert chemin_tex.exists()
    contenu = chemin_tex.read_text(encoding="utf-8")
    assert "Terre d'Ombre" in contenu
    assert "Fenn" in contenu
    assert "La taverne" in contenu
    assert resultat["statut_global"] == "termine"
    assert resultat["bible"]["latex_genere"] is True
    # latexmk n'est pas forcément installé dans l'environnement de test ;
    # l'agent ne doit jamais planter pour autant.
    assert resultat["bible"]["latex_compile"] in (True, False)


def test_construction_latex_echappe_le_contenu_genere(tmp_path):
    dossier = tmp_path / "campagne"
    state = {
        "config": {"univers": "Test", "systeme": "D&D 5.0", "dossier_destination": str(dossier)},
        "arcs": [],
        "sessions": [],
        "pnjs": [{"titre": "PNJ %spécial%", "contenu": "Gagne 20% de plus & triche."}],
        "lieux": [], "rencontres": [], "recompenses": [],
    }
    noeud_construction_latex(state)
    contenu = (dossier / "latex" / "campagne.tex").read_text(encoding="utf-8")
    assert r"20\%" in contenu
    assert r"\&" in contenu
