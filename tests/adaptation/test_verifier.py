from adaptation.agents.verifier import noeud_verification_adaptation, MAX_TENTATIVES

TACHE = {"id": "t1", "titre": "Test", "agent": "hook_weaver", "personnage": "Aldric", "statut": "en_cours", "tentatives": 0}


def test_verification_sans_contenu_est_acceptee():
    # cas normal pour choice_consequence quand aucun choix marquant n'existe :
    # ce n'est pas un échec, juste rien à proposer
    resultat = noeud_verification_adaptation({"propositions": []}, TACHE)
    assert resultat["plan"][0]["statut"] == "fait"
    assert resultat["rapports_verification"][0]["raison"] == "rien à proposer"


def test_verification_reussie(monkeypatch):
    monkeypatch.setattr("adaptation.agents.verifier.verifier_continuite", lambda bible, c: (True, "OK"))
    monkeypatch.setattr("adaptation.agents.verifier.verifier_variete", lambda c, autres, seuil=0.90: (True, 0.1))

    state = {"bible_campagne": {"bible": {}}, "propositions": [{"tache_id": "t1", "contenu": "Une proposition."}]}
    resultat = noeud_verification_adaptation(state, TACHE)

    assert resultat["plan"][0]["statut"] == "fait"


def test_verification_echoue_sur_continuite(monkeypatch):
    monkeypatch.setattr("adaptation.agents.verifier.verifier_continuite", lambda bible, c: (False, "contradiction"))
    monkeypatch.setattr("adaptation.agents.verifier.verifier_variete", lambda c, autres, seuil=0.90: (True, 0.1))

    state = {"bible_campagne": {"bible": {}}, "propositions": [{"tache_id": "t1", "contenu": "..."}]}
    resultat = noeud_verification_adaptation(state, TACHE)

    assert resultat["plan"][0]["statut"] == "echec_verification"


def test_verification_echoue_sur_redondance_entre_propositions(monkeypatch):
    monkeypatch.setattr("adaptation.agents.verifier.verifier_continuite", lambda bible, c: (True, "OK"))
    monkeypatch.setattr("adaptation.agents.verifier.verifier_variete", lambda c, autres, seuil=0.90: (False, 0.97))

    state = {
        "bible_campagne": {"bible": {}},
        "propositions": [
            {"tache_id": "autre", "contenu": "Une proposition presque identique."},
            {"tache_id": "t1", "contenu": "Une proposition presque identique aussi."},
        ],
    }
    resultat = noeud_verification_adaptation(state, TACHE)

    assert resultat["plan"][0]["statut"] == "echec_verification"


def test_verification_bascule_en_echec_definitif(monkeypatch):
    monkeypatch.setattr("adaptation.agents.verifier.verifier_continuite", lambda bible, c: (False, "..."))
    monkeypatch.setattr("adaptation.agents.verifier.verifier_variete", lambda c, autres, seuil=0.90: (True, 0.1))

    tache = {**TACHE, "tentatives": MAX_TENTATIVES - 1}
    state = {"bible_campagne": {"bible": {}}, "propositions": [{"tache_id": "t1", "contenu": "..."}]}
    resultat = noeud_verification_adaptation(state, tache)

    assert resultat["plan"][0]["statut"] == "echec_definitif"
