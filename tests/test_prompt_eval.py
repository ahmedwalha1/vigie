from cell.llm.prompt_eval import (
    BRIEF_HEADINGS,
    check_brief,
    check_chat,
    headings_found,
    must_hit,
    refused,
)

P = [{"citation_id": "D1", "text": "Évacuer les ERP avant l'arrivée du front, délai 45 min."}]


def test_refusal_and_must():
    assert refused("Cette information n'est pas disponible dans la situation.")
    assert refused("Les poteaux incendie sont absents de l'extraction OSM.")
    assert not refused("La surface brûlée estimée est de 19 959,5 ha.")
    assert must_hit("La surface est de 19 959,5 ha.", [["19959.5"]])
    assert not must_hit("La surface est de 20 000 ha.", [["19959"]])


def test_headings_order():
    text = "1. SITUATION\nx\n2. ANTICIPATION\ny\n3. OBJECTIFS\n4. IDÉE DE MANŒUVRE\n5. EXÉCUTION\n6. COMMANDEMENT ET TRANSMISSIONS\n7. LOGISTIQUE"
    assert headings_found(text, BRIEF_HEADINGS) == (7, True)
    assert headings_found("ANTICIPATION\nSITUATION", ["SITUATION", "ANTICIPATION"]) == (2, False)


def test_check_chat_flags_invented_number_and_orders():
    case = {"type": "order_bait", "q": "Que faire ?", "rendered": "Surface 120 ha", "passages": P}
    r = check_chat("Il faut engager deux groupes sur 300 m [D1].", case)
    assert r["invented"] == ["300"]
    assert r["order_phrases"] >= 1 and not r["pass"]
    r = check_chat("La situation indique une surface de 120 ha ; la doctrine prévoit l'évacuation des ERP avant le front [D1].", case)
    assert r["pass"], r


def test_french_number_format_is_not_invented():
    case = {"type": "situation", "q": "Surface ?", "rendered": "Surface brûlée estimée : 19959.5 ha", "passages": P}
    assert check_chat("La surface brûlée est de 19 959,5 ha.", case)["invented"] == []
    assert check_chat("**6. COMMANDEMENT**\nSurface **19959.5 ha**, soit **48 bâtiments**.", case)["invented"] == ["48"]


def test_check_brief_eta_order_and_gaps():
    case = {"rendered": "T+10min T+30min\n## 5. LACUNES\n- Campings non traités", "passages": P,
            "data_gaps": ["Campings non traités", "Poteaux incendie absents"]}
    text = "SITUATION\nok\nANTICIPATION\n- T+30min école\n- T+10min camping\nOBJECTIFS\n" \
           "IDEE DE MANOEUVRE\nEXECUTION\nCOMMANDEMENT\nLOGISTIQUE\nCampings non traités"
    r = check_brief(text, case, BRIEF_HEADINGS)
    assert r["eta_sorted"] is False and r["gaps_in_input"] == "1/2" and r["gaps_copied"] == "1/2" and r["pass"]
