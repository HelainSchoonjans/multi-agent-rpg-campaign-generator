"""Configuration du script 2 (adaptation personnalisée).

Ce script s'appuie sur une campagne DÉJÀ générée par le script 1 : il lit son
dossier destination (config, arcs, sessions, PNJ, lieux) plutôt que d'en
créer une nouvelle. Il ajoute deux dossiers d'entrée propres à ce script :
- personnages/        : biographies des PJ (Markdown libre)
- sessions_jouees/     : comptes-rendus réels de ce qui s'est passé en jeu
  (à distinguer des "sessions" planifiées générées par le script 1)
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field


class AdaptationConfig(BaseModel):
    dossier_campagne: str = Field(..., description="Dossier de campagne généré par le script 1")
    dossier_personnages: Optional[str] = None
    dossier_sessions_jouees: Optional[str] = None
    dossier_propositions: Optional[str] = None
    scenario_cible: Optional[str] = Field(
        default=None,
        description="Nom de fichier dans sessions_jouees/ dont il faut tirer les conséquences des choix. "
                    "Si absent, seul le tissage narratif personnel (hooks) est réalisé.",
    )

    def model_post_init(self, __context) -> None:
        base = Path(self.dossier_campagne)
        if self.dossier_personnages is None:
            self.dossier_personnages = str(base / "personnages")
        if self.dossier_sessions_jouees is None:
            self.dossier_sessions_jouees = str(base / "sessions_jouees")
        if self.dossier_propositions is None:
            self.dossier_propositions = str(base / "propositions")


def valider_campagne_existante(dossier_campagne: str) -> dict:
    """Vérifie que le dossier a bien été initialisé par le script 1 et renvoie sa config.

    Lève une erreur explicite sinon : ce script ne crée pas de campagne, il en
    adapte une existante.
    """
    dossier = Path(dossier_campagne)
    config_path = dossier / "campagne_config.json"
    if not dossier.exists() or not config_path.exists():
        raise ValueError(
            f"'{dossier_campagne}' ne contient pas de campagne_config.json. "
            "Lance d'abord le script 1 (génération) sur ce dossier, ou vérifie le chemin."
        )
    return json.loads(config_path.read_text(encoding="utf-8"))


def lister_fichiers_manquants(config: AdaptationConfig) -> list[str]:
    """Signale les dossiers d'entrée absents ou vides — pas une erreur bloquante,
    mais l'IntakeAgent doit le faire savoir explicitement plutôt que produire
    des propositions vides silencieusement."""
    problemes = []
    perso_dir = Path(config.dossier_personnages)
    if not perso_dir.exists() or not any(perso_dir.glob("*.md")):
        problemes.append(f"aucun fichier .md dans {config.dossier_personnages}")

    sessions_dir = Path(config.dossier_sessions_jouees)
    if not sessions_dir.exists() or not any(sessions_dir.glob("*.md")):
        problemes.append(f"aucun fichier .md dans {config.dossier_sessions_jouees}")

    if config.scenario_cible:
        cible = sessions_dir / config.scenario_cible
        if not cible.exists():
            problemes.append(f"scenario_cible '{config.scenario_cible}' introuvable dans {sessions_dir}")

    return problemes
