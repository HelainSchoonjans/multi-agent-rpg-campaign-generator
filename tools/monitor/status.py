"""Affiche un instantané de l'état de génération d'une campagne.

Usage :
    python tools/monitor/status.py --dossier ./campagnes/pierrenoire
"""
from __future__ import annotations
import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import msgpack
except ImportError:
    print("msgpack manquant — lance : pip install msgpack", file=sys.stderr)
    sys.exit(1)

# ── Couleurs ANSI (désactivées si stdout n'est pas un TTY) ────────────────────
_TTY = sys.stdout.isatty()

def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _TTY else text

GREEN  = lambda t: _c("32", t)
YELLOW = lambda t: _c("33", t)
RED    = lambda t: _c("31", t)
CYAN   = lambda t: _c("36", t)
BOLD   = lambda t: _c("1",  t)
DIM    = lambda t: _c("2",  t)


# ── Helpers DB ────────────────────────────────────────────────────────────────

def _open(dossier: str) -> sqlite3.Connection:
    db = Path(dossier) / "checkpoints.sqlite"
    if not db.exists():
        print(RED(f"Base introuvable : {db}"), file=sys.stderr)
        sys.exit(1)
    return sqlite3.connect(str(db))


def _latest(conn: sqlite3.Connection, channel: str):
    cur = conn.execute(
        "SELECT value FROM writes WHERE channel=? ORDER BY checkpoint_id DESC LIMIT 1",
        (channel,),
    )
    row = cur.fetchone()
    return msgpack.unpackb(row[0], raw=False) if row else None


def _ts_from_checkpoint(conn: sqlite3.Connection) -> str | None:
    """Extrait le timestamp ISO du dernier checkpoint via le blob 'ts'."""
    cur = conn.execute(
        "SELECT checkpoint FROM checkpoints ORDER BY checkpoint_id DESC LIMIT 1"
    )
    row = cur.fetchone()
    if not row:
        return None
    try:
        chk = msgpack.unpackb(row[0], raw=False)
        return chk.get("ts")
    except Exception:
        return None


def _latest_checkpoints(conn: sqlite3.Connection, n: int = 8) -> list[dict]:
    """Retourne les n derniers checkpoints avec timestamp, step et canaux mis à jour."""
    cur = conn.execute(
        "SELECT checkpoint_id, checkpoint, metadata FROM checkpoints "
        "ORDER BY checkpoint_id DESC LIMIT ?",
        (n,),
    )
    rows = cur.fetchall()
    results = []
    for chk_id, chk_raw, meta_raw in rows:
        try:
            chk  = msgpack.unpackb(chk_raw, raw=False)
            meta = json.loads(meta_raw)
            results.append({
                "id":       chk_id,
                "ts":       chk.get("ts", "?"),
                "step":     meta.get("step", "?"),
                "source":   meta.get("source", "?"),
                "updated":  chk.get("updated_channels", []),
            })
        except Exception:
            pass
    return results


# ── Formatters ────────────────────────────────────────────────────────────────

_STATUS_COLOR = {
    "fait":              GREEN,
    "a_faire":           YELLOW,
    "echec_verification": RED,
    "echec_definitif":   RED,
    "en_cours":          CYAN,
}

def _fmt_statut(s: str) -> str:
    fn = _STATUS_COLOR.get(s, DIM)
    labels = {
        "fait":              "✓ fait",
        "a_faire":           "○ à faire",
        "echec_verification":"✗ échec vérif.",
        "echec_definitif":   "✗ échec définitif",
        "en_cours":          "… en cours",
    }
    return fn(labels.get(s, s))


def _fmt_ts(ts: str | None) -> str:
    if not ts:
        return DIM("?")
    try:
        dt = datetime.fromisoformat(ts)
        local = dt.astimezone()
        return local.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return ts


# ── Affichage principal ───────────────────────────────────────────────────────

def afficher_statut(dossier: str) -> None:
    conn = _open(dossier)

    ts_now   = _fmt_ts(_ts_from_checkpoint(conn))
    statut   = _latest(conn, "statut_global") or "?"
    iteration = _latest(conn, "iteration") or 0
    tache_id = _latest(conn, "tache_courante")
    plan     = _latest(conn, "plan") or []
    arcs     = _latest(conn, "arcs") or []
    errors   = conn.execute(
        "SELECT COUNT(*) FROM writes WHERE channel='__error__'"
    ).fetchone()[0]

    cur = conn.execute("SELECT COUNT(*) FROM checkpoints")
    nb_checkpoints = cur.fetchone()[0]

    # ── En-tête ───────────────────────────────────────────────────────────────
    print()
    print(BOLD(f"Campagne : {dossier}"))
    print(f"  Dernière mise à jour : {CYAN(ts_now)}")
    print(f"  Statut global        : {_STATUS_COLOR.get(statut, DIM)(statut)}")
    print(f"  Itération            : {BOLD(str(iteration))}")
    print(f"  Checkpoints          : {nb_checkpoints}")
    if errors:
        print(f"  Erreurs enregistrées : {RED(str(errors))}")

    # ── Arcs narratifs ───────────────────────────────────────────────────────
    if arcs:
        print()
        print(BOLD("Arcs narratifs"))
        for a in arcs:
            print(f"  • {a.get('titre', '?')}  "
                  f"{DIM(str(a.get('sessions_estimees', '?')) + ' sessions')}")

    # ── Plan des tâches ──────────────────────────────────────────────────────
    if plan:
        done  = sum(1 for t in plan if t["statut"] == "fait")
        total = len(plan)
        pct   = int(done / total * 100) if total else 0
        bar_w = 30
        filled = int(bar_w * done / total) if total else 0
        bar   = GREEN("█" * filled) + DIM("░" * (bar_w - filled))
        print()
        print(BOLD(f"Tâches  {done}/{total}  [{bar}] {pct}%"))
        for t in plan:
            active = " ◄" if t["id"] == tache_id else ""
            tries  = f"  {DIM('tentatives: ' + str(t['tentatives']))}" if t["tentatives"] else ""
            print(f"  {_fmt_statut(t['statut']):<28}  {t['titre']}{tries}{CYAN(active)}")
    else:
        print(DIM("\n  (aucun plan chargé)"))

    # ── Derniers checkpoints ─────────────────────────────────────────────────
    print()
    print(BOLD("Derniers checkpoints"))
    for cp in _latest_checkpoints(conn, n=8):
        updated = ", ".join(cp["updated"]) if cp["updated"] else "-"
        print(f"  {_fmt_ts(cp['ts'])}  step={str(cp['step']):>4}  "
              f"{DIM(updated)}")

    print()
    conn.close()


def main() -> None:
    p = argparse.ArgumentParser(description="Instantané de la génération d'une campagne")
    p.add_argument("--dossier", required=True, help="Dossier de la campagne")
    args = p.parse_args()
    afficher_statut(args.dossier)


if __name__ == "__main__":
    main()
