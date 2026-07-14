from agents.verifier import noeud_verification, MAX_TENTATIVES

TACHE = {"id": "t1", "titre": "Test", "agent": "npc_generator", "statut": "en_cours", "tentatives": 0}


def _state_avec_pnj(contenu: str) -> dict:
    return {"bible": {}, "pnjs": [{"tache_id": "t1", "titre": "Test", "contenu": contenu}]}


def test_verification_reussie(monkeypatch):
    monkeypatch.setattr("agents.verifier.verifier_continuite", lambda bible, c: (True, "OK"))
    monkeypatch.setattr("agents.verifier.verifier_variete", lambda c, autres, seuil=0.90: (True, 0.1))

    resultat = noeud_verification(_state_avec_pnj("Un PNJ."), TACHE)

    assert resultat["plan"][0]["statut"] == "fait"
    assert resultat["rapports_verification"][0]["ok"] is True


def test_verification_echoue_sur_continuite(monkeypatch):
    monkeypatch.setattr("agents.verifier.verifier_continuite", lambda bible, c: (False, "contradiction X"))
    monkeypatch.setattr("agents.verifier.verifier_variete", lambda c, autres, seuil=0.90: (True, 0.1))

    resultat = noeud_verification(_state_avec_pnj("Un PNJ."), TACHE)

    assert resultat["plan"][0]["statut"] == "echec_verification"
    assert resultat["plan"][0]["tentatives"] == 1
    assert "continuité" in resultat["rapports_verification"][0]["raison"]


def test_verification_echoue_sur_variete(monkeypatch):
    monkeypatch.setattr("agents.verifier.verifier_continuite", lambda bible, c: (True, "OK"))
    monkeypatch.setattr("agents.verifier.verifier_variete", lambda c, autres, seuil=0.90: (False, 0.93))

    resultat = noeud_verification(_state_avec_pnj("Un PNJ."), TACHE)

    assert resultat["plan"][0]["statut"] == "echec_verification"
    assert "similaire" in resultat["rapports_verification"][0]["raison"]


def test_verification_bascule_en_echec_definitif_apres_max_tentatives(monkeypatch):
    monkeypatch.setattr("agents.verifier.verifier_continuite", lambda bible, c: (False, "toujours faux"))
    monkeypatch.setattr("agents.verifier.verifier_variete", lambda c, autres, seuil=0.90: (True, 0.1))

    tache = {**TACHE, "tentatives": MAX_TENTATIVES - 1}
    resultat = noeud_verification(_state_avec_pnj("Un PNJ."), tache)

    assert resultat["plan"][0]["statut"] == "echec_definitif"


def test_verification_aucun_contenu_produit():
    resultat = noeud_verification({"bible": {}}, TACHE)
    assert resultat["plan"][0]["statut"] == "echec_verification"
    assert resultat["rapports_verification"][0]["raison"] == "aucun contenu produit"
