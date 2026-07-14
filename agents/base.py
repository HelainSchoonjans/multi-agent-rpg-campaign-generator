"""Fabrique commune pour instancier un ChatOllama par rôle d'agent.

Permet d'utiliser des modèles différents selon la tâche (ex: un petit modèle
rapide pour la génération de descriptions, un plus gros pour la planification).
"""
from __future__ import annotations
from langchain_ollama import ChatOllama

MODELE_PAR_DEFAUT = "llama3.1:8b"

# Surcharge possible par agent, ex: PLANIFICATION plus exigeante -> modèle plus gros
MODELES_PAR_ROLE = {
    "planificateur": "llama3.1:70b",
    "verificateur": "llama3.1:70b",
}


def get_llm(role: str, temperature: float = 0.8) -> ChatOllama:
    modele = MODELES_PAR_ROLE.get(role, MODELE_PAR_DEFAUT)
    return ChatOllama(model=modele, temperature=temperature)
