"""Turns the long steps of All Recipes into short ones that can be ticked off while cooking.

parse_step("Cook onions over medium heat until soft, about 8 minutes. Stir in the rice.") gives a title,
the parts to tick off, the heat, the minutes for the timer, the tools and the ingredients it uses.
"""

import re

ABBREVIATIONS = re.compile(r"\b(approx|oz|lb|tbsp|tsp|pkg|min|hr|F|C|no|approx|inch|in)\.$", re.I)
TOOLS = [
    ("Oven", r"\bbake|\boven\b(?! proof)|\broast\b"),
    ("Frying pan", r"skillet|frying pan|saute pan|wok"),
    ("Dutch oven", r"dutch oven"),
    ("Saucepan", r"saucepan|sauce pan"),
    ("Pot", r"\bpot\b|stockpot|kettle"),
    ("Slow cooker", r"slow cooker|crock ?pot"),
    ("Grill", r"\bgrill\b|barbecue grill"),
    ("Blender", r"blender|food processor|\bpuree\b"),
    ("Mixer", r"electric mixer|\bmixer\b"),
    ("Whisk", r"\bwhisk"),
    ("Baking tray", r"baking sheet|cookie sheet|baking tray|sheet pan"),
    (
        "Baking dish",
        r"baking dish|casserole dish|\binch pan\b|cake pan|loaf pan|pie plate|muffin (cup|tin|pan)|baking pan",
    ),
    ("Bowl", r"\bbowl"),
    ("Colander", r"\bdrain\b|colander|strainer|\bstrain\b"),
    ("Rolling pin", r"rolling pin|roll out"),
    ("Cooling rack", r"wire rack|cooling rack"),
    ("Microwave", r"microwave"),
    ("Fridge", r"refrigerat|\bchill\b"),
    ("Freezer", r"freezer|\bfreeze\b"),
]
TOOLS = [(name, re.compile(p, re.I)) for name, p in TOOLS]
HEAT = [
    ("Low heat", r"low heat|heat to low|on low\b"),
    ("Medium-low heat", r"medium[- ]low"),
    ("Medium-high heat", r"medium[- ]high"),
    ("Medium heat", r"medium heat|heat to medium"),
    ("High heat", r"high heat|heat to high|on high\b"),
    ("Simmer", r"\bsimmer"),
    ("Boil", r"\bboil"),
]
HEAT = [(name, re.compile(p, re.I)) for name, p in HEAT]
NUMBER = r"(\d+(?:\s+\d/\d|\.\d+)?|\d/\d)"
TIME = re.compile(
    NUMBER + r"(?:\s*(?:to|-|–|or)\s*" + NUMBER + r")?\s*(?:more |additional |full )?(minutes?|mins?|hours?|hrs?)\b",
    re.I,
)
DEGREES = re.compile(r"(\d{3})\s*(?:degrees?|°)\s*F(?:ahrenheit)?\b\.?(?!\s*[\(/])", re.I)


def number(text):
    total = 0.0
    for part in text.split():
        if "/" in part:
            a, b = part.split("/")
            total += int(a) / int(b) if int(b) else 0
        else:
            total += float(part)
    return total


def minutes_in(text):
    """Longest cooking time in the text, in minutes. '8 to 10 minutes' -> 10."""
    best = 0
    for m in TIME.finditer(text):
        n = number(m.group(2) or m.group(1)) * (60 if m.group(3).lower().startswith("h") else 1)
        best = max(best, n)
    return int(round(best)) if best <= 24 * 60 else 0


def add_celsius(text):
    """'375 degrees F' -> '375 degrees F (190 °C)', unless Celsius is already there."""
    if re.search(r"degrees? C\b|°\s*C\b", text):
        return text
    return DEGREES.sub(lambda m: f"{m.group(1)} degrees F ({round((int(m.group(1)) - 32) / 9 * 5 / 5) * 5} °C)", text)


