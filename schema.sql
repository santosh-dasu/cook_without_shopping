-- Cook Without Shopping: database schema (SQLite)
-- Four groups of tables:
--   1. Items       : recipes and their features (ingredients, steps, nutrition)
--   2. Knowledge   : synonyms, substitutes, families, allergens, shop aisles
--   3. Users       : users, their preferences, pantry, staples, likes, plan
--   4. Logs        : every interaction and every recommendation list shown
-- Filled by import_allrecipes.py. If you change the recipe tables, raise DATA_VERSION in db.py.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------- 1. ITEMS

CREATE TABLE IF NOT EXISTS ingredients (
    ingredient_id   INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,          -- normalised name, e.g. "tomato"
    display_name    TEXT NOT NULL,                 -- how the UI shows it, e.g. "tomatoes"
    is_staple       INTEGER NOT NULL DEFAULT 0,    -- offered as "things you always have"
    default_staple  INTEGER NOT NULL DEFAULT 0     -- switched on for new users
);

CREATE TABLE IF NOT EXISTS recipes (
    recipe_id       INTEGER PRIMARY KEY,
    source_url      TEXT UNIQUE,                   -- All Recipes recipe_id (a URL)
    name            TEXT NOT NULL,
    duration_min    INTEGER,                       -- as given; NULL if missing (31 %)
    estimated_min   INTEGER,                       -- only if duration_min is missing: worked out from the steps
    diet            TEXT NOT NULL DEFAULT 'any'
                    CHECK (diet IN ('any', 'vegetarian', 'vegan')),
    kcal            REAL,
    protein_g       REAL,
    carbs_g         REAL,
    fat_g           REAL,
    avg_rating      REAL,
    n_ratings       INTEGER NOT NULL DEFAULT 0,
    description     TEXT,
    servings        INTEGER
);

CREATE TABLE IF NOT EXISTS recipe_ingredients (
    recipe_id       INTEGER NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    PRIMARY KEY (recipe_id, ingredient_id)
);
CREATE INDEX IF NOT EXISTS idx_ri_ingredient ON recipe_ingredients(ingredient_id);

CREATE TABLE IF NOT EXISTS recipe_steps (
    recipe_id       INTEGER NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    step_no         INTEGER NOT NULL,
    text            TEXT NOT NULL,
    PRIMARY KEY (recipe_id, step_no)
);

-- ------------------------------------------------------------ 2. KNOWLEDGE

-- "spaghetti" -> pasta, "capsicum" -> bell pepper
CREATE TABLE IF NOT EXISTS ingredient_synonyms (
    alias           TEXT PRIMARY KEY,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id)
);

-- "no butter? use oil". Shown as a tip on the recipe page.
CREATE TABLE IF NOT EXISTS ingredient_substitutes (
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    substitute_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    note            TEXT,
    PRIMARY KEY (ingredient_id, substitute_id)
);

-- A general ingredient covers its specific forms.
-- "rice" covers "white rice" and "basmati rice"; "oil" covers "olive oil".
-- Built from the rules in seed_data.py by db.build_ingredient_knowledge().
CREATE TABLE IF NOT EXISTS ingredient_families (
    general_id      INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    specific_id     INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    PRIMARY KEY (general_id, specific_id)
);
CREATE INDEX IF NOT EXISTS idx_fam_specific ON ingredient_families(specific_id);

-- Combined ingredients. "salt and pepper" = salt + pepper.
CREATE TABLE IF NOT EXISTS ingredient_parts (
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    part_id         INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    PRIMARY KEY (ingredient_id, part_id)
);

-- Which shop aisle an ingredient is in, by keyword. Lower
-- priority numbers are checked first ("garlic powder" before "garlic").
CREATE TABLE IF NOT EXISTS aisle_rules (
    keyword         TEXT PRIMARY KEY,
    aisle           TEXT NOT NULL,
    priority        INTEGER NOT NULL
);

-- What an ingredient contains, from the rules in food_rules.py.
-- flag  'a:milk' = allergen, 'v:pork' = something people avoid
-- level 2 = contains it, 1 = may contain it (depends on the brand)
CREATE TABLE IF NOT EXISTS ingredient_flags (
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    flag            TEXT NOT NULL,
    level           INTEGER NOT NULL,
    PRIMARY KEY (ingredient_id, flag)
);

-- The same flags found in the dish name. "Chicken Alfredo" may contain milk even if
-- the ingredient list only says chicken and potatoes.
CREATE TABLE IF NOT EXISTS recipe_flags (
    recipe_id       INTEGER NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    flag            TEXT NOT NULL,
    PRIMARY KEY (recipe_id, flag)
);

-- ---------------------------------------------------------------- 3. USERS

