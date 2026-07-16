#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
afficher_campagne.py
=====================

Affiche le contenu déjà généré d'une campagne de jeu de rôle, à partir des
checkpoints SQLite créés par LangGraph (fichiers checkpoints.sqlite /
checkpoints.sqlite-wal / checkpoints.sqlite-shm).

Le script ne dépend d'aucune bibliothèque tierce (ni `langgraph`, ni
`msgpack`) : il embarque un petit décodeur MessagePack pur Python suffisant
pour lire les checkpoints (config, plan, bible, arcs, sessions, rencontres,
pnjs, lieux, récompenses, rapports de vérification...).

Organisation attendue sur disque (par défaut) :

    ./campagnes/<nom_campagne>/checkpoints.sqlite
    ./campagnes/<nom_campagne>/checkpoints.sqlite-wal   (optionnel)
    ./campagnes/<nom_campagne>/checkpoints.sqlite-shm   (optionnel)

Exemples d'utilisation :

    # Aperçu de la campagne "pierrenoire" (dernier checkpoint)
    python afficher_campagne.py --campagne pierrenoire

    # Contenu complet (sans troncature) d'une section précise
    python afficher_campagne.py --campagne pierrenoire --section sessions --complet

    # Lister les campagnes disponibles
    python afficher_campagne.py --lister-campagnes

    # Voir l'historique des checkpoints (itérations successives)
    python afficher_campagne.py --campagne pierrenoire --historique

    # Générer un fichier Markdown (défaut : ./campagnes/pierrenoire/pierrenoire.md) plutôt qu'un
    # affichage console
    python afficher_campagne.py --campagne pierrenoire --format markdown

    # Exporter l'état brut décodé en JSON
    python afficher_campagne.py --campagne pierrenoire --format json --sortie etat.json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import struct
import sys
import textwrap
from pathlib import Path
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Décodeur MessagePack minimal (pas de dépendance externe)
# ---------------------------------------------------------------------------
#
# LangGraph sérialise ses checkpoints en MessagePack (colonne `type` =
# "msgpack" dans la table `checkpoints`). Les types "ext" (utilisés pour les
# objets Python non nativement supportés par msgpack, ex: certains objets
# LangChain) sont décodés au mieux : on tente d'abord un JSON, sinon on
# restitue une représentation lisible plutôt que de faire planter le script.


class MsgpackDecodeError(Exception):
    pass


