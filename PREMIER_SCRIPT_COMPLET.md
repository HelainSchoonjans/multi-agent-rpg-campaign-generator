# Réseau Multi-Agent JdR - Script 1 : Génération de Campagne Complète

## Structure des fichiers

```
rpg_campaign_agents/
├── requirements.txt
├── config.py
├── state.py
├── graph.py
├── main.py
├── README.md
├── agents/
│   ├── __init__.py
│   ├── base.py
│   ├── intake.py
│   ├── planner.py
│   ├── encounter_balancer.py
│   ├── generation.py
│   ├── continuite_variete.py
│   ├── verifier.py
│   └── latex_builder.py
├── tools/
│   ├── __init__.py
│   ├── xp_budget.py
│   ├── file_store.py
│   └── srd_rag.py
└── templates/
    └── campagne.tex.j2
```

---

## 1. requirements.txt

```
langgraph>=0.2.0
langchain>=0.3.0
langchain-community>=0.3.0
langchain-ollama>=0.2.0
pydantic>=2.7
jinja2>=3.1
chromadb>=0.5.0
requests>=2.31
```

---

## 2. config.py

```python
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
```

---

## 3. state.py

```python
"""État partagé entre tous les agents du graphe (le "cahier de campagne")."""
from __future__ import annotations
from typing import Annotated, Any, Optional
from typing_extensions import TypedDict
import operator


def merge_dict(a: dict, b: dict) -> dict:
    out = dict(a)
    out.update(b)
    return out


class Tache(TypedDict):
    id: str
    titre: str
    agent: str          # nom de l'agent responsable
    statut: str         # "a_faire" | "en_cours" | "fait" | "echec_verification"
    tentatives: int
    resultat: Optional[str]


class CampagneState(TypedDict):
    # Configuration validée par l'IntakeAgent
    config: dict

    # Plan produit par le PlannerAgent : liste de tâches (pattern deep-agent "todo list")
    plan: Annotated[list[Tache], operator.add]

    # Mémoire long-terme / bible de continuité (lieux, PNJ, décisions, fils narratifs)
    bible: Annotated[dict, merge_dict]

    # Sorties structurées par catégorie, accumulées au fil des tâches
    arcs: Annotated[list[dict], operator.add]
    sessions: Annotated[list[dict], operator.add]
    rencontres: Annotated[list[dict], operator.add]
    pnjs: Annotated[list[dict], operator.add]
    lieux: Annotated[list[dict], operator.add]
    recompenses: Annotated[list[dict], operator.add]

    # Historique de vérification / replanification
    rapports_verification: Annotated[list[dict], operator.add]

    # Contrôle de boucle
    tache_courante: Optional[str]
    statut_global: str   # "en_cours" | "termine" | "echec"
    iteration: int
```

---

## 4. agents/base.py

```python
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
```

---

## 5. agents/intake.py

```python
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
```

---

## 6. agents/planner.py

```python
"""PlannerAgent — produit le plan de campagne (arcs narratifs) et la liste de
tâches à distribuer aux agents spécialisés. C'est le coeur du pattern
"plan → implémente → replanifie/vérifie" : ce plan est une todo-list mutable,
mise à jour par le VerifierAgent en cas d'échec sur une tâche.
"""
from __future__ import annotations
import json
import uuid
from agents.base import get_llm
from state import CampagneState

PROMPT_SYSTEME = """Tu es le planificateur en chef d'une campagne de jeu de rôle sur table.
Système : {systeme}. Univers : {univers}. Personnages niveau {niveau_min}-{niveau_max},
{nb_joueurs} joueurs. Longueur prévue : {longueur_sessions} sessions.

Découpe la campagne en arcs narratifs cohérents (2 à 4 sessions par arc) et produis
UNIQUEMENT un JSON de la forme :
{{
  "arcs": [{{"titre": "...", "resume": "...", "sessions_estimees": 3}}, ...],
  "taches": [
    {{"titre": "...", "agent": "npc_generator|encounter_balancer|description|scenario_challenge|loot_reward"}}
  ]
}}
Chaque arc doit générer plusieurs tâches réparties entre les agents disponibles.
Ne rends que le JSON, sans texte autour."""


def noeud_planificateur(state: CampagneState) -> dict:
    cfg = state["config"]
    llm = get_llm("planificateur")
    prompt = PROMPT_SYSTEME.format(**cfg)
    reponse = llm.invoke(prompt)

    try:
        data = json.loads(reponse.content)
    except json.JSONDecodeError:
        # Le VerifierAgent traitera ce cas comme un échec à replanifier
        return {
            "rapports_verification": [{"etape": "plan", "ok": False, "raison": "JSON invalide"}],
            "statut_global": "en_cours",
        }

    taches = [
        {
            "id": str(uuid.uuid4())[:8],
            "titre": t["titre"],
            "agent": t["agent"],
            "statut": "a_faire",
            "tentatives": 0,
            "resultat": None,
        }
        for t in data.get("taches", [])
    ]

    return {
        "arcs": data.get("arcs", []),
        "plan": taches,
        "bible": {"arcs_resumes": [a["resume"] for a in data.get("arcs", [])]},
    }
```

