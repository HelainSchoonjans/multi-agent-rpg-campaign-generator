"""CLI du script 2 (adaptation personnalisée). Exemples :

# Tissage narratif personnel uniquement (pas de scénario ciblé)
python -m adaptation.main --dossier-campagne ./campagnes/tombeau_oublie

# + adaptation en fonction des choix faits dans une session précise
python -m adaptation.main --dossier-campagne ./campagnes/tombeau_oublie \\
  --scenario-cible session_05_le_marche_noir.md

Attend dans le dossier de campagne :
  personnages/*.md        (une biographie par PJ)
  sessions_jouees/*.md    (comptes-rendus réels, distincts des sessions planifiées)

Relancer la même commande après interruption reprend au dernier checkpoint
(thread_id = dossier_campagne + scenario_cible).
"""
from __future__ import annotations
import argparse
import sys
from adaptation.graph import construire_graphe_adaptation


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--dossier-campagne", required=True, help="Dossier généré par le script 1")
    p.add_argument("--scenario-cible", default=None, help="Fichier dans sessions_jouees/ dont tirer les conséquences")
    args = p.parse_args()

    config_initiale = {
        "config": {
            "dossier_campagne": args.dossier_campagne,
            "scenario_cible": args.scenario_cible,
        }
    }

    app = construire_graphe_adaptation(args.dossier_campagne, args.scenario_cible)
    thread_id = f"{args.dossier_campagne}::{args.scenario_cible or 'general'}"
    thread_config = {"configurable": {"thread_id": thread_id}}

    try:
        for event in app.stream(config_initiale, config=thread_config):
            for noeud, sortie in event.items():
                print(f"[{noeud}] -> statut_global={sortie.get('statut_global', '...')}")
    except ValueError as e:
        print(f"Erreur : {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Terminé. Voir {args.dossier_campagne}/propositions/")


if __name__ == "__main__":
    main()
