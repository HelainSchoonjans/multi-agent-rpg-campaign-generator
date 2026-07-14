from graph import (
    _prochaine_tache, _route_apres_verification, noeud_dispatch, construire_graphe,
)


def test_prochaine_tache_retourne_la_premiere_a_faire():
    plan = [
        {"id": "1", "statut": "fait"},
        {"id": "2", "statut": "a_faire"},
        {"id": "3", "statut": "a_faire"},
    ]
    tache = _prochaine_tache({"plan": plan})
    assert tache["id"] == "2"


def test_prochaine_tache_reprend_les_echecs_de_verification():
    plan = [{"id": "1", "statut": "echec_verification"}]
    tache = _prochaine_tache({"plan": plan})
    assert tache["id"] == "1"


def test_prochaine_tache_none_si_tout_est_fait():
    plan = [{"id": "1", "statut": "fait"}, {"id": "2", "statut": "echec_definitif"}]
    assert _prochaine_tache({"plan": plan}) is None


def test_route_apres_verification_dispatch_si_taches_en_attente():
    state = {"plan": [{"id": "1", "statut": "a_faire"}]}
    assert _route_apres_verification(state) == "dispatch"


def test_route_apres_verification_latex_si_tout_est_fait():
    state = {"plan": [{"id": "1", "statut": "fait"}]}
    assert _route_apres_verification(state) == "latex"


def test_route_apres_verification_replanifie_si_echecs_bloquants():
    state = {"plan": [{"id": "1", "statut": "echec_definitif"}]}
    assert _route_apres_verification(state) == "replanifier"


def test_dispatch_retourne_tache_courante_none_si_plan_vide():
    resultat = noeud_dispatch({"plan": []})
    assert resultat["tache_courante"] is None


def test_dispatch_appelle_le_bon_agent(monkeypatch):
    appels = []

    def faux_agent(state, tache):
        appels.append(tache["id"])
        return {"pnjs": [{"tache_id": tache["id"], "contenu": "..."}]}

    monkeypatch.setitem(__import__("graph").AGENT_POUR_ROLE, "npc_generator", faux_agent)

    state = {"plan": [{"id": "t1", "titre": "X", "agent": "npc_generator", "statut": "a_faire", "tentatives": 0}]}
    resultat = noeud_dispatch(state)

    assert appels == ["t1"]
    assert resultat["tache_courante"] == "t1"


def test_construire_graphe_compile_sans_appel_llm(tmp_path):
    # La construction du graphe (noeuds, arêtes, checkpointer SQLite) ne doit
    # jamais nécessiter de serveur Ollama actif.
    app = construire_graphe(str(tmp_path))
    assert app is not None
