from rag_cards import answer, search

P = {"D1": "Les conditions favorables : fortes températures (> à 35°C à l'ombre), hygrométrie inférieure à 30%.",
     "D2": "Le confinement doit rester la règle et l'évacuation devenir l'exception."}


def test_gate2_accepts_cited_supported_sentences():
    ok = "Le risque d'EGE augmente au-delà de 35 °C [D1]. Le confinement reste la règle [D2]."
    assert answer.check_citations(ok, P) == []
    assert answer.check_citations("Non précisé dans la doctrine disponible.", P) == []


def test_gate2_flags_missing_source_bad_id_and_invented_number():
    flags = answer.check_citations("Le risque est fort. Évacuer à 2 km [D2]. Voir aussi [D7].", P)
    assert len(flags) == 3 and "sans source" in flags[0] and "2" in flags[1] and "sans source" in flags[2]


def test_gate1_refuses_without_calling_the_llm(monkeypatch):
    monkeypatch.setattr(answer, "other_mission", lambda q: None)
    monkeypatch.setattr(search, "search", lambda q, k=5, filters=None: [{"cosine": 0.40}])
    called = []
    monkeypatch.setattr(answer, "_chat", lambda prompt, max_tokens=600: called.append(prompt) or "recette de tarte")
    out = answer.ask("Quelle est la recette de la tarte tatin ?")
    assert out["answer"] == answer.NO_DOCTRINE and not out["llm_called"] and len(called) == 1  # only the rewrite


def test_tag_filter_keeps_untagged_chunks():
    c = {"doc": "gdo", "tags": {"tier": 1, "level": ["colonne"], "topic": []}}
    assert search._keep(c, {"tier": [1, 2], "level": ["colonne", "site"]})
    assert not search._keep(c, {"level": ["equipe"]})
    assert search._keep(c, {"topic": ["securite"]})  # no topic tag: not filtered out
    assert not search._keep(c, {"doc": ["gto"]})


def test_gate0_refuses_other_missions(monkeypatch):
    monkeypatch.setattr(answer, "other_mission", lambda q: "GDO-Interventions-Silos")
    monkeypatch.setattr(search, "search", lambda *a, **k: (_ for _ in ()).throw(AssertionError("search must not run")))
    out = answer.ask("Comment intervenir sur un accident de la route ?")
    assert not out["llm_called"] and "hors du domaine" in out["answer"] and "Silos" in out["answer"]


def test_acronym_expansion_both_ways():
    acr = {"GAAR": "guet aérien armé", "COS": "commandant des opérations de secours"}
    assert search.expand("Quand engager un GAAr ?", acr).endswith("guet aérien armé")
    assert search.expand("le rôle du commandant des opérations de secours", acr).endswith("COS")
    assert search.expand("vent fort", acr) == "vent fort"
