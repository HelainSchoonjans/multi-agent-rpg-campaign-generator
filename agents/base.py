"""Fabrique commune pour instancier un ChatOllama par rôle d'agent.

Permet d'utiliser des modèles différents selon la tâche (ex: un petit modèle
rapide pour la génération de descriptions, un plus gros pour la planification).

Modèles disponibles par défaut (peut être surchargé via MODELES_PAR_ROLE) :
- Rôles lourds (planification, vérification) : qwen2.5:7b
- Rôles légers (génération de contenu)       : llama3.2:3b
"""
from __future__ import annotations
from langchain_ollama import ChatOllama

MODELE_PAR_DEFAUT = "qwen2.5:7b"

# Tous les rôles utilisent le même modèle pour éviter les rechargements coûteux.
# Modifier ici pour affecter un modèle différent par rôle si la VRAM le permet.
MODELES_PAR_ROLE: dict[str, str] = {}


def get_llm(role: str, temperature: float = 0.8) -> ChatOllama:
    modele = MODELES_PAR_ROLE.get(role, MODELE_PAR_DEFAUT)
    return ChatOllama(model=modele, temperature=temperature)