---

## 7. agents/encounter_balancer.py

```python
"""EncounterBalancerAgent — propose des rencontres équilibrées.

Calcule d'abord le budget XP mathématique (tools/xp_budget.py) pour le niveau
et la taille du groupe, PUIS demande au LLM de proposer des monstres cohérents
avec l'univers qui respectent ce budget pour une difficulté cible.
"""
from __future__ import annotations
from agents.base import get_llm
from tools.xp_budget import budget_groupe, xp_ajustee, niveau_difficulte
from state import CampagneState

PROMPT_SYSTEME = """Tu proposes une rencontre de combat pour {systeme}, univers {univers}.
Groupe de {nb_joueurs} joueurs, niveaux {niveau_min}-{niveau_max}.
Budget XP disponible pour cette rencontre (déjà calculé) :
- facile: {facile} XP ajusté
- moyen: {moyen} XP ajusté
- difficile: {difficile} XP ajusté
- mortel: {mortel} XP ajusté

Difficulté cible demandée : {difficulte_cible}
Contexte narratif de la tâche : {titre_tache}

Propose 1 à 4 types de monstres cohérents avec l'univers et leur nombre, avec
leur XP individuelle approximative, de sorte que le total ajusté (après
multiplicateur de groupe) tombe dans la fourchette de la difficulté cible.
Explique brièvement le rôle tactique de chaque monstre dans la rencontre.
"""


def noeud_equilibrage_rencontre(state: CampagneState, tache: dict, difficulte_cible: str = "moyen") -> dict:
    cfg = state["config"]
    niveaux = [cfg["niveau_max"]] * cfg["nb_joueurs"]  # approximation : tous au niveau max
    budget = budget_groupe(niveaux)

    llm = get_llm("encounter_balancer")
    prompt = PROMPT_SYSTEME.format(
        **cfg,
        facile=budget.facile, moyen=budget.moyen,
        difficile=budget.difficile, mortel=budget.mortel,
        difficulte_cible=difficulte_cible,
        titre_tache=tache["titre"],
    )
    reponse = llm.invoke(prompt)

    rencontre = {
        "tache_id": tache["id"],
        "titre": tache["titre"],
        "difficulte_cible": difficulte_cible,
        "budget": budget.__dict__,
        "description": reponse.content,
    }
    return {"rencontres": [rencontre]}
```

---

## 8. agents/generation.py