class _Unpacker:
    __slots__ = ("data", "pos", "length")

    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.length = len(data)

    def _read(self, n: int) -> bytes:
        if self.pos + n > self.length:
            raise MsgpackDecodeError(
                f"Fin de données inattendue (pos={self.pos}, besoin={n}, total={self.length})"
            )
        out = self.data[self.pos:self.pos + n]
        self.pos += n
        return out

    def _read_ext_payload(self, type_code: int, payload: bytes):
        try:
            text = payload.decode("utf-8")
            try:
                return {"__msgpack_ext_type__": type_code, "valeur": json.loads(text)}
            except (json.JSONDecodeError, ValueError):
                return {"__msgpack_ext_type__": type_code, "valeur": text}
        except UnicodeDecodeError:
            return {"__msgpack_ext_type__": type_code, "valeur": payload.hex()}

    def unpack(self):
        b = self._read(1)[0]

        if b <= 0x7F:  # positive fixint
            return b
        if 0x80 <= b <= 0x8F:  # fixmap
            return self._unpack_map(b & 0x0F)
        if 0x90 <= b <= 0x9F:  # fixarray
            return self._unpack_array(b & 0x0F)
        if 0xA0 <= b <= 0xBF:  # fixstr
            n = b & 0x1F
            return self._read(n).decode("utf-8", errors="replace")
        if b >= 0xE0:  # negative fixint
            return b - 0x100

        if b == 0xC0:
            return None
        if b == 0xC2:
            return False
        if b == 0xC3:
            return True

        if b == 0xC4:
            n = self._read(1)[0]
            return self._read(n)
        if b == 0xC5:
            n = struct.unpack(">H", self._read(2))[0]
            return self._read(n)
        if b == 0xC6:
            n = struct.unpack(">I", self._read(4))[0]
            return self._read(n)

        if b == 0xC7:
            n = self._read(1)[0]
            type_code = struct.unpack("b", self._read(1))[0]
            return self._read_ext_payload(type_code, self._read(n))
        if b == 0xC8:
            n = struct.unpack(">H", self._read(2))[0]
            type_code = struct.unpack("b", self._read(1))[0]
            return self._read_ext_payload(type_code, self._read(n))
        if b == 0xC9:
            n = struct.unpack(">I", self._read(4))[0]
            type_code = struct.unpack("b", self._read(1))[0]
            return self._read_ext_payload(type_code, self._read(n))

        if b == 0xCA:
            return struct.unpack(">f", self._read(4))[0]
        if b == 0xCB:
            return struct.unpack(">d", self._read(8))[0]

        if b == 0xCC:
            return self._read(1)[0]
        if b == 0xCD:
            return struct.unpack(">H", self._read(2))[0]
        if b == 0xCE:
            return struct.unpack(">I", self._read(4))[0]
        if b == 0xCF:
            return struct.unpack(">Q", self._read(8))[0]

        if b == 0xD0:
            return struct.unpack(">b", self._read(1))[0]
        if b == 0xD1:
            return struct.unpack(">h", self._read(2))[0]
        if b == 0xD2:
            return struct.unpack(">i", self._read(4))[0]
        if b == 0xD3:
            return struct.unpack(">q", self._read(8))[0]

        if b == 0xD4:
            type_code = struct.unpack("b", self._read(1))[0]
            return self._read_ext_payload(type_code, self._read(1))
        if b == 0xD5:
            type_code = struct.unpack("b", self._read(1))[0]
            return self._read_ext_payload(type_code, self._read(2))
        if b == 0xD6:
            type_code = struct.unpack("b", self._read(1))[0]
            return self._read_ext_payload(type_code, self._read(4))
        if b == 0xD7:
            type_code = struct.unpack("b", self._read(1))[0]
            return self._read_ext_payload(type_code, self._read(8))
        if b == 0xD8:
            type_code = struct.unpack("b", self._read(1))[0]
            return self._read_ext_payload(type_code, self._read(16))

        if b == 0xD9:
            n = self._read(1)[0]
            return self._read(n).decode("utf-8", errors="replace")
        if b == 0xDA:
            n = struct.unpack(">H", self._read(2))[0]
            return self._read(n).decode("utf-8", errors="replace")
        if b == 0xDB:
            n = struct.unpack(">I", self._read(4))[0]
            return self._read(n).decode("utf-8", errors="replace")

        if b == 0xDC:
            n = struct.unpack(">H", self._read(2))[0]
            return self._unpack_array(n)
        if b == 0xDD:
            n = struct.unpack(">I", self._read(4))[0]
            return self._unpack_array(n)

        if b == 0xDE:
            n = struct.unpack(">H", self._read(2))[0]
            return self._unpack_map(n)
        if b == 0xDF:
            n = struct.unpack(">I", self._read(4))[0]
            return self._unpack_map(n)

        raise MsgpackDecodeError(f"Octet d'en-tête msgpack non géré: 0x{b:02x}")

    def _unpack_array(self, n):
        return [self.unpack() for _ in range(n)]

    def _unpack_map(self, n):
        out = {}
        for _ in range(n):
            key = self.unpack()
            value = self.unpack()
            try:
                hash(key)
            except TypeError:
                key = str(key)
            out[key] = value
        return out


def msgpack_unpackb(data: bytes) -> Any:
    """Décode un blob MessagePack complet et retourne l'objet Python."""
    return _Unpacker(data).unpack()


# ---------------------------------------------------------------------------
# Accès aux checkpoints SQLite (schéma langgraph-checkpoint-sqlite)
# ---------------------------------------------------------------------------

def trouver_base_campagne(campagnes_dir: Path, campagne: str) -> Path:
    """Retourne le chemin du fichier checkpoints.sqlite pour la campagne."""
    dossier = campagnes_dir / campagne
    db_path = dossier / "checkpoints.sqlite"
    if not db_path.exists():
        raise FileNotFoundError(
            f"Base de checkpoints introuvable : {db_path}\n"
            f"(dossier de campagne attendu : {dossier})"
        )
    return db_path


