"""Tests pour les reducers de CampagneState, en particulier merge_plan.

Le bug original : plan utilisait operator.add, qui empile les tâches au lieu
de les mettre à jour. merge_plan doit écraser les tâches existantes par id
pour que _prochaine_tache voie toujours le bon statut.
"""
from state import merge_plan


def _tache(id: str, statut: str, tentatives: int = 0) -> dict:
    return {"id": id, "titre": "T", "agent": "npc_generator",
            "statut": statut, "tentatives": tentatives, "resultat": None}


# ── Comportement de base ───────────────────────────────────────────────────────

def test_merge_plan_ecrase_statut_existant():
    """Une tâche déjà présente doit voir son statut mis à jour, pas dupliquée."""
    old = [_tache("t1", "a_faire")]
    updates = [_tache("t1", "fait")]
    result = merge_plan(old, updates)
    assert len(result) == 1
    assert result[0]["statut"] == "fait"


def test_merge_plan_ajoute_nouvelle_tache():
    """Une tâche absente de old doit être ajoutée."""
    old = [_tache("t1", "fait")]
    updates = [_tache("t2", "a_faire")]
    result = merge_plan(old, updates)
    assert len(result) == 2
    ids = {t["id"] for t in result}
    assert ids == {"t1", "t2"}


def test_merge_plan_preserve_les_taches_non_mises_a_jour():
    """Les tâches absentes de updates ne doivent pas être supprimées."""
    old = [_tache("t1", "fait"), _tache("t2", "a_faire"), _tache("t3", "a_faire")]
    updates = [_tache("t2", "fait")]
    result = merge_plan(old, updates)
    assert len(result) == 3
    by_id = {t["id"]: t for t in result}
    assert by_id["t1"]["statut"] == "fait"
    assert by_id["t2"]["statut"] == "fait"
    assert by_id["t3"]["statut"] == "a_faire"


def test_merge_plan_vide_retourne_updates():
    """Depuis un état vide, merge_plan doit simplement retourner les updates."""
    updates = [_tache("t1", "a_faire"), _tache("t2", "a_faire")]
    result = merge_plan([], updates)
    assert len(result) == 2


def test_merge_plan_updates_vide_retourne_old():
    """Sans mise à jour, le plan existant doit être retourné intact."""
    old = [_tache("t1", "a_faire")]
    result = merge_plan(old, [])
    assert result == old


# ── Régression : le bug de la boucle infinie ──────────────────────────────────

def test_merge_plan_pas_de_doublon_apres_verification():
    """Simule le cycle dispatch → verification : la tâche doit passer de
    a_faire à fait sans laisser de copie a_faire dans le plan."""
    # État initial : planificateur a créé deux tâches
    plan = [_tache("t1", "a_faire"), _tache("t2", "a_faire")]

    # Vérification réussie sur t1 — renvoie [tache_maj] comme le fait noeud_verification
    plan = merge_plan(plan, [_tache("t1", "fait")])

    a_faire = [t for t in plan if t["statut"] == "a_faire"]
    fait = [t for t in plan if t["statut"] == "fait"]

    assert len(a_faire) == 1 and a_faire[0]["id"] == "t2", \
        "t2 doit être la seule tâche restante"
    assert len(fait) == 1 and fait[0]["id"] == "t1", \
        "t1 doit apparaître une seule fois avec statut fait"
    assert len(plan) == 2, "aucun doublon ne doit exister"


def test_merge_plan_incremente_tentatives_correctement():
    """Le compteur tentatives doit refléter la dernière mise à jour, pas s'accumuler."""
    old = [_tache("t1", "a_faire", tentatives=0)]
    step1 = merge_plan(old, [_tache("t1", "echec_verification", tentatives=1)])
    step2 = merge_plan(step1, [_tache("t1", "echec_verification", tentatives=2)])
    step3 = merge_plan(step2, [_tache("t1", "echec_definitif", tentatives=3)])

    assert len(step3) == 1
    assert step3[0]["tentatives"] == 3
    assert step3[0]["statut"] == "echec_definitif"
