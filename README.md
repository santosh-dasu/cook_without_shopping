# Cook Without Shopping

Project for the course Recommender Systems, winter semester 2026/27, University of Regensburg (Prof. Bernd Ludwig).

Dasu Sai Santosh, Dilip Reddy, Manohar

## The idea

We often have food at home and still don't know what to cook. Most recipe websites start with a dish and then send
you shopping. We start with the kitchen. You enter what you have, and the app suggests dishes you can cook now or with
one or two extra things. Whatever is missing goes on a shopping list.

The recipes come from the All Recipes data set of the course.

## How to run it

You need Python 3.12 or newer. We tested it with 3.14, the version on the university server.

bash

```bash
pip install -r requirements.txt
python app.py
```

Then open [http://127.0.0.1:5000](http://127.0.0.1:5000). At the first start the app unpacks the recipes into the folder `data`, which takes a
few seconds. Nothing is downloaded.

The tests run with `python test_api.py`. They use a temporary folder, so your own data is not changed. To start again
from zero, stop the app and delete the folder `data`.

## Deployment

We followed the Flask template of the course.

* `from app import app` works, and no second process is needed.
* The app has no fixed addresses, so it also runs under `/groupN/`.
* The database is written to `RECSYS_DATA_DIR`. A new version of the code keeps the existing user data, unless we also
  change the recipe data. In that case the old database is kept under another name.
* Recipes, fonts and scripts are part of the repository. The app does not call other services.
* No model is trained on the server. The only prepared model file is `server_data/neighbours.npz`.

After a deployment, `/groupN/health` should show `"status": "ok"` and 58424 recipes.

## Data

We use all 58,424 recipes. The raw files had some problems, and this is what we did about them:

| Problem                                                               | What we did                                                                     |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Same ingredient with different spellings, like "tomato" and "tomatoe" | Merged them, from 3,309 names to about 3,130                                    |
| Entries that are not food, like "toothpick"                           | Removed 689 entries                                                             |
| No cooking time in 18,096 recipes                                     | Estimated 11,336 of them from the minutes in the steps, shown as "About 35 min" |
| Reviews with broken lines, unknown recipes or duplicates              | Kept 1,033,665 of 1,162,056                                                     |

To check the estimated times, we compared them with 37,896 recipes where the time is known. Half of our estimates were at
most 10 minutes off.

Some things we could not fix. 6,760 recipes still have no time and 11,687 have no rating. The app says so and does not
make up a value. The links to the original recipes are also outdated, so we search All Recipes by the dish name.

The cleaning rules are in `cleaning.py`. The prepared database is already in the repository. To build it again, you need
the two CSV files from the course repository (PowerShell):

powershell

```powershell
pip install pandas
$env:CWS_DB = "full.db"
python import_allrecipes.py all_recipe.csv all_recipe_reviews.csv
python make_server_data.py full.db
python collaborative.py full.db
Remove-Item Env:CWS_DB
```

The last line is important. With `CWS_DB` still set, the app would open `full.db` and not its own database.

## How the recommender works

First, the app compares the kitchen with all recipes and counts what you have and what is missing. All Recipes uses very
exact names, so we wrote rules for this. "Rice" also matches "basmati rice", but "onion" does not match "green onion".

Then the filters remove dishes that don't fit: cooking time, diet, allergies and things the user avoids. If nothing is
left, the app looks for the smallest change that helps, for example 15 more minutes. It never suggests giving up a diet
or an allergy.

The remaining dishes are shown in three groups: ready to cook, one or two things to buy, and a bigger shop. The user can
choose how they are ranked:

| Button in the app    | Name in the code | Ranking                                                            |
| -------------------- | ---------------- | ------------------------------------------------------------------ |
| Uses most of my food | baseline         | Number of your ingredients in the dish                             |
| Least shopping       | improved         | Few missing ingredients, good ratings, and how many cooks tried it |
| For my taste         | hybrid           | Least shopping, plus your taste and more variety                   |

For the taste we use item-based collaborative filtering. Two dishes are similar if the same cooks liked both (cosine
similarity). Pairs with only a few common cooks count less. The similarities are calculated once on a laptop, and the
150 most similar dishes are stored for each dish. If nobody rated the dishes a user liked, we compare the ingredients.

Under "Why this dish?" the app gives the reasons for a suggestion. It also shows what would change without one of your
ingredients, for example that the dish would move to place 8 in "One or two things to buy". For this, the app really
removes the ingredient and ranks the dishes again.

The exact formula is at the top of `recommender.py`.

## Database

We use SQLite. All tables are explained in `schema.sql`.

| Content                 | Tables                                                                                                                                                |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Recipes and ingredients | `recipes`,`recipe_ingredients`,`recipe_steps`,`ingredients`                                                                                   |
| Knowledge base          | `ingredient_synonyms`,`ingredient_families`,`ingredient_parts`,`ingredient_substitutes`,`ingredient_flags`,`recipe_flags`,`aisle_rules` |
| Users                   | `users`,`auth_sessions`,`user_preferences`,`user_pantry`,`user_staples`,`ratings`,`cooked`,`plan_items`,`shopping_*`                |
| Logs                    | `interaction_log`,`recommendation_requests`,`recommendation_items`                                                                              |

We log every list a user sees, with rank and score, and what the user does with it. Passwords are stored as hashes.
Guest accounts are deleted at sign out.

## Files

| File                                                             | Content                                        |
| ---------------------------------------------------------------- | ---------------------------------------------- |
| `app.py`                                                       | Flask server and API                           |
| `recommender.py`                                               | Filters, ranking and explanations              |
| `collaborative.py`                                             | Collaborative filtering                        |
| `food_rules.py`                                                | Rules for allergies, diets and things to avoid |
| `cooking.py`                                                   | Splits recipe texts into short steps           |
| `seed_data.py`                                                 | Synonyms and ingredient families               |
| `db.py`,`schema.sql`                                         | Database                                       |
| `cleaning.py`,`import_allrecipes.py`,`make_server_data.py` | Import and cleaning of the data                |
| `server_data/`                                                 | Prepared recipes and similar dishes            |
| `templates/`,`static/`                                       | User interface                                 |
| `test_api.py`                                                  | Tests                                          |

Our design is in [Figma](https://www.figma.com/design/Gk2W3pClA0GYK2JujU4Ufk).

## Known problems

* The data has no allergy information. We guess it from the names, so users still have to check the packaging. We also
  can't say if a dish is halal or kosher.
* With only a few ingredients, "Ready to cook" sometimes shows strange dishes.
* "For my taste" needs about five liked dishes before it changes much.
* Most recipes are American. Some Indian and German ingredients are not recognised.
* We set most weights of the ranking by hand. The offline evaluation is not part of this step and comes later.