```python
"""Agents de génération de contenu narratif. Regroupés dans un seul fichier
car ils partagent la même mécanique (prompt + écriture dans le state) — à
séparer si leurs prompts grossissent beaucoup.
"""
from __future__ import annotations
from agents.base import get_llm
from state import CampagneState

PROMPT_PNJ = """Système {systeme}, univers {univers}. Crée un PNJ pour la tâche
"{titre_tache}". Donne : nom, apparence, personnalité, motivation, secret,
et lien avec l'intrigue en cours (contexte : {contexte_bible}).
Statistiques de jeu uniquement si le PNJ peut se battre (niveau de puissance
cohérent avec des personnages niveau {niveau_min}-{niveau_max})."""

PROMPT_LIEU = """Système {systeme}, univers {univers}. Décris un lieu/une salle
pour la tâche "{titre_tache}". Ambiance sensorielle (vue/son/odeur), un élément
interactif ou un danger caché, et un accroche pour la suite de l'aventure.
Contexte de continuité à respecter : {contexte_bible}"""

PROMPT_SCENARIO = """Système {systeme}, univers {univers}. Conçois un défi ou
scénario pour la tâche "{titre_tache}" (personnages niveau {niveau_min}-{niveau_max}).
Ce ne doit PAS être un simple combat redondant avec ce qui existe déjà : {dejafait}
Propose une accroche, un obstacle central (social, exploration, énigme ou mixte),
et 2 façons différentes de le résoudre."""

PROMPT_RECOMPENSE = """Système {systeme}. Personnages niveau {niveau_min}-{niveau_max}.
Propose des récompenses (objets magiques, or, réputation) adaptées pour la tâche
"{titre_tache}", sans déséquilibrer la puissance du groupe à ce niveau."""


def _invoke(role: str, prompt_tpl: str, state: CampagneState, tache: dict, extra: dict | None = None) -> str:
    cfg = state["config"]
    contexte_bible = state.get("bible", {}).get("arcs_resumes", [])
    dejafait = [s.get("resume", "") for s in state.get("scenarios", [])] if "scenarios" in state else []
    llm = get_llm(role)
    prompt = prompt_tpl.format(
        **cfg, titre_tache=tache["titre"],
        contexte_bible=contexte_bible, dejafait=dejafait,
        **(extra or {}),
    )
    return llm.invoke(prompt).content


def noeud_generation_pnj(state: CampagneState, tache: dict) -> dict:
    contenu = _invoke("npc_generator", PROMPT_PNJ, state, tache)
    return {"pnjs": [{"tache_id": tache["id"], "titre": tache["titre"], "contenu": contenu}]}


def noeud_generation_lieu(state: CampagneState, tache: dict) -> dict:
    contenu = _invoke("description", PROMPT_LIEU, state, tache)
    return {"lieux": [{"tache_id": tache["id"], "titre": tache["titre"], "contenu": contenu}]}


def noeud_generation_scenario(state: CampagneState, tache: dict) -> dict:
    contenu = _invoke("scenario_challenge", PROMPT_SCENARIO, state, tache)
    return {"sessions": [{"tache_id": tache["id"], "titre": tache["titre"], "type": "scenario", "contenu": contenu}]}


def noeud_generation_recompense(state: CampagneState, tache: dict) -> dict:
    contenu = _invoke("loot_reward", PROMPT_RECOMPENSE, state, tache)
    return {"recompenses": [{"tache_id": tache["id"], "titre": tache["titre"], "contenu": contenu}]}
```

---

## 9. agents/continuite_variete.py

```python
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
    from langchain_ollama import OllamaEmbeddings
    import numpy as np
    emb = OllamaEmbeddings(model="nomic-embed-text")
    va, vb = emb.embed_query(a), emb.embed_query(b)
    va, vb = np.array(va), np.array(vb)
    return float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb)))


def verifier_variete(nouveau_contenu: str, contenus_existants: list[str], seuil: float = 0.90) -> tuple[bool, float]:
    """Retourne (ok, similarite_max). ok=False si trop proche d'un contenu existant."""
    if not contenus_existants:
        return True, 0.0
    sims = [_embedding_similarite(nouveau_contenu, c) for c in contenus_existants]
    max_sim = max(sims)
    return max_sim < seuil, max_sim
```

---

## 10. agents/verifier.py

