from graph import (
    _prochaine_tache, _route_apres_verification, noeud_dispatch, construire_graphe,
    MAX_ITERATIONS, _resoudre_agent, AGENT_POUR_ROLE,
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


# ── Fix 2 & 3 : iteration counter and MAX_ITERATIONS circuit breaker ──────────

def test_dispatch_incremente_iteration(monkeypatch):
    """noeud_dispatch doit incrémenter iteration à chaque appel."""
    def faux_agent(state, tache):
        return {"pnjs": [{"tache_id": tache["id"], "contenu": "x"}]}

    monkeypatch.setitem(__import__("graph").AGENT_POUR_ROLE, "npc_generator", faux_agent)

    state = {
        "plan": [{"id": "t1", "titre": "X", "agent": "npc_generator", "statut": "a_faire", "tentatives": 0}],
        "iteration": 3,
    }
    resultat = noeud_dispatch(state)
    assert resultat["iteration"] == 4


def test_dispatch_initialise_iteration_si_absente(monkeypatch):
    """iteration doit démarrer à 1 même si absente de l'état initial."""
    def faux_agent(state, tache):
        return {"pnjs": [{"tache_id": tache["id"], "contenu": "x"}]}

    monkeypatch.setitem(__import__("graph").AGENT_POUR_ROLE, "npc_generator", faux_agent)

    state = {
        "plan": [{"id": "t1", "titre": "X", "agent": "npc_generator", "statut": "a_faire", "tentatives": 0}],
    }
    resultat = noeud_dispatch(state)
    assert resultat["iteration"] == 1


def test_route_force_latex_si_max_iterations_atteint():
    """Le disjoncteur doit forcer 'latex' dès que iteration >= MAX_ITERATIONS,
    même s'il reste des tâches en attente."""
    state = {
        "plan": [{"id": "1", "statut": "a_faire"}],
        "iteration": MAX_ITERATIONS,
    }
    assert _route_apres_verification(state) == "latex"


def test_route_ne_force_pas_latex_avant_max_iterations():
    """Sous le seuil, le routage normal doit s'appliquer."""
    state = {
        "plan": [{"id": "1", "statut": "a_faire"}],
        "iteration": MAX_ITERATIONS - 1,
    }
    assert _route_apres_verification(state) == "dispatch"


# ── Fix : résolution des agents pipe-séparés ──────────────────────────────────

def test_resoudre_agent_role_simple():
    """Un rôle exact doit retourner directement la fonction correspondante."""
    assert _resoudre_agent("npc_generator") is AGENT_POUR_ROLE["npc_generator"]


def test_resoudre_agent_pipe_separe_prend_le_premier_connu():
    """Avec 'description|scenario_challenge', le premier rôle reconnu est utilisé."""
    fn = _resoudre_agent("description|scenario_challenge")
    assert fn is AGENT_POUR_ROLE["description"]


def test_resoudre_agent_pipe_separe_avec_espaces():
    """Les espaces autour du | ne doivent pas faire échouer la résolution."""
    fn = _resoudre_agent("scenario_challenge | loot_reward")
    assert fn is AGENT_POUR_ROLE["scenario_challenge"]


def test_resoudre_agent_role_inconnu_leve_keyerror():
    """Un rôle totalement inconnu doit lever KeyError."""
    import pytest
    with pytest.raises(KeyError):
        _resoudre_agent("agent_inexistant")


def test_dispatch_gere_agent_pipe_separe(monkeypatch):
    """noeud_dispatch doit exécuter la tâche même si agent contient un '|'."""
    appels = []

    def faux_agent(state, tache):
        appels.append(tache["id"])
        return {"lieux": [{"tache_id": tache["id"], "contenu": "x"}]}

    monkeypatch.setitem(AGENT_POUR_ROLE, "description", faux_agent)

    state = {
        "plan": [{"id": "t1", "titre": "X", "agent": "description|scenario_challenge",
                  "statut": "a_faire", "tentatives": 0}],
        "iteration": 0,
    }
    resultat = noeud_dispatch(state)
    assert appels == ["t1"]
    assert resultat["tache_courante"] == "t1"
