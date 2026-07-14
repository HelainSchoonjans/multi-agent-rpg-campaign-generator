"""IntakeAgent (adaptation) — premier noeud du pipeline.

Contrairement au script 1, ce script ne part jamais de zéro : il DOIT
retrouver une campagne existante. Il :

1. valide que `dossier_campagne` a bien été généré par le script 1
   (présence de campagne_config.json),
2. récupère l'état complet produit par le script 1 (arcs, sessions, PNJ,
   lieux, rencontres, bible) en interrogeant directement le checkpointer
   LangGraph du script 1 — pas besoin de dupliquer cette donnée sur disque,
3. lit les biographies des personnages et les comptes-rendus de sessions
   réellement jouées (texte brut, l'extraction structurée est faite par
   les agents suivants),
4. signale si `scenario_cible` est fourni mais introuvable.
"""
from __future__ import annotations
import sys
from pathlib import Path

# Permet d'importer les modules du script 1 (graph.py, state.py) situés à la
# racine du dépôt, quel que soit le répertoire depuis lequel ce script est lancé.
# __file__ = adaptation/agents/intake.py -> .parent = adaptation/agents/ -> .parent = adaptation/ -> .parent = racine/
_RACINE = Path(__file__).resolve().parent.parent.parent
if str(_RACINE) not in sys.path:
    sys.path.insert(0, str(_RACINE))

from adaptation.config import AdaptationConfig, valider_campagne_existante, lister_fichiers_manquants
from adaptation.state import AdaptationState


def _charger_etat_script1(dossier_campagne: str) -> dict:
    """Récupère le dernier état connu du graphe du script 1 pour ce dossier,
    directement depuis son checkpointer SqliteSaver — évite toute duplication
    de données entre les deux scripts."""
    from graph import construire_graphe  # script 1

    app = construire_graphe(dossier_campagne)
    thread_config = {"configurable": {"thread_id": dossier_campagne}}
    snapshot = app.get_state(thread_config)
    if not snapshot.values:
        raise ValueError(
            f"Aucun état de campagne trouvé pour '{dossier_campagne}' dans le checkpoint du script 1. "
            "La génération initiale a-t-elle bien été menée à terme (statut_global='termine') ?"
        )
    return snapshot.values


def _lire_dossier_texte(chemin: str) -> dict[str, str]:
    d = Path(chemin)
    if not d.exists():
        return {}
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(d.glob("*.md"))}


def noeud_intake_adaptation(state: AdaptationState) -> dict:
    config_brute = state.get("config", {})
    if not config_brute.get("dossier_campagne"):
        raise ValueError("dossier_campagne manquant : impossible de savoir quelle campagne adapter.")

    valider_campagne_existante(config_brute["dossier_campagne"])
    cfg = AdaptationConfig(**config_brute)

    problemes = lister_fichiers_manquants(cfg)
    if problemes:
        raise ValueError(
            "Entrées manquantes pour l'adaptation : " + "; ".join(problemes) +
            ". Ajoute au moins un fichier .md de personnage et un compte-rendu de session jouée."
        )

    etat_script1 = _charger_etat_script1(cfg.dossier_campagne)
    personnages = _lire_dossier_texte(cfg.dossier_personnages)
    sessions_jouees = _lire_dossier_texte(cfg.dossier_sessions_jouees)

    return {
        "config": cfg.model_dump(),
        "personnages_bruts": personnages,
        "sessions_jouees_brutes": sessions_jouees,
        "bible_campagne": {
            "config": etat_script1.get("config", {}),
            "arcs": etat_script1.get("arcs", []),
            "bible": etat_script1.get("bible", {}),
        },
        "contenu_existant": {
            "sessions": etat_script1.get("sessions", []),
            "pnjs": etat_script1.get("pnjs", []),
            "lieux": etat_script1.get("lieux", []),
            "rencontres": etat_script1.get("rencontres", []),
            "recompenses": etat_script1.get("recompenses", []),
        },
        "statut_global": "en_cours",
    }