def lister_campagnes(campagnes_dir: Path) -> list[str]:
    """Liste les sous-dossiers de campagnes_dir contenant un checkpoints.sqlite."""
    if not campagnes_dir.exists():
        return []
    campagnes = []
    for entree in sorted(campagnes_dir.iterdir()):
        if entree.is_dir() and (entree / "checkpoints.sqlite").exists():
            campagnes.append(entree.name)
    return campagnes


def ouvrir_connexion(db_path: Path) -> sqlite3.Connection:
    """Ouvre la base en lecture seule (uri mode) pour ne rien modifier sur disque."""
    uri = f"file:{db_path.as_posix()}?mode=ro"
    try:
        return sqlite3.connect(uri, uri=True)
    except sqlite3.OperationalError as exc:
        raise RuntimeError(f"Impossible d'ouvrir la base '{db_path}' : {exc}") from exc


def choisir_thread_id(conn: sqlite3.Connection, campagne: str) -> str:
    """
    Détermine le thread_id à utiliser. En pratique chaque campagne a sa
    propre base checkpoints.sqlite et ne contient qu'un seul thread_id
    (ex: './campagnes/pierrenoire'), mais on reste tolérant si ce n'est
    pas le cas.
    """
    cur = conn.execute("SELECT DISTINCT thread_id FROM checkpoints")
    threads = [row[0] for row in cur.fetchall()]
    if not threads:
        raise RuntimeError("Aucun checkpoint trouvé dans cette base.")
    if len(threads) == 1:
        return threads[0]
    # Plusieurs threads : on essaie de matcher le nom de la campagne
    correspondances = [t for t in threads if campagne in t]
    if len(correspondances) == 1:
        return correspondances[0]
    # Sinon on prend le plus récent par prudence, mais on prévient l'utilisateur
    print(
        f"[avertissement] Plusieurs threads trouvés dans la base : {threads}. "
        f"Utilisation de : {threads[0]}",
        file=sys.stderr,
    )
    return threads[0]


def lister_checkpoints(conn: sqlite3.Connection, thread_id: str) -> list[tuple]:
    """Retourne (checkpoint_id, metadata_json) triés du plus ancien au plus récent."""
    cur = conn.execute(
        """
        SELECT checkpoint_id, metadata
        FROM checkpoints
        WHERE thread_id = ? AND checkpoint_ns = ''
        ORDER BY checkpoint_id ASC
        """,
        (thread_id,),
    )
    return cur.fetchall()


def charger_checkpoint(
    conn: sqlite3.Connection, thread_id: str, checkpoint_id: Optional[str] = None
) -> dict:
    """Charge et décode un checkpoint (le plus récent par défaut)."""
    if checkpoint_id:
        cur = conn.execute(
            """
            SELECT checkpoint, metadata FROM checkpoints
            WHERE thread_id = ? AND checkpoint_ns = '' AND checkpoint_id = ?
            """,
            (thread_id, checkpoint_id),
        )
    else:
        cur = conn.execute(
            """
            SELECT checkpoint, metadata FROM checkpoints
            WHERE thread_id = ? AND checkpoint_ns = ''
            ORDER BY checkpoint_id DESC LIMIT 1
            """,
            (thread_id,),
        )
    row = cur.fetchone()
    if row is None:
        raise RuntimeError("Checkpoint introuvable pour ces critères.")
    checkpoint_blob, metadata_blob = row
    checkpoint = msgpack_unpackb(checkpoint_blob)
    try:
        metadata = json.loads(metadata_blob) if metadata_blob else {}
    except (json.JSONDecodeError, TypeError):
        metadata = {}
    checkpoint["_metadata"] = metadata
    return checkpoint


# ---------------------------------------------------------------------------
# Mise en forme de l'affichage
# ---------------------------------------------------------------------------

LARGEUR = 88


def titre(texte: str, car: str = "=") -> str:
    ligne = car * LARGEUR
    return f"\n{ligne}\n{texte}\n{ligne}"


