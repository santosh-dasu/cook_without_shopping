"""Knowledge base rules: allergens, things people avoid, diets and dish types.

All Recipes has no allergen labels, so we work with ingredient names. Every rule has
  yes   : the ingredient contains it                        ("feta cheese" -> milk)
  maybe : it often does, depending on the brand or recipe   ("cake mix" -> milk)
  no    : names that look like a match but are not one      ("coconut milk", "butternut squash")
db.build_ingredient_knowledge() stores the result in the table ingredient_flags.

This is a help, not a guarantee: the interface always tells the user to check the packaging.
"""

import re

PLANT_MILK = (
    r"(almond|coconut|soy|soya|rice|hemp|oat|cashew|peanut|apple|cocoa|nut|macadamia nut|hazelnut|pumpkin)"
    r"( \w+)? (milk|butter|cream|creamer|yogurt|cheese)"
)
BAKED = (
    r"cake|cupcake|cookie|cooky|brownie|muffin|pancake mix|waffle|doughnut|baking mix|biscuit|pastry|pie crust|"
    r"piecrust|pie shell|crust|croissant|crescent|shortbread|wafer|cracker"
)

# key: (label, yes, maybe, no)
ALLERGENS = {
    "gluten": (
        "Gluten",
        r"flour|bread|breadcrumb|breadstick|flatbread|cornbread|pasta|noodle|spaghetti|macaroni|penne|linguine|fettuccine|"
        r"rotini|farfalle|ziti|rigatoni|orzo|fusilli|lasagn\w+|vermicelli|ravioli|tortellini|gnocchi|couscous?|bulgur|"
        r"barley|rye|wheat|semolina|farina|spelt|crouton|bun|bagel|baguette|phyllo|filo|dough|pretzel|pita|naan|roll|"
        r"beer|ale|stout|ipa|seitan|stuffing|graham|ramen|udon|gingersnap|ladyfinger|wonton|malt|malted|ciabatta|panko|"
        r"tortilla|soy sauce|soya sauce|teriyaki|hoisin|pizza|challah|brioche|sourdough|orecchiette|cavatappi|manicotti|"
        r"toast|matzo|grissini|" + BAKED,
        r"soup|soup mix|gravy|seasoning mix|cereal|oat|oats|granola|worcestershire|bouillon|sausage|meatball|"
        r"imitation crab\w*|imitation crab meat|licorice|candy|pudding mix|steak sauce|oyster sauce|barbe\w+ sauce|bbq sauce|"
        r"soba|fish stick|corn flake|cornflakes|crispy? rice|rice krispies|ice cream cone|veggie burger",
        r"gluten.free|(almond|rice|corn|coconut|potato|tapioca|chickpea|garbanzo bean|arrowroot|sorghum|millet|masa|quinoa|"
        r"buckwheat|soy|ground amaranth|stone ground|sweet rice) flour|corn tortilla|tortilla chip|rice noodle|bean thread|"
        r"brown rice pasta|ginger ale|root beer|(pasta|spaghetti|pizza|alfredo pasta) sauce|pasta water|spaghetti squash|"
        r"pancake syrup|rice cake|hash brown cake|tamari|low-carb|crab boil|bread and butter pickle|bread machine yeast|malt syrup",
    ),
    "milk": (
        "Milk",
        r"milk|cream|butter|cheese|cheez|yogurt|yoghurt|whey|ghee|custard|half n half|half and half|kefir|queso|mascarpone|"
        r"ricotta|mozzarella|parmesan|cheddar|feta|brie|velveeta|alfredo|buttermilk|tzatziki|creme fraiche|eggnog|nutella|"
        r"butterscotch|white chocolate|whipped topping|caramel|paneer|gelato|dulce de leche|baileys|halloumi|ranch",
        r"margarine|chocolate|bread|pudding|toffee|candy|pesto|roll|soup|frosting|icing|fudge|dressing|gravy|sausage|"
        r"non-dairy creamer|bun|pizza|stuffing|ravioli|tortellini|creamed corn|cream corn|mashed potato|hot dog|"
        + BAKED,
        PLANT_MILK + r"|coconut pecan|cream of (tartar|coconut|wheat)|butternut|butter nut|butter bean|butter lettuce|"
        r"cream (sherry|soda)|cream corn|creamed corn|vegan|non-dairy|creme de|butter flavou?r(ed)?|soymilk|"
        r"bread and butter|buttery|coconut",
    ),
    "eggs": (
        "Eggs",
        r"egg|eggs|mayonnaise|mayo|meringue|eggnog|hollandaise|aioli|challah|brioche|custard|tartar sauce|ladyfinger|"
        r"marshmallow creme|pastry cream|marshmallow cream",
        r"pasta|noodle|ravioli|tortellini|lasagn\w+|ranch|dressing|coleslaw|gnocchi|meatball|wonton|frosting|ice cream|"
        r"fettuccine|fish stick|egg replacer|" + BAKED,
        r"vegan|eggless|egg.free|egg replacer|rice noodle|ramen|udon|soba|bean thread|(pasta|spaghetti) sauce|pasta water|"
        r"graham cracker|saltine cracker|whole wheat",
    ),
    "peanuts": (
        "Peanuts",
        r"peanut|butterfinger|satay",
        r"nut|mixed nut|nut mix|trail mix|granola|candy bar|candy coated",
        r"water chestnut|soy nut|butter nut|pine nut|brazil nut|cashew nut|macadamia nut|pistachio nut|corn nut",
    ),
    "tree_nuts": (
        "Tree nuts",
        r"almond|walnut|pecan|cashew|hazelnut|pistachio|macadamia|brazil nut|pine nut|pinenut|amaretto|marzipan|praline|"
        r"nutella|frangelico|nut|nougat",
        r"granola|chocolate|trail mix|pesto|fruit cake|biscotti|muesli|chestnut|candy",
        r"water chestnut|soy nut|butter nut|corn nut|ground nut",
    ),
    "soy": (
        "Soy",
        r"soy|soya|tofu|tempeh|edamame|miso|tamari|teriyaki|hoisin|ponzu|shoyu|soymilk|soybean",
        r"worcestershire|margarine|shortening|mayonnaise|chocolate|bouillon|oyster sauce|salad dressing|imitation crab\w*|"
        r"bacon bit|vegan|veggie burger|cooking spray|stir.fry sauce|vegetarian|non-dairy|whipped topping|" + BAKED,
        r"soy.free",
    ),
    "fish": (
        "Fish",
        r"fish|salmon|tuna|cod|tilapia|halibut|trout|anchov\w+|sardine|mackerel|catfish|snapper|swordfish|whitefish|mahi|"
        r"mahi-mahi|haddock|sole|flounder|bass|grouper|perch|pollock|herring|caviar|surimi|imitation crab\w*|worcestershire|"
        r"caesar|orange roughy|monkfish|lox|walleye|bonito|dashi",
        r"seafood|steak sauce|kimchi",
        r"goldfish|seafood seasoning",
    ),
    "shellfish": (
        "Shellfish",
        r"shrimp|prawn|crab|crabmeat|lobster|crawfish|crayfish|langoustine|seafood",
        r"imitation crab\w*|seafood seasoning|crab boil|fish stock|thai curry paste|kimchi",
        r"imitation|seafood seasoning|crab boil|crab apple",
    ),
    "sesame": (
        "Sesame",
        r"sesame|tahini|hummus|halva",
        r"bun|bagel|hoisin|falafel|stir.fry sauce|teriyaki|multi-?grain bread",
        r"sesame.free",
    ),
    "celery": (
        "Celery",
        r"celery|celeriac",
        r"broth|stock|bouillon|soup|seasoned salt|stew vegetable|gravy|poultry seasoning|creole seasoning|cajun seasoning|"
        r"old bay seasoning|seafood seasoning|spaghetti sauce|vegetable juice|bloody mary\w*",
        r"$^",
    ),
    "mustard": (
        "Mustard",
        r"mustard|dijon",
        r"mayonnaise|dressing|vinaigrette|barbe\w+ sauce|bbq sauce|curry powder|pickle|steak sauce|relish|worcestershire|"
        r"sausage|hot dog|curry paste",
        r"$^",
    ),
    "sulphites": (
        "Sulphites",
        r"wine|sherry|port|vermouth|champagne|marsala",
        r"raisin|dried (apricot|fruit|cherry|cranberry|currant|mango|peach|pineapple|apple|fig)|vinegar|beer|ale|stout|"
        r"maraschino|sauerkraut|pickle|prune|cider|potato flake|shrimp|date|golden raisin|currant",
        r"ginger ale|root beer",
    ),
    "lupin": ("Lupin", r"lupin|lupine", r"gluten.free \w*.*flour|gluten.free.*", r"$^"),
    "molluscs": (
        "Molluscs",
        r"clam|mussel|oyster|scallop|squid|calamari|octopus|snail|escargot|abalone|conch|cuttlefish",
        r"seafood",
        r"oyster mushroom|oyster cracker|seafood seasoning",
    ),
}

