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
