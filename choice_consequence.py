"""ChoiceConsequenceAgent — fait vivre les choix des joueurs.

Prend les choix marquants extraits d'un scénario précis (ChoixExtractionAgent)
et propose des adaptations concrètes aux arcs/PNJ/rencontres PRÉVUS après ce
scénario dans la campagne — pas une réécriture globale, mais des branchements
localisés qui font que la table sente que ses décisions comptent.
"""
from __future__ import annotations
from agents.base import get_llm
from adaptation.state import AdaptationState

PROMPT_CONSEQUENCE = """Scénario joué : {scenario_cible}

Choix marquants faits par les joueurs pendant ce scénario :
{choix}

Arcs de la campagne prévus APRÈS ce scénario (résumés) :
{arcs_suivants}

Contenu déjà généré qui pourrait être affecté (PNJ, rencontres, lieux) :
{contenu_affecte}

Pour chaque choix marquant qui a un impact plausible sur la suite, propose UNE
adaptation concrète et localisée d'un élément existant (pas une réécriture
complète de l'arc) : quel PNJ change d'attitude, quelle rencontre est
remplacée ou modifiée, quelle porte se ferme ou s'ouvre.

Format : une liste à puces, avec la mention "[Cible: <titre exact de
l'élément existant>]" au début de chaque puce, suivie de la modification et
de sa justification (quel choix des joueurs l'explique)."""


def noeud_choice_consequence(state: AdaptationState, tache: dict) -> dict:
    cfg = state["config"]
    choix = state.get("choix_extraits", [])
    if not choix:
        return {"propositions": []}

    bible = state.get("bible_campagne", {})
    arcs_suivants = bible.get("arcs", [])
    contenu = state.get("contenu_existant", {})
    contenu_resume = "\n".join(
        f"[{cat}] {it.get('titre', '?')}" for cat in ("pnjs", "rencontres", "lieux") for it in contenu.get(cat, [])
    )

    llm = get_llm("choice_consequence")
    prompt = PROMPT_CONSEQUENCE.format(
        scenario_cible=cfg.get("scenario_cible"),
        choix="\n".join(f"- {c['description']} (conséquence observée : {c.get('consequence_immediate_observee', '?')})" for c in choix),
        arcs_suivants="\n".join(f"- {a.get('titre')}: {a.get('resume')}" for a in arcs_suivants),
        contenu_affecte=contenu_resume or "Aucun élément listé.",
    )
    contenu_reponse = llm.invoke(prompt).content

    return {
        "propositions": [{
            "tache_id": tache["id"],
            "type": "consequence_choix",
            "personnage": None,
            "titre": tache["titre"],
            "contenu": contenu_reponse,
        }]
    }