# Dishes with these are hidden, also when it is only likely ("maybe").
AVOID = {
    "pork": (
        "No pork",
        r"pork|bacon|ham|prosciutto|pancetta|salami|pepperoni|chorizo|lard|sausage|bratwurst|kielbasa|mortadella|"
        r"capicola|guanciale|andouille|sparerib|spam|soppressata|hot dog|frankfurter|wiener|bologna",
        r"gelatin|gelatine|jell-o|marshmallow|marshmallow creme|marshmallow cream",
        r"(turkey|chicken|beef|lamb|elk|vegan|vegetarian|veggie|soy|meatless) (\w+ )?(bacon|sausage|ham|pepperoni|salami|hot dog|"
        r"bologna|kielbasa)( link)?|pork rub",
    ),
    "alcohol": (
        "No alcohol",
        r"wine|beer|ale|rum|vodka|whiske?y|bourbon|brandy|liqueur|sherry|port|tequila|gin|cognac|kahlua|amaretto|schnapps|"
        r"stout|champagne|vermouth|marsala|triple sec|grand marnier|kirsch|baileys|irish cream|sake|mirin|hard cider|ipa|"
        r"lager|moonshine|absinthe|curacao|cointreau|frangelico|limoncello|creme de \w+|prosecco|scotch",
        r"bitters|rum extract",
        r"vinegar|ginger ale|root beer|non.?alcoholic|rum extract|creme de (leche|cacao bean)",
    ),
    "beef": (
        "No beef",
        r"beef|steak|veal|brisket|hamburger|pastrami|sirloin|chuck|short rib|rump roast|ground round|oxtail|pot roast|"
        r"rib eye|ribeye|prime rib",
        r"meatball|hot dog|bologna|salami|gelatin|gelatine|jell-o|marshmallow",
        r"steak (sauce|seasoning|fry)|montreal steak|(ham|salmon|tuna|swordfish|halibut|pork|turkey|cauliflower) steak|"
        r"hamburger bun|hamburger roll|beefsteak|pork|vegan|turkey|chicken",
    ),
    "seafood": (
        "No seafood",
        (
            r"fish|salmon|tuna|cod|tilapia|halibut|trout|anchov\w+|sardine|mackerel|catfish|snapper|swordfish|"
            r"whitefish|mahi|mahi-mahi|haddock|sole|flounder|bass|grouper|perch|pollock|herring|caviar|surimi|imitation crab\w*|"
            r"orange roughy|monkfish|lox|walleye|bonito|dashi|shrimp|prawn|crab|crabmeat|lobster|crawfish|crayfish|langoustine|"
            r"seafood|clam|mussel|oyster|scallop|squid|calamari|octopus|snail|escargot|conch"
        ),
        r"caesar dressing",
        r"goldfish|seafood seasoning|crab boil|crab apple|oyster mushroom|oyster cracker",
    ),
}


