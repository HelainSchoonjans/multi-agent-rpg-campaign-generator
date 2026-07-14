"""CLI de fusion assistée. Exemples :

# Choix interactif parmi la dernière proposition générée
python -m adaptation.appliquer_main --dossier-campagne ./campagnes/tombeau_oublie

# Cibler un fichier de proposition précis, appliquer sans prompt (automatisation/CI)
python -m adaptation.appliquer_main --dossier-campagne ./campagnes/tombeau_oublie \\
  --proposition ./campagnes/tombeau_oublie/propositions/proposition_20260713_1200.json \\
  --indices 0,2 --regenerer-latex

Rien n'est jamais appliqué sans une sélection explicite (interactive par
défaut, ou --indices / --tous si scripté).
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
from adaptation.appliquer import (
    trouver_derniere_proposition, charger_propositions, lister_pour_selection,
    choisir_interactivement, sauvegarder_adaptations_appliquees,
    regenerer_latex_avec_adaptations,
)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--dossier-campagne", required=True)
    p.add_argument("--proposition", default=None, help="Chemin d'un proposition_*.json précis (défaut: le plus récent)")
    p.add_argument("--indices", default=None, help="Indices séparés par des virgules, ex: 0,2,4 (sinon prompt interactif)")
    p.add_argument("--tous", action="store_true", help="Applique toutes les modifications sans prompt")
    p.add_argument("--regenerer-latex", action="store_true", help="Recompile campagne.tex avec le chapitre d'adaptations")
    args = p.parse_args()

    chemin_proposition = args.proposition or trouver_derniere_proposition(
        str(Path(args.dossier_campagne) / "propositions")
    )
    propositions = charger_propositions(str(chemin_proposition))
    print(f"Propositions chargées depuis {chemin_proposition}\n")

    items = lister_pour_selection(propositions)
    if not items:
        print("Aucune modification proposée dans ce fichier.")
        return

    if args.tous:
        retenues = items
    elif args.indices is not None:
        idx = [int(x) for x in args.indices.split(",") if x.strip().isdigit()]
        retenues = [items[i] for i in idx if 0 <= i < len(items)]
    else:
        retenues = choisir_interactivement(items)

    if not retenues:
        print("Aucune modification retenue — rien n'a été appliqué.")
        return

    appliquees = sauvegarder_adaptations_appliquees(args.dossier_campagne, retenues)
    print(f"\n{len(retenues)} modification(s) ajoutée(s) à adaptations_appliquees.json "
          f"({len(appliquees)} au total).")

    if args.regenerer_latex:
        try:
            chemin_tex = regenerer_latex_avec_adaptations(args.dossier_campagne)
            print(f"LaTeX régénéré : {chemin_tex}")
        except ValueError as e:
            print(f"Erreur lors de la régénération LaTeX : {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
