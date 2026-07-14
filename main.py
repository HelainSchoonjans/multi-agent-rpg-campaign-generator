"""CLI de démarrage. Exemple :

python main.py \
  --dossier ./campagnes/tombeau_oublie \
  --univers "Ruines de l'ancien empire" \
  --niveau-min 3 --niveau-max 7 \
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
