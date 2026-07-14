"""VerifierAgent (adaptation) — même logique que le script 1, réutilisée :
1. continuité contre la bible de la campagne existante,
2. variété contre les autres propositions déjà générées dans CE run
   (éviter que deux personnages se voient proposer le même PNJ comme lien).
"""
from __future__ import annotations
from agents.continuite_variete import verifier_continuite, verifier_variete  # script 1
from adaptation.state import AdaptationState

MAX_TENTATIVES = 3


def _contenu_pour_tache(state: AdaptationState, tache_id: str) -> str | None:
    for p in state.get("propositions", []):
        if p.get("tache_id") == tache_id:
            return p.get("contenu")
    return None


def _autres_contenus(state: AdaptationState, sauf_tache_id: str) -> list[str]:
    return [p["contenu"] for p in state.get("propositions", []) if p.get("tache_id") != sauf_tache_id]


def noeud_verification_adaptation(state: AdaptationState, tache: dict) -> dict:
    contenu = _contenu_pour_tache(state, tache["id"])
    if contenu is None:
        # Cas normal pour choice_consequence si aucun choix marquant n'a été trouvé
        tache_maj = {**tache, "statut": "fait"}
        return {"plan": [tache_maj], "rapports_verification": [{"tache_id": tache["id"], "ok": True, "raison": "rien à proposer"}]}

    bible = state.get("bible_campagne", {}).get("bible", {})
    ok_continuite, detail = verifier_continuite(bible, contenu)
    if not ok_continuite:
        return _issue(tache, {"tache_id": tache["id"], "ok": False, "raison": f"continuité: {detail}"})

    ok_variete, similarite = verifier_variete(contenu, _autres_contenus(state, tache["id"]))
    if not ok_variete:
        return _issue(tache, {"tache_id": tache["id"], "ok": False, "raison": f"proposition trop similaire à une autre (score={similarite:.2f})"})

    tache_maj = {**tache, "statut": "fait"}
    return {"plan": [tache_maj], "rapports_verification": [{"tache_id": tache["id"], "ok": True}]}


def _issue(tache: dict, rapport: dict) -> dict:
    tentatives = tache["tentatives"] + 1
    statut = "echec_verification" if tentatives < MAX_TENTATIVES else "echec_definitif"
    return {"plan": [{**tache, "statut": statut, "tentatives": tentatives}], "rapports_verification": [rapport]}
