"""The recommender: ranks every recipe for what a user has at home.

Used by the web server (app.py).

How it works
------------
1. Catalogue loads all recipes once into a sparse matrix R
   (rows = recipes, columns = ingredients, 1 = recipe uses the ingredient).
2. coverage() turns the user's kitchen into a 0/1 vector over ingredients,
   using the knowledge base: "rice" also covers "white rice", "salt and
   pepper" is covered when both salt and pepper are.
3. One matrix product R @ kitchen gives, for every recipe at once, how many
   of its ingredients the user has and how many are missing.
4. Constraints (time, diet, things to avoid, ...) leave out dishes. If nothing is
   left, relaxations() finds the smallest change of the settings that helps (lecture 4).
5. A ranking method turns the counts into a score:

   baseline : number of the user's own ingredients the dish uses
   improved : coverage - 0.18 * missing + 0.05 * (rating - 4) + 0.06 * min(used, 6) + 0.25 * popularity
              (used = how many of the user's own ingredients the dish uses;
              a dish without ratings gets -0.10 instead of the rating part;
              popularity = logarithm of the number of ratings, scaled to 0..1)
   hybrid   : improved + 0.60 * taste, then MMR re-ranking for variety
              taste = item-based collaborative filtering (collaborative.py), scaled to 0..1;
              if none of the liked dishes has neighbours, ingredient similarity instead
   popular  : number of ratings (only used as a reference in the evaluation)

6. The dishes are shown in three groups (ready, one or two to buy, bigger shop) and ranked
   inside each group: a cascade, knowledge-based first, collaborative second (lecture 5).

The weights 0.25 and 0.60 were chosen on one year of older reviews.
"""

import difflib
import itertools
import math
import os
import threading
from dataclasses import dataclass, replace

# The server is shared: one thread is plenty for these small matrix products.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
from scipy import sparse

import collaborative
import db
import food_rules

DIET_LEVEL = {"any": 0, "vegetarian": 1, "vegan": 2}
METHODS = ("baseline", "improved", "hybrid", "popular")

MISSING_PENALTY = 0.18  # improved: cost of each missing ingredient
RATING_WEIGHT = 0.05  # improved: bonus per star above 4
USE_WEIGHT, USE_CAP = 0.06, 6  # improved: bonus per own ingredient used, so trivial dishes don't win
POPULARITY_WEIGHT = 0.25  # improved: dishes many cooks tried go up
TASTE_WEIGHT = 0.60  # hybrid: weight of the liked dishes
MMR_LAMBDA = 0.75  # hybrid: 1 = only relevance, 0 = only variety
MMR_POOL = 200  # hybrid: how many top dishes MMR re-orders
UNRATED_PENALTY = 0.10  # improved: dishes nobody rated go a little lower
MEAL_FROM = 2  # dishes using fewer ingredients than this (besides staples) are not a meal: moved down
SHOWN = {"ready": 20, "few": 30, "more": 20}  # dishes sent to the page per group
WHAT_IF_TRIES = 5  # counterfactual explanations: each try ranks all dishes again
RECENT_DAYS = 14  # dishes cooked in the last two weeks move down ("something new")
PRIOR_RATING, PRIOR_COUNT = 4.0, 5  # shrink ratings of dishes with few reviews
GROUPS = ("ready", "few", "more")
GROUP_LABEL = {"ready": "Ready to cook", "few": "One or two things to buy", "more": "Needs a bigger shop"}
TIME_STEPS = (30, 45, 60, None)  # the time limits a user can choose, None = no limit
MISSING_STEPS = ("1", "2", "any")


@dataclass(frozen=True)
class Constraints:
    """What a dish must fulfil to be suggested."""

    time_limit: int | None = None
    diet: str = "any"
    max_missing: str = "any"
    avoid: tuple = ()  # hidden, also when an ingredient only may contain it
    allergies: tuple = ()  # marked on the dish; hidden as well if hide_allergens is on
    hide_allergens: bool = False