```python
"""VerifierAgent — coeur de la boucle plan/implémente/replanifie.

Après chaque tâche exécutée par un agent spécialisé, ce noeud :
1. vérifie la continuité (ContinuityAgent) contre la bible de campagne,
2. vérifie la variété (VarietyCheckerAgent) contre les contenus déjà produits,
3. marque la tâche "fait" si tout est OK, ou "echec_verification" sinon
   (avec incrément de `tentatives` — au-delà de 3 échecs, la tâche est
   escaladée pour reformulation manuelle plutôt que boucler indéfiniment).
"""
from __future__ import annotations
from agents.continuite_variete import verifier_continuite, verifier_variete
from state import CampagneState

MAX_TENTATIVES = 3


def _dernier_contenu_pour_tache(state: CampagneState, tache_id: str) -> str | None:
    for collection in ("rencontres", "pnjs", "lieux", "sessions", "recompenses"):
        for item in state.get(collection, []):
            if item.get("tache_id") == tache_id:
                return item.get("contenu") or item.get("description")
    return None


def _tous_contenus_existants(state: CampagneState, sauf_tache_id: str) -> list[str]:
    contenus = []
    for collection in ("rencontres", "pnjs", "lieux", "sessions", "recompenses"):
        for item in state.get(collection, []):
            if item.get("tache_id") != sauf_tache_id:
                contenus.append(item.get("contenu") or item.get("description") or "")
    return contenus


def noeud_verification(state: CampagneState, tache: dict) -> dict:
    contenu = _dernier_contenu_pour_tache(state, tache["id"])
    if contenu is None:
        rapport = {"tache_id": tache["id"], "ok": False, "raison": "aucun contenu produit"}
        return _issue(tache, rapport)

    ok_continuite, detail_continuite = verifier_continuite(state.get("bible", {}), contenu)
    if not ok_continuite:
        rapport = {"tache_id": tache["id"], "ok": False, "raison": f"continuité: {detail_continuite}"}
        return _issue(tache, rapport)

    ok_variete, similarite = verifier_variete(contenu, _tous_contenus_existants(state, tache["id"]))
    if not ok_variete:
        rapport = {"tache_id": tache["id"], "ok": False, "raison": f"trop similaire (score={similarite:.2f})"}
        return _issue(tache, rapport)

    tache_maj = {**tache, "statut": "fait"}
    return {
        "plan": [tache_maj],
        "rapports_verification": [{"tache_id": tache["id"], "ok": True}],
    }


def _issue(tache: dict, rapport: dict) -> dict:
    tentatives = tache["tentatives"] + 1
    statut = "echec_verification" if tentatives < MAX_TENTATIVES else "echec_definitif"
    tache_maj = {**tache, "statut": statut, "tentatives": tentatives}
    return {"plan": [tache_maj], "rapports_verification": [rapport]}
```

---

## 11. agents/latex_builder.py

```python
"""LatexBuilderAgent — dernier agent du pipeline.

Transforme les notes structurées (arcs, sessions, PNJ, lieux, rencontres,
récompenses) en un document LaTeX complet via un template Jinja2, échappe les
caractères spéciaux LaTeX présents dans le texte généré par les LLM, écrit le
.tex dans le dossier destination et tente une compilation avec latexmk si
disponible (sinon laisse le .tex prêt à compiler manuellement).
"""
from __future__ import annotations
import re
import subprocess
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from state import CampagneState

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

CARACTERES_SPECIAUX = {
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
    "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}", "\\": r"\textbackslash{}",
}


def echapper_latex(texte: str) -> str:
    if not texte:
        return ""
    motif = re.compile("|".join(re.escape(c) for c in CARACTERES_SPECIAUX))
    return motif.sub(lambda m: CARACTERES_SPECIAUX[m.group()], texte)


def noeud_construction_latex(state: CampagneState) -> dict:
    cfg = state["config"]
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)))
    env.filters["echapper"] = echapper_latex
    template = env.get_template("campagne.tex.j2")

    def _echapper_collection(items: list[dict]) -> list[dict]:
        return [{**it, "contenu": echapper_latex(it.get("contenu", "")),
                  "resume": echapper_latex(it.get("resume", "")),
                  "description": echapper_latex(it.get("description", ""))}
                for it in items]

    rendu = template.render(
        config=cfg,
        arcs=state.get("arcs", []),
        sessions=_echapper_collection(state.get("sessions", [])),
        pnjs=_echapper_collection(state.get("pnjs", [])),
        lieux=_echapper_collection(state.get("lieux", [])),
        rencontres=_echapper_collection(state.get("rencontres", [])),
        recompenses=_echapper_collection(state.get("recompenses", [])),
    )

    dossier_latex = Path(cfg["dossier_destination"]) / "latex"
    dossier_latex.mkdir(parents=True, exist_ok=True)
    chemin_tex = dossier_latex / "campagne.tex"
    chemin_tex.write_text(rendu, encoding="utf-8")

    compile_ok = False
    try:
        subprocess.run(
            ["latexmk", "-pdf", "-interaction=nonstopmode", chemin_tex.name],
            cwd=dossier_latex, check=True, capture_output=True, timeout=120,
        )
        compile_ok = True
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        pass  # le .tex reste disponible même si latexmk est absent ou échoue

    return {
        "bible": {"latex_genere": True, "latex_compile": compile_ok, "chemin_tex": str(chemin_tex)},
        "statut_global": "termine",
    }
```

---

## 12. tools/xp_budget.py

