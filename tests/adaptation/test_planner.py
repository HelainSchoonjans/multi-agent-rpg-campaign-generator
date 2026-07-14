from adaptation.agents.planner import noeud_planificateur_adaptation


def test_planificateur_une_tache_par_personnage():
    state = {
        "config": {"scenario_cible": None},
        "profils_personnages": [{"nom": "Aldric"}, {"nom": "Séraphine"}],
    }
    resultat = noeud_planificateur_adaptation(state)

    taches = resultat["plan"]
    assert len(taches) == 2
    assert all(t["agent"] == "hook_weaver" for t in taches)
    assert {t["personnage"] for t in taches} == {"Aldric", "Séraphine"}
    assert all(t["statut"] == "a_faire" for t in taches)


def test_planificateur_ajoute_tache_consequence_si_scenario_cible_et_choix(): 
    state = {
        "config": {"scenario_cible": "session_02.md"},
        "profils_personnages": [{"nom": "Aldric"}],
        "choix_extraits": [{"description": "..."}],
    }
    resultat = noeud_planificateur_adaptation(state)

    agents = [t["agent"] for t in resultat["plan"]]
    assert "choice_consequence" in agents
    assert len(resultat["plan"]) == 2


def test_planificateur_pas_de_tache_consequence_sans_choix_extraits():
    state = {
        "config": {"scenario_cible": "session_02.md"},
        "profils_personnages": [{"nom": "Aldric"}],
        "choix_extraits": [],
    }
    resultat = noeud_planificateur_adaptation(state)

    agents = [t["agent"] for t in resultat["plan"]]
    assert "choice_consequence" not in agents


def test_planificateur_ids_uniques():
    state = {
        "config": {"scenario_cible": None},
        "profils_personnages": [{"nom": "A"}, {"nom": "B"}, {"nom": "C"}],
    }
    resultat = noeud_planificateur_adaptation(state)
    ids = [t["id"] for t in resultat["plan"]]
    assert len(ids) == len(set(ids))