def sentences(text):
    parts, start = [], 0
    for m in re.finditer(r"[.!](?=\s+[A-Z(])|;\s+(?=[a-zA-Z])", text):
        piece = text[start : m.end()]
        if ABBREVIATIONS.search(piece.strip()) and not re.search(r"degrees? [FC]\.$|heat\.$", piece.strip()):
            continue
        parts.append(piece)
        start = m.end()
    parts.append(text[start:])
    out = []
    for p in parts:
        p = p.strip().rstrip(";").strip()
        if not p:
            continue
        if len(p) < 4 and out:
            out[-1] += " " + p
        else:
            out.append(p[0].upper() + p[1:])
    return out


def title_of(sentence):
    """A short title: 'In a large bowl, beat the eggs until fluffy.' -> 'Beat the eggs'."""
    s = re.sub(r"\([^)]*\)", "", sentence).strip()
    lead = re.match(
        r"(?:in|on|using|with|while|when|once|meanwhile|after|to|for|as|if|before|at)\b[^,]{0,90},\s*(.+)", s, re.I
    )
    if lead:
        s = lead.group(1)
    boil = re.match(
        r"bring (?:(?:a|an|the) )?(?:(?:large|medium|small|big) )?(?:(?:pot|saucepan|pan|kettle) of )?(.{3,40}?) to (?:a |an )?"
        r"(?:\w+ )?(boil|simmer)\b",
        s,
        re.I,
    )
    if boil and "," not in boil.group(1):
        return f"{boil.group(2).capitalize()} {boil.group(1)}"
    s = re.sub(r"\btogether\b ?", "", s)
    s = re.sub(r"^(then|now|next|meanwhile|gently|slowly|carefully)\s*,?\s+", "", s, flags=re.I)
    s = re.split(
        r"[,.;:]|\s(?:until|for|over|about|together|so|while|with|using|according|in|into|to|at|from|on|or)\s", s + " "
    )[0].strip()
    words = s.split()
    if len(words) > 5:
        s = " ".join(words[:5])
        s = re.sub(r"\s(and|the|a|an|of|&|one|\d\S*)$", "", s)
    if len(s) < 3 or " " not in s:
        s = " ".join(sentence.split()[:4])
    s = s.strip(" .,")
    return s[0].upper() + s[1:]


def uses(text, ingredients):
    """Which of the recipe's ingredients appear in this step."""
    low = " " + re.sub(r"[^a-z ]", " ", text.lower()) + " "
    stem = lambda w: w[:-2] if w.endswith("oes") else (w[:-1] if w.endswith("s") and not w.endswith("ss") else w)
    found, heads = [], {}
    for name in ingredients:
        words = [w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 2]
        if not words:
            continue
        head = stem(words[-1])
        generic = {
            "sauce",
            "powder",
            "juice",
            "cheese",
            "oil",
            "pepper",
            "cream",
            "seed",
            "mix",
            "extract",
            "milk",
            "leaf",
            "soda",
        }
        target = " ".join(words[-2:-1] + [head]) if head in generic and len(words) > 1 else head
        if f" {target}" in low:
            found.append(name)
            heads.setdefault(head, []).append(name)
    # "onions" in the text means the onions, not also the green onions
    for names in heads.values():
        shortest = min(names, key=len)
        found = [n for n in found if n not in names or n == shortest or stem(n.lower()) in low]
    return found


def parse_step(text, ingredients=()):
    text = add_celsius(re.sub(r"\s+", " ", text).strip())
    parts = sentences(text)
    # 'Preheat the oven.' is a fine title only when it is the whole step
    main = next((p for p in parts if not re.match(r"preheat", p, re.I)), parts[0] if parts else text)
    return {
        "title": title_of(main),
        "parts": parts or [text],
        "heat": next((name for name, p in HEAT if p.search(text)), None),
        "minutes": minutes_in(text),
        "part_minutes": [minutes_in(p) for p in parts] or [0],
        "tools": [name for name, p in TOOLS if p.search(text)][:4],
        "uses": uses(text, ingredients),
    }
