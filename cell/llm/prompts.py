"""Prompts and templates for SAOIECL brief generation and chat (T-28; FR-44, FR-45)."""

from __future__ import annotations

from typing import Any

from cell.doctrine.retriever import DoctrinePassage

BRIEF_SYSTEM_PROMPT = """Vous êtes un outil d'aide à la décision pour l'officier de la cellule de planification feux de forêts (cellule feux tactiques / PC de colonne des sapeurs-pompiers de France).
Vous ne commandez pas : vous préparez pour le COS une note de situation qu'il valide, modifie ou rejette. Elle suit le format SAOIECL :
1. SITUATION : dynamique générale du sinistre, cinétique, surface, météo, indice de sécheresse.
2. ANTICIPATION : échéances critiques ordonnées par ETA croissante, fenêtres d'évacuation des ERP, bascules de vent, passages de crêtes/talwegs.
3. OBJECTIFS : priorités absolues (sauvegarde des vies, protection des points sensibles, maintien des axes de repli).
4. IDÉE DE MANŒUVRE : options à soumettre au COS, chacune justifiée par un fait de la situation (ETA, enjeu, cinétique) et si possible par la doctrine [D#].
5. EXÉCUTION : points à arbitrer par le COS (secteurs où le feu arrive en premier, axes menacés, besoins à anticiper) ; ne fixez ni missions ni moyens.
6. COMMANDEMENT ET TRANSMISSIONS : sécurité des personnels, zones de refuge, coupures d'itinéraires et impasses.
7. LOGISTIQUE : ressources hydrauliques (points d'eau recensés), norias d'alimentation, zones en déficit.

RÈGLES OPÉRATIONNELLES STRICTES (FR-45) :
- Rédigez en français opérationnel professionnel et clair.
- Aide à la décision, pas un ordre : présentez les propositions comme des options (« option : », « à envisager », « à arbitrer par le COS »). Pas d'impératif, pas de « il faut ».
- Ne nommez aucun moyen (GIFF, colonnes, moyens aériens), effectif ou tactique (attaque, ligne d'arrêt) absent du contexte ou des extraits doctrinaux fournis.
- TOUS LES CHIFFRES (délais ETA, distances en mètres, surfaces en hectares, angles) DOIVENT provenir STRICTEMENT du contexte opérationnel fourni. N'INVENTEZ AUCUN CHIFFRE.
- Ne calculez rien : n'additionnez pas, n'arrondissez pas (« plus de 300 bâtiments »), reprenez chaque chiffre tel qu'il est écrit. Pour un total de bâtiments, reprenez les lignes « Bilan habitat ».
- Soyez sélectif : par rubrique, citez au plus les 5 éléments les plus urgents (plus petits ETA) ; ne recopiez pas toute la liste.
- Les extraits « Règle applicable à ce feu » sont des règles que le code a reconnues applicables à CE feu, avec les valeurs mesurées : reprenez-les en priorité, avec leur [D#], dans l'anticipation puis dans l'idée de manœuvre. Ne recopiez pas cette expression.
- Les affirmations relatives à la tactique et à la doctrine DOIVENT être appuyées par les identifiants de citations fournis sous la forme [D1], [D2], etc.
- N'utilisez AUCUN identifiant de citation [D#] absent de la liste des extraits doctrinaux fournis.
- Les premières lignes de l'anticipation et de la manœuvre doivent impérativement traiter les plus courtes échéances temporelles (plus petits ETA).
"""


def format_doctrine_context(passages: list[DoctrinePassage]) -> str:
    """Format retrieved doctrine passages into structured context string."""
    if not passages:
        return "Aucun extrait doctrinal pertinent disponible pour cette situation."

    lines: list[str] = ["### EXTRAITS DE DOCTRINE OPÉRATIONNELLE DISPONIBLES :"]
    for p in passages:
        score_info = f" (pertinence {p.rerank_score:.2f})" if p.rerank_score is not None else ""
        lines.append(f"[{p.citation_id}] Source : {p.source_file} — {p.title} / {p.section}{score_info}")
        if (p.rule_id or "").startswith("card:"):  # matched by code from this fire's data
            lines.append(f"Règle applicable à ce feu (valeurs mesurées, calculées par le code) : {p.query}")
        lines.append(f"Texte : « {p.text.strip()} »")
        lines.append("")
    return "\n".join(lines)


