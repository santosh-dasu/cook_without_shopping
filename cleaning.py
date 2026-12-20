"""Cleaning rules for the All Recipes data, used once by import_allrecipes.py.

What is cleaned and why (the importer prints the numbers):
  1. things that are not food ("toothpick", "as desired") are not ingredients
  2. spellings of the same ingredient are merged ("breadcrumb" = "bread crumb")
  3. impossible cooking times (more than a week) count as not given
  4. a missing cooking time is estimated from the minutes named in the steps, and marked as estimated
"""

import re
from collections import Counter, defaultdict

import cooking

NOT_FOOD = {
    "as desired",
    "foil",
    "garnish",
    "metal skewer",
    "mix",
    "optional",
    "or",
    "seasoning packet",
    "skewer",
    "toothpick",
    "topping",
    "up",
    "wooden skewer",
}

# Typing errors that differ in more than spaces and hyphens. wrong -> right
SPELLING = {
    "anchovy filet": "anchovy fillet",
    "bleu cheese": "blue cheese",
    "black eye pea": "black eyed pea",
    "brussel sprout": "brussels sprout",
    "buter": "butter",
    "calamata olive": "kalamata olive",
    "cannelini bean": "cannellini bean",
    "caulifloweret": "cauliflower",
    "cummin": "cumin",
    "fettuccini": "fettuccine",
    "fettucine": "fettuccine",
    "food colouring": "food coloring",
    "green chili pepper": "green chile pepper",
    "ground tumeric": "ground turmeric",
    "haas avocado": "hass avocado",
    "lasagne noodle": "lasagna noodle",
    "lite coconut milk": "light coconut milk",
    "parley": "parsley",
    "pearled barley": "pearl barley",
    "pimiento": "pimento",
    "pork n bean": "pork and bean",
    "portabella mushroom cap": "portobello mushroom cap",
    "portabello mushroom": "portobello mushroom",
    "red chili pepper": "red chile pepper",
    "red food colouring": "red food coloring",
    "salmon filet": "salmon fillet",
    "serrano chili pepper": "serrano chile pepper",
    "soya sauce": "soy sauce",
    "sweet chilli sauce": "sweet chili sauce",
    "tomatoe": "tomato",
}

LONGEST_TIME = 7 * 24 * 60  # minutes; only two recipes claim more (10 and 30 days)
PREPARATION = 15  # typical minutes on top of those in the steps, measured on recipes with a given time


def canonical_names(counts):
    """{variant: best spelling} for a Counter of ingredient names. The most frequent spelling wins."""
    merged = Counter()
    for name, n in counts.items():
        merged[SPELLING.get(name, name)] += n
    groups = defaultdict(list)
    for name in merged:
        if not re.search(r"\d", name):  # "85% lean" and "90% lean" stay different
            groups[re.sub(r"[^a-z]", "", name)].append(name)
    best = {name: max(group, key=merged.get) for group in groups.values() for name in group}
    out = {name: best.get(SPELLING.get(name, name), SPELLING.get(name, name)) for name in counts}
    return {variant: name for variant, name in out.items() if variant != name}


def given_minutes(value):
    """The cooking time from the data, or None if it is missing or impossible."""
    return int(value) if value and 0 < value <= LONGEST_TIME else None


def estimated_minutes(steps):
    """Cooking time from the steps: all named minutes plus preparation, rounded to 5. None if no step names any."""
    total = sum(cooking.minutes_in(sentence) for step in steps for sentence in cooking.sentences(step))
    return 5 * round((total + PREPARATION) / 5) if 0 < total <= LONGEST_TIME else None
