"""Knowledge base: synonyms, staples, substitutes, ingredient families and shop aisles.

The rules for allergens, diets and things to avoid are in food_rules.py.
"""

# Everyday ingredients that look better in the plural than the singular names of the data.
DISPLAY_NAMES = [
    "onions",
    "tomatoes",
    "potatoes",
    "carrots",
    "mushrooms",
    "peas",
    "noodles",
    "oats",
    "eggs",
    "beans",
    "lentils",
    "chickpeas",
    "lemons",
    "limes",
    "apples",
    "bananas",
    "green onions",
]

# Offered under "Things you always have"; the first four are on by default.
STAPLES = [
    "salt",
    "pepper",
    "oil",
    "water",
    "sugar",
    "butter",
    "flour",
    "milk",
    "vinegar",
    "soy sauce",
    "ketchup",
    "paprika",
    "cumin",
    "turmeric",
    "curry powder",
    "chili flakes",
    "baking powder",
]
DEFAULT_STAPLES = ["salt", "pepper", "oil", "water"]

# alias -> ingredient it means. Names people use here or in India for what the (American) data calls differently.
SYNONYMS = {
    "spaghetti": "pasta",
    "penne": "pasta",
    "macaroni": "pasta",
    "chicken breast": "chicken",
    "chicken thigh": "chicken",
    "mozzarella": "mozzarella cheese",
    "cheddar": "cheddar cheese",
    "parmesan": "parmesan cheese",
    "feta": "feta cheese",
    "ricotta": "ricotta cheese",
    "gouda": "gouda cheese",
    "brie": "brie cheese",
    "goat milk cheese": "goat cheese",
    "mince": "beef",
    "minced meat": "beef",
    "minced beef": "beef",
    "ground beef": "beef",
    "hamburger meat": "beef",
    "capsicum": "bell pepper",
    "aubergine": "eggplant",
    "brinjal": "eggplant",
    "courgette": "zucchini",
    "beetroot": "beet",
    "rocket": "arugula",
    "spring onion": "green onion",
    "scallion": "green onion",
    "coriander": "cilantro",
    "coriander leaf": "cilantro",
    "kidney beans": "beans",
    "garbanzo bean": "chickpeas",
    "chana": "chickpeas",
    "dal": "lentils",
    "daal": "lentils",
    "prawn": "shrimp",
    "curd": "yogurt",
    "dahi": "yogurt",
    "yoghurt": "yogurt",
    "mayo": "mayonnaise",
    "atta": "whole wheat flour",
    "maida": "flour",
    "besan": "chickpea flour",
    "gram flour": "chickpea flour",
    "icing sugar": "confectioners' sugar",
    "powdered sugar": "confectioners' sugar",
    "jeera": "cumin",
    "haldi": "turmeric",
    "tomato ketchup": "ketchup",
    "sweet corn": "corn",
    "maggi": "ramen noodle",
    "instant noodle": "ramen noodle",
    "green chili": "green chile",
    "green chilli": "green chile",
    "green chilly": "green chile",
    "green chillie": "green chile",
    "green chilie": "green chile",
    "red chillie": "red chile pepper",
    "red chilie": "red chile pepper",
    "red chili": "red chile pepper",
    "red chilli": "red chile pepper",
    "red chilly": "red chile pepper",
    "chilli powder": "chili powder",
    "red chilli powder": "chili powder",
    "dhania": "cilantro",
    "lady finger": "okra",
    "bhindi": "okra",
    "palak": "spinach",
    "toor dal": "lentils",
    "moong dal": "lentils",
    "masoor dal": "lentils",
    "chana dal": "lentils",
    "rajma": "beans",
    "sooji": "semolina flour",
    "semolina": "semolina flour",
    "rava": "semolina flour",
    "hing": "asafoetida powder",
    "fenugreek": "fenugreek seed",
    "soya chunk": "textured vegetable protein",
    "pork mince": "ground pork",
    "minced pork": "ground pork",
    "sweetcorn": "corn",
    "frozen pea": "pea",
    "bicarbonate of soda": "baking soda",
    "drumstick": "chicken drumstick",
    "ice": "water",
    "ice cube": "water",
    "crushed ice": "water",
    "crushed ice cube": "water",
}

# (ingredient, substitute, note)
SUBSTITUTES = [
    ("butter", "oil", "for frying"),
    ("cream", "milk", "thinner but works in soups"),
    ("parmesan", "cheese", "any hard cheese"),
    ("basil", "parsley", "different taste, same freshness"),
    ("tortillas", "bread", "make it a sandwich instead"),
    ("lime", "vinegar", "for acidity"),
]


