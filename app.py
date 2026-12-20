"""Web server: serves the interface and a JSON API on top of SQLite.

    python app.py        then open http://127.0.0.1:5000

API overview (all JSON). Routes under /api/users/<id>/ need the header
X-Session: <token> that /api/register, /api/login or /api/guest return.

  GET  /health                              is the app running, how many recipes are loaded
  GET  /api/meta                            staples and aisles (knowledge base)
  GET  /api/ingredients/search?q=tom        autocomplete for the kitchen search box
  GET  /api/ingredients/check?name=tomatos  the ingredient it means, or similar names
  POST /api/register  {name, username, password}
  POST /api/login     {username, password}
  POST /api/guest                           a throw-away guest account
  POST /api/logout

  GET  /api/users/<id>/state                kitchen, staples, likes, plan, settings
  PUT  /api/users/<id>/state                save them (one transaction)
  GET  /api/users/<id>/suggestions          "often cooked with these"
  POST /api/users/<id>/recommend            ranked dishes in three groups; the list is logged
  GET  /api/users/<id>/likes                the liked dishes, compared with the kitchen
  GET  /api/users/<id>/recipes/<recipe_id>  one recipe with have / missing per ingredient
  GET  /api/users/<id>/recipes/<recipe_id>/what-if   what would change without one of the user's inputs
  POST /api/users/<id>/cooked               {recipe_id, on}: cooked today
  GET  /api/users/<id>/shopping             the shopping list, built from the planned dishes
  POST /api/users/<id>/shopping             change it: toggle, qty, remove, add, done, ...
  POST /api/users/<id>/events               log interactions
  GET  /api/users/<id>/summary              counts of what is stored about the user
  GET  /api/stats                           row count of every table (for us, not shown in the app)
"""

import json
import logging
import platform
import re
import secrets
from importlib.metadata import version

from flask import Flask, abort, jsonify, render_template, request
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import cooking
import db
import food_rules
import recommender

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024  # the app only receives small JSON messages

SETTINGS = {  # interface key -> (column, allowed values or None)
    "time": ("max_time_min", None),
    "diet": ("diet", {"any", "nonveg", "vegetarian", "vegan"}),
    "mode": ("ranking_mode", {"baseline", "improved", "hybrid"}),
    "maxMiss": ("max_missing", {"any", "0", "1", "2"}),
    "sort": ("sort_by", {"best", "fast", "rated"}),
    "hideAllergens": ("hide_allergens", {"0", "1"}),
}
CHOICES = {"allergies": set(food_rules.ALLERGENS), "avoid": set(food_rules.AVOID)}  # lists, stored as "milk,peanuts"
UNITS = ["piece", "pack", "bunch", "can", "jar", "bottle", "g", "kg", "ml", "l"]
AISLE_UNIT = {
    "Meat & fish": "pack",
    "Dairy & eggs": "pack",
    "Grains & pasta": "pack",
    "Bakery": "pack",
    "Cans & jars": "can",
    "Oil & vinegar": "bottle",
    "Spices & herbs": "pack",
    "Baking": "pack",
    "Nuts & dried fruit": "pack",
}
NO_TIME_LIMIT = 600
AISLE_ORDER = [
    "Vegetables",
    "Fruit",
    "Meat & fish",
    "Dairy & eggs",
    "Grains & pasta",
    "Bakery",
    "Cans & jars",
    "Oil & vinegar",
    "Spices & herbs",
    "Baking",
    "Nuts & dried fruit",
    "Other",
]
USERNAME = re.compile(r"^[a-z0-9_.-]{3,30}$")


def get_conn():
    return db.connect()


def catalogue():
    return recommender.get_catalogue()


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description="expected a JSON object")
    return data


def require_user(conn, user_id):
    """The user must exist and the request must carry this user's session token."""
    token = request.headers.get("X-Session", "")
    row = conn.execute(
        "SELECT u.user_id, u.username, u.display_name FROM auth_sessions s JOIN users u USING (user_id) "
        "WHERE s.token = ? AND u.user_id = ?",
        (token, user_id),
    ).fetchone()
    if row is None:
        abort(401, description="please sign in again")
    return row


