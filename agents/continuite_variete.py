"""ContinuityAgent : détecte les contradictions avec la bible de campagne.
VarietyCheckerAgent : détecte la redondance entre rencontres/scénarios déjà générés
(similarité d'embeddings plutôt que jugement LLM seul, plus fiable et moins cher).
"""
from __future__ import annotations
from agents.base import get_llm

PROMPT_CONTINUITE = """Voici la bible de campagne (faits établis) :
{bible}

Voici un nouveau contenu proposé :
{nouveau_contenu}

Ce contenu contredit-il un fait déjà établi (nom, lieu, mort d'un PNJ, chronologie) ?
Réponds uniquement par "OK" si aucune contradiction, sinon par une description
précise de la contradiction trouvée."""


def verifier_continuite(bible: dict, nouveau_contenu: str) -> tuple[bool, str]:
    llm = get_llm("verificateur", temperature=0.0)
    reponse = llm.invoke(PROMPT_CONTINUITE.format(bible=bible, nouveau_contenu=nouveau_contenu)).content
    ok = reponse.strip().upper().startswith("OK")
    return ok, reponse


def _embedding_similarite(a: str, b: str) -> float:
    try:
        from langchain_ollama import OllamaEmbeddings
        import numpy as np
        emb = OllamaEmbeddings(model="nomic-embed-text")
        va, vb = emb.embed_query(a), emb.embed_query(b)
        va, vb = np.array(va), np.array(vb)
        return float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb)))
    except Exception:
        # nomic-embed-text non disponible : similarité lexicale naïve (bag-of-words)
        import re
        def tokens(t: str) -> set:
            return set(re.findall(r"\w+", t.lower()))
        ta, tb = tokens(a), tokens(b)
        if not ta or not tb:
            return 0.0
        return len(ta & tb) / len(ta | tb)


def verifier_variete(nouveau_contenu: str, contenus_existants: list[str], seuil: float = 0.90) -> tuple[bool, float]:
    """Retourne (ok, similarite_max). ok=False si trop proche d'un contenu existant."""
    if not contenus_existants:
        return True, 0.0
    sims = [_embedding_similarite(nouveau_contenu, c) for c in contenus_existants]
    max_sim = max(sims)
    return max_sim < seuil, max_sim