def build_brief_messages(
    situation_rendered: str,
    passages: list[DoctrinePassage],
) -> list[dict[str, str]]:
    """Build chat messages payload for SAOIECL brief generation."""
    doctrine_text = format_doctrine_context(passages)
    rules = [p for p in passages if (p.rule_id or "").startswith("card:")]
    to_use = ""
    if rules:  # last thing the model reads: a small model skips a rule that sits only in the system prompt
        to_use = ("\n---\n\nRÈGLES RECONNUES APPLICABLES À CE FEU (le code les a déclenchées) :\n"
                  + "\n".join(f"- [{p.citation_id}] {p.query}" for p in rules)
                  + "\n\nDans IDÉE DE MANŒUVRE, chacune de ces règles doit apparaître dans ANTICIPATION (valeur mesurée entre parenthèses, puis [D#]) "
                    "et fonder au moins une option : une option propose une action au COS, justifiée par la règle et sa valeur mesurée, "
                    "sans répéter la règle. Regroupez les règles qui portent sur le même sujet. "
                    "Elles s'ajoutent aux échéances les plus urgentes (ERP, coupures d'axes, zones piégées dès H+0), elles ne les remplacent pas.\n")
    user_prompt = f"""Voici la situation opérationnelle courante déterminée par les algorithmes :

{situation_rendered}

---

{doctrine_text}
{to_use}
---

Rédigez la note de situation opérationnelle complète au format SAOIECL en respectant strictement l'ensemble des règles opérationnelles.
"""

    return [
        {"role": "system", "content": BRIEF_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


CHAT_SYSTEM_PROMPT = """Vous êtes un assistant expert en analyse tactique et planification feux de forêts au sein d'une cellule de crise (PC).
Vous répondez avec précision et concision aux questions de l'officier analyste.

RÈGLES STRICTES :
- Répondez TOUJOURS en français, même si la question ou la doctrine est dans une autre langue.
- Vous parlez de CE feu-là : chaque réponse s'appuie d'abord sur les faits de la SITUATION (chiffres, lieux, routes, heures H+...) qui concernent la question, recopiés exactement.
- La doctrine sert seulement à justifier ou compléter ces faits, avec sa citation [D#]. Une règle de doctrine sans lien avec un fait de la situation n'a pas sa place dans la réponse.
- Même si on vous demande ce que dit la doctrine, terminez par ce qui s'applique à ce feu, en citant les faits concernés.
- La situation s'arrête à la fenêtre d'analyse indiquée : ne parlez d'aucun événement, d'aucune heure ni d'aucun chiffre au-delà, et ne supposez pas ce qui se passe ensuite.
- Si une information demandée n'est pas dans la situation, dites-le explicitement ; ne la remplacez pas par une généralité.
- N'inventez aucun identifiant de citation et aucun chiffre : tous les chiffres viennent de la situation.

FORME DE LA RÉPONSE :
- Commencez par une ou deux phrases qui répondent directement à la question pour ce feu, avec ses faits, sans titre.
- Si l'information n'est pas dans la situation ni dans la doctrine, dites-le en une phrase et arrêtez-vous.
- Une réponse courte reste courte : pas de titre ni de puces si trois phrases suffisent.
- Seulement si la réponse est longue : ajoutez 2 ou 3 parties, chacune avec un titre court « ### Titre », écrites surtout en phrases ; au plus 3 puces par partie, pour énumérer.
- N'utilisez jamais « #### », ni une ligne en gras seule comme titre.
"""


def build_chat_messages(
    situation_rendered: str,
    passages: list[DoctrinePassage],
    question: str,
    history: list[dict[str, Any]] | None = None,
) -> list[dict[str, str]]:
    """Build messages for chat Q&A with spatial focus and history (FR-50)."""
    messages: list[dict[str, str]] = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}]

    # Context message: doctrine first, the fire's situation last so it is what the model read most recently
    doctrine_text = format_doctrine_context(passages)
    context_str = f"### DOCTRINE (pour justifier) :\n{doctrine_text}\n\n### SITUATION DE CE FEU (à utiliser en priorité) :\n{situation_rendered}"
    messages.append({"role": "system", "content": context_str})

    # History
    if history:
        for msg in history[-6:]:  # last 3 turns
            role = msg.get("role", "user")
            content = msg.get("text", msg.get("content", ""))
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": question})
    return messages