CREATE TABLE IF NOT EXISTS users (
    user_id         INTEGER PRIMARY KEY,
    username        TEXT UNIQUE,                   -- app users pick a name
    external_id     TEXT UNIQUE,                   -- All Recipes cook_id for imported users
    source          TEXT NOT NULL DEFAULT 'app',   -- 'app' or 'allrecipes'
    display_name    TEXT,
    password_hash   TEXT,                          -- NULL for guests and All Recipes cooks
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- One row per user: the settings panel of the interface.
CREATE TABLE IF NOT EXISTS user_preferences (
    user_id         INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    max_time_min    INTEGER NOT NULL DEFAULT 45,
    diet            TEXT NOT NULL DEFAULT 'any',
    ranking_mode    TEXT NOT NULL DEFAULT 'improved',
    max_missing     TEXT NOT NULL DEFAULT 'any',
    sort_by         TEXT NOT NULL DEFAULT 'best',
    allergies       TEXT NOT NULL DEFAULT '',      -- "milk,peanuts"
    avoid           TEXT NOT NULL DEFAULT '',      -- "pork,alcohol"
    hide_allergens  TEXT NOT NULL DEFAULT '0',
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Ingredients the user has at home right now.
CREATE TABLE IF NOT EXISTS user_pantry (
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    added_at        TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, ingredient_id)
);

-- "Things you always have" switched on by this user.
CREATE TABLE IF NOT EXISTS user_staples (
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    PRIMARY KEY (user_id, ingredient_id)
);

-- Explicit feedback. App "Like" = rating 5 with source 'app_like';
-- All Recipes reviews are imported here with source 'allrecipes'.
CREATE TABLE IF NOT EXISTS ratings (
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    recipe_id       INTEGER NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    rating          REAL NOT NULL,
    source          TEXT NOT NULL DEFAULT 'app_like',
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, recipe_id)
);
CREATE INDEX IF NOT EXISTS idx_ratings_recipe ON ratings(recipe_id);

-- Dishes the user put on the shopping plan.
CREATE TABLE IF NOT EXISTS plan_items (
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    recipe_id       INTEGER NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    added_at        TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, recipe_id)
);

-- Items ticked off on the shopping list.
CREATE TABLE IF NOT EXISTS shopping_bought (
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    bought_at       TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, ingredient_id)
);

-- Dishes the user cooked. Used for "something new": what was cooked recently moves down.
CREATE TABLE IF NOT EXISTS cooked (
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    recipe_id       INTEGER NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    cooked_on       TEXT NOT NULL DEFAULT (date('now')),
    PRIMARY KEY (user_id, recipe_id, cooked_on)
);

-- Shopping list: things the user added by hand ("coffee").
CREATE TABLE IF NOT EXISTS shopping_extra (
    item_id         INTEGER PRIMARY KEY,
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    qty             INTEGER NOT NULL DEFAULT 1,
    unit            TEXT,
    bought          INTEGER NOT NULL DEFAULT 0,
    added_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Shopping list: how many of a missing ingredient the user wants to buy.
CREATE TABLE IF NOT EXISTS shopping_qty (
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    qty             INTEGER NOT NULL DEFAULT 1,
    unit            TEXT,
    PRIMARY KEY (user_id, ingredient_id)
);

-- Shopping list: missing ingredients the user removed ("I'll skip it").
CREATE TABLE IF NOT EXISTS shopping_skip (
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(ingredient_id),
    PRIMARY KEY (user_id, ingredient_id)
);

-- Login sessions: the browser sends the token with every request.
CREATE TABLE IF NOT EXISTS auth_sessions (
    token           TEXT PRIMARY KEY,
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ----------------------------------------------------------------- 4. LOGS

-- Every click that changes something: add_ingredient, like, add_plan,
-- open_details, change_mode, ... payload holds the details as JSON.
CREATE TABLE IF NOT EXISTS interaction_log (
    event_id        INTEGER PRIMARY KEY,
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    session_id      TEXT,
    event_type      TEXT NOT NULL,
    recipe_id       INTEGER REFERENCES recipes(recipe_id) ON DELETE SET NULL,
    ingredient_id   INTEGER REFERENCES ingredients(ingredient_id),
    payload         TEXT,                          -- JSON
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_log_user ON interaction_log(user_id, created_at);

-- Every ranked list the user actually saw (impressions). Together with the
-- interaction log this is what offline evaluation needs later.
CREATE TABLE IF NOT EXISTS recommendation_requests (
    request_id      INTEGER PRIMARY KEY,
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    session_id      TEXT,
    ranking_mode    TEXT NOT NULL,
    params          TEXT,                          -- JSON: pantry, time, diet, filters
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS recommendation_items (
    request_id      INTEGER NOT NULL REFERENCES recommendation_requests(request_id) ON DELETE CASCADE,
    rank            INTEGER NOT NULL,
    recipe_id       INTEGER NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    score           REAL,
    n_missing       INTEGER,
    PRIMARY KEY (request_id, rank)
);