def sous_titre(texte: str) -> str:
    return f"\n--- {texte} " + "-" * max(0, LARGEUR - len(texte) - 5)


def tronquer(texte: str, complet: bool, limite: int = 400) -> str:
    if not texte:
        return ""
    texte = texte.strip()
    if complet or len(texte) <= limite:
        return texte
    return texte[:limite].rstrip() + "\n[... tronqué, utiliser --complet pour le texte intégral ...]"


def indenter(texte: str, prefixe: str = "    ") -> str:
    return textwrap.indent(texte, prefixe)


def afficher_config(cv: dict, out: list[str]) -> None:
    config = cv.get("config", {})
    if not config:
        return
    out.append(sous_titre("Paramètres de la campagne"))
    libelles = {
        "univers": "Univers",
        "systeme": "Système",
        "niveau_min": "Niveau min.",
        "niveau_max": "Niveau max.",
        "nb_joueurs": "Nombre de joueurs",
        "longueur_sessions": "Longueur des sessions (h)",
        "ton": "Ton",
        "dossier_destination": "Dossier de destination",
    }
    for cle, libelle in libelles.items():
        if cle in config:
            out.append(f"  {libelle:<28}: {config[cle]}")


def afficher_progression(cv: dict, out: list[str]) -> None:
    out.append(sous_titre("Progression"))
    out.append(f"  Statut global               : {cv.get('statut_global', 'inconnu')}")
    out.append(f"  Itération                   : {cv.get('iteration', '?')}")
    out.append(f"  Tâche courante               : {cv.get('tache_courante', '-')}")

    plan = cv.get("plan", [])
    if plan:
        compteurs: dict[str, int] = {}
        for tache in plan:
            statut = tache.get("statut", "inconnu")
            compteurs[statut] = compteurs.get(statut, 0) + 1
        resume = ", ".join(f"{s}: {n}" for s, n in sorted(compteurs.items()))
        out.append(f"  Tâches du plan ({len(plan)} au total) : {resume}")

    rapports = cv.get("rapports_verification", [])
    if rapports:
        ok = sum(1 for r in rapports if r.get("ok"))
        out.append(f"  Rapports de vérification     : {ok}/{len(rapports)} OK")


def afficher_plan(cv: dict, out: list[str], complet: bool) -> None:
    plan = cv.get("plan", [])
    if not plan:
        return
    out.append(sous_titre(f"Plan de génération ({len(plan)} tâches)"))
    for tache in plan:
        statut = tache.get("statut", "?")
        marque = {"fait": "[x]", "en_cours": "[~]", "echec": "[!]"}.get(statut, "[ ]")
        out.append(
            f"  {marque} {tache.get('id', '')}  {tache.get('titre', '(sans titre)')}"
            f"  (agent: {tache.get('agent', '?')}, statut: {statut})"
        )


def afficher_bible(cv: dict, out: list[str], complet: bool) -> None:
    bible = cv.get("bible", {})
    if not bible:
        return
    out.append(sous_titre("Bible de campagne"))
    out.append(f"  Reprise détectée             : {bible.get('reprise_detectee')}")
    arcs_resumes = bible.get("arcs_resumes", [])
    if arcs_resumes:
        out.append("  Arcs résumés :")
        for a in arcs_resumes:
            out.append(indenter(tronquer(str(a), complet, 300), "    - "))


CHAMPS_CONTENU_CANDIDATS = ("contenu", "description")


def resoudre_champ_contenu(elt: dict, champ_contenu: str) -> Optional[str]:
    """Retourne (clé, valeur) du champ de contenu principal d'un élément.
    Certaines listes (ex: rencontres) stockent le texte long sous 'description'
    plutôt que 'contenu' : on essaie les deux plutôt que de le rater et de le
    faire passer, non tronqué et non ré-indenté, dans les 'champs additionnels'.
    """
    for cle in (champ_contenu,) + CHAMPS_CONTENU_CANDIDATS:
        if elt.get(cle):
            return cle
    return None


