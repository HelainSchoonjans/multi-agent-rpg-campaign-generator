"""HookWeaverAgent — coeur de la "personnalisation".

Étape 1 (calcul, pas de créativité) : parmi les arcs et contenus déjà générés
par le script 1, on retrouve par similarité d'embeddings les 2-3 éléments les
plus thématiquement proches des fils non résolus du personnage — plutôt que
de laisser le LLM choisir "à l'aveugle" parmi tout le contenu (coûteux et
moins fiable sur un long contexte).

Étape 2 (créative) : le LLM rédige une proposition concrète d'insertion
(quel PNJ devient un lien avec le passé du personnage, quelle scène ajouter,
quelle réplique change) en citant explicitement le fichier/l'arc concerné.
"""
from __future__ import annotations
from agents.base import get_llm  # script 1
from adaptation.state import AdaptationState

PROMPT_HOOK = """Personnage concerné : {nom}
Fils narratifs non résolus de son passé : {fils_non_resolus}
Thèmes personnels : {themes}
Relations connues : {relations}

Éléments de la campagne identifiés comme les plus pertinents pour créer du lien
(les plus proches thématiquement de son passé) :
{candidats}

Propose 1 à 2 modifications CONCRÈTES et localisées (pas une réécriture
complète) qui rendent un de ces éléments personnel pour {nom} :
- quel élément exact modifier (cite le titre de l'arc/PNJ/lieu concerné),
- ce qui change précisément (une réplique, un détail, un lien de parenté, un objet),
- pourquoi ça résonne avec son passé,
- l'impact sur la suite si les joueurs découvrent ce lien.

Format : une liste à puces, une proposition par puce, avec la mention
"[Cible: <titre exact de l'élément existant>]" au début de chaque puce."""


def _meilleurs_candidats(fils_non_resolus: list[str], contenu_existant: dict, top_k: int = 4) -> list[dict]:
    from langchain_ollama import OllamaEmbeddings
    import numpy as np

    elements = []
    for cat in ("pnjs", "lieux", "sessions"):
        for item in contenu_existant.get(cat, []):
            texte = item.get("contenu") or item.get("description") or ""
            if texte:
                elements.append({"titre": item.get("titre", "?"), "categorie": cat, "texte": texte})

    if not elements or not fils_non_resolus:
        return elements[:top_k]

    emb = OllamaEmbeddings(model="nomic-embed-text")
    requete = " ; ".join(fils_non_resolus)
    v_requete = np.array(emb.embed_query(requete))

    scores = []
    for el in elements:
        v = np.array(emb.embed_query(el["texte"][:500]))
        sim = float(v_requete @ v / (np.linalg.norm(v_requete) * np.linalg.norm(v) + 1e-9))
        scores.append((sim, el))

    scores.sort(key=lambda x: x[0], reverse=True)
    return [el for _, el in scores[:top_k]]


def noeud_hook_weaver(state: AdaptationState, tache: dict) -> dict:
    profil = next(p for p in state["profils_personnages"] if p.get("nom") == tache["personnage"])
    candidats = _meilleurs_candidats(
        profil.get("fils_non_resolus", []), state.get("contenu_existant", {})
    )
    candidats_txt = "\n---\n".join(f"[{c['categorie']}] {c['titre']} : {c['texte'][:400]}" for c in candidats)

    llm = get_llm("hook_weaver")
    prompt = PROMPT_HOOK.format(
        nom=profil.get("nom"),
        fils_non_resolus=profil.get("fils_non_resolus", []),
        themes=profil.get("themes_personnels", []),
        relations=profil.get("relations", []),
        candidats=candidats_txt or "Aucun contenu existant trouvé.",
    )
    contenu = llm.invoke(prompt).content

    return {
        "propositions": [{
            "tache_id": tache["id"],
            "type": "lien_personnel",
            "personnage": profil.get("nom"),
            "titre": tache["titre"],
            "contenu": contenu,
        }]
    }
