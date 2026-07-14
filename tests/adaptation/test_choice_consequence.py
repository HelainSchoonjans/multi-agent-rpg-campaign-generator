from tests.conftest import FakeLLM
from adaptation.agents.choice_consequence import noeud_choice_consequence

TACHE = {"id": "t1", "titre": "Conséquences de session_02"}


def test_choice_consequence_sans_choix_extraits_ne_propose_rien():
    state = {"config": {"scenario_cible": "session_02.md"}, "choix_extraits": []}
    resultat = noeud_choice_consequence(state, TACHE)
    assert resultat["propositions"] == []


def test_choice_consequence_produit_une_proposition(monkeypatch):
    llm = FakeLLM("[Cible: Old Fenn] Il se méfie désormais du groupe.")
    monkeypatch.setattr("adaptation.agents.choice_consequence.get_llm", lambda role, temperature=0.8: llm)

    state = {
        "config": {"scenario_cible": "session_02_le_marche_noir.md"},
        "choix_extraits": [{
            "description": "Voler le fragment de grimoire",
            "consequence_immediate_observee": "Old Fenn se méfie",
        }],
        "bible_campagne": {"arcs": [{"titre": "Arc 2", "resume": "La suite."}]},
        "contenu_existant": {"pnjs": [{"titre": "Old Fenn"}], "rencontres": [], "lieux": []},
    }
    resultat = noeud_choice_consequence(state, TACHE)

    proposition = resultat["propositions"][0]
    assert proposition["type"] == "consequence_choix"
    assert proposition["personnage"] is None
    assert "[Cible: Old Fenn]" in proposition["contenu"]

    # le prompt envoyé doit citer le scénario, les choix et les arcs suivants
    prompt = llm.appels[0]
    assert "session_02_le_marche_noir.md" in prompt
    assert "grimoire" in prompt
    assert "Arc 2" in prompt
