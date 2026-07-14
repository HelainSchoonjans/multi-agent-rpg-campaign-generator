from tools.xp_budget import budget_groupe, multiplicateur, niveau_difficulte, BudgetRencontre


def test_budget_groupe_additionne_les_seuils_individuels():
    budget = budget_groupe([3, 3, 3, 3])
    # seuils niveau 3 : (75, 150, 225, 400) -> x4
    assert budget.facile == 300
    assert budget.moyen == 600
    assert budget.difficile == 900
    assert budget.mortel == 1600


def test_budget_groupe_niveaux_heterogenes():
    budget = budget_groupe([1, 5])
    # niveau 1: (25,50,75,100) + niveau 5: (250,500,750,1100)
    assert budget.facile == 275
    assert budget.moyen == 550
    assert budget.difficile == 825
    assert budget.mortel == 1200


def test_budget_groupe_borne_les_niveaux_hors_plage():
    # un niveau 0 ou 25 ne doit pas planter, il est ramené dans [1, 20]
    budget_bas = budget_groupe([0])
    budget_haut = budget_groupe([25])
    assert budget_bas.facile == 25       # équivalent niveau 1
    assert budget_haut.facile == 2800    # équivalent niveau 20


def test_multiplicateur_groupe_standard():
    assert multiplicateur(1, 4) == 1.0
    assert multiplicateur(2, 4) == 1.5
    assert multiplicateur(4, 4) == 2.0
    assert multiplicateur(8, 4) == 2.5
    assert multiplicateur(12, 4) == 3.0
    assert multiplicateur(20, 4) == 4.0


def test_multiplicateur_ajuste_petit_groupe():
    # groupe de 2 joueurs : chaque palier remonte d'un cran
    assert multiplicateur(1, 2) == 1.5
    assert multiplicateur(3, 2) == 2.5


def test_multiplicateur_ajuste_grand_groupe():
    # groupe de 6 joueurs : chaque palier descend d'un cran
    assert multiplicateur(1, 6) == 0.5
    assert multiplicateur(3, 6) == 1.5


def test_niveau_difficulte_toutes_les_tranches():
    budget = BudgetRencontre(facile=100, moyen=200, difficile=300, mortel=400)
    assert niveau_difficulte(50, budget) == "trivial"
    assert niveau_difficulte(150, budget) == "facile"
    assert niveau_difficulte(250, budget) == "moyen"
    assert niveau_difficulte(350, budget) == "difficile"
    assert niveau_difficulte(450, budget) == "mortel"