def afficher_liste_textuelle(
    cv: dict, cle: str, titre_section: str, out: list[str], complet: bool,
    champ_titre: str = "titre", champ_contenu: str = "contenu",
) -> None:
    elements = cv.get(cle, [])
    if not elements:
        return
    out.append(sous_titre(f"{titre_section} ({len(elements)})"))
    for i, elt in enumerate(elements, 1):
        nom = elt.get(champ_titre, f"(élément {i})")
        out.append(f"\n  {i}. {nom}")
        cle_contenu = resoudre_champ_contenu(elt, champ_contenu)
        contenu = elt.get(cle_contenu) if cle_contenu else None
        if contenu:
            out.append(indenter(tronquer(str(contenu), complet)))
        # Champs additionnels utiles (ex: budget XP des rencontres)
        for k, v in elt.items():
            if k in (champ_titre, cle_contenu, "tache_id"):
                continue
            if isinstance(v, (dict, list)):
                out.append(f"     {k}: {json.dumps(v, ensure_ascii=False)}")
            elif v not in (None, ""):
                out.append(f"     {k}: {v}")


def afficher_arcs(cv: dict, out: list[str], complet: bool) -> None:
    arcs = cv.get("arcs", [])
    if not arcs:
        return
    out.append(sous_titre(f"Arcs narratifs ({len(arcs)})"))
    for i, arc in enumerate(arcs, 1):
        out.append(f"\n  {i}. {arc.get('titre', '(sans titre)')}"
                    f"  [~{arc.get('sessions_estimees', '?')} session(s)]")
        resume = arc.get("resume")
        if resume:
            out.append(indenter(tronquer(resume, complet, 500)))


SECTIONS_DISPONIBLES = [
    "config", "progression", "plan", "bible", "arcs",
    "sessions", "rencontres", "pnjs", "lieux", "recompenses",
]


# ---------------------------------------------------------------------------
# Rendu Markdown
# ---------------------------------------------------------------------------
#
# Le texte généré par les agents (sessions, PNJ, lieux...) contient déjà ses
# propres titres Markdown (### Scénario, #### Étape 1...). Pour les imbriquer
# proprement sous les titres de section du document final (## Sessions, ###
# 1. Titre de la tâche), on "rétrograde" leurs niveaux de 2 crans plutôt que
# de les laisser entrer en collision avec la structure du document.

_RE_TITRE_MD = __import__("re").compile(r"^(#{1,6})(\s+)", flags=__import__("re").MULTILINE)


def retrograder_titres_md(texte: str, decalage: int = 2) -> str:
    """Décale les titres Markdown (#, ##...) d'un texte de `decalage` niveaux,
    plafonné à 6 (niveau maximal en Markdown)."""

    def _decaler(match: "__import__('re').Match") -> str:
        niveau = min(len(match.group(1)) + decalage, 6)
        return "#" * niveau + match.group(2)

    return _RE_TITRE_MD.sub(_decaler, texte)


def echapper_pipe_md(texte: str) -> str:
    """Échappe les caractères '|' pour ne pas casser une cellule de tableau Markdown."""
    return str(texte).replace("|", "\\|").replace("\n", " ")


def bloc_contenu_md(texte: str, complet: bool, limite: int = 400, decalage_titres: int = 2) -> str:
    """Prépare un bloc de contenu (texte long généré par un agent) pour
    insertion dans le document : troncature éventuelle puis rétrogradation
    des titres Markdown qu'il contient."""
    texte = tronquer(texte, complet, limite)
    return retrograder_titres_md(texte, decalage_titres)


def afficher_config_md(cv: dict, out: list[str]) -> None:
    config = cv.get("config", {})
    if not config:
        return
    out.append("## Paramètres de la campagne\n")
    libelles = {
        "univers": "Univers",
        "systeme": "Système",
        "niveau_min": "Niveau min.",
        "niveau_max": "Niveau max.",
        "nb_joueurs": "Nombre de joueurs",
        "longueur_sessions": "Longueur des sessions (h)",
        "ton": "Ton",
        "dossier_destination": "Dossier de destination",
    }
    out.append("| Paramètre | Valeur |")
    out.append("|---|---|")
    for cle, libelle in libelles.items():
        if cle in config:
            out.append(f"| {libelle} | {echapper_pipe_md(config[cle])} |")
    out.append("")


