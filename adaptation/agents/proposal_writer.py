"""ProposalWriterAgent — dernier noeud du pipeline.

Important : ce script ne modifie JAMAIS automatiquement les fichiers de la
campagne générés par le script 1. Il produit un document de propositions,
clairement organisé, que le MJ relit et intègre manuellement (ou via un
futur outil de fusion assistée). C'est un choix délibéré : la continuité
d'une campagne est trop sensible pour un écrasement silencieux.
"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from adaptation.state import AdaptationState

GABARIT = """# Propositions d'adaptation — {date}

Campagne : {univers} ({systeme})
{contexte_scenario}

> Ce document est une PROPOSITION. Rien n'a été modifié automatiquement dans
> les fichiers de la campagne. Relis, ajuste, puis reporte toi-même les
> éléments retenus dans les fichiers concernés (cités entre crochets).

## Liens personnels proposés

{liens_personnels}

## Conséquences des choix des joueurs

{consequences}
"""


def _formatter_section(propositions: list[dict]) -> str:
    if not propositions:
        return "_Aucune proposition dans cette catégorie._\n"
    blocs = []
    for p in propositions:
        entete = f"### {p['titre']}"
        if p.get("personnage"):
            entete += f" — {p['personnage']}"
        blocs.append(f"{entete}\n\n{p['contenu']}\n")
    return "\n".join(blocs)


def noeud_ecriture_propositions(state: AdaptationState) -> dict:
    cfg = state["config"]
    propositions = [p for p in state.get("propositions", []) if p.get("contenu")]
    liens = [p for p in propositions if p["type"] == "lien_personnel"]
    consequences = [p for p in propositions if p["type"] == "consequence_choix"]

    bible_cfg = state.get("bible_campagne", {}).get("config", {})
    contexte_scenario = (
        f"Scénario analysé pour les conséquences : {cfg['scenario_cible']}\n" if cfg.get("scenario_cible") else ""
    )

    contenu_md = GABARIT.format(
        date=datetime.now().strftime("%Y-%m-%d %H:%M"),
        univers=bible_cfg.get("univers", "?"),
        systeme=bible_cfg.get("systeme", "?"),
        contexte_scenario=contexte_scenario,
        liens_personnels=_formatter_section(liens),
        consequences=_formatter_section(consequences),
    )

    dossier = Path(cfg["dossier_propositions"])
    dossier.mkdir(parents=True, exist_ok=True)
    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    chemin_md = dossier / f"proposition_{horodatage}.md"
    chemin_json = dossier / f"proposition_{horodatage}.json"

    chemin_md.write_text(contenu_md, encoding="utf-8")
    chemin_json.write_text(json.dumps(propositions, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "statut_global": "termine",
        "rapports_verification": [{"etape": "ecriture", "ok": True, "fichier": str(chemin_md)}],
    }