# Names that are never a match for this flag, not even "maybe".
NEVER = {
    "sulphites": r"ginger ale|root beer",
    "tree_nuts": r"water chestnut",
    "eggs": r"(pasta|spaghetti) sauce|pasta water",
    "peanuts": r"pine nut|macadamia|pistachio|cashew|brazil nut|soy nut|butter nut",
    "pork": r"hot dog (bun|roll)",
    "beef": r"hot dog (bun|roll)",
    "alcohol": r"scotch bonnet|baking chip",
}
NEVER = {key: re.compile(p) for key, p in NEVER.items()}


def _compile(rules):
    word = lambda p: re.compile(rf"\b(?:{p})\b")
    return {key: (word(yes), word(maybe), re.compile(no)) for key, (_, yes, maybe, no) in rules.items()}


_ALLERGENS, _AVOID = _compile(ALLERGENS), _compile(AVOID)


OTHER_MEAT = re.compile(
    r"\b(?:chicken|turkey|lamb|mutton|duck|goose|quail|cornish|venison|rabbit|goat meat|elk|bison|"
    r"poultry|meat|meatball|meatloaf|rib|liver|giblet|bone|gelatin|gelatine|jell-o|marshmallow)s?\b"
)
NO_MEAT = re.compile(r"vegan|vegetarian|veggie|meatless|tofu|poultry seasoning")