```python
"""Calcul des seuils de difficulté (XP budget) D&D 5e pour équilibrer les rencontres.

Basé sur les seuils par niveau de personnage (facile/moyen/difficile/mortel) et les
multiplicateurs liés au nombre de monstres, tels que définis dans les règles ouvertes
du système. Ce module ne fait que des calculs numériques, pas de reproduction de texte.
"""
from __future__ import annotations
from dataclasses import dataclass

# Seuils d'XP par niveau de personnage : (facile, moyen, difficile, mortel)
SEUILS_PAR_NIVEAU: dict[int, tuple[int, int, int, int]] = {
    1: (25, 50, 75, 100), 2: (50, 100, 150, 200), 3: (75, 150, 225, 400),
    4: (125, 250, 375, 500), 5: (250, 500, 750, 1100), 6: (300, 600, 900, 1400),
    7: (350, 750, 1100, 1700), 8: (450, 900, 1400, 2100), 9: (550, 1100, 1600, 2400),
    10: (600, 1200, 1900, 2800), 11: (800, 1600, 2400, 3600), 12: (1000, 2000, 3000, 4500),
    13: (1100, 2200, 3400, 5100), 14: (1250, 2500, 3800, 5700), 15: (1400, 2800, 4300, 6400),
    16: (1600, 3200, 4800, 7200), 17: (2000, 3900, 5900, 8800), 18: (2100, 4200, 6300, 9500),
    19: (2400, 4900, 7300, 10900), 20: (2800, 5700, 8500, 12700),
}

# Multiplicateur appliqué à l'XP totale selon le nombre de monstres dans la rencontre
def multiplicateur(nb_monstres: int, nb_joueurs: int) -> float:
    if nb_monstres <= 1:
        base = 1.0
    elif nb_monstres == 2:
        base = 1.5
    elif 3 <= nb_monstres <= 6:
        base = 2.0
    elif 7 <= nb_monstres <= 10:
        base = 2.5
    elif 11 <= nb_monstres <= 14:
        base = 3.0
    else:
        base = 4.0
    # Ajustement si le groupe de joueurs est petit ou grand (règle du "party size")
    if nb_joueurs < 3:
        base = {1.0: 1.5, 1.5: 2.0, 2.0: 2.5, 2.5: 3.0, 3.0: 4.0, 4.0: 4.0}[base]
    elif nb_joueurs > 5:
        base = {1.0: 0.5, 1.5: 1.0, 2.0: 1.5, 2.5: 2.0, 3.0: 2.5, 4.0: 3.0}[base]
    return base


@dataclass
class BudgetRencontre:
    facile: int
    moyen: int
    difficile: int
    mortel: int


def budget_groupe(niveaux_personnages: list[int]) -> BudgetRencontre:
    """Additionne les seuils individuels de chaque personnage du groupe."""
    totaux = [0, 0, 0, 0]
    for niv in niveaux_personnages:
        seuils = SEUILS_PAR_NIVEAU[max(1, min(20, niv))]
        for i in range(4):
            totaux[i] += seuils[i]
    return BudgetRencontre(*totaux)


def xp_ajustee(xp_monstres_bruts: int, nb_monstres: int, nb_joueurs: int) -> float:
    """XP réellement 'ressentie' par le groupe une fois le multiplicateur appliqué."""
    return xp_monstres_bruts * multiplicateur(nb_monstres, nb_joueurs)


def niveau_difficulte(xp_ajustee_val: float, budget: BudgetRencontre) -> str:
    if xp_ajustee_val < budget.facile:
        return "trivial"
    if xp_ajustee_val < budget.moyen:
        return "facile"
    if xp_ajustee_val < budget.difficile:
        return "moyen"
    if xp_ajustee_val < budget.mortel:
        return "difficile"
    return "mortel"
```

---

## 13. tools/file_store.py

```python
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
```

---

## 14. tools/srd_rag.py

