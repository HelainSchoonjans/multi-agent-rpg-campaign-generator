"""Assemble le deep agent complet sous forme de StateGraph LangGraph.

Pattern plan/implémente/replanifie/vérifie :
  intake -> planificateur -> dispatch_tache -> [agent spécialisé] -> verification
      -> (tâches restantes ?) -> dispatch_tache
      -> (plan épuisé, tout vérifié ?) -> latex_builder -> END
      -> (échecs persistants ?) -> planificateur (replanification ciblée)

Le checkpointing SqliteSaver permet de relancer `main.py` après une
interruption : LangGraph reprend exactement au dernier noeud non terminé.
"""
from __future__ import annotations
import sqlite3
from pathlib import Path
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver

from state import CampagneState
from agents.intake import noeud_intake
from agents.planner import noeud_planificateur
from agents.encounter_balancer import noeud_equilibrage_rencontre
from agents.generation import (
    noeud_generation_pnj, noeud_generation_lieu,
    noeud_generation_scenario, noeud_generation_recompense,
)
from agents.verifier import noeud_verification
from agents.latex_builder import noeud_construction_latex

AGENT_POUR_ROLE = {
    "encounter_balancer": noeud_equilibrage_rencontre,
    "npc_generator": noeud_generation_pnj,
    "description": noeud_generation_lieu,
    "scenario_challenge": noeud_generation_scenario,
    "loot_reward": noeud_generation_recompense,
}


def _prochaine_tache(state: CampagneState) -> dict | None:
    for tache in state.get("plan", []):
        if tache["statut"] in ("a_faire", "echec_verification"):
            return tache
    return None


def noeud_dispatch(state: CampagneState) -> dict:
    tache = _prochaine_tache(state)
    if tache is None:
        return {"tache_courante": None}
    fn = AGENT_POUR_ROLE[tache["agent"]]
    resultat = fn(state, tache)
    resultat["tache_courante"] = tache["id"]
    return resultat


def noeud_verif_wrapper(state: CampagneState) -> dict:
    tache = next(t for t in state["plan"] if t["id"] == state["tache_courante"])
    return noeud_verification(state, tache)


def _route_apres_verification(state: CampagneState) -> str:
    en_attente = [t for t in state.get("plan", []) if t["statut"] in ("a_faire", "echec_verification")]
    echecs_definitifs = [t for t in state.get("plan", []) if t["statut"] == "echec_definitif"]
    if echecs_definitifs and not en_attente:
        # Trop d'échecs répétés sur certaines tâches -> on redemande un plan
        # (le planificateur verra les rapports_verification pour ajuster)
        return "replanifier"
    if en_attente:
        return "dispatch"
    return "latex"


def construire_graphe(dossier_checkpoint: str):
    graph = StateGraph(CampagneState)

    graph.add_node("intake", noeud_intake)
    graph.add_node("planificateur", noeud_planificateur)
    graph.add_node("dispatch", noeud_dispatch)
    graph.add_node("verification", noeud_verif_wrapper)
    graph.add_node("latex_builder", noeud_construction_latex)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "planificateur")
    graph.add_edge("planificateur", "dispatch")
    graph.add_edge("dispatch", "verification")
    graph.add_conditional_edges(
        "verification", _route_apres_verification,
        {"dispatch": "dispatch", "replanifier": "planificateur", "latex": "latex_builder"},
    )
    graph.add_edge("latex_builder", END)

    Path(dossier_checkpoint).mkdir(parents=True, exist_ok=True)
    db_path = str(Path(dossier_checkpoint) / "checkpoints.sqlite")
    conn = sqlite3.connect(db_path, check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    return graph.compile(checkpointer=checkpointer)