def diet_kind(name):
    """'meat' (also fish and gelatin), 'animal' (milk, egg, honey) or 'plant' for one ingredient name."""
    contains = {flag for flag, level in flags_for(name) if level == 2}
    meat = contains & {"v:pork", "v:beef", "v:seafood", "a:fish"} or OTHER_MEAT.search(name)
    if meat and not NO_MEAT.search(name):
        return "meat"
    return "animal" if contains & {"a:milk", "a:eggs"} or re.search(r"\bhoney\b", name) else "plant"


def diet_of(names):
    """Diet label of a dish from its ingredients and its name: 'any', 'vegetarian' or 'vegan'."""
    kinds = {diet_kind(n) for n in names}
    return "any" if "meat" in kinds else "vegetarian" if "animal" in kinds else "vegan"


def flags_for(name):
    """[(flag, level)] for one normalised ingredient name; level 2 = contains, 1 = may contain."""
    found = []
    for prefix, rules in (("a:", _ALLERGENS), ("v:", _AVOID)):
        for key, (yes, maybe, no) in rules.items():
            if key in NEVER and NEVER[key].search(name):
                continue
            if yes.search(name) and not no.search(name):
                found.append((prefix + key, 2))
            elif maybe.search(name):
                found.append((prefix + key, 1))
    return found


# First match wins. The interface has one drawing per type.
DISH_TYPES = [
    (kind, re.compile(rf"\b(?:{words})s?\b", re.I))
    for kind, words in [
        ("pizza", r"pizza|calzone|stromboli"),
        ("soup", r"soup|stew|chili|chowder|gumbo|bisque|broth|goulash|ramen|pho|borscht|gazpacho|minestrone"),
        (
            "drink",
            r"smoothie|cocktail|punch|lemonade|margarita|martini|tea|coffee|latte|shake|milkshake|eggnog|cider|juice|"
            r"sangria|daiquiri|mojito|shooter|cooler|slush|cocoa|hot chocolate",
        ),
        (
            "cake",
            r"cake|cupcake|cheesecake|pie|tart|brownie|torte|cobbler|crumble|pudding|trifle|gingerbread|strudel|"
            r"pavlova|tiramisu|crisp|icing|frosting|custard|mousse",
        ),
        (
            "cookie",
            r"cookie|biscotti|macaroon|snickerdoodle|shortbread|fudge|candy|truffle|bars?|brittle|toffee|caramel|bark",
        ),
        ("salad", r"salad|slaw|coleslaw|tabbouleh"),
        (
            "sandwich",
            r"sandwich|burger|wrap|panini|taco|burrito|quesadilla|sub|hoagie|gyro|fajita|enchilada|slider|sloppy joe",
        ),
        (
            "pasta",
            r"pasta|spaghetti|lasagna|macaroni|mac|noodle|fettuccine|linguine|penne|ziti|ravioli|gnocchi|alfredo|"
            r"carbonara|tortellini|manicotti|orzo|rigatoni|stroganoff|lo mein|pad thai",
        ),
        ("rice", r"rice|risotto|pilaf|paella|biryani|sushi|jambalaya|quinoa|couscous"),
        (
            "bread",
            r"bread|muffin|roll|biscuit|scone|bun|loaf|bagel|focaccia|pita|naan|pretzel|doughnut|cornbread|crust|waffle|"
            r"pancake|crepe|toast|dough",
        ),
        (
            "fish",
            r"fish|salmon|tuna|shrimp|crab|cod|tilapia|halibut|trout|seafood|scallop|lobster|clam|oyster|prawn|snapper|"
            r"catfish|mahi|ceviche|mussel",
        ),
        ("egg", r"egg|omelet|omelette|frittata|quiche|scramble|tortilla espanola"),
        (
            "meat",
            r"chicken|turkey|beef|pork|steak|lamb|ribs?|roast|meatball|meatloaf|sausage|ham|duck|brisket|bacon|wing|kabob|"
            r"veal|venison|drumstick|thigh",
        ),
        (
            "sauce",
            r"sauce|dip|salsa|dressing|marinade|gravy|pesto|hummus|guacamole|spread|jam|jelly|relish|chutney|rub|butter|"
            r"syrup|seasoning|vinaigrette|glaze|aioli|mayonnaise",
        ),
        (
            "veg",
            r"potato(?:e)?|vegetable|bean|carrot|broccoli|zucchini|squash|cabbage|spinach|asparagus|cauliflower|mushroom|"
            r"eggplant|corn|pea|tomato(?:e)?|onion|lentil|tofu|kale|beet|sprout|pepper|curry|casserole|stir[- ]fry",
        ),
    ]
]


def dish_type(name):
    for kind, pattern in DISH_TYPES:
        if pattern.search(name):
            return kind
    return "pan"
