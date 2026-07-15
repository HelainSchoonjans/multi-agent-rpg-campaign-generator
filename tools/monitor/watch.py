"""Surveille la génération en continu, en rafraîchissant l'affichage à
intervalle régulier. Appuyer sur Ctrl+C pour quitter.

Usage :
    python tools/monitor/watch.py --dossier ./campagnes/pierrenoire
    python tools/monitor/watch.py --dossier ./campagnes/pierrenoire --intervalle 30
"""
from __future__ import annotations
import argparse
import os
import sys
import time
from pathlib import Path

# Réutilise toute la logique de status.py
_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
from status import afficher_statut, _open, _latest, _ts_from_checkpoint, GREEN, RED, BOLD, DIM, CYAN

try:
    import msgpack
except ImportError:
    print("msgpack manquant — lance : pip install msgpack", file=sys.stderr)
    sys.exit(1)


def _clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _is_done(dossier: str) -> bool:
    try:
        conn = _open(dossier)
        statut = _latest(conn, "statut_global")
        conn.close()
        return statut == "termine"
    except Exception:
        return False


def watch(dossier: str, intervalle: int) -> None:
    print(BOLD(f"Surveillance de {dossier}  (Ctrl+C pour quitter, rafraîchissement toutes les {intervalle}s)"))

    derniere_iteration: int | None = None
    derniere_ts: str | None = None
    nb_sans_changement = 0

    while True:
        _clear()

        try:
            conn   = _open(dossier)
            iteration = _latest(conn, "iteration") or 0
            ts     = _ts_from_checkpoint(conn)
            conn.close()
        except Exception as e:
            print(RED(f"Erreur lecture DB : {e}"))
            iteration, ts = None, None

        # Détection de progression
        if iteration is not None and iteration == derniere_iteration:
            nb_sans_changement += 1
        else:
            nb_sans_changement = 0
        derniere_iteration = iteration
        derniere_ts = ts

        afficher_statut(dossier)

        # Avertissement si aucun changement depuis plusieurs cycles
        if nb_sans_changement >= 3:
            print(RED(f"  ⚠  Aucune progression depuis {nb_sans_changement * intervalle}s "
                      f"(itération bloquée à {iteration})"))
        elif nb_sans_changement > 0:
            print(DIM(f"  (pas de changement depuis le dernier cycle)"))

        if _is_done(dossier):
            print(GREEN(BOLD("  ✓ Génération terminée !")))
            break

        # Compteur de rafraîchissement
        for remaining in range(intervalle, 0, -1):
            sys.stdout.write(f"\r  Prochain rafraîchissement dans {remaining}s ...  ")
            sys.stdout.flush()
            time.sleep(1)
        print()


def main() -> None:
    p = argparse.ArgumentParser(description="Surveillance en direct de la génération")
    p.add_argument("--dossier",    required=True,       help="Dossier de la campagne")
    p.add_argument("--intervalle", type=int, default=60, help="Secondes entre chaque rafraîchissement (défaut : 60)")
    args = p.parse_args()

    try:
        watch(args.dossier, args.intervalle)
    except KeyboardInterrupt:
        print("\nSurveillance arrêtée.")


if __name__ == "__main__":
    main()
