"""Build the full database from the lab's All Recipes files (data/raw/all_recipe/ in the recsys26 repository).

Unzip both files, then run (PowerShell):

    $env:CWS_DB = "full.db"
    python import_allrecipes.py all_recipe.csv all_recipe_reviews.csv

Columns used:
  all_recipe.csv          (comma)  recipe_id, recipe_name, recipe_description, kcal, protein, carbohydrates, fat,
                                   duration, servings, recipe_directions, ingredients_list
  all_recipe_reviews.csv  (tab)    cook_id, recipe_id, rating, date_added

The cleaning rules are in cleaning.py. At the end the script prints what was cleaned.
"""

import ast
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

import cleaning
import db
import food_rules
import seed_data as seed

RECIPE_COLUMNS = [
    "recipe_id",
    "recipe_name",
    "recipe_description",
    "kcal",
    "protein",
    "carbohydrates",
    "fat",
    "duration",
    "servings",
    "recipe_directions",
    "ingredients_list",
]


def add_knowledge(conn):
    """Staples, synonyms and substitutes. The rest of the knowledge base is built after the import."""

    def ingredient(name):
        return db.resolve_ingredient(conn, name, create=True)

    for name in seed.DISPLAY_NAMES:
        ingredient(name)
    for name in seed.STAPLES:
        conn.execute(
            "UPDATE ingredients SET is_staple = 1, default_staple = ? WHERE ingredient_id = ?",
            (name in seed.DEFAULT_STAPLES, ingredient(name)),
        )
    for alias, target in seed.SYNONYMS.items():
        conn.execute("INSERT INTO ingredient_synonyms VALUES (?, ?)", (db.normalize_name(alias), ingredient(target)))
    for original, substitute, note in seed.SUBSTITUTES:
        conn.execute(
            "INSERT INTO ingredient_substitutes VALUES (?, ?, ?)", (ingredient(original), ingredient(substitute), note)
        )


def clean_text(value):
    return value.strip().strip("'\"").strip() or None


def import_recipes(conn, path):
    recipes = pd.read_csv(path, usecols=RECIPE_COLUMNS).to_dict("records")
    report = Counter(recipes=len(recipes))
    for row in recipes:
        names = [db.normalize_name(n) for n in ast.literal_eval(row["ingredients_list"])]
        row["ingredients"] = [n for n in names if n not in cleaning.NOT_FOOD]
        report["not food"] += len(names) - len(row["ingredients"])

    counts = Counter(n for row in recipes for n in row["ingredients"])
    variants = cleaning.canonical_names(counts)
    report["ingredient names before"], report["spellings merged"] = len(counts), len(variants)
    ids = {}

    def ingredient_id(name):
        if name not in ids:
            ids[name] = db.resolve_ingredient(conn, variants.get(name, name), create=True)
        return ids[name]

    for row in recipes:
        steps = [s.strip() for s in re.split(r"<br\s*/?>", row["recipe_directions"]) if s.strip()]
        given = cleaning.given_minutes(0 if pd.isna(row["duration"]) else row["duration"])
        estimated = None if given else cleaning.estimated_minutes(steps)
        report["time given" if given else "time estimated" if estimated else "time unknown"] += 1
        rid = conn.execute(
            "INSERT INTO recipes (source_url, name, description, duration_min, estimated_min, servings, diet, "
            "kcal, protein_g, carbs_g, fat_g) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row["recipe_id"],
                clean_text(row["recipe_name"]),
                clean_text(row["recipe_description"]),
                given,
                estimated,
                row["servings"],
                food_rules.diet_of([*row["ingredients"], db.normalize_name(row["recipe_name"])]),
                row["kcal"],
                row["protein"],
                row["carbohydrates"],
                row["fat"],
            ),
        ).lastrowid
        used = dict.fromkeys(ingredient_id(n) for n in row["ingredients"])
        report["listed twice"] += len(row["ingredients"]) - len(used)
        conn.executemany("INSERT INTO recipe_ingredients VALUES (?, ?)", [(rid, i) for i in used])
        conn.executemany("INSERT INTO recipe_steps VALUES (?, ?, ?)", [(rid, n, s) for n, s in enumerate(steps, 1)])
    for variant in variants:  # so that a user who types "breadcrumbs" finds "bread crumbs"
        conn.execute("INSERT OR IGNORE INTO ingredient_synonyms VALUES (?, ?)", (variant, ids[variant]))
    report["ingredient names after"] = len(set(ids.values()))
    return report


def import_reviews(conn, path):
    """Read line by line, because a few lines of the file are broken and pandas cannot parse them."""
    recipe_ids = dict(conn.execute("SELECT source_url, recipe_id FROM recipes"))
    user_ids, ratings = {}, {}
    report = Counter()
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        header = f.readline().rstrip("\r\n").split("\t")
        cook_col, recipe_col, rating_col, date_col = (
            header.index(c) for c in ("cook_id", "recipe_id", "rating", "date_added")
        )
        for line in f:
            report["reviews"] += 1
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != len(header) or not parts[cook_col].startswith("http://allrecipes.com/cook/"):
                report["reviews broken"] += 1
            elif parts[recipe_col] not in recipe_ids:
                report["reviews of unknown recipes"] += 1
            else:
                user = user_ids.setdefault(parts[cook_col], len(user_ids) + 1)
                # the last review counts
                ratings[user, recipe_ids[parts[recipe_col]]] = (float(parts[rating_col]), parts[date_col])
    report["reviews kept"] = len(ratings)
    conn.executemany(
        "INSERT INTO users (user_id, external_id, source) VALUES (?, ?, 'allrecipes')",
        [(uid, cook) for cook, uid in user_ids.items()],
    )
    conn.executemany(
        "INSERT INTO ratings (user_id, recipe_id, rating, created_at, source) VALUES (?, ?, ?, ?, 'allrecipes')",
        [(*key, *rating) for key, rating in ratings.items()],
    )
    conn.execute("""UPDATE recipes SET
                        avg_rating = (SELECT AVG(rating) FROM ratings r WHERE r.recipe_id = recipes.recipe_id),
                        n_ratings = (SELECT COUNT(*) FROM ratings r WHERE r.recipe_id = recipes.recipe_id)""")
    report["recipes without rating"] = conn.execute("SELECT COUNT(*) FROM recipes WHERE n_ratings = 0").fetchone()[0]
    return report


def main():
    if len(sys.argv) != 3 or not db.CUSTOM_DB or db.DB_PATH.exists() or not all(Path(p).exists() for p in sys.argv[1:]):
        sys.exit(__doc__ + "\nBoth files must exist, CWS_DB must be set, and the new database must not exist yet.")
    conn = db.connect()
    with conn:
        add_knowledge(conn)
        report = import_recipes(conn, sys.argv[1]) + import_reviews(conn, sys.argv[2])
    db.build_ingredient_knowledge(conn)
    conn.close()
    for name, number in report.items():
        print(f"  {name:28s}{number:>12,}")


if __name__ == "__main__":
    main()
