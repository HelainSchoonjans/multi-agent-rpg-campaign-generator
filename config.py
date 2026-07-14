"""Schémas de configuration et détection de reprise de campagne."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field


class CampagneConfig(BaseModel):
    """Informations obligatoires avant de lancer la génération."""
    systeme: str = Field(default="D&D 5.0", description="Système de jeu utilisé")
    univers: str = Field(..., description="Univers / setting de la campagne")
    niveau_min: int = Field(..., ge=1, le=20)
    niveau_max: int = Field(..., ge=1, le=20)
    nb_joueurs: int = Field(..., ge=1)
    longueur_sessions: int = Field(..., description="Nombre de sessions prévues")
    ton: Optional[str] = Field(default=None, description="Ton de la campagne (sombre, héroïque, comique, etc.)")
    dossier_destination: str = Field(..., description="Dossier où écrire les fichiers de campagne")

    def chemin_config(self) -> Path:
        return Path(self.dossier_destination) / "campagne_config.json"

    def sauvegarder(self) -> None:
        Path(self.dossier_destination).mkdir(parents=True, exist_ok=True)
        self.chemin_config().write_text(self.model_dump_json(indent=2), encoding="utf-8")


CHAMPS_OBLIGATOIRES = [
    "systeme", "univers", "niveau_min", "niveau_max",
    "nb_joueurs", "longueur_sessions", "dossier_destination",
]


def detecter_reprise(dossier_destination: str) -> Optional[dict]:
    """Regarde si le dossier destination contient déjà une config et un état de graphe.

    Retourne un dict avec la config existante + la liste des artefacts déjà présents,
    ou None si rien n'existe (première itération).
    """
    dossier = Path(dossier_destination)
    if not dossier.exists():
        return None

    config_path = dossier / "campagne_config.json"
    checkpoint_db = dossier / "checkpoints.sqlite"
    etat_path = dossier / "state.json"

    if not config_path.exists():
        return None

    config = json.loads(config_path.read_text(encoding="utf-8"))
    artefacts = {
        "config": True,
        "checkpoint_db": checkpoint_db.exists(),
        "state_json": etat_path.exists(),
        "arcs": sorted(p.name for p in (dossier / "arcs").glob("*.md")) if (dossier / "arcs").exists() else [],
        "npcs": sorted(p.name for p in (dossier / "npcs").glob("*.md")) if (dossier / "npcs").exists() else [],
        "sessions": sorted(p.name for p in (dossier / "sessions").glob("*.md")) if (dossier / "sessions").exists() else [],
        "latex_genere": (dossier / "latex" / "campagne.tex").exists(),
    }
    return {"config": config, "artefacts": artefacts}
