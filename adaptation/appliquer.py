"""Fusion assistée des propositions du script 2.

Choix de conception important : les listes d'état du script 1 (pnjs, lieux,
rencontres...) utilisent des reducers LangGraph `operator.add` — les mettre à
jour via `app.update_state()` les ADDITIONNERAIT plutôt que de les remplacer,
ce qui dupliquerait silencieusement du contenu. Plutôt que de contourner ça
de façon fragile, ce module applique les adaptations comme un ADDENDUM
traçable (fichier `adaptations_appliquees.json` + chapitre LaTeX séparé) :
le contenu original du script 1 n'est jamais réécrit, seulement complété.
C'est aussi plus sain pour une table de jeu : on voit ce qui a changé et
pourquoi, comme un changelog de campagne.
"""
from __future__ import annotations
import json
import re
import sys
from datetime import datetime
from pathlib import Path

_RACINE = Path(__file__).resolve().parent.parent
if str(_RACINE) not in sys.path:
    sys.path.insert(0, str(_RACINE))

MOTIF_CIBLE = re.compile(r"^\s*[-*]\s*\[Cible:\s*(?P<cible>[^\]]+)\]\s*(?P<note>.+)$", re.MULTILINE)


def trouver_derniere_proposition(dossier_propositions: str) -> Path:
    d = Path(dossier_propositions)
    fichiers = sorted(d.glob("proposition_*.json"), key=lambda p: p.stat().st_mtime)
    if not fichiers:
        raise ValueError(f"Aucun fichier proposition_*.json trouvé dans {dossier_propositions}")
    return fichiers[-1]


def charger_propositions(chemin_json: str) -> list[dict]:
    return json.loads(Path(chemin_json).read_text(encoding="utf-8"))


def extraire_cibles(proposition: dict) -> list[dict]:
    """Découpe le texte libre d'une proposition en modifications ciblées
    (une par puce '[Cible: ...]'), pour permettre une acceptation granulaire."""
    contenu = proposition.get("contenu", "")
    trouvailles = [
        {"cible": m.group("cible").strip(), "note": m.group("note").strip()}
        for m in MOTIF_CIBLE.finditer(contenu)
    ]
    if not trouvailles:
        # Filet de sécurité si le LLM n'a pas respecté le format demandé :
        # on garde la proposition entière, sans cible identifiée précisément.
        trouvailles = [{"cible": "(cible non identifiée — voir texte complet)", "note": contenu}]
    for t in trouvailles:
        t["personnage"] = proposition.get("personnage")
        t["type"] = proposition.get("type")
        t["titre_proposition"] = proposition.get("titre")
    return trouvailles


def lister_pour_selection(propositions: list[dict]) -> list[dict]:
    """Aplati toutes les propositions en items sélectionnables individuellement
    et les affiche numérotés pour un choix interactif."""
    items = []
    for p in propositions:
        items.extend(extraire_cibles(p))
    for i, item in enumerate(items):
        entete = f"[{i}] ({item['type']}"
        if item.get("personnage"):
            entete += f", {item['personnage']}"
        entete += f") Cible: {item['cible']}"
        print(entete)
        print(f"     {item['note'][:160]}{'...' if len(item['note']) > 160 else ''}")
    return items


def choisir_interactivement(items: list[dict]) -> list[dict]:
    brut = input("\nIndices à appliquer (ex: 0,2,4 ; 'tous' ; 'aucun') : ").strip().lower()
    if brut in ("aucun", ""):
        return []
    if brut == "tous":
        return items
    indices = [int(x) for x in brut.split(",") if x.strip().isdigit()]
    return [items[i] for i in indices if 0 <= i < len(items)]


def charger_adaptations_appliquees(dossier_campagne: str) -> list[dict]:
    chemin = Path(dossier_campagne) / "adaptations_appliquees.json"
    if not chemin.exists():
        return []
    return json.loads(chemin.read_text(encoding="utf-8"))


def sauvegarder_adaptations_appliquees(dossier_campagne: str, nouvelles: list[dict]) -> list[dict]:
    existantes = charger_adaptations_appliquees(dossier_campagne)
    dejavu = {(a["cible"], a["note"]) for a in existantes}
    for n in nouvelles:
        cle = (n["cible"], n["note"])
        if cle not in dejavu:
            n["date_application"] = datetime.now().isoformat(timespec="minutes")
            existantes.append(n)
            dejavu.add(cle)
    chemin = Path(dossier_campagne) / "adaptations_appliquees.json"
    chemin.write_text(json.dumps(existantes, ensure_ascii=False, indent=2), encoding="utf-8")
    return existantes


def regenerer_latex_avec_adaptations(dossier_campagne: str) -> Path:
    """Régénère campagne.tex via le script 1 (contenu original inchangé), puis
    ajoute un chapitre 'Adaptations appliquées' juste avant \\end{document} —
    jamais d'écrasement des chapitres existants."""
    import subprocess
    from graph import construire_graphe  # script 1
    from agents.latex_builder import noeud_construction_latex, echapper_latex  # script 1

    app = construire_graphe(dossier_campagne)
    thread_config = {"configurable": {"thread_id": dossier_campagne}}
    snapshot = app.get_state(thread_config)
    if not snapshot.values:
        raise ValueError(f"Aucun état de campagne trouvé pour '{dossier_campagne}'.")

    noeud_construction_latex(snapshot.values)  # réécrit latex/campagne.tex à l'identique (base)

    chemin_tex = Path(dossier_campagne) / "latex" / "campagne.tex"
    texte = chemin_tex.read_text(encoding="utf-8")

    adaptations = charger_adaptations_appliquees(dossier_campagne)
    if adaptations:
        chapitre = "\\chapter{Adaptations appliquées}\n"
        chapitre += (
            "% Chapitre généré par adaptation/appliquer.py — "
            "addendum traçable, le contenu original n'est jamais modifié.\n"
        )
        for a in adaptations:
            entete = echapper_latex(a["cible"])
            chapitre += f"\\section{{{entete}}}\n{echapper_latex(a['note'])}\n\n"
        texte = texte.replace("\\end{document}", chapitre + "\n\\end{document}")
        chemin_tex.write_text(texte, encoding="utf-8")

    try:
        subprocess.run(
            ["latexmk", "-pdf", "-interaction=nonstopmode", chemin_tex.name],
            cwd=chemin_tex.parent, check=True, capture_output=True, timeout=120,
        )
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        pass

    return chemin_tex
