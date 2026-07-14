"""Écriture des artefacts en Markdown lisible par un humain, en plus du checkpoint
LangGraph — redondance volontaire : même si le graphe perd son état, les fichiers
texte dans le dossier destination permettent de reprendre "à la main" ou de ré-ingérer
le contenu existant au prochain lancement.
"""
from __future__ import annotations
from pathlib import Path
import json


def ecrire_markdown(dossier_destination: str, sous_dossier: str, nom_fichier: str, contenu: str) -> Path:
    d = Path(dossier_destination) / sous_dossier
    d.mkdir(parents=True, exist_ok=True)
    chemin = d / f"{nom_fichier}.md"
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


def lire_tous_markdown(dossier_destination: str, sous_dossier: str) -> dict[str, str]:
    d = Path(dossier_destination) / sous_dossier
    if not d.exists():
        return {}
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(d.glob("*.md"))}


def sauvegarder_etat_json(dossier_destination: str, etat: dict) -> None:
    Path(dossier_destination).mkdir(parents=True, exist_ok=True)
    (Path(dossier_destination) / "state.json").write_text(
        json.dumps(etat, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def charger_etat_json(dossier_destination: str) -> dict | None:
    p = Path(dossier_destination) / "state.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))