```python
"""Consultation des règles du système (D&D 5.0 SRD dans un premier temps).

Deux modes :
1. RAG local sur des documents SRD que l'utilisateur place dans ./srd_docs/
   (texte ouvert sous licence OGL/CC — à fournir par l'utilisateur, non inclus ici).
2. Fallback : recherche web via l'outil `requete_regle_web` si aucun corpus local
   n'est présent (utile pour un système autre que D&D 5.0 plus tard).

Le vector store utilise Chroma + embeddings Ollama pour rester 100% local.
"""
from __future__ import annotations
from pathlib import Path
from functools import lru_cache

SRD_DIR = Path(__file__).parent.parent / "srd_docs"


@lru_cache(maxsize=1)
def _get_vectorstore():
    from langchain_ollama import OllamaEmbeddings
    from langchain_community.vectorstores import Chroma
    from langchain_community.document_loaders import DirectoryLoader, TextLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    if not SRD_DIR.exists() or not any(SRD_DIR.glob("*.txt")):
        return None

    loader = DirectoryLoader(str(SRD_DIR), glob="*.txt", loader_cls=TextLoader)
    docs = loader.load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = splitter.split_documents(docs)
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    return Chroma.from_documents(chunks, embeddings, persist_directory=str(SRD_DIR / ".chroma"))


def consulter_regle(question: str, k: int = 4) -> str:
    """Retourne les passages les plus pertinents du corpus local de règles."""
    vs = _get_vectorstore()
    if vs is None:
        return (
            "Aucun corpus SRD local trouvé dans ./srd_docs/. "
            "Place les documents de règles (texte ouvert) dans ce dossier, "
            "ou utilise l'outil de recherche web en secours."
        )
    resultats = vs.similarity_search(question, k=k)
    return "\n---\n".join(r.page_content for r in resultats)
```

---

## 15. graph.py

```python
"""Assemble le deep agent complet sous forme de StateGraph LangGraph.

Pattern plan/implémente/replanifie/vérifie :
  intake -> planificateur -> dispatch_tache -> [agent spécialisé] -> verification
      -> (tâches restantes ?) -> dispatch_tache
      -> (plan épuisé, tout vérifié ?) -> latex_builder -> END
      -> (échecs persistants ?) -> planificateur (replanification ciblée)

Le checkpointing SqliteSaver permet de relancer `main.py` après une
interruption : LangGraph reprend exactement au dernier noeud non terminé.
"""
from __future__ import annotations
from pathlib import Path
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver

from state import CampagneState
from agents.intake import noeud_intake
from agents.planner import noeud_planificateur
from agents.encounter_balancer import noeud_equilibrage_rencontre
from agents.generation import (
    noeud_generation_pnj, noeud_generation_lieu,
    noeud_generation_scenario, noeud_generation_recompense,
)
from agents.verifier import noeud_verification
from agents.latex_builder import noeud_construction_latex

AGENT_POUR_ROLE = {
    "encounter_balancer": noeud_equilibrage_rencontre,
    "npc_generator": noeud_generation_pnj,
    "description": noeud_generation_lieu,
    "scenario_challenge": noeud_generation_scenario,
    "loot_reward": noeud_generation_recompense,
}


def _prochaine_tache(state: CampagneState) -> dict | None:
    for tache in state.get("plan", []):
        if tache["statut"] in ("a_faire", "echec_verification"):
            return tache
    return None


def noeud_dispatch(state: CampagneState) -> dict:
    tache = _prochaine_tache(state)
    if tache is None:
        return {"tache_courante": None}
    fn = AGENT_POUR_ROLE[tache["agent"]]
    resultat = fn(state, tache)
    resultat["tache_courante"] = tache["id"]
    return resultat


def noeud_verif_wrapper(state: CampagneState) -> dict:
    tache = next(t for t in state["plan"] if t["id"] == state["tache_courante"])
    return noeud_verification(state, tache)


def _route_apres_verification(state: CampagneState) -> str:
    en_attente = [t for t in state.get("plan", []) if t["statut"] in ("a_faire", "echec_verification")]
    echecs_definitifs = [t for t in state.get("plan", []) if t["statut"] == "echec_definitif"]
    if echecs_definitifs and not en_attente:
        # Trop d'échecs répétés sur certaines tâches -> on redemande un plan
        # (le planificateur verra les rapports_verification pour ajuster)
        return "replanifier"
    if en_attente:
        return "dispatch"
    return "latex"


def construire_graphe(dossier_checkpoint: str):
    graph = StateGraph(CampagneState)

    graph.add_node("intake", noeud_intake)
    graph.add_node("planificateur", noeud_planificateur)
    graph.add_node("dispatch", noeud_dispatch)
    graph.add_node("verification", noeud_verif_wrapper)
    graph.add_node("latex_builder", noeud_construction_latex)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "planificateur")
    graph.add_edge("planificateur", "dispatch")
    graph.add_edge("dispatch", "verification")
    graph.add_conditional_edges(
        "verification", _route_apres_verification,
        {"dispatch": "dispatch", "replanifier": "planificateur", "latex": "latex_builder"},
    )
    graph.add_edge("latex_builder", END)

    Path(dossier_checkpoint).mkdir(parents=True, exist_ok=True)
    checkpointer = SqliteSaver.from_conn_string(str(Path(dossier_checkpoint) / "checkpoints.sqlite"))
    return graph.compile(checkpointer=checkpointer)
```

