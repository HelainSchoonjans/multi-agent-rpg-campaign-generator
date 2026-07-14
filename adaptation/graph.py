"""Graphe du script 2 (adaptation personnalisée).

  intake ─► profils ─► extraction_choix ─► planificateur ─► dispatch ─► verification ─┬─► dispatch (tâche suivante)
                                                                                        └─► ecriture_propositions ─► FIN

Contrairement au script 1, le plan est ici déterministe (une tâche par
personnage + une tâche de conséquences) donc il n'y a pas de replanification
LLM : les échecs définitifs sont simplement omis du document final plutôt que
de bloquer le pipeline.

Checkpoint séparé de celui du script 1 (fichier distinct dans le même dossier
de campagne), avec un thread_id qui inclut le scénario ciblé : relancer la
même commande reprend l'analyse de CE scénario précis là où elle s'est arrêtée.
"""
from __future__ import annotations
import sqlite3
from pathlib import Path
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver

from adaptation.state import AdaptationState
from adaptation.agents.intake import noeud_intake_adaptation
from adaptation.agents.profils import noeud_profils
from adaptation.agents.choix_extraction import noeud_extraction_choix
from adaptation.agents.planner import noeud_planificateur_adaptation
from adaptation.agents.hook_weaver import noeud_hook_weaver
from adaptation.agents.choice_consequence import noeud_choice_consequence
from adaptation.agents.verifier import noeud_verification_adaptation
from adaptation.agents.proposal_writer import noeud_ecriture_propositions

AGENT_POUR_ROLE = {
    "hook_weaver": noeud_hook_weaver,
    "choice_consequence": noeud_choice_consequence,
}


def _prochaine_tache(state: AdaptationState) -> dict | None:
    for t in state.get("plan", []):
        if t["statut"] in ("a_faire", "echec_verification"):
            return t
    return None


def noeud_dispatch(state: AdaptationState) -> dict:
    tache = _prochaine_tache(state)
    if tache is None:
        return {"tache_courante": None}
    resultat = AGENT_POUR_ROLE[tache["agent"]](state, tache)
    resultat["tache_courante"] = tache["id"]
    return resultat


def noeud_verif_wrapper(state: AdaptationState) -> dict:
    tache = next(t for t in state["plan"] if t["id"] == state["tache_courante"])
    return noeud_verification_adaptation(state, tache)


def _route_apres_verification(state: AdaptationState) -> str:
    en_attente = [t for t in state.get("plan", []) if t["statut"] in ("a_faire", "echec_verification")]
    echecs_definitifs = [t for t in state.get("plan", []) if t["statut"] == "echec_definitif"]
    if en_attente:
        return "dispatch"
    if echecs_definitifs:
        # Toutes les tâches en attente sont épuisées mais certaines ont
        # définitivement échoué : on écrit quand même les propositions
        # valides plutôt que de bloquer indéfiniment.
        return "ecriture"
    return "ecriture"


def construire_graphe_adaptation(dossier_campagne: str, scenario_cible: str | None):
    graph = StateGraph(AdaptationState)

    graph.add_node("intake", noeud_intake_adaptation)
    graph.add_node("profils", noeud_profils)
    graph.add_node("extraction_choix", noeud_extraction_choix)
    graph.add_node("planificateur", noeud_planificateur_adaptation)
    graph.add_node("dispatch", noeud_dispatch)
    graph.add_node("verification", noeud_verif_wrapper)
    graph.add_node("ecriture", noeud_ecriture_propositions)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "profils")
    graph.add_edge("profils", "extraction_choix")
    graph.add_edge("extraction_choix", "planificateur")
    graph.add_edge("planificateur", "dispatch")
    graph.add_edge("dispatch", "verification")
    graph.add_conditional_edges(
        "verification", _route_apres_verification,
        {"dispatch": "dispatch", "ecriture": "ecriture"},
    )
    graph.add_edge("ecriture", END)

    checkpoint_path = str(Path(dossier_campagne) / "adaptation_checkpoints.sqlite")
    conn = sqlite3.connect(checkpoint_path, check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    return graph.compile(checkpointer=checkpointer)
