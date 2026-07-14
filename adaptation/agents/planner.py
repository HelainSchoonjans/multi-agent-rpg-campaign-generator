"""PlanificateurAdaptation — contrairement au script 1, la structure des
tâches est ici déterministe (pas besoin d'un LLM pour la définir) : un
tissage narratif par personnage, plus une tâche de conséquences si un
scénario cible a été précisé. On garde malgré tout le pattern
dispatch/vérification/replanification du script 1 pour la robustesse et
l'homogénéité des deux scripts.
"""
from __future__ import annotations
import uuid
from adaptation.state import AdaptationState


def noeud_planificateur_adaptation(state: AdaptationState) -> dict:
    cfg = state["config"]
    profils = state.get("profils_personnages", [])

    taches = [
        {
            "id": str(uuid.uuid4())[:8],
            "titre": f"Tisser des liens narratifs pour {p.get('nom', '??')}",
            "agent": "hook_weaver",
            "personnage": p.get("nom"),
            "statut": "a_faire",
            "tentatives": 0,
        }
        for p in profils
    ]

    if cfg.get("scenario_cible") and state.get("choix_extraits"):
        taches.append({
            "id": str(uuid.uuid4())[:8],
            "titre": f"Conséquences des choix de {cfg['scenario_cible']}",
            "agent": "choice_consequence",
            "personnage": None,
            "statut": "a_faire",
            "tentatives": 0,
        })

    return {"plan": taches}
