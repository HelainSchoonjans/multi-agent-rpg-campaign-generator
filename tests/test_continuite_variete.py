from tests.conftest import FakeLLM
from agents.continuite_variete import verifier_continuite, verifier_variete


def test_verifier_continuite_ok(monkeypatch):
    monkeypatch.setattr(
        "agents.continuite_variete.get_llm",
        lambda role, temperature=0.0: FakeLLM("OK"),
    )
    ok, detail = verifier_continuite({"arcs_resumes": ["..."]}, "Un nouveau PNJ apparaît.")
    assert ok is True


def test_verifier_continuite_contradiction(monkeypatch):
    monkeypatch.setattr(
        "agents.continuite_variete.get_llm",
        lambda role, temperature=0.0: FakeLLM("Le PNJ Orven est déjà mort dans l'arc 1."),
    )
    ok, detail = verifier_continuite({}, "Orven apparaît vivant.")
    assert ok is False
    assert "Orven" in detail


def test_verifier_variete_aucun_contenu_existant():
    ok, score = verifier_variete("Un nouveau contenu.", [])
    assert ok is True
    assert score == 0.0


def test_verifier_variete_detecte_similarite(monkeypatch):
    # on remplace directement la fonction de similarité interne pour ne pas
    # dépendre d'un vrai modèle d'embeddings
    monkeypatch.setattr(
        "agents.continuite_variete._embedding_similarite",
        lambda a, b: 0.95,
    )
    ok, score = verifier_variete("Contenu presque identique", ["Contenu très proche"])
    assert ok is False
    assert score == 0.95


def test_verifier_variete_accepte_sous_le_seuil(monkeypatch):
    monkeypatch.setattr(
        "agents.continuite_variete._embedding_similarite",
        lambda a, b: 0.4,
    )
    ok, score = verifier_variete("Contenu original", ["Autre chose"])
    assert ok is True