# A general name G covers a specific name S when S = <descriptors> G <cuts>:
# every word before G is a harmless descriptor and every word after it is a cut.
#   rice  covers  "long grain white rice"      (long, grain, white = descriptors)
#   chicken covers "boneless chicken breast half" (breast, half = cuts)
#   pepper does NOT cover "green bell pepper"  (bell is not a descriptor)
# FALSE_FRIENDS lists names that pass this rule but mean something else.

DESCRIPTORS = set(
    """
white brown yellow red green purple black golden orange
large small medium extra jumbo baby mini whole fresh freshly dried dry
ground cracked coarsely finely coarse chopped diced minced sliced shredded grated crushed
cooked uncooked raw frozen canned plain regular unsalted salted low fat sodium reduced
light lean extra-lean skinless boneless organic kosher sea table granulated virgin
extra-virgin all-purpose long grain long-grain short basmati jasmine arborio
russet yukon gold idaho new red-skinned roma plum cherry grape vine ripe ripened
button cremini crimini portobello shiitake spanish vidalia maui hothouse english
flat-leaf curly firm extra-firm hard hard-boiled hard-cooked boiled free range pasteurized
cloves head bulb packed wheat whole-wheat penne rotini fusilli farfalle rigatoni ziti
angel hair bow tie bow-tie elbow spiral shell orzo ditalini tri-color spaghetti
cheddar sharp mozzarella parmesan swiss feta monterey jack provolone romano gouda gruyere
asiago american rotisserie stew peeled seedless navel
""".split()
)

CUTS = set(
    """
breast half halves thigh wing drumstick leg piece meat tender tenderloin fillet filet
cube chunk clove yolk white cap floret steak roast chuck sirloin top round strip
""".split()
)

FALSE_FRIENDS = {
    "green onion",
    "green onion top",
    "green tomato",
    "sweet potato",
    "green pepper",
    "red pepper",
    "green bean",
    "white chocolate",
    "white pepper sauce",
    "black bean sauce",
    "orange pepper",
    "yellow pepper",
    "crushed red pepper",
    "dried tomato",
    "dry milk",
    "orange oil",
}

# Links the word rule cannot find: oil covers the usual cooking oils.
EXTRA_FAMILIES = {
    "oil": [
        "olive oil",
        "extra virgin olive oil",
        "extra-virgin olive oil",
        "light olive oil",
        "vegetable oil",
        "canola oil",
        "sunflower oil",
        "corn oil",
        "cooking oil",
        "salad oil",
        "peanut oil",
        "grapeseed oil",
        "safflower oil",
        "avocado oil",
    ],
    "vinegar": [
        "white vinegar",
        "distilled white vinegar",
        "apple cider vinegar",
        "cider vinegar",
        "red wine vinegar",
        "white wine vinegar",
    ],
    "sugar": ["white sugar", "granulated sugar", "brown sugar", "light brown sugar", "dark brown sugar"],
    "flour": ["all-purpose flour", "white flour", "plain flour", "bread flour"],
}

# Which aisle of the shop. Checked in this order; first keyword found wins.
AISLE_RULES = [
    ("Oil & vinegar", "oil vinegar"),
    ("Vegetables", "bell_pepper green_pepper red_pepper yellow_pepper jalapeno chile_pepper"),
    (
        "Cans & jars",
        "broth stock bouillon sauce paste soup salsa canned ketchup mayonnaise mustard "
        "peanut_butter jam honey syrup olive",
    ),
    (
        "Spices & herbs",
        "powder black_pepper ground_pepper peppercorn cinnamon cumin oregano thyme paprika "
        "nutmeg clove bay_leaf rosemary basil parsley cilantro dill sage cayenne curry "
        "pepper_flake ground_ginger chili_powder seasoning salt pepper",
    ),
    ("Dairy & eggs", "milk cheese butter cream yogurt egg buttermilk margarine sour_cream"),
    ("Meat & fish", "chicken beef pork bacon sausage ham turkey lamb shrimp salmon tuna fish crab steak meat"),
    ("Baking", "flour sugar baking yeast cocoa chocolate cornstarch vanilla shortening"),
    ("Grains & pasta", "rice pasta noodle spaghetti oat quinoa couscous lentil bean chickpea"),
    ("Bakery", "bread tortilla bun roll pita"),
    ("Nuts & dried fruit", "walnut pecan almond peanut cashew raisin nut"),
    ("Fruit", "lemon lime apple banana orange strawberry berry pineapple mango peach pear grape"),
    (
        "Vegetables",
        "onion garlic tomato potato carrot celery bell_pepper spinach lettuce mushroom zucchini "
        "cucumber cabbage broccoli cauliflower corn pea squash eggplant kale leek scallion "
        "shallot jalapeno chile avocado ginger herb",
    ),
]
