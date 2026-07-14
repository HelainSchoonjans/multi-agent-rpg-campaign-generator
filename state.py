"""État partagé entre tous les agents du graphe (le "cahier de campagne")."""
from __future__ import annotations
from typing import Annotated, Any, Optional
from typing_extensions import TypedDict
import operator


def merge_dict(a: dict, b: dict) -> dict:
    out = dict(a)
    out.update(b)
    return out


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
    plan: Annotated[list[Tache], operator.add]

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