@app.errorhandler(HTTPException)
def json_error(err):
    return jsonify(error=err.description), err.code


@app.errorhandler(Exception)
def unexpected_error(err):
    app.logger.exception("Error in %s %s", request.method, request.path)  # goes to the server log
    return jsonify(error="Something went wrong. Try again."), 500


# ------------------------------------------------------------------ pages


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    """Open this after a deployment: it loads the database and the recommender."""
    cat = catalogue()
    return jsonify(
        status="ok",
        recipes=len(cat.recipe_ids),
        ingredients=len(cat.ing_ids),
        python=platform.python_version(),
        flask=version("flask"),
    )


# ------------------------------------------------------------ items + KB


@app.get("/api/meta")
def meta():
    catalogue()  # after a restart the recipes load here, while the page shows "Loading"
    conn = get_conn()
    staples = conn.execute(
        "SELECT display_name, default_staple FROM ingredients WHERE is_staple = 1 ORDER BY ingredient_id"
    ).fetchall()
    n = conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
    conn.close()
    return jsonify(
        staples=[s["display_name"] for s in staples],
        default_staples=[s["display_name"] for s in staples if s["default_staple"]],
        n_recipes=n,
        allergens=[{"key": k, "label": v[0]} for k, v in food_rules.ALLERGENS.items()],
        avoid=[{"key": k, "label": v[0]} for k, v in food_rules.AVOID.items()],
        units=UNITS,
    )


@app.get("/api/ingredients/search")
def search_ingredients():
    return jsonify(catalogue().search(request.args.get("q", "")))


@app.get("/api/ingredients/check")
def check_ingredient():
    conn = get_conn()
    out = catalogue().check_name(conn, request.args.get("name", "")[:60])
    conn.close()
    return jsonify(out)


# ------------------------------------------------------------------- auth


def new_user(conn, username, display_name, password_hash):
    uid = conn.execute(
        "INSERT INTO users (username, display_name, password_hash) VALUES (?, ?, ?)",
        (username, display_name, password_hash),
    ).lastrowid
    conn.execute("INSERT INTO user_preferences (user_id) VALUES (?)", (uid,))
    conn.execute("INSERT INTO user_staples SELECT ?, ingredient_id FROM ingredients WHERE default_staple = 1", (uid,))
    conn.execute("INSERT INTO interaction_log (user_id, event_type) VALUES (?, 'sign_up')", (uid,))
    return uid


def start_session(conn, uid):
    token = secrets.token_urlsafe(24)
    conn.execute("INSERT INTO auth_sessions (token, user_id) VALUES (?, ?)", (token, uid))
    row = conn.execute("SELECT username, display_name FROM users WHERE user_id = ?", (uid,)).fetchone()
    return {"user_id": uid, "username": row["username"], "name": row["display_name"] or row["username"], "token": token}


@app.post("/api/register")
def register():
    data = body()
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", ""))
    name = str(data.get("name", "")).strip()[:60] or username
    if not USERNAME.match(username):
        abort(400, description="Usernames use 3 to 30 letters, numbers, dots, dashes or underscores.")
    if len(password) < 8:
        abort(400, description="Use at least 8 characters for your password.")
    conn = get_conn()
    with conn:
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            abort(409, description="That username is taken. Try another one or sign in.")
        uid = new_user(conn, username, name, generate_password_hash(password))
        out = start_session(conn, uid)
    conn.close()
    return jsonify(out), 201


@app.post("/api/login")
def login():
    data = body()
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", ""))
    conn = get_conn()
    with conn:
        row = conn.execute(
            "SELECT user_id, password_hash FROM users WHERE username = ? AND source = 'app'", (username,)
        ).fetchone()
        if row is None or not row["password_hash"] or not check_password_hash(row["password_hash"], password):
            abort(401, description="Username or password is not right.")
        conn.execute("INSERT INTO interaction_log (user_id, event_type) VALUES (?, 'sign_in')", (row["user_id"],))
        out = start_session(conn, row["user_id"])
    conn.close()
    return jsonify(out)


