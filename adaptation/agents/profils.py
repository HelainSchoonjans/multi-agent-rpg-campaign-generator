"""ProfilAgent — transforme chaque biographie brute (texte libre) en profil
structuré exploitable par les agents créatifs suivants : objectifs, relations,
peurs/secrets, fils narratifs non résolus, évènements marquants déjà vécus.

Mise en cache sur disque (par hash du texte brut) : relancer le script sans
modifier une biographie ne recoûte pas un appel LLM.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from agents.base import get_llm  # réutilisé depuis le script 1

PROMPT_PROFIL = """Voici la biographie brute d'un personnage joueur :
---
{texte_brut}
---

Extrait un profil structuré au format JSON strict, uniquement le JSON :
{{
  "nom": "...",
  "objectifs": ["...", "..."],
  "relations": [{{"avec": "...", "nature": "..."}}],
  "peurs_ou_secrets": ["..."],
  "fils_non_resolus": ["éléments de son passé qui pourraient revenir dans l'intrigue"],
  "themes_personnels": ["thèmes narratifs associés à ce personnage (vengeance, rédemption, appartenance, etc.)"]
}}"""


def _cle_cache(texte_brut: str) -> str:
    return hashlib.sha256(texte_brut.encode("utf-8")).hexdigest()[:16]


def _chemin_cache(dossier_personnages: str, nom_fichier: str) -> Path:
    d = Path(dossier_personnages) / ".cache_profils"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{nom_fichier}.json"


def extraire_profil(nom_fichier: str, texte_brut: str, dossier_personnages: str) -> dict:
    chemin_cache = _chemin_cache(dossier_personnages, nom_fichier)
    cle = _cle_cache(texte_brut)

    if chemin_cache.exists():
        cache = json.loads(chemin_cache.read_text(encoding="utf-8"))
        if cache.get("_cle") == cle:
            return cache["profil"]

    llm = get_llm("profil_personnage", temperature=0.2)
    reponse = llm.invoke(PROMPT_PROFIL.format(texte_brut=texte_brut)).content
    try:
        profil = json.loads(reponse)
    except json.JSONDecodeError:
        profil = {"nom": nom_fichier, "erreur_extraction": True, "texte_brut_tronque": texte_brut[:300]}

    chemin_cache.write_text(json.dumps({"_cle": cle, "profil": profil}, ensure_ascii=False, indent=2), encoding="utf-8")
    return profil


def noeud_profils(state: dict) -> dict:
    cfg = state["config"]
    profils = [
        extraire_profil(nom_fichier, texte, cfg["dossier_personnages"])
        for nom_fichier, texte in state.get("personnages_bruts", {}).items()
    ]
    return {"profils_personnages": profils}