def afficher_progression_md(cv: dict, out: list[str]) -> None:
    out.append("## Progression\n")
    out.append(f"- **Statut global** : {cv.get('statut_global', 'inconnu')}")
    out.append(f"- **Itération** : {cv.get('iteration', '?')}")
    out.append(f"- **Tâche courante** : {cv.get('tache_courante', '-')}")

    plan = cv.get("plan", [])
    if plan:
        compteurs: dict[str, int] = {}
        for tache in plan:
            statut = tache.get("statut", "inconnu")
            compteurs[statut] = compteurs.get(statut, 0) + 1
        resume = ", ".join(f"{s}: {n}" for s, n in sorted(compteurs.items()))
        out.append(f"- **Tâches du plan** ({len(plan)} au total) : {resume}")

    rapports = cv.get("rapports_verification", [])
    if rapports:
        ok = sum(1 for r in rapports if r.get("ok"))
        out.append(f"- **Rapports de vérification** : {ok}/{len(rapports)} OK")
    out.append("")


def afficher_plan_md(cv: dict, out: list[str], complet: bool) -> None:
    plan = cv.get("plan", [])
    if not plan:
        return
    out.append(f"## Plan de génération ({len(plan)} tâches)\n")
    marques = {"fait": "x", "en_cours": " ", "echec": " "}
    for tache in plan:
        statut = tache.get("statut", "?")
        case = marques.get(statut, " ")
        suffixe = " ⚠️ échec" if statut == "echec" else (" ⏳ en cours" if statut == "en_cours" else "")
        out.append(
            f"- [{case}] `{tache.get('id', '')}` — {tache.get('titre', '(sans titre)')}"
            f" (agent : `{tache.get('agent', '?')}`){suffixe}"
        )
    out.append("")


def afficher_bible_md(cv: dict, out: list[str], complet: bool) -> None:
    bible = cv.get("bible", {})
    if not bible:
        return
    out.append("## Bible de campagne\n")
    out.append(f"- **Reprise détectée** : {bible.get('reprise_detectee')}")
    arcs_resumes = bible.get("arcs_resumes", [])
    if arcs_resumes:
        out.append("\n**Arcs résumés :**\n")
        for a in arcs_resumes:
            out.append(f"- {tronquer(str(a), complet, 300)}")
    out.append("")


def afficher_liste_textuelle_md(
    cv: dict, cle: str, titre_section: str, out: list[str], complet: bool,
    champ_titre: str = "titre", champ_contenu: str = "contenu",
) -> None:
    elements = cv.get(cle, [])
    if not elements:
        return
    out.append(f"## {titre_section} ({len(elements)})\n")
    for i, elt in enumerate(elements, 1):
        nom = elt.get(champ_titre, f"(élément {i})")
        out.append(f"### {i}. {nom}\n")

        cle_contenu = resoudre_champ_contenu(elt, champ_contenu)

        # Champs additionnels utiles (ex: difficulté / budget XP des rencontres),
        # affichés avant le contenu pour un repérage rapide.
        for k, v in elt.items():
            if k in (champ_titre, cle_contenu, "tache_id"):
                continue
            if isinstance(v, (dict, list)):
                out.append(f"- **{k}** : `{json.dumps(v, ensure_ascii=False)}`")
            elif v not in (None, ""):
                out.append(f"- **{k}** : {v}")

        contenu = elt.get(cle_contenu) if cle_contenu else None
        if contenu:
            out.append("")
            out.append(bloc_contenu_md(str(contenu), complet))
        out.append("")


def afficher_arcs_md(cv: dict, out: list[str], complet: bool) -> None:
    arcs = cv.get("arcs", [])
    if not arcs:
        return
    out.append(f"## Arcs narratifs ({len(arcs)})\n")
    for i, arc in enumerate(arcs, 1):
        out.append(f"### {i}. {arc.get('titre', '(sans titre)')} "
                    f"*(~{arc.get('sessions_estimees', '?')} session(s))*\n")
        resume = arc.get("resume")
        if resume:
            out.append(tronquer(resume, complet, 500))
        out.append("")