@app.post("/api/guest")
def guest():
    conn = get_conn()
    with conn:
        uid = new_user(conn, "guest-" + secrets.token_hex(4), "Guest", None)
        out = start_session(conn, uid)
    conn.close()
    return jsonify(out), 201


@app.post("/api/logout")
def logout():
    conn = get_conn()
    with conn:
        token = request.headers.get("X-Session", "")
        # a guest is told that nothing is kept after signing out, so the guest is deleted with all data
        conn.execute(
            "DELETE FROM users WHERE password_hash IS NULL AND source = 'app' AND username LIKE 'guest-%' "
            "AND user_id IN (SELECT user_id FROM auth_sessions WHERE token = ?)",
            (token,),
        )
        conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
    conn.close()
    return jsonify(ok=True)


# ------------------------------------------------------------------ state


def cooked_days(conn, user_id):
    """{recipe_id: days since the user last cooked it}"""
    return {
        r[0]: r[1]
        for r in conn.execute(
            "SELECT recipe_id, CAST(julianday(date('now')) - julianday(MAX(cooked_on)) AS INTEGER) FROM cooked "
            "WHERE user_id = ? GROUP BY recipe_id",
            (user_id,),
        )
    }


def split(text):
    return [x for x in (text or "").split(",") if x]


def load_kitchen(conn, user_id):
    """Ingredient ids of pantry and staples, liked recipe ids and settings."""

    def ids(sql):
        return [r[0] for r in conn.execute(sql, (user_id,))]

    prefs = conn.execute("SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
    return {
        "pantry": ids("SELECT ingredient_id FROM user_pantry WHERE user_id = ? ORDER BY added_at, rowid"),
        "staples": ids("SELECT ingredient_id FROM user_staples WHERE user_id = ?"),
        "likes": ids("SELECT recipe_id FROM ratings WHERE user_id = ? AND source = 'app_like' ORDER BY created_at"),
        "plan": ids("SELECT recipe_id FROM plan_items WHERE user_id = ? ORDER BY added_at, rowid"),
        "prefs": prefs,
    }


@app.get("/api/users/<int:user_id>/state")
def get_state(user_id):
    conn = get_conn()
    user = require_user(conn, user_id)

    def names(sql):
        return [r[0] for r in conn.execute(sql, (user_id,))]

    state = {
        "name": user["display_name"] or user["username"],
        "ing": names(
            "SELECT i.display_name FROM user_pantry p JOIN ingredients i USING (ingredient_id) "
            "WHERE p.user_id = ? ORDER BY p.added_at, p.rowid"
        ),
        "staples": names(
            "SELECT i.display_name FROM user_staples s JOIN ingredients i USING (ingredient_id) WHERE s.user_id = ?"
        ),
        "likes": names("SELECT recipe_id FROM ratings WHERE user_id = ? AND source = 'app_like' ORDER BY created_at"),
        "plan": names("SELECT recipe_id FROM plan_items WHERE user_id = ? ORDER BY added_at, rowid"),
        "to_buy": shopping_list(conn, user_id)["left"],
    }
    prefs = conn.execute("SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
    if prefs:
        for key, (col, _) in SETTINGS.items():
            state[key] = prefs[col]
        for key in CHOICES:
            state[key] = split(prefs[key])
    conn.close()
    return jsonify(state)


@app.put("/api/users/<int:user_id>/state")
def put_state(user_id):
    """Replace the saved state with what the interface sends, in one transaction."""
    data = body()
    conn = get_conn()
    require_user(conn, user_id)

    def ingredient_ids(key):
        values = data.get(key, [])
        if not isinstance(values, list):
            abort(400, description=f"{key} must be a list")
        ids = []
        for v in values:
            iid = db.resolve_ingredient(conn, v)
            if iid and iid not in ids:
                ids.append(iid)
        return ids

    def recipe_ids(key):
        values = data.get(key, [])
        if not isinstance(values, list):
            abort(400, description=f"{key} must be a list")
        wanted = [int(v) for v in values if str(v).isdigit()]
        if not wanted:
            return []
        marks = ",".join("?" * len(wanted))
        found = {r[0] for r in conn.execute(f"SELECT recipe_id FROM recipes WHERE recipe_id IN ({marks})", wanted)}
        return [r for r in dict.fromkeys(wanted) if r in found]

    def sync(table, column, ids, extra_where=""):
        """Delete rows that are gone, insert new ones; keeps timestamps of rows that stay."""
        old = {r[0] for r in conn.execute(f"SELECT {column} FROM {table} WHERE user_id = ? {extra_where}", (user_id,))}
        for gone in old - set(ids):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ? AND {column} = ? {extra_where}", (user_id, gone))
        return [i for i in ids if i not in old]

    with conn:  # commit at the end, roll back on any error
        if "ing" in data:
            for iid in sync("user_pantry", "ingredient_id", ingredient_ids("ing")):
                conn.execute("INSERT INTO user_pantry (user_id, ingredient_id) VALUES (?, ?)", (user_id, iid))
        if "staples" in data:
            for iid in sync("user_staples", "ingredient_id", ingredient_ids("staples")):
                conn.execute("INSERT INTO user_staples VALUES (?, ?)", (user_id, iid))
        if "likes" in data:
            for rid in sync("ratings", "recipe_id", recipe_ids("likes"), "AND source = 'app_like'"):
                conn.execute(
                    "INSERT OR REPLACE INTO ratings (user_id, recipe_id, rating, source) VALUES (?, ?, 5, 'app_like')",
                    (user_id, rid),
                )
        if "plan" in data:
            for rid in sync("plan_items", "recipe_id", recipe_ids("plan")):
                conn.execute("INSERT INTO plan_items (user_id, recipe_id) VALUES (?, ?)", (user_id, rid))
        updates = {}
        for key, (col, allowed) in SETTINGS.items():
            if key in data:
                value = data[key]
                if key == "time":
                    if not isinstance(value, int) or not 5 <= value <= NO_TIME_LIMIT:
                        abort(400, description="time must be minutes between 5 and 600")
                elif value not in allowed:
                    abort(400, description=f"{key} must be one of {sorted(allowed)}")
                updates[col] = value
        for key, allowed in CHOICES.items():
            if key in data:
                values = data[key]
                if not isinstance(values, list) or not all(isinstance(v, str) and v in allowed for v in values):
                    abort(400, description=f"{key} must be a list of {sorted(allowed)}")
                updates[key] = ",".join(
                    k for k in (food_rules.ALLERGENS if key == "allergies" else food_rules.AVOID) if k in values
                )
        if updates:
            sets = ", ".join(f"{c} = ?" for c in updates)
            conn.execute(
                f"UPDATE user_preferences SET {sets}, updated_at = datetime('now') WHERE user_id = ?",
                (*updates.values(), user_id),
            )
    conn.close()
    return jsonify(ok=True)


# -------------------------------------------------------- recommendations


@app.get("/api/users/<int:user_id>/suggestions")
def suggestions(user_id):
    conn = get_conn()
    require_user(conn, user_id)
    k = load_kitchen(conn, user_id)
    conn.close()
    return jsonify(catalogue().suggest(k["pantry"], k["staples"]))


def ranking_input(conn, user_id, k):
    """The user's kitchen and settings as arguments for the recommender."""
    p = k["prefs"]
    return {
        "pantry_ids": k["pantry"],
        "staple_ids": k["staples"],
        "liked_ids": k["likes"],
        "method": p["ranking_mode"],
        "sort": p["sort_by"],
        "cooked": cooked_days(conn, user_id),
        "limits": recommender.Constraints(
            time_limit=None if p["max_time_min"] >= NO_TIME_LIMIT else p["max_time_min"],
            diet=p["diet"],
            max_missing=p["max_missing"],
            avoid=tuple(split(p["avoid"])),
            allergies=tuple(split(p["allergies"])),
            hide_allergens=p["hide_allergens"] == "1",
        ),
    }


@app.post("/api/users/<int:user_id>/recommend")
def recommend(user_id):
    data = request.get_json(silent=True) or {}
    conn = get_conn()
    require_user(conn, user_id)
    k = load_kitchen(conn, user_id)
    p = k["prefs"]
    out = catalogue().recommend(**ranking_input(conn, user_id, k))
    shown = [d for g in ("ready", "few", "more") for d in out["groups"][g]]
    with conn:  # log the list the user sees: needed for offline evaluation later
        params = {
            "pantry": k["pantry"],
            "staples": k["staples"],
            "time": p["max_time_min"],
            "diet": p["diet"],
            "max_missing": p["max_missing"],
            "sort": p["sort_by"],
            "avoid": split(p["avoid"]),
            "n_likes": len(k["likes"]),
        }
        req = conn.execute(
            "INSERT INTO recommendation_requests (user_id, session_id, ranking_mode, params) VALUES (?, ?, ?, ?)",
            (user_id, data.get("session_id"), p["ranking_mode"], json.dumps(params)),
        ).lastrowid
        conn.executemany(
            "INSERT INTO recommendation_items (request_id, rank, recipe_id, score, n_missing) VALUES (?, ?, ?, ?, ?)",
            [(req, i + 1, d["id"], d["score"], len(d["missing"])) for i, d in enumerate(shown)],
        )
    conn.close()
    out["request_id"] = req
    out["mode"] = p["ranking_mode"]
    return jsonify(out)


@app.get("/api/users/<int:user_id>/likes")
def liked_dishes(user_id):
    conn = get_conn()
    require_user(conn, user_id)
    k = load_kitchen(conn, user_id)
    dishes = catalogue().liked(
        k["pantry"], k["staples"], k["likes"], split(k["prefs"]["allergies"]), cooked_days(conn, user_id)
    )
    conn.close()
    return jsonify(dishes)


@app.get("/api/users/<int:user_id>/recipes/<int:recipe_id>")
def recipe_detail(user_id, recipe_id):
    conn = get_conn()
    require_user(conn, user_id)
    r = conn.execute("SELECT * FROM recipes WHERE recipe_id = ?", (recipe_id,)).fetchone()
    if r is None:
        abort(404, description="unknown recipe")
    k = load_kitchen(conn, user_id)
    cat = catalogue()
    _, _, _, pantry, kitchen = cat.counts(cat.cols(k["pantry"]), cat.cols(k["staples"]))
    ingredients = []
    for row in conn.execute(
        "SELECT ri.ingredient_id, i.display_name FROM recipe_ingredients ri "
        "JOIN ingredients i USING (ingredient_id) WHERE ri.recipe_id = ? ORDER BY ri.rowid",
        (recipe_id,),
    ):
        status = cat.status_of(row["ingredient_id"], pantry, kitchen)
        item = {"id": row["ingredient_id"], "name": row["display_name"], "status": status}
        if status == "missing":
            sub = conn.execute(
                "SELECT s.display_name, x.note FROM ingredient_substitutes x JOIN ingredients s "
                "ON s.ingredient_id = x.substitute_id WHERE x.ingredient_id = ? LIMIT 1",
                (row["ingredient_id"],),
            ).fetchone()
            if sub:
                item["substitute"] = sub["display_name"]
                item["note"] = sub["note"]
        ingredients.append(item)
    row = cat.row_of.get(recipe_id)
    allergies = split(k["prefs"]["allergies"])
    allergens = cat.allergens_in(row, allergies) if row is not None else []
    for item in ingredients:
        item["allergens"] = [a["label"] for a in allergens if item["name"] in a["ingredients"]]
    names = [i["name"] for i in ingredients]
    steps = [
        cooking.parse_step(s[0], names)
        for s in conn.execute("SELECT text FROM recipe_steps WHERE recipe_id = ? ORDER BY step_no", (recipe_id,))
    ]
    url = r["source_url"] if r["source_url"] and str(r["source_url"]).startswith("http") else None
    out = {
        "id": recipe_id,
        "name": r["name"],
        "description": r["description"] or "",
        "time": r["duration_min"] or r["estimated_min"],
        "time_estimated": r["duration_min"] is None,
        "diet": r["diet"],
        "servings": r["servings"],
        "rating": round(r["avg_rating"] or 0, 1),
        "n_ratings": r["n_ratings"],
        "kcal": round(r["kcal"] or 0),
        "protein": round(r["protein_g"] or 0, 1),
        "carbs": round(r["carbs_g"] or 0, 1),
        "fat": round(r["fat_g"] or 0, 1),
        "url": url,
        "ingredients": ingredients,
        "steps": steps,
        "allergens": allergens,
        "type": food_rules.dish_type(r["name"]),
        "liked": recipe_id in k["likes"],
        "planned": recipe_id in k["plan"],
        "cooked_days": cooked_days(conn, user_id).get(recipe_id),
    }
    conn.close()
    return jsonify(out)


@app.get("/api/users/<int:user_id>/recipes/<int:recipe_id>/what-if")
def what_if(user_id, recipe_id):
    conn = get_conn()
    require_user(conn, user_id)
    if recipe_id not in catalogue().row_of:
        abort(404)
    sentences = catalogue().what_if(recipe_id, **ranking_input(conn, user_id, load_kitchen(conn, user_id)))
    conn.close()
    return jsonify(sentences)


@app.post("/api/users/<int:user_id>/cooked")
def set_cooked(user_id):
    """{recipe_id, on}: the user cooked this dish today, or takes it back."""
    data = body()
    rid = data.get("recipe_id")
    conn = get_conn()
    require_user(conn, user_id)
    if not isinstance(rid, int) or not conn.execute("SELECT 1 FROM recipes WHERE recipe_id = ?", (rid,)).fetchone():
        abort(404, description="unknown recipe")
    with conn:
        if data.get("on", True):
            conn.execute("INSERT OR IGNORE INTO cooked (user_id, recipe_id) VALUES (?, ?)", (user_id, rid))
        else:
            conn.execute(
                "DELETE FROM cooked WHERE user_id = ? AND recipe_id = ? AND cooked_on = date('now')", (user_id, rid)
            )
        conn.execute(
            "INSERT INTO interaction_log (user_id, event_type, recipe_id) VALUES (?, ?, ?)",
            (user_id, "cooked" if data.get("on", True) else "not_cooked", rid),
        )
    days = cooked_days(conn, user_id).get(rid)
    conn.close()
    return jsonify(cooked_days=days)


# --------------------------------------------------------------- shopping


def shopping_list(conn, user_id):
    """Missing ingredients of the planned dishes, grouped by aisle, plus own items."""
    cat = catalogue()
    k = load_kitchen(conn, user_id)
    _, _, _, _, kitchen = cat.counts(cat.cols(k["pantry"]), cat.cols(k["staples"]))
    bought = {r[0] for r in conn.execute("SELECT ingredient_id FROM shopping_bought WHERE user_id = ?", (user_id,))}
    skip = {r[0] for r in conn.execute("SELECT ingredient_id FROM shopping_skip WHERE user_id = ?", (user_id,))}
    qty = {r["ingredient_id"]: r for r in conn.execute("SELECT * FROM shopping_qty WHERE user_id = ?", (user_id,))}
    items, dishes = {}, []
    for rid in k["plan"]:
        row = cat.row_of.get(rid)
        if row is None:
            continue
        cols = cat.R.indices[cat.R.indptr[row] : cat.R.indptr[row + 1]]
        need = [int(cat.ing_ids[c]) for c in cols if not kitchen[c] and int(cat.ing_ids[c]) not in skip]
        for c in cols:
            iid = int(cat.ing_ids[c])
            if iid in need:
                saved = qty.get(iid)
                it = items.setdefault(
                    iid,
                    {
                        "id": iid,
                        "name": cat.ing_display[c],
                        "aisle": cat.aisle[c],
                        "qty": saved["qty"] if saved else 1,
                        "unit": (saved and saved["unit"]) or AISLE_UNIT.get(cat.aisle[c], "piece"),
                        "bought": iid in bought,
                        "for": [],
                    },
                )
                it["for"].append(cat.names[row])
        dishes.append(
            {
                "id": rid,
                "name": cat.names[row],
                "missing": len(need),
                "bought": sum(1 for i in need if i in bought),
                "needs": [items[i]["name"] for i in need],
            }
        )
    extras = [
        dict(r)
        for r in conn.execute(
            "SELECT item_id AS id, name, qty, COALESCE(unit, 'pack') AS unit, bought FROM shopping_extra WHERE user_id = ? ORDER BY item_id",
            (user_id,),
        )
    ]
    aisles = []
    for aisle in AISLE_ORDER:
        group = sorted((i for i in items.values() if i["aisle"] == aisle), key=lambda i: i["name"])
        if group:
            aisles.append({"aisle": aisle, "items": group})
    total = len(items) + len(extras)
    done = sum(i["bought"] for i in items.values()) + sum(bool(e["bought"]) for e in extras)
    return {"aisles": aisles, "extras": extras, "dishes": dishes, "total": total, "bought": done, "left": total - done}


@app.get("/api/users/<int:user_id>/shopping")
def get_shopping(user_id):
    conn = get_conn()
    require_user(conn, user_id)
    out = shopping_list(conn, user_id)
    conn.close()
    return jsonify(out)


@app.post("/api/users/<int:user_id>/shopping")
def change_shopping(user_id):
    """One change to the list. action is one of:
    toggle {id}, qty {id, qty, unit}, remove {id}, add {name}, toggle_extra {id}, qty_extra {id, qty, unit},
    remove_extra {id}, remove_dish {id}, done (bought items move into the kitchen)."""
    data = body()
    action = data.get("action")
    conn = get_conn()
    require_user(conn, user_id)
    iid = data.get("id")
    qty = data.get("qty", 1)
    if action not in ("add", "done") and not isinstance(iid, int):
        abort(400, description="id must be a number")
    if not isinstance(qty, int):
        abort(400, description="qty must be a number")
    qty = max(1, min(qty, 9999))
    unit = data.get("unit")
    if unit is not None and unit not in UNITS:
        abort(400, description=f"unit must be one of {UNITS}")
    if (
        action in ("toggle", "qty", "remove")
        and not conn.execute("SELECT 1 FROM ingredients WHERE ingredient_id = ?", (iid,)).fetchone()
    ):
        abort(404, description="unknown ingredient")
    with conn:
        if action == "toggle":
            if (
                conn.execute(
                    "DELETE FROM shopping_bought WHERE user_id = ? AND ingredient_id = ?", (user_id, iid)
                ).rowcount
                == 0
            ):
                conn.execute("INSERT INTO shopping_bought (user_id, ingredient_id) VALUES (?, ?)", (user_id, iid))
        elif action == "qty":
            conn.execute(
                "INSERT OR REPLACE INTO shopping_qty (user_id, ingredient_id, qty, unit) VALUES (?, ?, ?, ?)",
                (user_id, iid, qty, unit),
            )
        elif action == "remove":
            conn.execute("INSERT OR IGNORE INTO shopping_skip VALUES (?, ?)", (user_id, iid))
        elif action == "add":
            name = str(data.get("name", "")).strip()[:60]
            if not name:
                abort(400, description="type what you want to add")
            conn.execute("INSERT INTO shopping_extra (user_id, name) VALUES (?, ?)", (user_id, name))
        elif action == "toggle_extra":
            conn.execute(
                "UPDATE shopping_extra SET bought = 1 - bought WHERE user_id = ? AND item_id = ?", (user_id, iid)
            )
        elif action == "qty_extra":
            conn.execute(
                "UPDATE shopping_extra SET qty = ?, unit = COALESCE(?, unit) WHERE user_id = ? AND item_id = ?",
                (qty, unit, user_id, iid),
            )
        elif action == "remove_extra":
            conn.execute("DELETE FROM shopping_extra WHERE user_id = ? AND item_id = ?", (user_id, iid))
        elif action == "remove_dish":
            conn.execute("DELETE FROM plan_items WHERE user_id = ? AND recipe_id = ?", (user_id, iid))
        elif action == "done":
            moved = [
                r[0] for r in conn.execute("SELECT ingredient_id FROM shopping_bought WHERE user_id = ?", (user_id,))
            ]
            for m in moved:
                conn.execute("INSERT OR IGNORE INTO user_pantry (user_id, ingredient_id) VALUES (?, ?)", (user_id, m))
                conn.execute("DELETE FROM shopping_qty WHERE user_id = ? AND ingredient_id = ?", (user_id, m))
            conn.execute("DELETE FROM shopping_bought WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM shopping_extra WHERE user_id = ? AND bought = 1", (user_id,))
        else:
            abort(400, description="unknown action")
        conn.execute(
            "INSERT INTO interaction_log (user_id, event_type, ingredient_id, payload) VALUES (?, ?, ?, ?)",
            (
                user_id,
                "shopping_" + action,
                iid if action in ("toggle", "qty", "remove") and isinstance(iid, int) else None,
                json.dumps({k: v for k, v in data.items() if k != "action"}),
            ),
        )
    out = shopping_list(conn, user_id)
    conn.close()
    return jsonify(out)


# ------------------------------------------------------------------- logs


@app.post("/api/users/<int:user_id>/events")
def log_events(user_id):
    data = body()
    events = data.get("events", [])
    if not isinstance(events, list) or len(events) > 200:
        abort(400, description="events must be a list of at most 200 items")
    conn = get_conn()
    require_user(conn, user_id)
    with conn:
        for e in events:
            if not isinstance(e, dict) or not e.get("type"):
                continue
            rid = e.get("recipe_id")
            if rid is not None and not conn.execute("SELECT 1 FROM recipes WHERE recipe_id = ?", (rid,)).fetchone():
                rid = None
            iid = db.resolve_ingredient(conn, e["ingredient"]) if e.get("ingredient") else None
            conn.execute(
                "INSERT INTO interaction_log (user_id, session_id, event_type, recipe_id, ingredient_id, payload) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    user_id,
                    data.get("session_id"),
                    str(e["type"])[:40],
                    rid,
                    iid,
                    json.dumps(e.get("payload")) if e.get("payload") is not None else None,
                ),
            )
    conn.close()
    return jsonify(ok=True, logged=len(events))


@app.get("/api/users/<int:user_id>/summary")
def summary(user_id):
    conn = get_conn()
    user = require_user(conn, user_id)

    def count(sql):
        return conn.execute(sql, (user_id,)).fetchone()[0]

    out = {
        "username": user["username"],
        "counts": {
            "pantry": count("SELECT COUNT(*) FROM user_pantry WHERE user_id = ?"),
            "likes": count("SELECT COUNT(*) FROM ratings WHERE user_id = ? AND source = 'app_like'"),
            "plan": count("SELECT COUNT(*) FROM plan_items WHERE user_id = ?"),
            "events": count("SELECT COUNT(*) FROM interaction_log WHERE user_id = ?"),
            "recommendation_lists": count("SELECT COUNT(*) FROM recommendation_requests WHERE user_id = ?"),
        },
    }
    conn.close()
    return jsonify(out)


@app.get("/api/stats")
def stats():
    conn = get_conn()
    tables = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    out = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
    conn.close()
    return jsonify(out)


if __name__ == "__main__":  # only on a laptop; the server imports app through mod_wsgi
    logging.basicConfig(level=logging.INFO)
    recommender.get_catalogue()  # load the recipes before the first request
    app.run(host="127.0.0.1", port=5000)