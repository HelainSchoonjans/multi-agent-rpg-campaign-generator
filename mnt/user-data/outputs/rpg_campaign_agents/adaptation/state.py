"""État partagé du pipeline d'adaptation (script 2)."""
from __future__ import annotations
from typing import Annotated, Optional
from typing_extensions import TypedDict
import operator


def merge_dict(a: dict, b: dict) -> dict:
    out = dict(a)
    out.update(b)
    return out


class TacheAdaptation(TypedDict):
    id: str
    titre: str
    agent: str          # "hook_weaver" | "choice_consequence"
    personnage: Optional[str]   # nom du personnage concerné, si applicable
    statut: str
    tentatives: int


class AdaptationState(TypedDict):
    config: dict

    # Contexte chargé une fois par l'IntakeAgent
    personnages_bruts: Annotated[dict, merge_dict]        # nom -> texte markdown brut
    sessions_jouees_brutes: Annotated[dict, merge_dict]    # nom_fichier -> texte
    bible_campagne: Annotated[dict, merge_dict]            # config + arcs + résumés du script 1
    contenu_existant: Annotated[dict, merge_dict]          # arcs/sessions/pnjs/lieux déjà générés

    # Sorties des agents d'extraction (mise en cache pour ne pas ré-appeler le LLM à chaque run)
    profils_personnages: Annotated[list[dict], operator.add]   # {nom, objectifs, relations, fils_non_resolus, ...}
    choix_extraits: Annotated[list[dict], operator.add]        # {session, description, consequence, personnages}

    # Plan et propositions (pattern plan/implémente/vérifie du script 1, réutilisé)
    plan: Annotated[list[TacheAdaptation], operator.add]
    propositions: Annotated[list[dict], operator.add]
    rapports_verification: Annotated[list[dict], operator.add]

    tache_courante: Optional[str]
    statut_global: str
