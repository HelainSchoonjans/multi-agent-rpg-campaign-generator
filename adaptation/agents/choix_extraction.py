"""ChoixExtractionAgent — extrait les choix marquants faits par les joueurs
lors d'une session réellement jouée (compte-rendu en texte libre), pour
alimenter le ChoiceConsequenceAgent. Mise en cache comme ProfilAgent.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from agents.base import get_llm

PROMPT_CHOIX = """Voici le compte-rendu d'une session de jeu de rôle réellement jouée :
---
{texte_brut}
---

Liste UNIQUEMENT en JSON les choix marquants faits par les joueurs (décisions
qui pourraient avoir des conséquences narratives ultérieures — épargner ou
tuer un PNJ, trahir un allié, révéler un secret, éviter un combat, etc.) :
{{
  "choix": [
    {{
      "description": "...",
      "consequence_immediate_observee": "...",
      "personnages_impliques": ["..."]
    }}
  ]
}}
Si aucun choix notable n'est identifiable, renvoie {{"choix": []}}."""


def _chemin_cache(dossier_sessions: str, nom_fichier: str) -> Path:
    d = Path(dossier_sessions) / ".cache_choix"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{nom_fichier}.json"


def extraire_choix(nom_fichier: str, texte_brut: str, dossier_sessions: str) -> list[dict]:
    cle = hashlib.sha256(texte_brut.encode("utf-8")).hexdigest()[:16]
    chemin_cache = _chemin_cache(dossier_sessions, nom_fichier)

    if chemin_cache.exists():
        cache = json.loads(chemin_cache.read_text(encoding="utf-8"))
        if cache.get("_cle") == cle:
            return cache["choix"]

    llm = get_llm("choix_extraction", temperature=0.1)
    reponse = llm.invoke(PROMPT_CHOIX.format(texte_brut=texte_brut)).content
    try:
        choix = json.loads(reponse).get("choix", [])
    except json.JSONDecodeError:
        choix = []

    for c in choix:
        c["session"] = nom_fichier

    chemin_cache.write_text(json.dumps({"_cle": cle, "choix": choix}, ensure_ascii=False, indent=2), encoding="utf-8")
    return choix


def noeud_extraction_choix(state: dict) -> dict:
    """N'extrait les choix QUE de scenario_cible si précisé (économie d'appels
    LLM) — sinon de toutes les sessions jouées disponibles, pour nourrir le
    tissage narratif général."""
    cfg = state["config"]
    sessions = state.get("sessions_jouees_brutes", {})
    cible = cfg.get("scenario_cible")

    if cible:
        cle_fichier = Path(cible).stem
        if cle_fichier not in sessions:
            return {"choix_extraits": []}
        return {"choix_extraits": extraire_choix(cle_fichier, sessions[cle_fichier], cfg["dossier_sessions_jouees"])}

    tous_choix = []
    for nom_fichier, texte in sessions.items():
        tous_choix.extend(extraire_choix(nom_fichier, texte, cfg["dossier_sessions_jouees"]))
    return {"choix_extraits": tous_choix}