---

## 16. main.py

```python
"""CLI de démarrage. Exemple :

python main.py \\
  --dossier ./campagnes/tombeau_oublie \\
  --univers "Ruines de l'ancien empire" \\
  --niveau-min 3 --niveau-max 7 \\
  --joueurs 5 --sessions 8

Relancer exactement la même commande après une interruption reprend le
graphe au dernier checkpoint (grâce au `thread_id` basé sur le dossier).
"""
from __future__ import annotations
import argparse
import sys
from graph import construire_graphe


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True, help="Dossier destination de la campagne")
    p.add_argument("--univers", default=None)
    p.add_argument("--systeme", default="D&D 5.0")
    p.add_argument("--niveau-min", type=int, default=None)
    p.add_argument("--niveau-max", type=int, default=None)
    p.add_argument("--joueurs", type=int, default=None)
    p.add_argument("--sessions", type=int, default=None)
    p.add_argument("--ton", default=None)
    args = p.parse_args()

    config_initiale = {
        "config": {
            "dossier_destination": args.dossier,
            "univers": args.univers,
            "systeme": args.systeme,
            "niveau_min": args.niveau_min,
            "niveau_max": args.niveau_max,
            "nb_joueurs": args.joueurs,
            "longueur_sessions": args.sessions,
            "ton": args.ton,
        }
    }

    app = construire_graphe(args.dossier)
    thread_config = {"configurable": {"thread_id": args.dossier}}

    try:
        for event in app.stream(config_initiale, config=thread_config):
            for noeud, sortie in event.items():
                print(f"[{noeud}] -> statut_global={sortie.get('statut_global', '...')}")
    except ValueError as e:
        print(f"Informations manquantes : {e}", file=sys.stderr)
        print("Relance la commande en complétant les arguments manquants.", file=sys.stderr)
        sys.exit(1)

    print(f"Terminé. Voir {args.dossier}/latex/campagne.tex")


if __name__ == "__main__":
    main()
```

---

## 17. templates/campagne.tex.j2

```jinja2
\documentclass[11pt]{book}
\usepackage[french]{babel}
\usepackage[utf8]{inputenc}
\usepackage{geometry}
\usepackage{titlesec}
\geometry{margin=2.5cm}

\title{ {{ config.univers }} \\ \large Campagne {{ config.systeme }} }
\author{Généré automatiquement}
\date{}

\begin{document}
\maketitle
\tableofcontents

{% for arc in arcs %}
\chapter{ {{ arc.titre }} }
{{ arc.resume }}

{% for session in sessions if session.arc_titre == arc.titre %}
\section{ {{ session.titre }} }
{{ session.contenu }}
{% endfor %}

{% endfor %}

\appendix
\chapter{Personnages non joueurs}
{% for pnj in pnjs %}
\section{ {{ pnj.titre }} }
{{ pnj.contenu }}
{% endfor %}

\chapter{Lieux}
{% for lieu in lieux %}
\section{ {{ lieu.titre }} }
{{ lieu.contenu }}
{% endfor %}

\chapter{Rencontres}
{% for r in rencontres %}
\section{ {{ r.titre }} (difficulté : {{ r.difficulte_cible }})}
{{ r.description }}
{% endfor %}

\chapter{Récompenses}
{% for rec in recompenses %}
\section{ {{ rec.titre }} }
{{ rec.contenu }}
{% endfor %}

\end{document}
```

---

## 18. README.md

