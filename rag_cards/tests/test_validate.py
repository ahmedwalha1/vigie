from rag_cards.validate import check, norm

PAGE = "Conditions favorisant :\n- fortes températures (> à 35°C à l'ombre) ; vent faible (20 à 50km/h) ;\ntaux d’hygro-\nmétrie inférieur à 30%."
QUOTE = "fortes températures (> à 35°C à l'ombre) ; vent faible (20 à 50km/h)"


def raw(**kw):
    d = {"id": "ege_flashover", "source": {"doc": "gdo", "page": 1, "quote": QUOTE}, "kind": "threshold",
         "statement": "Au-dessus de 35 °C le risque augmente.", "action": "Alerter.",
         "when": [{"term": "air_temperature_c", "op": ">", "value": 35}]}
    d.update(kw)
    return d


def run(r, seen=()):
    return check(r, {1: PAGE}, set(seen))


def test_good_card_passes():
    card, warns = run(raw())
    assert card and warns == []


def test_paraphrased_quote_rejected():
    card, errs = run(raw(source={"doc": "gdo", "page": 1, "quote": "il fait très chaud"}))
    assert card is None and "verbatim" in errs[0]


def test_invented_number_rejected():
    card, errs = run(raw(statement="Au-dessus de 40 °C le risque augmente."))
    assert card is None and "numbers" in errs[0]


def test_duplicate_rejected_and_unknown_term_dropped():
    card, errs = run(raw(), seen={"ege_flashover"})
    assert card is None and errs == ["duplicate id"]
    card, warns = run(raw(when=[{"term": "weather.hourly.temp_c", "op": ">", "value": 35}]))
    assert card and card.when == [] and "unknown term" in warns[0]


def test_enumerated_value_checked():
    card, warns = run(raw(when=[{"term": "vegetation_type", "op": "any_in", "value": ["garrigue", "bananier"]}]))
    assert card and card.when == [] and "bananier" in warns[0]


def test_bad_condition_drops_its_whole_same_hour_group():
    card, warns = run(raw(when=[{"each": [{"term": "air_temperature_c", "op": ">", "value": 35},
                                          {"term": "fire_spread_direction", "op": "==", "value": "montante"}]}]))
    assert card and card.when == [] and "montante" in warns[0]


def test_same_hour_group_is_checked_inside():
    page = PAGE + " Humidité < 38 %."
    good = {"each": [{"term": "air_temperature_c", "op": ">", "value": 35}, {"term": "relative_humidity_pct", "op": "<", "value": 38}]}
    card, warns = check(raw(source={"doc": "gdo", "page": 1, "quote": QUOTE + " Humidité < 38 %"}, when=[good]), {1: page + " " + QUOTE + " Humidité < 38 %"}, set())
    assert card and warns == [] and len(card.conditions()) == 2


def test_threshold_absent_from_quote_is_dropped():
    card, warns = run(raw(when=[{"term": "air_temperature_c", "op": ">", "value": 0}]))  # LLM filler
    assert card and card.when == [] and "not in the quote" in warns[0]


def test_norm_handles_hyphenation_and_apostrophes():
    assert "hygrométrie" in norm(PAGE) and "d'hygrométrie" in norm(PAGE)


def test_word_condition_must_come_from_the_quote():
    card, warns = run(raw(when=[{"term": "fire_spread_direction", "op": "==", "value": "montante"}]))
    assert card and card.when == [] and "not supported by the quote" in warns[0]


def test_sign_of_a_number_matters():
    page = "Largages interdits si T extérieure au sol + 5 °"
    card, errs = check(raw(source={"doc": "gdo", "page": 1, "quote": page}, statement="Interdits sous -5 °C.", when=[]), {1: page}, set())
    assert card is None and "-5" in errs[0]


def test_unit_range_and_equality_checks():
    def conds(quote, when):
        card, warns = check(raw(source={"doc": "gdo", "page": 1, "quote": quote}, statement="s.", kind="rule", when=when), {1: quote}, set())
        return card.when, warns
    assert conds("Faible 2 | 400 m/h <V < 800 m/h", [{"term": "wind_speed_kmh", "op": "<", "value": 400}])[0] == []  # m/h is not km/h
    assert conds("Jusqu'à 280°C, les produits ne sont pas inflammables.", [{"term": "air_temperature_c", "op": "<=", "value": 280}])[0] == []
    assert conds("vent de 54 km/h", [{"term": "wind_speed_kmh", "op": "==", "value": 54}])[0] == []
    ok, warns = conds("vent faible (20 à 50km/h) ; hygrométrie inférieure à 30 %",
                      [{"each": [{"term": "wind_speed_kmh", "op": "<=", "value": 50}, {"term": "relative_humidity_pct", "op": "<", "value": 30}]}])
    assert len(ok) == 1 and warns == []


def test_maximum_limit_flips_and_tables_are_dropped():
    def conds(quote, when):
        card, warns = check(raw(source={"doc": "gdo", "page": 1, "quote": quote}, statement="s.", kind="rule", when=when), {1: quote}, set())
        return [(c.term, c.op, c.value) for c in card.conditions()]
    assert conds("Vent nul ou max. : 15 nds (27 km/h)", [{"term": "wind_speed_kmh", "op": "<=", "value": 27}]) == [("wind_speed_kmh", ">", 27)]
    table = "faible < 15 mn ; moyenne 15 à 30 mn ; longue > 30 mn."
    assert conds(table, [{"term": "fire_arrival_min", "op": "<", "value": 15}, {"term": "fire_arrival_min", "op": ">", "value": 30}]) == []
    assert conds("Sans objet (sauf si pélicandrome < 10 km.)", [{"term": "ifm", "op": "<", "value": 10}]) == []


def test_fragment_statement_replaced_by_quote():
    card, warns = run(raw(statement="Lorsque la température dépasse 35 °C."))
    assert card.statement == QUOTE and "fragment" in warns[0]


def test_invented_number_in_action_rejected():
    card, errs = run(raw(action="Alerter si le vent dépasse 60 km/h."))
    assert card is None and "action numbers" in errs[0]


def test_percent_slope_repaired_and_max_wording_flipped():
    q = "P – Pente : évaluée en pourcentage (%), elle se franchit de face et ne doit pas dépasser 50% pour un CCF ;"
    card, warns = check(raw(source={"doc": "gdo", "page": 1, "quote": q}, statement="s.", kind="rule",
                            when=[{"term": "slope_deg", "op": "<=", "value": 50}]), {1: q}, set())
    assert [(c.term, c.op, c.value) for c in card.conditions()] == [("slope_pct", ">", 50)]


def test_degree_slope_kept_when_another_term_uses_percent():
    q = "règle dite des E 30 F) • pente > 30°, • température > 30°C, • hygrométrie < 30% • vent > 30km/h."
    card, _ = check(raw(source={"doc": "gdo", "page": 1, "quote": q}, statement="s.", kind="rule",
                        when=[{"term": "slope_deg", "op": ">=", "value": 30}]), {1: q}, set())
    assert [(c.term, c.value) for c in card.conditions()] == [("slope_deg", 30)]
