"""VerifierAgent — coeur de la boucle plan/implémente/replanifie.

Après chaque tâche exécutée par un agent spécialisé, ce noeud :
1. vérifie la continuité (ContinuityAgent) contre la bible de campagne,
2. vérifie la variété (VarietyCheckerAgent) contre les contenus déjà produits,
3. marque la tâche "fait" si tout est OK, ou "echec_verification" sinon
   (avec incrément de `tentatives` — au-delà de 3 échecs, la tâche est
   escaladée pour reformulation manuelle plutôt que boucler indéfiniment).
"""
from __future__ import annotations
from agents.continuite_variete import verifier_continuite, verifier_variete
from state import CampagneState

MAX_TENTATIVES = 3


def _dernier_contenu_pour_tache(state: CampagneState, tache_id: str) -> str | None:
    for collection in ("rencontres", "pnjs", "lieux", "sessions", "recompenses"):
        for item in state.get(collection, []):
            if item.get("tache_id") == tache_id:
                return item.get("contenu") or item.get("description")
    return None


def _tous_contenus_existants(state: CampagneState, sauf_tache_id: str) -> list[str]:
    contenus = []
    for collection in ("rencontres", "pnjs", "lieux", "sessions", "recompenses"):
        for item in state.get(collection, []):
            if item.get("tache_id") != sauf_tache_id:
                contenus.append(item.get("contenu") or item.get("description") or "")
    return contenus


def noeud_verification(state: CampagneState, tache: dict) -> dict:
    contenu = _dernier_contenu_pour_tache(state, tache["id"])
    if contenu is None:
        rapport = {"tache_id": tache["id"], "ok": False, "raison": "aucun contenu produit"}
        return _issue(tache, rapport)

    ok_continuite, detail_continuite = verifier_continuite(state.get("bible", {}), contenu)
    if not ok_continuite:
        rapport = {"tache_id": tache["id"], "ok": False, "raison": f"continuité: {detail_continuite}"}
        return _issue(tache, rapport)

    ok_variete, similarite = verifier_variete(contenu, _tous_contenus_existants(state, tache["id"]))
    if not ok_variete:
        rapport = {"tache_id": tache["id"], "ok": False, "raison": f"trop similaire (score={similarite:.2f})"}
        return _issue(tache, rapport)

    tache_maj = {**tache, "statut": "fait"}
    return {
        "plan": [tache_maj],
        "rapports_verification": [{"tache_id": tache["id"], "ok": True}],
    }


def _issue(tache: dict, rapport: dict) -> dict:
    tentatives = tache["tentatives"] + 1
    statut = "echec_verification" if tentatives < MAX_TENTATIVES else "echec_definitif"
    tache_maj = {**tache, "statut": statut, "tentatives": tentatives}
    return {"plan": [tache_maj], "rapports_verification": [rapport]}
