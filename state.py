"""État partagé entre tous les agents du graphe (le "cahier de campagne")."""
from __future__ import annotations
from typing import Annotated, Any, Optional
from typing_extensions import TypedDict
import operator


def merge_dict(a: dict, b: dict) -> dict:
    out = dict(a)
    out.update(b)
    return out


def merge_plan(old: list, updates: list) -> list:
    """Met à jour les tâches existantes par id, ajoute les nouvelles.

    Remplace operator.add pour éviter l'accumulation de doublons : chaque
    écriture {"plan": [tache_maj]} écrase la tâche existante au lieu de
    l'empiler, ce qui permet à _prochaine_tache de voir le bon statut et
    empêche la boucle infinie dispatch → verification → dispatch.
    """
    index = {t["id"]: t for t in old}
    for t in updates:
        index[t["id"]] = t   # écrase si existant, ajoute sinon
    return list(index.values())


class Tache(TypedDict):
    id: str
    titre: str
    agent: str          # nom de l'agent responsable
    statut: str         # "a_faire" | "en_cours" | "fait" | "echec_verification"
    tentatives: int
    resultat: Optional[str]


class CampagneState(TypedDict):
    # Configuration validée par l'IntakeAgent
    config: dict

    # Plan produit par le PlannerAgent : liste de tâches (pattern deep-agent "todo list")
    plan: Annotated[list[Tache], merge_plan]

    # Mémoire long-terme / bible de continuité (lieux, PNJ, décisions, fils narratifs)
    bible: Annotated[dict, merge_dict]

    # Sorties structurées par catégorie, accumulées au fil des tâches
    arcs: Annotated[list[dict], operator.add]
    sessions: Annotated[list[dict], operator.add]
    rencontres: Annotated[list[dict], operator.add]
    pnjs: Annotated[list[dict], operator.add]
    lieux: Annotated[list[dict], operator.add]
    recompenses: Annotated[list[dict], operator.add]

    # Historique de vérification / replanification
    rapports_verification: Annotated[list[dict], operator.add]

    # Contrôle de boucle
    tache_courante: Optional[str]
    statut_global: str   # "en_cours" | "termine" | "echec"
    iteration: int