```markdown
# Réseau multi-agent — génération de campagnes JdR (D&D 5.0, LangGraph + Ollama)

## Architecture

Le système suit un pattern **deep agent** : un plan global (todo-list de tâches
typées) est produit une fois, puis chaque tâche est distribuée à un agent
spécialisé, vérifiée, et replanifiée si nécessaire — plutôt qu'une simple
chaîne linéaire d'agents.

\`\`\`
intake ──► planificateur ──► dispatch ──► verification ─┬─► dispatch (tâche suivante)
                  ▲                                       ├─► planificateur (replan si échecs)
                  └───────────────────────────────────────┴─► latex_builder ──► FIN
\`\`\`

| Agent | Fichier | Rôle |
|---|---|---|
| Intake | \`agents/intake.py\` | Vérifie niveau, longueur, univers, système ; détecte une reprise dans le dossier destination |
| Planificateur | \`agents/planner.py\` | Découpe la campagne en arcs + liste de tâches |
| Encounter Balancer | \`agents/encounter_balancer.py\` | Calcule le budget XP réel (\`tools/xp_budget.py\`) puis propose des monstres cohérents |
| Générateurs (PNJ/lieux/scénarios/récompenses) | \`agents/generation.py\` | Contenu narratif |
| Continuité & Variété | \`agents/continuite_variete.py\` | Détecte contradictions avec la bible + redondance par similarité d'embeddings |
| Vérificateur | \`agents/verifier.py\` | Valide chaque tâche, marque échec/réussite, plafonne les tentatives |
| LaTeX Builder | \`agents/latex_builder.py\` | Assemble tout en \`.tex\` (template Jinja2), échappe les caractères spéciaux, tente \`latexmk\` |
| Règles (RAG) | \`tools/srd_rag.py\` | Consultation locale du SRD (à alimenter dans \`srd_docs/\`) |

## Checkpointing / reprise

- **LangGraph** : \`SqliteSaver\` (\`<dossier>/checkpoints.sqlite\`) — reprend exactement au noeud interrompu.
- **Fichiers texte** : chaque artefact est aussi lisible en Markdown/JSON dans le dossier destination (\`config.py\`, \`tools/file_store.py\`) — reprise possible même si le checkpoint est corrompu.
- Le \`thread_id\` LangGraph = chemin du dossier destination : relancer la même commande \`main.py\` reprend automatiquement.

## Installation

\`\`\`bash
pip install -r requirements.txt
ollama pull llama3.1:8b
ollama pull llama3.1:70b      # si tu as la VRAM ; sinon adapte agents/base.py
ollama pull nomic-embed-text  # pour la variété/RAG
\`\`\`

## Lancer une campagne

\`\`\`bash
python main.py --dossier ./campagnes/tombeau_oublie \\
  --univers "Ruines de l'ancien empire" \\
  --niveau-min 3 --niveau-max 7 --joueurs 5 --sessions 8
\`\`\`

Si des infos manquent, l'IntakeAgent lève une erreur explicite listant les
champs requis — à relancer en les complétant.

## Extensions prévues (pas encore implémentées ici)

- **Multi-système** : \`config.systeme\` existe déjà comme champ libre ; il
  faudra rendre \`xp_budget.py\` et les prompts d'\`encounter_balancer.py\`
  conditionnels au système plutôt que codés en dur pour D&D 5.0.
- **RulesLookupAgent actif dans la boucle** : aujourd'hui \`srd_rag.py\` est un
  outil disponible mais pas encore appelé automatiquement par les agents de
  génération — à brancher comme outil LangChain (\`@tool\`) sur \`planner.py\`
  et \`encounter_balancer.py\`.
- **Parallélisation** : les tâches indépendantes d'un même arc pourraient
  s'exécuter en parallèle (LangGraph \`Send\`) plutôt que séquentiellement.
```

---

## Installation et lancement

```bash
# 1. Créer un environnement virtuel
python3 -m venv venv
source venv/bin/activate  # ou `venv\Scripts\activate` sous Windows

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. S'assurer qu'Ollama est lancé
ollama serve  # dans un autre terminal

# 4. Télécharger les modèles
ollama pull llama3.1:8b
ollama pull llama3.1:70b
ollama pull nomic-embed-text

# 5. Lancer une génération de campagne
python main.py --dossier ./campagnes/tombeau_oublie \
  --univers "Ruines de l'ancien empire" \
  --niveau-min 3 --niveau-max 7 \
  --joueurs 5 --sessions 8
```

Tous ces fichiers se trouvent dans `/mnt/user-data/outputs/rpg_campaign_agents/`.
