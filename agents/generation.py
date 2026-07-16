"""Agents de génération de contenu narratif. Regroupés dans un seul fichier
car ils partagent la même mécanique (prompt + écriture dans le state) — à
séparer si leurs prompts grossissent beaucoup.
"""
from __future__ import annotations
from agents.base import get_llm
from state import CampagneState

PROMPT_PNJ = """Système {systeme}, univers {univers}. Crée un PNJ pour la tâche
"{titre_tache}". Donne : nom, apparence, personnalité, motivation, secret,
et lien avec l'intrigue en cours (contexte : {contexte_bible}).
Plutôt que des statistiques détaillées décrit le personnage ou monstre de manière à ce que le mj puisse le créer/consulter dans les livres de référence 
Exemple: Alric, Humain voleur de niveau 3 et dague de maître ou Sbluluth, illithid intriguant"""

PROMPT_LIEU = """Système {systeme}, univers {univers}. Décris un lieu/une salle
pour la tâche "{titre_tache}". Rédige une description en un paragraphe destinée à être lue aux joueurs. Pour le mj décrit un élément
interactif ou un danger caché, et un accroche pour la suite de l'aventure.
Contexte de continuité à respecter : {contexte_bible}"""

PROMPT_SCENARIO = """Système {systeme}, univers {univers}. Conçois un défi ou
scénario pour la tâche "{titre_tache}" (personnages niveau {niveau_min}-{niveau_max}).
Ce ne doit PAS être un simple combat redondant avec ce qui existe déjà : {dejafait}
Propose une accroche, un obstacle central (social, exploration, énigme ou mixte),
et 2 façons différentes de le résoudre."""

PROMPT_RECOMPENSE = """Système {systeme}. Personnages niveau {niveau_min}-{niveau_max}.
Propose des récompenses (objets magiques, or, réputation) adaptées pour la tâche
"{titre_tache}", sans déséquilibrer la puissance du groupe à ce niveau."""


def _invoke(role: str, prompt_tpl: str, state: CampagneState, tache: dict, extra: dict | None = None) -> str:
    cfg = state["config"]
    contexte_bible = state.get("bible", {}).get("arcs_resumes", [])
    dejafait = [s.get("resume", "") for s in state.get("scenarios", [])] if "scenarios" in state else []
    llm = get_llm(role)
    prompt = prompt_tpl.format(
        **cfg, titre_tache=tache["titre"],
        contexte_bible=contexte_bible, dejafait=dejafait,
        **(extra or {}),
    )
    return llm.invoke(prompt).content


def noeud_generation_pnj(state: CampagneState, tache: dict) -> dict:
    contenu = _invoke("npc_generator", PROMPT_PNJ, state, tache)
    return {"pnjs": [{"tache_id": tache["id"], "titre": tache["titre"], "contenu": contenu}]}


def noeud_generation_lieu(state: CampagneState, tache: dict) -> dict:
    contenu = _invoke("description", PROMPT_LIEU, state, tache)
    return {"lieux": [{"tache_id": tache["id"], "titre": tache["titre"], "contenu": contenu}]}


def noeud_generation_scenario(state: CampagneState, tache: dict) -> dict:
    contenu = _invoke("scenario_challenge", PROMPT_SCENARIO, state, tache)
    return {"sessions": [{"tache_id": tache["id"], "titre": tache["titre"], "type": "scenario", "contenu": contenu}]}


def noeud_generation_recompense(state: CampagneState, tache: dict) -> dict:
    contenu = _invoke("loot_reward", PROMPT_RECOMPENSE, state, tache)
    return {"recompenses": [{"tache_id": tache["id"], "titre": tache["titre"], "contenu": contenu}]}