def construire_affichage_markdown(
    checkpoint: dict, campagne: str, complet: bool, sections: list[str]
) -> str:
    cv = checkpoint.get("channel_values", {})
    out: list[str] = []

    out.append(f"# Campagne : {campagne}\n")
    out.append(
        f"*Checkpoint : `{checkpoint.get('id', '?')}` "
        f"&nbsp;|&nbsp; Horodatage : {checkpoint.get('ts', '?')}*\n"
    )

    if "config" in sections:
        afficher_config_md(cv, out)
    if "progression" in sections:
        afficher_progression_md(cv, out)
    if "plan" in sections:
        afficher_plan_md(cv, out, complet)
    if "bible" in sections:
        afficher_bible_md(cv, out, complet)
    if "arcs" in sections:
        afficher_arcs_md(cv, out, complet)
    if "sessions" in sections:
        afficher_liste_textuelle_md(cv, "sessions", "Sessions générées", out, complet)
    if "rencontres" in sections:
        afficher_liste_textuelle_md(cv, "rencontres", "Rencontres", out, complet)
    if "pnjs" in sections:
        afficher_liste_textuelle_md(cv, "pnjs", "PNJ", out, complet)
    if "lieux" in sections:
        afficher_liste_textuelle_md(cv, "lieux", "Lieux", out, complet)
    if "recompenses" in sections:
        afficher_liste_textuelle_md(cv, "recompenses", "Récompenses", out, complet)

    return "\n".join(out).rstrip() + "\n"


def construire_historique_markdown(conn: sqlite3.Connection, thread_id: str, campagne: str) -> str:
    lignes = [f"# Historique des checkpoints — {campagne}\n", "| Checkpoint | Étape | Source |", "|---|---|---|"]
    for checkpoint_id, metadata_blob in lister_checkpoints(conn, thread_id):
        try:
            meta = json.loads(metadata_blob) if metadata_blob else {}
        except (json.JSONDecodeError, TypeError):
            meta = {}
        lignes.append(f"| `{checkpoint_id}` | {meta.get('step', '?')} | {meta.get('source', '?')} |")
    return "\n".join(lignes) + "\n"


def construire_affichage(
    checkpoint: dict, campagne: str, complet: bool, sections: list[str]
) -> str:
    cv = checkpoint.get("channel_values", {})
    out: list[str] = []

    out.append(titre(f"CAMPAGNE : {campagne}"))
    out.append(f"Checkpoint : {checkpoint.get('id', '?')}   |   Horodatage : {checkpoint.get('ts', '?')}")

    if "config" in sections:
        afficher_config(cv, out)
    if "progression" in sections:
        afficher_progression(cv, out)
    if "plan" in sections:
        afficher_plan(cv, out, complet)
    if "bible" in sections:
        afficher_bible(cv, out, complet)
    if "arcs" in sections:
        afficher_arcs(cv, out, complet)
    if "sessions" in sections:
        afficher_liste_textuelle(cv, "sessions", "Sessions générées", out, complet)
    if "rencontres" in sections:
        afficher_liste_textuelle(cv, "rencontres", "Rencontres", out, complet)
    if "pnjs" in sections:
        afficher_liste_textuelle(cv, "pnjs", "PNJ", out, complet)
    if "lieux" in sections:
        afficher_liste_textuelle(cv, "lieux", "Lieux", out, complet)
    if "recompenses" in sections:
        afficher_liste_textuelle(cv, "recompenses", "Récompenses", out, complet)

    out.append("\n")
    return "\n".join(out)


def construire_historique(conn: sqlite3.Connection, thread_id: str) -> str:
    lignes = [titre("HISTORIQUE DES CHECKPOINTS")]
    for checkpoint_id, metadata_blob in lister_checkpoints(conn, thread_id):
        try:
            meta = json.loads(metadata_blob) if metadata_blob else {}
        except (json.JSONDecodeError, TypeError):
            meta = {}
        lignes.append(
            f"  {checkpoint_id}   step={meta.get('step', '?'):<5} source={meta.get('source', '?')}"
        )
    lignes.append("")
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------