NO_LIMITS = Constraints()


class Catalogue:
    """All recipes and the ingredient knowledge, held in memory."""

    def __init__(self, conn):
        rows = conn.execute(
            "SELECT recipe_id, name, duration_min, estimated_min, diet, avg_rating, n_ratings, kcal "
            "FROM recipes ORDER BY recipe_id"
        ).fetchall()
        self.recipe_ids = np.array([r["recipe_id"] for r in rows])
        self.row_of = {rid: i for i, rid in enumerate(self.recipe_ids)}
        self.names = [r["name"] for r in rows]
        self.time_estimated = np.array([r["duration_min"] is None for r in rows])
        self.time = np.array([r["duration_min"] or r["estimated_min"] or np.nan for r in rows], float)
        self.diet = np.array([DIET_LEVEL.get(r["diet"], 0) for r in rows])
        self.kcal = np.array([r["kcal"] or 0 for r in rows], float)
        self.n_ratings = np.array([r["n_ratings"] or 0 for r in rows], float)
        raw = np.array([r["avg_rating"] if r["avg_rating"] is not None else PRIOR_RATING for r in rows], float)
        # Bayesian average: a 5.0 from one review should not beat a 4.7 from 500.
        self.rating_raw = raw
        self.set_ratings(raw, self.n_ratings)
        self.neighbours = collaborative.load(len(rows))

        ings = conn.execute("SELECT ingredient_id, name, display_name, is_staple FROM ingredients").fetchall()
        self.ing_ids = np.array([r["ingredient_id"] for r in ings])
        self.col_of = {iid: j for j, iid in enumerate(self.ing_ids)}
        self.ing_name = [r["name"] for r in ings]
        self.ing_display = [r["display_name"] for r in ings]

        pairs = [
            p for p in conn.execute("SELECT recipe_id, ingredient_id FROM recipe_ingredients") if p[0] in self.row_of
        ]
        r_idx = [self.row_of[p[0]] for p in pairs]
        c_idx = [self.col_of[p[1]] for p in pairs]
        self.R = sparse.csr_matrix(
            (np.ones(len(pairs), np.float32), (r_idx, c_idx)), shape=(len(self.recipe_ids), len(self.ing_ids))
        )
        self.R.data[:] = 1
        self.n_ing = np.asarray(self.R.sum(axis=1)).ravel()
        self.doc_freq = np.asarray(self.R.sum(axis=0)).ravel()

        # knowledge: general -> specifics, specific -> generals, combined -> parts
        self.specifics, self.generals, self.parts = {}, {}, {}
        for g, s in conn.execute("SELECT general_id, specific_id FROM ingredient_families"):
            gc, sc = self.col_of[g], self.col_of[s]
            self.specifics.setdefault(gc, []).append(sc)
            self.generals.setdefault(sc, []).append(gc)
        for i, p in conn.execute("SELECT ingredient_id, part_id FROM ingredient_parts"):
            self.parts.setdefault(self.col_of[i], []).append(self.col_of[p])
        self.aliases = {
            r["alias"]: self.col_of[r["ingredient_id"]]
            for r in conn.execute("SELECT alias, ingredient_id FROM ingredient_synonyms")
        }
        # ingredients that are not a specific form of another one: shown as suggestions
        self.is_base = np.array([j not in self.generals for j in range(len(self.ing_ids))])
        # what each ingredient contains: allergens ("a:milk") and things people avoid ("v:pork")
        self.flags = {}
        for iid, flag, level in conn.execute("SELECT ingredient_id, flag, level FROM ingredient_flags"):
            self.flags.setdefault(flag, np.zeros(len(self.ing_ids), np.float32))[self.col_of[iid]] = level
        self.name_flags = {}  # the same, found in the dish name
        for rid, flag in conn.execute("SELECT recipe_id, flag FROM recipe_flags"):
            if rid in self.row_of:
                self.name_flags.setdefault(flag, np.zeros(len(self.recipe_ids), bool))[self.row_of[rid]] = True
        self.dish_type = [food_rules.dish_type(n) for n in self.names]
        rules = db.load_aisle_rules(conn)
        self.aisle = [db.aisle_for(n, rules) for n in self.ing_name]

    def set_ratings(self, average, n_ratings):
        """Also used by the evaluation, which may only look at the ratings before the test period."""
        self.n_ratings = n_ratings
        self.rating = (average * n_ratings + PRIOR_RATING * PRIOR_COUNT) / (n_ratings + PRIOR_COUNT)
        self.popularity = np.log1p(n_ratings) / np.log1p(max(n_ratings.max(), 1))

    # ---------------------------------------------------------- kitchen

    def cols(self, ingredient_ids):
        return [self.col_of[i] for i in ingredient_ids if i in self.col_of]

    def coverage(self, cols):
        """0/1 vector over ingredients: everything the given ingredients cover."""
        v = np.zeros(len(self.ing_ids), np.float32)
        for c in cols:
            v[c] = 1
            for s in self.specifics.get(c, ()):  # rice covers white rice
                v[s] = 1
            for g in self.generals.get(c, ()):  # white rice covers rice
                v[g] = 1
        for combo, parts in self.parts.items():  # salt and pepper
            if all(v[p] for p in parts):
                v[combo] = 1
        return v

    def counts(self, pantry_cols, staple_cols):
        """For every recipe: (#ingredients from the pantry, #missing, #needed)."""
        pantry = self.coverage(pantry_cols)
        kitchen = np.maximum(pantry, self.coverage(staple_cols))
        have = self.R @ pantry
        covered = self.R @ kitchen
        missing = self.n_ing - covered
        needed = have + missing  # ingredients that are not just staples
        return have, missing, needed, pantry, kitchen

    # ---------------------------------------------------------- scoring

    def taste(self, rows, liked_rows):
        """0..1 for each recipe in rows: how well it fits the liked dishes. A liked dish itself gets 1."""
        liked_rows = np.asarray(liked_rows, int)
        if len(liked_rows) == 0 or len(rows) == 0:
            return np.zeros(len(rows))
        if self.have_neighbours(liked_rows):
            taste = np.asarray(self.neighbours[liked_rows].sum(axis=0)).ravel()[rows]
            taste = taste / max(taste.max(), 1e-9)
        else:  # cold start: hardly anybody rated the liked dishes, so use their ingredients (switching hybrid)
            taste = self.ingredient_similarity(rows, liked_rows).max(axis=1)
        return np.where(np.isin(rows, liked_rows), 1.0, taste)

    def have_neighbours(self, liked_rows):
        return self.neighbours[liked_rows].nnz > 0

    def ingredient_similarity(self, rows, others):
        """Jaccard similarity of the ingredient sets, one row per recipe in rows."""
        inter = (self.R[rows] @ self.R[others].T).toarray()
        union = self.n_ing[rows][:, None] + self.n_ing[others][None, :] - inter
        return inter / np.maximum(union, 1)

    def score(self, method, rows, have, missing, needed, liked_rows=()):
        """Score for the recipes in rows (higher = better)."""
        if method == "popular":
            return self.n_ratings[rows].astype(float)
        if method == "baseline":
            return have[rows] + 0.001 * self.rating[rows]  # rating only breaks ties
        coverage = have[rows] / np.maximum(needed[rows], 1)
        stars = np.where(self.n_ratings[rows] > 0, RATING_WEIGHT * (self.rating[rows] - 4), -UNRATED_PENALTY)
        s = coverage - MISSING_PENALTY * missing[rows] + stars + USE_WEIGHT * np.minimum(have[rows], USE_CAP)
        s = s + POPULARITY_WEIGHT * self.popularity[rows]
        if method == "hybrid":
            s = s + TASTE_WEIGHT * self.taste(rows, liked_rows)
        return s

    def mmr(self, rows, scores, k):
        """Maximal Marginal Relevance: re-order so the top of the list is varied."""
        order = np.argsort(-scores)[:MMR_POOL]
        rows, scores = rows[order], scores[order]
        if len(rows) <= 1:
            return rows
        span = scores.max() - scores.min()
        rel = (scores - scores.min()) / span if span > 0 else np.ones_like(scores)
        sim = self.ingredient_similarity(rows, rows)
        chosen, left = [], list(range(len(rows)))
        max_sim = np.zeros(len(rows))
        while left and len(chosen) < k:
            vals = MMR_LAMBDA * rel[left] - (1 - MMR_LAMBDA) * max_sim[left]
            best = left[int(np.argmax(vals))]
            chosen.append(best)
            left.remove(best)
            max_sim = np.maximum(max_sim, sim[best])
        return rows[chosen]

    def rank(self, method, pantry_cols, staple_cols, liked_rows=(), exclude_rows=(), k=10, candidates=None):
        """Top-k recipe rows for one user. Used by the offline evaluation."""
        have, missing, needed, _, _ = self.counts(pantry_cols, staple_cols)
        rows = np.flatnonzero(have > 0) if candidates is None else candidates
        if len(exclude_rows):
            rows = np.setdiff1d(rows, exclude_rows)
        if method == "popular":
            rows = np.arange(len(self.recipe_ids)) if candidates is None else rows
            rows = np.setdiff1d(rows, exclude_rows) if len(exclude_rows) else rows
        s = self.score(method, rows, have, missing, needed, liked_rows)
        if method == "hybrid":
            return self.mmr(rows, s, k)
        top = np.argpartition(-s, min(k, len(s) - 1))[:k] if len(s) > k else np.arange(len(s))
        return rows[top[np.argsort(-s[top])]]

    # ---------------------------------------------------------- for the app

    def feasible(self, have, missing, limits):
        """(mask of the dishes that fulfil the constraints, how many each constraint hides)."""
        mask = have > 0
        if limits.diet == "nonveg":
            mask &= self.diet == 0  # only dishes with meat or fish
        else:
            mask &= self.diet >= DIET_LEVEL.get(limits.diet, 0)
        hidden = {"no_time": int((mask & np.isnan(self.time)).sum()) if limits.time_limit else 0}
        if limits.time_limit:
            mask &= self.time <= limits.time_limit  # also leaves out dishes without any time
        if limits.max_missing != "any":
            mask &= missing <= int(limits.max_missing)
        before = int(mask.sum())
        for key in limits.avoid:
            mask &= ~self.recipes_with("v:" + key)
        after_avoid = int(mask.sum())
        if limits.hide_allergens:
            for key in limits.allergies:
                mask &= ~self.recipes_with("a:" + key)
        return mask, hidden | {"avoid": before - after_avoid, "allergens": after_avoid - int(mask.sum())}

    def relaxations(self, have, missing, limits):
        """When no dish fits: the smallest changes of the settings that give dishes (constraint relaxation).

        As few settings as possible are changed, and each as little as possible. Allergies, things to
        avoid and the diet are never relaxed. Returns [{"time": ..., "maxMiss": ..., "dishes": number}].
        """
        longer = [t for t in TIME_STEPS if limits.time_limit and (t is None or t > limits.time_limit)]
        more = [m for m in MISSING_STEPS if limits.max_missing != "any" and (m == "any" or m > limits.max_missing)]
        found = {}
        for time, buy in itertools.product([limits.time_limit, *longer], [limits.max_missing, *more]):
            changed = {}
            if time != limits.time_limit:
                changed["time"] = time
            if buy != limits.max_missing:
                changed["maxMiss"] = buy
            if tuple(changed) not in found:  # the product starts with the smallest steps
                mask, _ = self.feasible(have, missing, replace(limits, time_limit=time, max_missing=buy))
                if mask.any():
                    found[tuple(changed)] = changed | {"dishes": int(mask.sum())}
        fewest = min(map(len, found), default=0)
        return [option for names, option in found.items() if len(names) == fewest]

    def ordered_groups(self, pantry_cols, staple_cols, liked_rows, method, sort, recent, limits):
        """Everything up to the ranked list: (kitchen data, hidden, {group: ranked rows}, {row: score})."""
        kitchen_data = have, missing, needed, _, _ = self.counts(pantry_cols, staple_cols)
        mask, hidden = self.feasible(have, missing, limits)
        rows = np.flatnonzero(mask)
        scores = self.score(method, rows, have, missing, needed, liked_rows)
        ordered = rows[np.argsort(-scores, kind="stable")]
        if method == "hybrid":
            head = self.mmr(rows, scores, MMR_POOL)
            ordered = np.concatenate([head, ordered[~np.isin(ordered, head)]])
        if sort == "fast":
            t = np.where(np.isnan(self.time[ordered]), 1e9, self.time[ordered])
            ordered = ordered[np.argsort(t, kind="stable")]
        elif sort == "rated":
            stars = np.where(self.n_ratings[ordered] > 0, self.rating[ordered], 0)
            ordered = ordered[np.argsort(-stars, kind="stable")]
        else:  # meals first, then single ingredients, then recently cooked
            single = needed[ordered] < (MEAL_FROM if len(pantry_cols) > 1 else 1)
            last = np.where(np.isin(ordered, recent), 2, single)
            ordered = ordered[np.argsort(last, kind="stable")]
        m = missing[ordered]
        groups = {"ready": ordered[m == 0], "few": ordered[(m > 0) & (m <= 2)], "more": ordered[m > 2]}
        return kitchen_data, hidden, groups, dict(zip(rows.tolist(), scores.tolist()))

    def recommend(
        self, pantry_ids, staple_ids, liked_ids, method="improved", sort="best", cooked=None, limits=NO_LIMITS
    ):
        """Grouped recommendations in the format the interface shows. cooked: {recipe_id: days ago}."""
        cooked = cooked or {}
        method = method if method in METHODS else "improved"
        pantry_cols, liked_rows, recent = self.cols(pantry_ids), self.rows(liked_ids), self.recent_rows(cooked)
        (have, missing, _, pantry, kitchen), hidden, ranked, score_of = self.ordered_groups(
            pantry_cols, self.cols(staple_ids), liked_rows, method, sort, recent, limits
        )
        groups = {}
        for group, size in SHOWN.items():
            groups[group] = []
            for place, row in enumerate(ranked[group][:size], 1):
                d = self.card(row, pantry, kitchen, limits.allergies, cooked, score_of[int(row)])
                d["place"] = f"Place {place} in {GROUP_LABEL[group]}"
                d["why"] = self.why(row, d, method, sort, liked_rows)
                groups[group].append(d)
        total = len(score_of)
        return {
            "groups": groups,
            "counts": {g: len(r) for g, r in ranked.items()},
            "total": total,
            "hidden": hidden,
            "relax": [] if total else self.relaxations(have, missing, limits),
            "recent": sum(r in score_of for r in recent) if sort == "best" else 0,
        }

    def rows(self, recipe_ids):
        return [self.row_of[r] for r in recipe_ids if r in self.row_of]

    def recent_rows(self, cooked):
        return self.rows(r for r, days in cooked.items() if days <= RECENT_DAYS)

    def what_if(
        self,
        recipe_id,
        pantry_ids,
        staple_ids,
        liked_ids,
        method="improved",
        sort="best",
        cooked=None,
        limits=NO_LIMITS,
    ):
        """Counterfactual explanation (lecture 6): what would change without one of the user's inputs?

        Removes the ingredients and liked dishes behind this dish one at a time, ranks again, and returns a
        sentence about the ingredient, and one about the liked dish, whose removal moves the dish down most.
        """
        row = self.row_of[recipe_id]
        staple_cols, recent = self.cols(staple_ids), self.recent_rows(cooked or {})

        def place(pantry_cols, liked_rows):
            """(position in the whole list, text)"""
            _, _, ranked, _ = self.ordered_groups(pantry_cols, staple_cols, liked_rows, method, sort, recent, limits)
            before = 0
            for group in GROUPS:
                found = np.flatnonzero(ranked[group] == row)
                if len(found):
                    return before + int(found[0]), f"place {int(found[0]) + 1:,} in {GROUP_LABEL[group]}"
                before += len(ranked[group])
            return before, "not in your list any more"

        pantry_cols, liked_rows = self.cols(pantry_ids), self.rows(liked_ids)
        now, _ = place(pantry_cols, liked_rows)
        uses = self.R[row].indices
        mine = [c for c in pantry_cols if self.coverage([c])[uses].any()][:WHAT_IF_TRIES]
        changes = [[(*place([p for p in pantry_cols if p != c], liked_rows), self.ing_display[c]) for c in mine]]
        if method == "hybrid" and sort == "best":
            liked = [r for r, _ in self.liked_influence(row, liked_rows)][:WHAT_IF_TRIES]
            changes.append([(*place(pantry_cols, [x for x in liked_rows if x != r]), self.names[r]) for r in liked])
        sentences = []
        for options, start in zip(changes, ("Without {}", "If you had not liked {}")):
            position, text, name = max(options, default=(now, "", ""))
            if position > now:
                sentences.append(f"{start.format(name)}, it would be {text}.")
        return sentences

    def liked(self, pantry_ids, staple_ids, liked_ids, allergies=(), cooked=None):
        """The liked dishes, newest first, compared with the kitchen of today."""
        _, _, _, pantry, kitchen = self.counts(self.cols(pantry_ids), self.cols(staple_ids))
        return [self.card(row, pantry, kitchen, allergies, cooked or {}) for row in reversed(self.rows(liked_ids))]

    # ------------------------------------------- allergens and explanations

    def recipes_with(self, flag):
        """True for every recipe whose ingredients or name say that it contains or may contain the flag."""
        v, named = self.flags.get(flag), self.name_flags.get(flag)
        out = np.zeros(len(self.recipe_ids), bool) if v is None else (self.R @ v) > 0
        return out if named is None else out | named

    def allergens_in(self, row, allergies):
        """[{key, label, level, ingredients}] for the user's allergies. level 2 = contains, 1 = may contain."""
        cols = self.R.indices[self.R.indptr[row] : self.R.indptr[row + 1]]
        out = []
        for key in allergies:
            if key not in food_rules.ALLERGENS:
                continue
            v = self.flags.get("a:" + key)
            level = int(v[cols].max()) if v is not None and len(cols) else 0
            named = self.name_flags.get("a:" + key)
            if not level and named is not None and named[row]:
                out.append(
                    {
                        "key": key,
                        "label": food_rules.ALLERGENS[key][0],
                        "level": 1,
                        "ingredients": ["see the dish name"],
                    }
                )
            if level:
                out.append(
                    {
                        "key": key,
                        "label": food_rules.ALLERGENS[key][0],
                        "level": level,
                        "ingredients": [self.ing_display[c] for c in cols if v[c] == level],
                    }
                )
        return sorted(out, key=lambda a: -a["level"])

    def liked_influence(self, row, liked_rows):
        """[(liked row, share of the taste score)] for one dish, the strongest first."""
        others = [r for r in liked_rows if r != row]
        if not others:
            return []
        value = self.neighbours[others][:, [row]].toarray().ravel()
        order = np.argsort(-value)
        return [(others[i], float(value[i] / value.sum())) for i in order if value[i] > 0]

    def why(self, row, d, method, sort, liked_rows):
        """Reasons for this dish. Only things the ranking really used are named (lecture: explanations)."""
        have, missing = list(dict.fromkeys(d["have"])), list(dict.fromkeys(d["missing"]))
        things = lambda n: "1 ingredient" if n == 1 else f"{n} ingredients"
        points = [
            {
                "icon": "check",
                "text": f"Uses {len(have)} of your {'ingredient' if len(have) == 1 else 'ingredients'}: {', '.join(have)}",
            }
        ]
        if not missing:
            points.append({"icon": "check", "text": "You have everything it needs"})
        elif len(missing) <= 4:
            points.append({"icon": "plus", "text": f"Needs {len(missing)} from the shop: {', '.join(missing)}"})
        else:
            points.append({"icon": "plus", "text": f"Needs {len(missing)} things from the shop"})
        short = (
            "You have everything it needs"
            if not missing
            else f"Uses {things(len(have))} you have, needs {len(missing)} more"
        )
        if method in ("improved", "hybrid") and d["n_ratings"]:
            points.append(
                {
                    "icon": "star",
                    "text": f"Rated {d['rating']:.1f} by {d['n_ratings']:,} {'cook' if d['n_ratings'] == 1 else 'cooks'}",
                }
            )
            if not missing and d["n_ratings"] >= 20 and d["rating"] >= 4.5:
                short = f"You have everything, and {d['n_ratings']:,} cooks rate it {d['rating']:.1f}"
        if method == "hybrid":
            influence = self.liked_influence(row, liked_rows)
            if influence:
                short = f"Cooks who liked {self.names[influence[0][0]]} also liked this"
                points.append({"icon": "heart", "text": short})
            elif row in liked_rows:
                points.append({"icon": "heart", "text": "You liked this dish"})
            elif liked_rows and not self.have_neighbours(liked_rows):
                similarity = self.ingredient_similarity([row], liked_rows)[0]
                if similarity.max() >= 0.2:
                    short = f"Similar ingredients to {self.names[liked_rows[similarity.argmax()]]}, which you liked"
                    points.append({"icon": "heart", "text": short})
        if d["cooked_days"] is not None and d["cooked_days"] <= RECENT_DAYS and sort == "best":
            points.append({"icon": "info", "text": "You cooked this recently, so it is further down"})
        if len(have) + len(missing) < MEAL_FROM and sort == "best":
            points.append({"icon": "info", "text": "It uses a single ingredient, so full meals come first"})
        rule = {
            "baseline": "Uses most of my food puts dishes first that use more of your ingredients.",
            "improved": "Least shopping moves dishes up when little is missing and many cooks rated them well.",
            "hybrid": "For my taste also looks at what cooks with the same favourites liked, and mixes different dishes.",
        }[method]
        if sort == "fast":
            rule = "You sorted by time, so the quickest dishes come first."
        elif sort == "rated":
            rule = "You sorted by rating, so the best rated dishes come first."
        points.append({"icon": "info", "text": rule})
        return {"short": short, "points": points}

    def card(self, row, pantry, kitchen, allergies, cooked, score=None):
        """Everything the interface shows about one dish in a list."""
        cols = self.R.indices[self.R.indptr[row] : self.R.indptr[row + 1]]
        have = [self.ing_display[c] for c in cols if pantry[c]]
        missing = [self.ing_display[c] for c in cols if not kitchen[c]]
        t = self.time[row]
        return {
            "id": int(self.recipe_ids[row]),
            "name": self.names[row],
            "time": None if math.isnan(t) else int(t),
            "time_estimated": bool(self.time_estimated[row]),
            "type": self.dish_type[row],
            "kcal": int(round(self.kcal[row])),
            "rating": round(float(self.rating_raw[row]), 1),
            "n_ratings": int(self.n_ratings[row]),
            "diet": {0: "any", 1: "vegetarian", 2: "vegan"}[int(self.diet[row])],
            "have": have,
            "missing": missing,
            "score": None if score is None else round(float(score), 4),
            "allergens": self.allergens_in(row, allergies),
            "cooked_days": cooked.get(int(self.recipe_ids[row])),
        }

    def status_of(self, ingredient_id, pantry, kitchen):
        """'have', 'staple' or 'missing' for one recipe ingredient."""
        c = self.col_of.get(ingredient_id)
        if c is None:
            return "missing"
        return "have" if pantry[c] else ("staple" if kitchen[c] else "missing")

    def suggest(self, pantry_ids, staple_ids, k=8):
        """Ingredients that are often cooked together with what the user has."""
        pantry_cols, staple_cols = self.cols(pantry_ids), self.cols(staple_ids)
        covered = np.maximum(self.coverage(pantry_cols), self.coverage(staple_cols))
        if pantry_cols:
            weight = self.R @ self.coverage(pantry_cols)  # recipes sharing more count more
            co = self.R.T @ weight
            score = co / np.sqrt(np.maximum(self.doc_freq, 1))  # do not just suggest salt
        else:
            score = self.doc_freq.astype(float)
        savoury = np.array([a not in ("Baking", "Spices & herbs") for a in self.aisle])
        ok = self.is_base & (covered == 0) & (self.doc_freq >= 150) & savoury
        order = np.argsort(-np.where(ok, score, -1))[:k]
        return [self.ing_display[c] for c in order if ok[c]]

    def search(self, text, k=8):
        """Autocomplete: ingredient names that start with (or have a word starting with) the text."""
        q = db.normalize_name(text) if text.strip() else ""
        raw = text.strip().lower()
        if len(raw) < 2:
            return []
        hits = []
        for c, name in enumerate(self.ing_name):
            if self.doc_freq[c] == 0:
                continue
            if name in (raw, q):
                rank = -1
            elif name.startswith(raw) or name.startswith(q):
                rank = 0
            elif (" " + raw) in (" " + name):
                rank = 1
            else:
                continue
            hits.append((rank, not self.is_base[c], -self.doc_freq[c], c))
        found = {c for *_, c in hits}
        also = {
            c: alias
            for alias, c in self.aliases.items()
            if alias.startswith(q) and c not in found and self.recipes_using(c)
        }
        hits += [(0, False, -self.doc_freq[c], c) for c in also]
        hits.sort()
        return [
            {"name": self.ing_display[c], "recipes": self.recipes_using(c), "also": also.get(c)} for *_, c in hits[:k]
        ]

    def recipes_using(self, c):
        """Number of recipes with this ingredient or a specific form of it."""
        return int((self.R[:, [c] + self.specifics.get(c, [])].sum(axis=1) > 0).sum())

    def check_name(self, conn, text):
        """{name, suggestions}: the ingredient the text means, or similar names if we do not know it."""
        col = self.col_of.get(db.resolve_ingredient(conn, text))
        if col is not None and self.recipes_using(col):
            return {"name": self.ing_display[col], "suggestions": []}
        names = {n: c for c, n in enumerate(self.ing_name) if self.doc_freq[c] >= 5} | self.aliases
        close = difflib.get_close_matches(db.normalize_name(text), names, n=6, cutoff=0.72)
        return {"name": None, "suggestions": list(dict.fromkeys(self.ing_display[names[n]] for n in close))[:3]}


_catalogue = None
_load_lock = threading.Lock()


def get_catalogue(conn=None):
    """Load the catalogue once per process (about 2 seconds for 58,000 recipes)."""
    global _catalogue
    if _catalogue is None:
        with _load_lock:  # two first requests at once must not load it twice
            if _catalogue is None:
                own = conn is None
                conn = conn or db.connect()
                _catalogue = Catalogue(conn)
                if own:
                    conn.close()
    return _catalogue


def reset_catalogue():
    global _catalogue
    _catalogue = None
