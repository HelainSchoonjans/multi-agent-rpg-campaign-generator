"""PlannerAgent — produit le plan de campagne (arcs narratifs) et la liste de
tâches à distribuer aux agents spécialisés. C'est le coeur du pattern
"plan → implémente → replanifie/vérifie" : ce plan est une todo-list mutable,
mise à jour par le VerifierAgent en cas d'échec sur une tâche.
"""
from __future__ import annotations
import json
import uuid
from agents.base import get_llm
from state import CampagneState

PROMPT_SYSTEME = """Tu es le planificateur en chef d'une campagne de jeu de rôle sur table.
Système : {systeme}. Univers : {univers}. Personnages niveau {niveau_min}-{niveau_max},
{nb_joueurs} joueurs. Longueur prévue : {longueur_sessions} sessions.

Découpe la campagne en arcs narratifs cohérents (2 à 4 sessions par arc) et produis
UNIQUEMENT un JSON de la forme :
{{
  "arcs": [{{"titre": "...", "resume": "...", "sessions_estimees": 3}}, ...],
  "taches": [
    {{"titre": "...", "agent": "npc_generator"}}
  ]
}}
Chaque arc doit générer plusieurs tâches réparties entre les agents disponibles.
La valeur de "agent" doit être EXACTEMENT l'un de ces cinq choix (un seul par tâche,
sans combiner avec |) :
  npc_generator, encounter_balancer, description, scenario_challenge, loot_reward
Ne rends que le JSON, sans texte autour."""


def noeud_planificateur(state: CampagneState) -> dict:
    cfg = state["config"]
    llm = get_llm("planificateur")
    prompt = PROMPT_SYSTEME.format(**cfg)
    reponse = llm.invoke(prompt)

    try:
        data = json.loads(reponse.content)
    except json.JSONDecodeError:
        # Le VerifierAgent traitera ce cas comme un échec à replanifier
        return {
            "rapports_verification": [{"etape": "plan", "ok": False, "raison": "JSON invalide"}],
            "statut_global": "en_cours",
        }

    taches = [
        {
            "id": str(uuid.uuid4())[:8],
            "titre": t["titre"],
            "agent": t["agent"],
            "statut": "a_faire",
            "tentatives": 0,
            "resultat": None,
        }
        for t in data.get("taches", [])
    ]

    return {
        "arcs": data.get("arcs", []),
        "plan": taches,
        "bible": {"arcs_resumes": [a["resume"] for a in data.get("arcs", [])]},
    }
