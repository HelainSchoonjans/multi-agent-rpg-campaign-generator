from adaptation.graph import _prochaine_tache, _route_apres_verification, construire_graphe_adaptation


def test_prochaine_tache_adaptation():
    plan = [{"id": "1", "statut": "fait"}, {"id": "2", "statut": "a_faire"}]
    tache = _prochaine_tache({"plan": plan})
    assert tache["id"] == "2"


def test_route_apres_verification_dispatch_si_en_attente():
    assert _route_apres_verification({"plan": [{"id": "1", "statut": "a_faire"}]}) == "dispatch"


def test_route_apres_verification_ecriture_si_tout_fait():
    assert _route_apres_verification({"plan": [{"id": "1", "statut": "fait"}]}) == "ecriture"


def test_route_apres_verification_ecriture_meme_avec_echecs_definitifs():
    # contrairement au script 1, pas de replan : les échecs définitifs sont
    # simplement omis du document final plutôt que de bloquer le pipeline
    state = {"plan": [{"id": "1", "statut": "echec_definitif"}, {"id": "2", "statut": "fait"}]}
    assert _route_apres_verification(state) == "ecriture"


def test_construire_graphe_adaptation_compile_sans_llm(tmp_path):
    app = construire_graphe_adaptation(str(tmp_path), scenario_cible=None)
    assert app is not None
