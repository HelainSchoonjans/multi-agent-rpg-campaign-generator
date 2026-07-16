"""EncounterBalancerAgent — propose des rencontres équilibrées.

Calcule d'abord le budget XP mathématique (tools/xp_budget.py) pour le niveau
et la taille du groupe, PUIS demande au LLM de proposer des monstres cohérents
avec l'univers qui respectent ce budget pour une difficulté cible.
"""
from __future__ import annotations
from agents.base import get_llm
from tools.xp_budget import budget_groupe, xp_ajustee, niveau_difficulte
from state import CampagneState

PROMPT_SYSTEME = """Tu proposes une rencontre de combat pour {systeme}, univers {univers}.
Groupe de {nb_joueurs} joueurs, niveaux {niveau_min}-{niveau_max}.
Budget XP disponible pour cette rencontre (déjà calculé) :
- facile: {facile} XP ajusté
- moyen: {moyen} XP ajusté
- difficile: {difficile} XP ajusté
- mortel: {mortel} XP ajusté

Difficulté cible demandée : {difficulte_cible}
Contexte narratif de la tâche : {titre_tache}

Propose 1 à 4 types de monstres et/ou pièges/facteurs environnementaux cohérents avec l'univers et leur nombre, avec
leur XP individuelle approximative, de sorte que le total ajusté (après
multiplicateur de groupe) tombe dans la fourchette de la difficulté cible.
Explique brièvement le rôle tactique de chaque monstre dans la rencontre.

N'hésite pas à avoir des enjeux dans la recontre autre que le combat lui-même, pour rendre la recontre intéressante au delà de son aspect tactique. Exemple: s'enfuir, protéger des civils, etc.
"""


def noeud_equilibrage_rencontre(state: CampagneState, tache: dict, difficulte_cible: str = "moyen") -> dict:
    cfg = state["config"]
    niveaux = [cfg["niveau_max"]] * cfg["nb_joueurs"]  # approximation : tous au niveau max
    budget = budget_groupe(niveaux)

    llm = get_llm("encounter_balancer")
    prompt = PROMPT_SYSTEME.format(
        **cfg,
        facile=budget.facile, moyen=budget.moyen,
        difficile=budget.difficile, mortel=budget.mortel,
        difficulte_cible=difficulte_cible,
        titre_tache=tache["titre"],
    )
    reponse = llm.invoke(prompt)

    rencontre = {
        "tache_id": tache["id"],
        "titre": tache["titre"],
        "difficulte_cible": difficulte_cible,
        "budget": budget.__dict__,
        "description": reponse.content,
    }
    return {"rencontres": [rencontre]}
