"""CLI de démarrage. Exemple (première génération) :

python main.py \
  --dossier ./campagnes/tombeau_oublie \
  --univers "Ruines de l'ancien empire" \
  --niveau-min 3 --niveau-max 7 \
  --joueurs 5 --sessions 8

Les arguments sont sauvegardés dans <dossier>/args.json à la première
exécution. Pour reprendre après une interruption, seul --dossier suffit :

python main.py --dossier ./campagnes/tombeau_oublie

Les arguments passés explicitement ont toujours priorité sur les valeurs
sauvegardées, ce qui permet de modifier un paramètre à la reprise.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from graph import construire_graphe

_ARGS_FILE = "args.json"


def _charger_args_sauvegardes(dossier: str) -> dict:
    """Lit args.json dans le dossier de campagne, retourne {} si absent."""
    path = Path(dossier) / _ARGS_FILE
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _sauvegarder_args(dossier: str, args: argparse.Namespace) -> None:
    """Persiste les arguments résolus dans args.json."""
    Path(dossier).mkdir(parents=True, exist_ok=True)
    data = {
        "univers": args.univers,
        "systeme": args.systeme,
        "niveau_min": args.niveau_min,
        "niveau_max": args.niveau_max,
        "joueurs": args.joueurs,
        "sessions": args.sessions,
        "ton": args.ton,
    }
    path = Path(dossier) / _ARGS_FILE
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(
        description="Génère ou reprend une campagne JdR. "
                    "Seul --dossier est requis pour une reprise."
    )
    p.add_argument("--dossier", required=True, help="Dossier destination de la campagne")
    p.add_argument("--univers", default=None)
    p.add_argument("--systeme", default=None)
    p.add_argument("--niveau-min", type=int, default=None)
    p.add_argument("--niveau-max", type=int, default=None)
    p.add_argument("--joueurs", type=int, default=None)
    p.add_argument("--sessions", type=int, default=None)
    p.add_argument("--ton", default=None)

    # Parse une première fois pour récupérer --dossier uniquement
    args, _ = p.parse_known_args()
    saved = _charger_args_sauvegardes(args.dossier)

    # Injecter les valeurs sauvegardées comme defaults ; les arguments
    # fournis explicitement sur la ligne de commande les écrasent.
    p.set_defaults(
        systeme=saved.get("systeme", "D&D 5.0"),
        univers=saved.get("univers"),
        niveau_min=saved.get("niveau_min"),
        niveau_max=saved.get("niveau_max"),
        joueurs=saved.get("joueurs"),
        sessions=saved.get("sessions"),
        ton=saved.get("ton"),
    )
    args = p.parse_args()

    _sauvegarder_args(args.dossier, args)

    if saved:
        print(f"Arguments chargés depuis {args.dossier}/{_ARGS_FILE}")
    else:
        print(f"Arguments sauvegardés dans {args.dossier}/{_ARGS_FILE}")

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
