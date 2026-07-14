from tests.conftest import FakeLLM
from adaptation.agents.hook_weaver import noeud_hook_weaver, _meilleurs_candidats

TACHE = {"id": "t1", "titre": "Tisser des liens pour Aldric", "personnage": "Aldric"}


class FakeEmbeddings:
    """Simule OllamaEmbeddings : renvoie un vecteur dont la similarité est
    contrôlée par la présence d'un mot-clé partagé avec la requête, pour
    tester le classement sans dépendre d'un vrai modèle."""
    def __init__(self, model=None):
        pass

    def embed_query(self, texte: str):
        # vecteur 2D simple : [présence du mot "magistrat", longueur normalisée]
        return [1.0 if "magistrat" in texte.lower() else 0.0, len(texte) / 1000]


def test_meilleurs_candidats_classe_par_pertinence_thematique(monkeypatch):
    monkeypatch.setattr("langchain_ollama.OllamaEmbeddings", FakeEmbeddings)

    contenu_existant = {
        "pnjs": [
            {"titre": "Le magistrat Orven", "contenu": "Un magistrat corrompu dirige la ville."},
            {"titre": "Un marchand quelconque", "contenu": "Vend des légumes."},
        ],
        "lieux": [], "sessions": [],
    }
    candidats = _meilleurs_candidats(["Le magistrat corrompu est toujours en poste"], contenu_existant, top_k=2)

    assert candidats[0]["titre"] == "Le magistrat Orven"


def test_meilleurs_candidats_sans_fils_non_resolus_retourne_les_premiers():
    contenu_existant = {"pnjs": [{"titre": "X", "contenu": "..."}], "lieux": [], "sessions": []}
    candidats = _meilleurs_candidats([], contenu_existant, top_k=1)
    assert len(candidats) == 1


def test_noeud_hook_weaver_produit_une_proposition(monkeypatch):
    llm = FakeLLM("[Cible: Le magistrat Orven] Il connaît la sœur d'Aldric.")
    monkeypatch.setattr("adaptation.agents.hook_weaver.get_llm", lambda role, temperature=0.8: llm)
    monkeypatch.setattr(
        "adaptation.agents.hook_weaver._meilleurs_candidats",
        lambda fils, contenu, top_k=4: [{"titre": "Le magistrat Orven", "categorie": "pnjs", "texte": "..."}],
    )

    state = {
        "profils_personnages": [{
            "nom": "Aldric",
            "fils_non_resolus": ["Le magistrat corrompu est toujours en poste"],
            "themes_personnels": ["rédemption"],
            "relations": [],
        }],
        "contenu_existant": {"pnjs": [], "lieux": [], "sessions": []},
    }
    resultat = noeud_hook_weaver(state, TACHE)

    proposition = resultat["propositions"][0]
    assert proposition["type"] == "lien_personnel"
    assert proposition["personnage"] == "Aldric"
    assert "[Cible: Le magistrat Orven]" in proposition["contenu"]
