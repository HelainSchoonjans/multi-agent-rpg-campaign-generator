"""IntakeAgent — premier agent du pipeline.

Rôle :
1. S'assurer que toutes les infos obligatoires sont présentes (niveau des
   personnages, longueur de campagne, univers, système — D&D 5.0 pour cette
   première itération).
2. Vérifier si le dossier destination contient déjà une campagne en cours
   (config.json, checkpoints, artefacts partiels) et proposer de reprendre
   plutôt que repartir de zéro.

Cet agent ne génère pas de contenu créatif : il garantit que l'état de départ
du graphe est valide avant de lancer le PlannerAgent.
"""
from __future__ import annotations
from config import CampagneConfig, CHAMPS_OBLIGATOIRES, detecter_reprise
from state import CampagneState


def noeud_intake(state: CampagneState) -> dict:
    config_brute = state.get("config", {})
    dossier = config_brute.get("dossier_destination")

    if not dossier:
        raise ValueError(
            "dossier_destination manquant : impossible de vérifier une reprise "
            "ni d'initialiser la campagne."
        )

    reprise = detecter_reprise(dossier)
    if reprise is not None:
        # Une config existe déjà -> on fusionne (la nouvelle config ne remplace
        # que les champs explicitement fournis par l'utilisateur cette fois-ci)
        config_fusionnee = {**reprise["config"], **{k: v for k, v in config_brute.items() if v is not None}}
        manquants = [c for c in CHAMPS_OBLIGATOIRES if config_fusionnee.get(c) in (None, "")]
        if manquants:
            raise ValueError(f"Reprise détectée mais champs toujours manquants : {manquants}")

        cfg = CampagneConfig(**config_fusionnee)
        cfg.sauvegarder()
        return {
            "config": cfg.model_dump(),
            "bible": {"reprise_detectee": True, "artefacts_existants": reprise["artefacts"]},
            "statut_global": "en_cours",
        }

    # Pas de reprise : première itération, tout doit être fourni
    manquants = [c for c in CHAMPS_OBLIGATOIRES if config_brute.get(c) in (None, "")]
    if manquants:
        raise ValueError(
            f"Informations manquantes pour démarrer la campagne : {manquants}. "
            "Demande-les explicitement à l'utilisateur avant de continuer."
        )

    cfg = CampagneConfig(**config_brute)
    cfg.sauvegarder()
    return {
        "config": cfg.model_dump(),
        "bible": {"reprise_detectee": False},
        "statut_global": "en_cours",
        "iteration": 0,
    }