def parse_arguments(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Affiche le contenu déjà généré d'une campagne (checkpoints LangGraph SQLite).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--campagne", "-c",
        help="Nom de la campagne (dossier sous --campagnes-dir), ex: pierrenoire",
    )
    parser.add_argument(
        "--campagnes-dir", default="./campagnes",
        help="Dossier racine contenant les campagnes (défaut: ./campagnes)",
    )
    parser.add_argument(
        "--section", action="append", dest="sections", choices=SECTIONS_DISPONIBLES,
        help="Section(s) à afficher (répétable). Par défaut : toutes.",
    )
    parser.add_argument(
        "--complet", action="store_true",
        help="Affiche le texte intégral des sections (sans troncature).",
    )
    parser.add_argument(
        "--checkpoint",
        help="Identifiant de checkpoint précis à afficher (défaut : le plus récent).",
    )
    parser.add_argument(
        "--historique", action="store_true",
        help="Affiche l'historique des checkpoints (itérations successives) au lieu du contenu.",
    )
    parser.add_argument(
        "--lister-campagnes", action="store_true",
        help="Liste les campagnes disponibles dans --campagnes-dir puis quitte.",
    )
    parser.add_argument(
        "--format", "-f", choices=["texte", "markdown", "json"], default="texte",
        help="Format de sortie : 'texte' (affichage console, défaut), "
             "'markdown' (fichier .md structuré, écrit sur disque par défaut), "
             "ou 'json' (état brut décodé).",
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Raccourci équivalent à --format json (conservé pour compatibilité).",
    )
    parser.add_argument(
        "--sortie", "-o",
        help="Fichier où écrire le résultat. En mode --format markdown, "
             "défaut : ./<campagne>.md. Pour les autres formats, défaut : affichage à l'écran.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_arguments(argv)
    campagnes_dir = Path(args.campagnes_dir)

    if args.lister_campagnes:
        campagnes = lister_campagnes(campagnes_dir)
        if not campagnes:
            print(f"Aucune campagne trouvée dans '{campagnes_dir}'.")
        else:
            print(f"Campagnes disponibles dans '{campagnes_dir}' :")
            for c in campagnes:
                print(f"  - {c}")
        return 0

    if not args.campagne:
        print("Erreur : l'option --campagne est requise (ou utilisez --lister-campagnes).", file=sys.stderr)
        return 2

    format_sortie = "json" if args.json else args.format

    try:
        db_path = trouver_base_campagne(campagnes_dir, args.campagne)
        conn = ouvrir_connexion(db_path)
        thread_id = choisir_thread_id(conn, args.campagne)

        if args.historique:
            if format_sortie == "markdown":
                resultat = construire_historique_markdown(conn, thread_id, args.campagne)
            else:
                resultat = construire_historique(conn, thread_id)
        else:
            checkpoint = charger_checkpoint(conn, thread_id, args.checkpoint)
            if format_sortie == "json":
                resultat = json.dumps(
                    checkpoint.get("channel_values", {}), ensure_ascii=False, indent=2
                )
            elif format_sortie == "markdown":
                sections = args.sections or SECTIONS_DISPONIBLES
                resultat = construire_affichage_markdown(checkpoint, args.campagne, args.complet, sections)
            else:
                sections = args.sections or SECTIONS_DISPONIBLES
                resultat = construire_affichage(checkpoint, args.campagne, args.complet, sections)
    except (FileNotFoundError, RuntimeError, MsgpackDecodeError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    finally:
        try:
            conn.close()  # type: ignore[possibly-undefined]
        except Exception:
            pass

    # En mode markdown, on écrit un fichier par défaut plutôt que d'inonder
    # la console (c'est tout l'intérêt de ce format) : ./<campagne>.md sauf
    # si --sortie précise un autre chemin.
    sortie = args.sortie
    if sortie is None and format_sortie == "markdown":
        sortie = f"campagnes/{args.campagne}/{args.campagne}.md"

    if sortie:
        Path(sortie).write_text(resultat, encoding="utf-8")
        print(f"Résultat écrit dans : {sortie}")
    else:
        print(resultat)

    return 0


if __name__ == "__main__":
    sys.exit(main())