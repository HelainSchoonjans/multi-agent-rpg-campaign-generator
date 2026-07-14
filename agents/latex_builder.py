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
